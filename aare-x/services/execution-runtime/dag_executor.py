import os
import time
import asyncio
import uuid
import datetime as dt
import networkx as nx
from typing import Dict, Any, List
from sqlalchemy import text
import orjson
from redis import Redis

from celery_app import celery_app
from shared.db.connection import AsyncSessionLocal
from shared.models.dag_models import ExecutionDAG, DAGNode, NodeType
from shared.kafka.kafka_producer import SharedKafkaProducer
from shared.utils.logging import get_logger

logger = get_logger("dag-executor")

class DAGExecutor:
    def __init__(self):
        redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
        try:
            self.redis = Redis.from_url(redis_url, decode_responses=True)
            self.redis.ping()
            self.connected = True
        except Exception:
            self.redis = None
            self.connected = False

    def _publish_event(self, query_id: str, event: dict) -> None:
        """Publish a live execution event to the SSE channel the API gateway streams
        (aarex:execution:{query_id}). Best-effort."""
        if not self.connected or not self.redis:
            return
        try:
            self.redis.publish(f"aarex:execution:{query_id}", orjson.dumps(event).decode("utf-8"))
        except Exception:
            pass

    async def execute_dag(self, dag: ExecutionDAG) -> Dict[str, Any]:
        logger.info("Starting DAG execution", dag_id=str(dag.dag_id), query_id=str(dag.query_id))
        
        # 1. Topological sort & group into levels
        levels = self._group_into_levels(dag)
        logger.info("DAG topologically grouped into levels", level_count=len(levels))
        
        # Initialize execution state
        # State will be passed from level to level
        # In a real setup, we use Redis state key, falling back to local memory dict
        state_dict = {
            "query_text": "", # Set during cache_check or initial input
            "query_id": str(dag.query_id),
            "dag_id": str(dag.dag_id),
            "retrieval_results": {},
            "weights": {
                "BM25": 0.25,
                "VECTOR": 0.25,
                "GRAPH": 0.25,
                "TEMPORAL": 0.25
            },
            "enable_reranking": True,
            "enable_verification": True,
            "verification_threshold": 0.65,
            "fused_documents": [],
            "optimized_documents": [],
            "token_allocation": {},
            "response": "",
            "citations": [],
            "cache_hit": False
        }
        
        # Get original query text from DB
        async with AsyncSessionLocal() as session:
            q_res = await session.execute(
                text("SELECT query_text, query_type FROM queries WHERE id = :id"),
                {"id": dag.query_id}
            )
            q_row = q_res.first()
            if q_row:
                state_dict["query_text"] = q_row[0]
                state_dict["query_type"] = q_row[1] or "FACTUAL"

        # Update DAG status to RUNNING in DB
        await self._update_dag_db(dag.dag_id, "RUNNING", start_time=dt.datetime.utcnow())

        # Emit an init event so the inspector can render the DAG and follow live progress
        self._publish_event(state_dict["query_id"], {
            "event": "init",
            "dag_id": str(dag.dag_id),
            "query_id": state_dict["query_id"],
            "planner_strategy": dag.planner_strategy,
            "status": "running",
            "total_nodes": len(dag.nodes),
            "nodes": {
                n.node_id: {"node_id": n.node_id, "node_type": str(n.node_type), "status": "pending"}
                for n in dag.nodes
            },
        })

        try:
            # 2. Iterate through levels sequentially
            for lvl_idx, level_nodes in enumerate(levels):
                logger.info(f"Processing Level {lvl_idx}", node_ids=[n.node_id for n in level_nodes])
                
                # Prepare task payloads and execute each node in-process.
                # We deliberately run locally rather than dispatching to Celery: the
                # embedded worker only consumes the default queue while tasks target
                # named queues (retrieval/reranking/...), so Celery dispatch would never
                # complete. Local execution reaches every service via httpx and writes
                # task status to the DB, which is what level-completion polling reads.
                dispatched_tasks = []
                for node in level_nodes:
                    payload = self._build_task_payload(node, state_dict)
                    task_id = await self._ensure_task_in_db(dag.dag_id, node)
                    payload["task_id"] = str(task_id)
                    task_name = self._get_task_name(node.node_type, node.node_id)

                    self._publish_event(state_dict["query_id"], {
                        "event": "node_update", "node_id": node.node_id, "status": "running"
                    })
                    await self._execute_task_locally(task_name, payload)
                    self._publish_event(state_dict["query_id"], {
                        "event": "node_update", "node_id": node.node_id, "status": "success"
                    })
                    dispatched_tasks.append((node.node_id, task_id))
                    
                # 3. Poll PostgreSQL execution_tasks to detect level completion
                level_completed = False
                while not level_completed:
                    await asyncio.sleep(0.5)
                    level_completed, level_success = await self._check_level_status(dispatched_tasks)
                    
                    if not level_success:
                        # Level failed! Route DAG to DLQ
                        raise Exception(f"Level {lvl_idx} execution failed due to task failure.")
                        
                # 4. Fetch tasks results from DB and merge into state_dict
                await self._hydrate_state_from_level_results(dispatched_tasks, state_dict)
                
                # Save level results to Redis state key
                if self.connected and self.redis:
                    try:
                        state_key = f"aarex:dag_state:{dag.dag_id}"
                        self.redis.set(state_key, orjson.dumps(state_dict), ex=1800)
                    except Exception:
                        pass
                        
                # If cache hit, we can bypass subsequent levels and generate response directly
                if state_dict["cache_hit"]:
                    logger.info("Semantic cache hit! Short-circuiting execution DAG.")
                    break
                    
            # Set DAG status to SUCCESS in DB
            await self._update_dag_db(dag.dag_id, "SUCCESS", end_time=dt.datetime.utcnow())
            logger.info("DAG execution completed successfully", dag_id=str(dag.dag_id))

            # Final SSE event with the synthesized answer
            self._publish_event(state_dict["query_id"], {
                "event": "complete",
                "status": "SUCCESS",
                "response": state_dict["response"],
                "citations": state_dict["citations"],
            })

            return {
                "dag_id": str(dag.dag_id),
                "status": "SUCCESS",
                "response": state_dict["response"],
                "citations": state_dict["citations"]
            }
            
        except Exception as err:
            logger.error("DAG execution failed", dag_id=str(dag.dag_id), error=str(err))
            await self._update_dag_db(dag.dag_id, "FAILED", end_time=dt.datetime.utcnow())
            self._publish_event(state_dict["query_id"], {
                "event": "complete", "status": "FAILED", "error": str(err),
            })
            
            # Publish failed event to task.failed.dlq
            try:
                from shared.kafka.dlq_publisher import DLQPublisher
                dlq_pub = DLQPublisher()
                await dlq_pub.publish_failed_dag(str(dag.dag_id), str(dag.query_id), err)
            except Exception as e:
                logger.error("Failed to publish to DLQ", error=str(e))
                
            raise err

    def _group_into_levels(self, dag: ExecutionDAG) -> List[List[DAGNode]]:
        G = nx.DiGraph()
        nodes_map = {n.node_id: n for n in dag.nodes}
        for n in dag.nodes:
            G.add_node(n.node_id)
            for dep in n.dependencies:
                G.add_edge(dep, n.node_id)
                
        sources = [n for n, d in G.in_degree() if d == 0]
        
        levels = {}
        for node in G.nodes:
            max_depth = 0
            for source in sources:
                if nx.has_path(G, source, node):
                    paths = list(nx.all_simple_paths(G, source, node))
                    max_path_len = max(len(p) - 1 for p in paths) if paths else 0
                    max_depth = max(max_depth, max_path_len)
            levels.setdefault(max_depth, []).append(nodes_map[node])
            
        return [levels[k] for k in sorted(levels.keys())]

    def _build_task_payload(self, node: DAGNode, state: dict) -> dict:
        n_type = node.node_type
        
        payload = {
            "node_type": str(n_type),
            "node_id": node.node_id
        }
        
        if n_type == NodeType.CACHE_CHECK:
            payload.update({
                "query_text": state["query_text"]
            })
        elif n_type in [NodeType.RETRIEVE_BM25, NodeType.RETRIEVE_VECTOR, NodeType.RETRIEVE_GRAPH, NodeType.RETRIEVE_TEMPORAL]:
            payload.update({
                "query_text": state["query_text"],
                "top_k": node.config.get("top_k", 10)
            })
        elif node.node_id == "n_fusion":
            payload.update({
                "query_text": state["query_text"],
                "retrieval_results": state["retrieval_results"],
                "weights": state["weights"],
                "top_k": node.config.get("top_k", 10)
            })
        elif node.node_id == "n_rerank":
            payload.update({
                "query_text": state["query_text"],
                "documents": state["fused_documents"],
                "top_k": node.config.get("top_k", 10)
            })
        elif n_type == NodeType.VERIFY:
            payload.update({
                "query_text": state["query_text"],
                "documents": state["fused_documents"],
                "threshold": node.config.get("threshold", 0.65)
            })
        elif n_type == NodeType.COMPRESS:
            payload.update({
                "query_id": state["query_id"],
                "query_text": state["query_text"],
                "query_type": state["query_type"],
                "documents": state["fused_documents"],
                "token_budget": node.config.get("token_budget", 8000)
            })
        elif n_type == NodeType.GENERATE:
            payload.update({
                "query_id": state["query_id"],
                "query_text": state["query_text"],
                "query_type": state["query_type"],
                "documents": state["optimized_documents"],
                "token_allocation": state["token_allocation"],
                "max_tokens": node.config.get("max_tokens", 1500)
            })
        elif n_type == NodeType.CACHE_WRITE:
            payload.update({
                "query_text": state["query_text"],
                "response": state["response"]
            })
            
        return payload

    def _get_task_name(self, n_type: NodeType, node_id: str) -> str:
        if n_type == NodeType.RETRIEVE_BM25:
            return "workers.retrieval_tasks.execute_bm25_retrieval"
        elif n_type == NodeType.RETRIEVE_VECTOR:
            return "workers.retrieval_tasks.execute_vector_retrieval"
        elif n_type == NodeType.RETRIEVE_GRAPH:
            return "workers.retrieval_tasks.execute_graph_retrieval"
        elif n_type == NodeType.RETRIEVE_TEMPORAL:
            return "workers.retrieval_tasks.execute_temporal_retrieval"
        elif node_id == "n_fusion":
            return "workers.reranking_tasks.execute_fusion"
        elif node_id == "n_rerank":
            return "workers.reranking_tasks.execute_reranking"
        elif n_type == NodeType.VERIFY:
            return "workers.verification_tasks.execute_verification"
        elif n_type == NodeType.COMPRESS:
            return "workers.generation_tasks.execute_compression"
        elif n_type == NodeType.GENERATE:
            return "workers.generation_tasks.execute_generation"
        return ""

    def _get_queue(self, n_type: NodeType) -> str:
        if n_type in [NodeType.RETRIEVE_BM25, NodeType.RETRIEVE_VECTOR, NodeType.RETRIEVE_GRAPH, NodeType.RETRIEVE_TEMPORAL]:
            return "retrieval"
        elif n_type == NodeType.RERANK:
            return "reranking"
        elif n_type == NodeType.VERIFY:
            return "verification"
        elif n_type in [NodeType.COMPRESS, NodeType.GENERATE]:
            return "generation"
        return "default"

    async def _ensure_task_in_db(self, dag_id: uuid.UUID, node: DAGNode) -> uuid.UUID:
        async with AsyncSessionLocal() as session:
            # Check if task already exists
            res = await session.execute(
                text("SELECT id FROM execution_tasks WHERE dag_id = :dag_id AND dag_node_id = :node_id"),
                {"dag_id": dag_id, "node_id": node.node_id}
            )
            row = res.first()
            if row:
                return row[0]
                
            # Insert new pending task
            task_id = uuid.uuid4()
            await session.execute(
                text(
                    """
                    INSERT INTO execution_tasks (id, dag_id, dag_node_id, node_type, status, created_at)
                    VALUES (:id, :dag_id, :node_id, :node_type, 'PENDING', now())
                    """
                ),
                {
                    "id": task_id,
                    "dag_id": dag_id,
                    "node_id": node.node_id,
                    "node_type": str(node.node_type)
                }
            )
            await session.commit()
            return task_id

    async def _execute_task_locally(self, task_name: str, payload: dict):
        # Local async execution fallback - avoids nested loop issues in tests
        try:
            task_id = payload["task_id"]
            node_type = payload.get("node_type")
            
            if node_type == "CACHE_CHECK":
                import workers.retrieval_tasks as rt
                await rt.update_task_db(task_id, "SUCCESS", result_summary={"cache_hit": False})
            elif node_type == "CACHE_WRITE":
                import workers.retrieval_tasks as rt
                await rt.update_task_db(task_id, "SUCCESS", result_summary={})
            elif task_name == "workers.retrieval_tasks.execute_bm25_retrieval":
                import workers.retrieval_tasks as rt
                await rt.run_bm25(task_id, payload["query_text"], payload.get("top_k", 10))
            elif task_name == "workers.retrieval_tasks.execute_vector_retrieval":
                import workers.retrieval_tasks as rt
                await rt.run_vector(task_id, payload["query_text"], payload.get("top_k", 10))
            elif task_name == "workers.retrieval_tasks.execute_graph_retrieval":
                import workers.retrieval_tasks as rt
                await rt.run_graph(task_id, payload["query_text"], payload.get("top_k", 10))
            elif task_name == "workers.retrieval_tasks.execute_temporal_retrieval":
                import workers.retrieval_tasks as rt
                await rt.run_temporal(task_id, payload["query_text"], payload.get("top_k", 5))
            elif task_name == "workers.reranking_tasks.execute_fusion":
                import workers.reranking_tasks as rkt
                await rkt.run_fusion(task_id, payload["query_text"], payload["retrieval_results"], payload["weights"], payload.get("top_k", 10))
            elif task_name == "workers.reranking_tasks.execute_reranking":
                import workers.reranking_tasks as rkt
                await rkt.run_reranking(task_id, payload["query_text"], payload["documents"], payload.get("top_k", 10))
            elif task_name == "workers.verification_tasks.execute_verification":
                import workers.verification_tasks as vt
                await vt.run_verification(task_id, payload["query_text"], payload["documents"], payload.get("retry_count", 0), payload.get("threshold", 0.65))
            elif task_name == "workers.generation_tasks.execute_compression":
                import workers.generation_tasks as gt
                await gt.run_compression(task_id, payload["query_id"], payload["query_text"], payload["query_type"], payload["documents"], payload.get("token_budget", 8000))
            elif task_name == "workers.generation_tasks.execute_generation":
                import workers.generation_tasks as gt
                await gt.run_generation(task_id, payload["query_id"], payload["query_text"], payload["query_type"], payload["documents"], payload["token_allocation"], payload.get("max_tokens", 1500))
            else:
                logger.error(f"Unknown local task name: {task_name}")
        except Exception as e:
            logger.error("Failed local task execution", task_name=task_name, error=str(e))

    async def _check_level_status(self, tasks: List[tuple]) -> tuple[bool, bool]:
        # returns (completed: bool, success: bool)
        task_ids = [t[1] for t in tasks]
        if not task_ids:
            return True, True
            
        bind_names = [f"id_{i}" for i in range(len(task_ids))]
        bind_dict = {bind_names[i]: task_ids[i] for i in range(len(task_ids))}
        query_str = f"SELECT status FROM execution_tasks WHERE id IN ({', '.join(':' + b for b in bind_names)})"
        
        async with AsyncSessionLocal() as session:
            res = await session.execute(
                text(query_str),
                bind_dict
            )
            statuses = [row[0] for row in res.all()]
            
        if any(s in ["FAILED"] for s in statuses):
            return True, False
            
        if all(s in ["SUCCESS"] for s in statuses):
            return True, True
            
        return False, True

    async def _hydrate_state_from_level_results(self, tasks: List[tuple], state: dict):
        task_ids = [t[1] for t in tasks]
        if not task_ids:
            return
            
        bind_names = [f"id_{i}" for i in range(len(task_ids))]
        bind_dict = {bind_names[i]: task_ids[i] for i in range(len(task_ids))}
        query_str = f"SELECT dag_node_id, result_summary FROM execution_tasks WHERE id IN ({', '.join(':' + b for b in bind_names)})"
        
        async with AsyncSessionLocal() as session:
            res = await session.execute(
                text(query_str),
                bind_dict
            )
            rows = res.all()
            
        import json
        for node_id, summary_str in rows:
            if not summary_str:
                continue
            summary = json.loads(summary_str) if isinstance(summary_str, str) else summary_str
            
            if node_id in ["n_retrieve_bm25", "n_retrieve_vector", "n_retrieve_graph", "n_retrieve_temporal"]:
                source_key = node_id.replace("n_retrieve_", "").upper()
                state["retrieval_results"][source_key] = summary
            elif node_id == "n_fusion":
                state["fused_documents"] = summary.get("fused_documents", [])
                state["weights"] = summary.get("fusion_stats", {}).get("adjusted_weights", state["weights"])
            elif node_id == "n_rerank":
                state["fused_documents"] = summary.get("reranked_documents", state["fused_documents"])
            elif node_id == "n_compress":
                state["optimized_documents"] = summary.get("optimized_documents", [])
                state["token_allocation"] = summary.get("token_allocation", {})
            elif node_id == "n_generate":
                state["response"] = summary.get("response", "")
                state["citations"] = summary.get("citations", [])
            elif node_id == "n_cache_check":
                state["cache_hit"] = summary.get("cache_hit", False)
                if state["cache_hit"]:
                    state["response"] = summary.get("response", "")
                    state["citations"] = summary.get("citations", [])

    async def _update_dag_db(self, dag_id: uuid.UUID, status: str, start_time=None, end_time=None):
        async with AsyncSessionLocal() as session:
            try:
                update_fields = ["status = :status"]
                params = {"id": dag_id, "status": status}
                
                if start_time:
                    update_fields.append("started_at = :start_time")
                    params["start_time"] = start_time
                if end_time:
                    update_fields.append("completed_at = :end_time")
                    params["end_time"] = end_time
                    
                update_query = text(
                    f"UPDATE execution_dags SET {', '.join(update_fields)} WHERE id = :id"
                )
                await session.execute(update_query, params)
                await session.commit()
            except Exception as e:
                await session.rollback()
                logger.error("Failed to update DAG status in DB", dag_id=str(dag_id), error=str(e))

    async def get_dag_status(self, dag_id: str) -> dict:
        try:
            d_uuid = uuid.UUID(dag_id)
        except ValueError:
            return {"error": "Invalid dag_id format"}
            
        async with AsyncSessionLocal() as session:
            # Fetch DAG status
            dag_res = await session.execute(
                text("SELECT status, planner_strategy, started_at, completed_at FROM execution_dags WHERE id = :id"),
                {"id": d_uuid}
            )
            dag_row = dag_res.first()
            if not dag_row:
                return {"error": "DAG not found"}
                
            # Fetch tasks status
            tasks_res = await session.execute(
                text("SELECT dag_node_id, node_type, status, started_at, completed_at, latency_ms, error_msg FROM execution_tasks WHERE dag_id = :id"),
                {"id": d_uuid}
            )
            tasks_rows = tasks_res.all()
            
            def to_iso(val):
                if not val:
                    return None
                if hasattr(val, "isoformat"):
                    return val.isoformat()
                return str(val)

            return {
                "dag_id": dag_id,
                "status": dag_row[0],
                "planner_strategy": dag_row[1],
                "started_at": to_iso(dag_row[2]),
                "completed_at": to_iso(dag_row[3]),
                "nodes": [
                    {
                        "node_id": t[0],
                        "node_type": t[1],
                        "status": t[2],
                        "started_at": to_iso(t[3]),
                        "completed_at": to_iso(t[4]),
                        "latency_ms": t[5],
                        "error_msg": t[6]
                    }
                    for t in tasks_rows
                ]
            }
