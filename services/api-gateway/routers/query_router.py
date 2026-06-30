import uuid
import asyncio
from typing import Dict, Any
from fastapi import APIRouter, Depends, Request, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from shared.models.query_models import QueryRequest, QueryIntent
from shared.models.dag_models import NodeType
from shared.db.connection import get_db
from shared.db.models import Query, DBExecutionDAG, DBExecutionTask
from shared.utils.telemetry import get_tracer
from shared.utils.cache import CacheClient
from shared.kafka.kafka_producer import SharedKafkaProducer
from auth.jwt import get_current_user, TokenData
from auth.rbac import require_permission, Permission
from middleware.rate_limiter import RateLimiter

router = APIRouter(prefix="/api/v1")
rate_limiter = RateLimiter(limit=100, window_secs=60)
tracer = get_tracer("api-gateway")

@router.post("/query", response_model=Dict[str, Any], status_code=status.HTTP_201_CREATED)
async def submit_query(
    query_req: QueryRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    token_data: TokenData = Depends(require_permission(Permission.QUERY_SUBMIT))
):
    # Enforce sliding-window rate limit
    await rate_limiter.check_rate_limit(request, token_data)

    query_id = uuid.uuid4()

    with tracer.start_as_current_span("query.submit") as span:
        span.set_attribute("query_id", str(query_id))
        span.set_attribute("user_id", token_data.user_id)

        # Check Semantic Cache (cache-first: the cheapest rate limiter — a hit
        # never touches the downstream pipeline or any paid API). Embed the real
        # query via Gemini (768-d) so semantically-similar queries actually match.
        try:
            cache = request.app.state.cache
            from shared.utils.embeddings import GeminiEmbedder
            query_embedding = await GeminiEmbedder().embed(query_req.query_text)
            cached_result = await cache.get_semantic_cache(query_embedding, threshold=0.95)

            if cached_result:
                span.set_attribute("cache_hit", True)
                return {
                    "query_id": str(query_id),
                    "status": "success",
                    "cached": True,
                    "estimated_latency_ms": 15,
                    "response": cached_result.get("response", "")
                }
        except Exception:
            pass

        # Create record in PostgreSQL
        db_query = Query(
            id=query_id,
            query_text=query_req.query_text,
            token_budget=query_req.token_budget,
            latency_budget_ms=query_req.latency_budget_ms,
            user_id=token_data.user_id,
            metadata=query_req.metadata
        )
        db.add(db_query)
        await db.commit()

        # Publish to Kafka "query.submitted"
        producer: SharedKafkaProducer = request.app.state.kafka_producer
        kafka_payload = {
            "query_id": str(query_id),
            "query_text": query_req.query_text,
            "user_id": token_data.user_id,
            "token_budget": query_req.token_budget,
            "latency_budget_ms": query_req.latency_budget_ms,
            "metadata": query_req.metadata
        }
        await producer.publish("query.submitted", kafka_payload, key=str(query_id))

        return {
            "query_id": str(query_id),
            "status": "queued",
            "estimated_latency_ms": 1500  # Default initial estimate
        }

@router.get("/execution/{query_id}", response_model=Dict[str, Any])
async def get_execution_status(
    query_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    token_data: TokenData = Depends(require_permission(Permission.QUERY_READ))
):
    cache: CacheClient = request.app.state.cache
    cache_key = f"aarex:execution_status_cache:{query_id}"
    
    # Try fetching from cache first
    cached_val = await cache.client.get(cache_key)
    if cached_val:
        import orjson
        return orjson.loads(cached_val)

    try:
        q_uuid = uuid.UUID(query_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid query_id format")

    # Fetch ExecutionDAG and associated tasks
    dag_query = await db.execute(
        select(DBExecutionDAG).filter(DBExecutionDAG.query_id == q_uuid)
    )
    db_dag = dag_query.scalars().first()
    if not db_dag:
        raise HTTPException(status_code=404, detail="Execution DAG not found for this query")

    tasks_query = await db.execute(
        select(DBExecutionTask).filter(DBExecutionTask.dag_id == db_dag.id)
    )
    db_tasks = tasks_query.scalars().all()

    # Form response payload
    response_data = {
        "dag_id": str(db_dag.id),
        "query_id": str(db_dag.query_id),
        "planner_strategy": db_dag.planner_strategy,
        "status": db_dag.status,
        "total_nodes": db_dag.total_nodes,
        "created_at": db_dag.created_at.isoformat() if db_dag.created_at else None,
        "started_at": db_dag.started_at.isoformat() if db_dag.started_at else None,
        "completed_at": db_dag.completed_at.isoformat() if db_dag.completed_at else None,
        "tasks": [
            {
                "task_id": str(t.id),
                "dag_node_id": t.dag_node_id,
                "node_type": t.node_type,
                "status": t.status,
                "latency_ms": t.latency_ms,
                "error_msg": t.error_msg,
                "result_summary": t.result_summary,
                "worker_id": t.worker_id,
                "started_at": t.started_at.isoformat() if t.started_at else None,
                "completed_at": t.completed_at.isoformat() if t.completed_at else None
            }
            for t in db_tasks
        ]
    }

    # Cache response in Redis for 30 seconds
    import orjson
    await cache.client.set(cache_key, orjson.dumps(response_data), ex=30)
    
    return response_data

@router.get("/execution/{query_id}/stream")
async def stream_execution_events(
    query_id: str,
    request: Request,
    token_data: TokenData = Depends(require_permission(Permission.QUERY_READ))
):
    cache: CacheClient = request.app.state.cache

    async def event_generator():
        pubsub = cache.client.pubsub()
        channel_name = f"aarex:execution:{query_id}"
        await pubsub.subscribe(channel_name)
        
        try:
            # Yield initial connection confirmation
            yield f"data: {{\"event\": \"connected\", \"channel\": \"{channel_name}\"}}\n\n"
            
            while True:
                # Check for messages on the pub/sub channel
                message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
                if message:
                    data = message['data'].decode('utf-8')
                    yield f"data: {data}\n\n"
                else:
                    # Keep-alive heartbeat ping
                    yield "data: {\"event\": \"ping\"}\n\n"
                await asyncio.sleep(0.5)
        except asyncio.CancelledError:
            pass
        finally:
            await pubsub.unsubscribe(channel_name)
            await pubsub.close()

    return StreamingResponse(event_generator(), media_type="text/event-stream")
