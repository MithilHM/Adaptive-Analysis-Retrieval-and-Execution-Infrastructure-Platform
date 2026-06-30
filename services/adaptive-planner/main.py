import os
import time
import uuid
import asyncio
import threading
from contextlib import asynccontextmanager
from typing import Dict, Any
from fastapi import FastAPI, HTTPException, status, Request
from prometheus_fastapi_instrumentator import Instrumentator
from sqlalchemy.future import select
from sqlalchemy.ext.asyncio import AsyncSession
import orjson

from shared.db.connection import AsyncSessionLocal, engine
from shared.db.models import Query, DBExecutionDAG, DBExecutionTask, DBPlannerDecision
from shared.models.query_models import QueryIntent
from shared.utils.telemetry import setup_telemetry
from shared.utils.cache import CacheClient
from shared.utils.logging import configure_logging, get_logger
from shared.utils.metrics import aarex_dag_nodes_total
from shared.kafka.kafka_producer import SharedKafkaProducer
from planner.decision_engine import AdaptivePlannerEngine, PlannerDecision
from planner.dag_builder import DAGBuilder

# Configure structured logging
configure_logging("adaptive-planner")
logger = get_logger("adaptive-planner-main")

# Background thread handle
consumer_thread_handle = None
consumer_active = True

def run_background_consumer(producer: SharedKafkaProducer):
    """Sync thread run loop for Kafka consumer."""
    global consumer_active
    from kafka import KafkaConsumer
    
    servers = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
    logger.info("Starting background classified consumer...", bootstrap_servers=servers)
    
    try:
        consumer = KafkaConsumer(
            "query.classified",
            bootstrap_servers=servers,
            value_deserializer=lambda v: orjson.loads(v),
            group_id="adaptive-planner-group",
            auto_offset_reset='latest'
        )
    except Exception as e:
        logger.error("Failed to connect classified consumer to Kafka", error=str(e))
        return
        
    while consumer_active:
        try:
            # Poll messages with 1s timeout so we can exit cleanly
            msg_pack = consumer.poll(timeout_ms=1000)
            for tp, messages in msg_pack.items():
                for msg in messages:
                    payload = msg.value
                    logger.info("Classified event received", topic=msg.topic, partition=msg.partition)
                    
                    # Message schema check
                    event_data = payload.get("data", payload)
                    intent = QueryIntent(**event_data)
                    
                    # Run planning
                    asyncio.run(process_classification_event(intent, producer))
        except Exception as e:
            logger.error("Error in classified consumer loop", error=str(e))
            time.sleep(2)
            
    consumer.close()
    logger.info("Classified consumer thread stopped clean.")

async def process_classification_event(intent: QueryIntent, producer: SharedKafkaProducer):
    """Processes classified query, generates plan and DAG, and saves to database."""
    logger.info("Processing classification event", query_id=str(intent.query_id))
    
    decision = AdaptivePlannerEngine.plan(intent)
    dag = DAGBuilder.build_dag(intent.query_id, decision)
    
    # Save to Database
    async with AsyncSessionLocal() as session:
        try:
            # 1. Create DBExecutionDAG
            db_dag = DBExecutionDAG(
                id=dag.dag_id,
                query_id=dag.query_id,
                dag_json=dag.model_dump()["nodes"],
                planner_strategy=dag.planner_strategy,
                status=dag.status,
                total_nodes=len(dag.nodes)
            )
            session.add(db_dag)
            
            # 2. Add tasks matching nodes
            for node in dag.nodes:
                db_task = DBExecutionTask(
                    id=uuid.uuid4(),
                    dag_id=dag.dag_id,
                    dag_node_id=node.node_id,
                    node_type=node.node_type,
                    status=node.status
                )
                session.add(db_task)
                
            # 3. Save DBPlannerDecision
            db_decision = DBPlannerDecision(
                id=uuid.uuid4(),
                query_id=dag.query_id,
                retrieval_strategies={
                    "bm25": decision.use_bm25,
                    "vector": decision.use_vector,
                    "graph": decision.use_graph,
                    "temporal": decision.use_temporal
                },
                reranking_enabled=decision.enable_reranking,
                verification_enabled=decision.enable_verification,
                cache_hit=False,
                token_allocation={"budget": decision.token_budget},
                cost_estimate=0.0,
                latency_estimate_ms=decision.estimated_latency_ms
            )
            session.add(db_decision)
            
            await session.commit()
            logger.info("Execution DAG and plan saved successfully", query_id=str(intent.query_id), dag_id=str(dag.dag_id))
        except Exception as e:
            await session.rollback()
            logger.error("Failed to commit DAG execution to Postgres", error=str(e))
            return
            
    # Publish to Kafka "dag.created"
    await producer.publish("dag.created", dag.model_dump(), key=str(dag.dag_id))

@asynccontextmanager
async def lifespan(app: FastAPI):
    global consumer_thread_handle, consumer_active
    
    logger.info("Initializing Adaptive Planner...")
    setup_telemetry("adaptive-planner")
    
    cache = CacheClient()
    app.state.cache = cache
    
    kafka_producer = SharedKafkaProducer()
    app.state.kafka_producer = kafka_producer
    
    # Start background thread consumer
    consumer_active = True
    consumer_thread_handle = threading.Thread(
        target=run_background_consumer, 
        args=(kafka_producer,), 
        daemon=True
    )
    consumer_thread_handle.start()
    
    yield
    
    # Shutdown
    logger.info("Shutting down Adaptive Planner...")
    consumer_active = False
    if consumer_thread_handle:
        consumer_thread_handle.join(timeout=3)
    await cache.close()
    kafka_producer.close()
    logger.info("Adaptive Planner components shut down clean.")

app = FastAPI(
    title="AARE-X Adaptive Planner",
    version="2.0.0",
    lifespan=lifespan
)

@app.post("/plan", response_model=Dict[str, Any])
@app.post("/api/v1/plan", response_model=Dict[str, Any])
async def create_plan(intent: QueryIntent):
    """Synchronous route to compute planner decisions and execution DAGs."""
    logger.info("Received plan request", query_id=str(intent.query_id))
    start_time = time.time()
    
    decision = AdaptivePlannerEngine.plan(intent)
    dag = DAGBuilder.build_dag(intent.query_id, decision)
    
    latency = (time.time() - start_time) * 1000
    logger.info("Sync plan generated successfully", query_id=str(intent.query_id), latency_ms=round(latency, 2))
    
    return {
        "dag_id": str(dag.dag_id),
        "dag": dag.model_dump(),
        "decision": decision.to_dict()
    }

@app.get("/plan/{query_id}", response_model=Dict[str, Any])
@app.get("/api/v1/plan/{query_id}", response_model=Dict[str, Any])
async def get_plan(query_id: str):
    """Retrieves computed plan and execution status from PostgreSQL."""
    try:
        q_uuid = uuid.UUID(query_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid query_id format")
        
    async with AsyncSessionLocal() as session:
        # Fetch DAG
        dag_query = await session.execute(
            select(DBExecutionDAG).filter(DBExecutionDAG.query_id == q_uuid)
        )
        db_dag = dag_query.scalars().first()
        if not db_dag:
            raise HTTPException(status_code=404, detail="Execution DAG not found")
            
        # Fetch Decision
        dec_query = await session.execute(
            select(DBPlannerDecision).filter(DBPlannerDecision.query_id == q_uuid)
        )
        db_dec = dec_query.scalars().first()
        
        # Fetch Tasks
        tasks_query = await session.execute(
            select(DBExecutionTask).filter(DBExecutionTask.dag_id == db_dag.id)
        )
        db_tasks = tasks_query.scalars().all()
        
        return {
            "dag_id": str(db_dag.id),
            "query_id": str(db_dag.query_id),
            "planner_strategy": db_dag.planner_strategy,
            "status": db_dag.status,
            "decision": {
                "strategies": db_dec.retrieval_strategies if db_dec else {},
                "reranking_enabled": db_dec.reranking_enabled if db_dec else False,
                "verification_enabled": db_dec.verification_enabled if db_dec else False,
                "token_allocation": db_dec.token_allocation if db_dec else {},
                "latency_estimate_ms": db_dec.latency_estimate_ms if db_dec else 0.0
            } if db_dec else None,
            "tasks": [
                {
                    "node_id": t.dag_node_id,
                    "node_type": t.node_type,
                    "status": t.status,
                    "latency_ms": t.latency_ms
                }
                for t in db_tasks
            ]
        }

@app.get("/plan/{query_id}/visualize", response_model=Dict[str, Any])
@app.get("/api/v1/plan/{query_id}/visualize", response_model=Dict[str, Any])
async def visualize_query_plan(query_id: str):
    """Generates ReactFlow-compatible nodes and edges layout."""
    try:
        q_uuid = uuid.UUID(query_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid query_id format")
        
    async with AsyncSessionLocal() as session:
        dag_query = await session.execute(
            select(DBExecutionDAG).filter(DBExecutionDAG.query_id == q_uuid)
        )
        db_dag = dag_query.scalars().first()
        if not db_dag:
            raise HTTPException(status_code=404, detail="Execution DAG not found")
            
        tasks_query = await session.execute(
            select(DBExecutionTask).filter(DBExecutionTask.dag_id == db_dag.id)
        )
        db_tasks = tasks_query.scalars().all()
        
        # We rebuild an ExecutionDAG instance to feed into visualize_dag
        from shared.models.dag_models import DAGNode
        nodes = [
            DAGNode(
                node_id=t.dag_node_id,
                node_type=t.node_type,
                dependencies=[],  # Dependencies not strictly used for coordinates in visualizer
                status=t.status
            )
            for t in db_tasks
        ]
        
        # Populate dependencies for correct edge drawings
        nodes_map = {n.node_id: n for n in nodes}
        # In a real setup, we parse dependencies from the stored DAG JSON or models
        # Let's read from the nodes list we built
        # For coordinates layout we need edge source/target:
        # We can construct the default dependencies based on built-in rules or parse them
        # Let's parse dependencies using simple rules matching our DAG structure
        for n in nodes:
            if n.node_id in ["n_retrieve_bm25", "n_retrieve_vector", "n_retrieve_graph", "n_retrieve_temporal"]:
                n.dependencies = ["n_cache_check"]
            elif n.node_id == "n_fusion":
                n.dependencies = [x for x in ["n_retrieve_bm25", "n_retrieve_vector", "n_retrieve_graph", "n_retrieve_temporal"] if x in nodes_map]
            elif n.node_id == "n_rerank":
                n.dependencies = ["n_fusion"]
            elif n.node_id == "n_verify":
                n.dependencies = ["n_rerank"] if "n_rerank" in nodes_map else ["n_fusion"]
            elif n.node_id == "n_compress":
                n.dependencies = ["n_verify"] if "n_verify" in nodes_map else ["n_rerank"] if "n_rerank" in nodes_map else ["n_fusion"]
            elif n.node_id in ["n_generate", "n_cache_write"]:
                n.dependencies = ["n_compress"]

        from shared.models.dag_models import ExecutionDAG
        rebuild_dag = ExecutionDAG(
            dag_id=db_dag.id,
            query_id=db_dag.query_id,
            nodes=nodes,
            planner_strategy=db_dag.planner_strategy,
            status=db_dag.status
        )
        
        return DAGBuilder.visualize_dag(rebuild_dag)

@app.get("/strategies", response_model=Dict[str, Any])
@app.get("/api/v1/strategies", response_model=Dict[str, Any])
async def get_strategies_stats():
    """Aggregates strategy usage count from PostgreSQL planner decisions."""
    async with AsyncSessionLocal() as session:
        # Simple count group by
        from sqlalchemy import func
        res = await session.execute(
            select(DBExecutionDAG.planner_strategy, func.count(DBExecutionDAG.id))
            .group_by(DBExecutionDAG.planner_strategy)
        )
        stats = {strategy: count for strategy, count in res.all()}
        return {"strategy_usage": stats}

@app.get("/health", status_code=status.HTTP_200_OK)
@app.get("/api/v1/health", status_code=status.HTTP_200_OK)
async def health_check(request: Request):
    checks = {}
    
    # 1. DB check
    try:
        async with engine.connect() as conn:
            await conn.execute(select(1))
        checks["database"] = "healthy"
    except Exception as e:
        checks["database"] = f"unhealthy: {str(e)}"
        
    # 2. Redis check
    try:
        cache: CacheClient = request.app.state.cache
        await cache.client.ping()
        checks["redis"] = "healthy"
    except Exception as e:
        checks["redis"] = f"unhealthy: {str(e)}"
        
    # 3. Kafka check
    checks["kafka_consumer"] = "active" if consumer_active and (consumer_thread_handle and consumer_thread_handle.is_alive()) else "inactive"
    
    overall_status = "ok" if all(v == "healthy" or v == "active" for v in checks.values()) else "degraded"
    return {
        "status": overall_status,
        "checks": checks
    }

# Prometheus Instrumentator
Instrumentator().instrument(app).expose(app, endpoint="/metrics")
