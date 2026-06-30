import os
import time
import asyncio
import datetime as dt
import uuid
import httpx
from celery_app import celery_app
from shared.db.connection import AsyncSessionLocal
from sqlalchemy import text
from shared.kafka.kafka_producer import SharedKafkaProducer
from shared.utils.logging import get_logger

logger = get_logger("retrieval-tasks")

import json
import uuid
import datetime
from enum import Enum

class CustomJSONEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, uuid.UUID):
            return str(obj)
        if isinstance(obj, datetime.datetime):
            return obj.isoformat()
        if isinstance(obj, Enum):
            return obj.value
        return super().default(obj)

def json_dumps(obj):
    return json.dumps(obj, cls=CustomJSONEncoder)

async def update_task_db(task_id: str, status: str, result_summary: dict = None, error_msg: str = None, start_time=None, end_time=None):
    async with AsyncSessionLocal() as session:
        try:
            latency = None
            if start_time and end_time:
                latency = (end_time - start_time).total_seconds() * 1000.0
            
            update_query = text(
                """
                UPDATE execution_tasks
                SET status = :status,
                    result_summary = :result_summary,
                    error_msg = :error_msg,
                    started_at = :started_at,
                    completed_at = :completed_at,
                    latency_ms = :latency_ms
                WHERE id = :id
                """
            )
            await session.execute(
                update_query,
                {
                    "id": uuid.UUID(task_id) if isinstance(task_id, str) else task_id,
                    "status": status,
                    "result_summary": json_dumps(result_summary) if result_summary else None,
                    "error_msg": error_msg,
                    "started_at": start_time,
                    "completed_at": end_time,
                    "latency_ms": latency
                }
            )
            await session.commit()
        except Exception as e:
            await session.rollback()
            logger.error("Failed to update execution task in DB", task_id=str(task_id), error=str(e))

async def publish_task_completed(task_id: str, result: dict):
    try:
        producer = SharedKafkaProducer()
        await producer.publish(
            "task.completed",
            {
                "task_id": str(task_id),
                "result": result
            },
            key=str(task_id)
        )
    except Exception as e:
        logger.error("Failed to publish task.completed event to Kafka", error=str(e))

async def run_bm25(task_id: str, query_text: str, top_k: int):
    start_time = dt.datetime.utcnow()
    # Call DB status update: RUNNING
    await update_task_db(task_id, "RUNNING", start_time=start_time)
    
    retrieval_url = os.getenv("RETRIEVAL_URL", "http://retrieval-service:8003")
    
    try:
        # Try HTTP request first
        async with httpx.AsyncClient() as client:
            res = await client.post(
                f"{retrieval_url}/api/v1/retrieve",
                json={
                    "query_id": str(uuid.uuid4()),
                    "query_text": query_text,
                    "decision": {"use_bm25": True, "top_k_retrieval": top_k}
                },
                timeout=5.0
            )
            res.raise_for_status()
            data = res.json()
            result = data.get("BM25", {})
    except Exception as e:
        logger.warning(f"HTTP call to retrieval service failed: {e}. Falling back to direct mock.")
        # Local mock fallback
        import sys
        sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "retrieval")))
        from retrievers.bm25_retriever import BM25Retriever
        
        bm25 = BM25Retriever()
        res_obj = await bm25.retrieve(query_text, top_k=top_k)
        result = res_obj.model_dump()
        
    end_time = dt.datetime.utcnow()
    await update_task_db(task_id, "SUCCESS", result_summary=result, start_time=start_time, end_time=end_time)
    await publish_task_completed(task_id, result)
    return result

async def run_vector(task_id: str, query_text: str, top_k: int):
    start_time = dt.datetime.utcnow()
    await update_task_db(task_id, "RUNNING", start_time=start_time)
    
    retrieval_url = os.getenv("RETRIEVAL_URL", "http://retrieval-service:8003")
    try:
        async with httpx.AsyncClient() as client:
            res = await client.post(
                f"{retrieval_url}/api/v1/retrieve",
                json={
                    "query_id": str(uuid.uuid4()),
                    "query_text": query_text,
                    "decision": {"use_vector": True, "top_k_retrieval": top_k}
                },
                timeout=5.0
            )
            res.raise_for_status()
            data = res.json()
            result = data.get("VECTOR", {})
    except Exception as e:
        logger.warning(f"HTTP call to retrieval service failed: {e}. Falling back to direct mock.")
        import sys
        sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "retrieval")))
        from retrievers.vector_retriever import VectorRetriever
        
        vector = VectorRetriever()
        res_obj = await vector.retrieve(query_text, top_k=top_k)
        result = res_obj.model_dump()
        
    end_time = dt.datetime.utcnow()
    await update_task_db(task_id, "SUCCESS", result_summary=result, start_time=start_time, end_time=end_time)
    await publish_task_completed(task_id, result)
    return result

async def run_graph(task_id: str, query_text: str, top_k: int):
    start_time = dt.datetime.utcnow()
    await update_task_db(task_id, "RUNNING", start_time=start_time)
    
    retrieval_url = os.getenv("RETRIEVAL_URL", "http://retrieval-service:8003")
    try:
        async with httpx.AsyncClient() as client:
            res = await client.post(
                f"{retrieval_url}/api/v1/retrieve",
                json={
                    "query_id": str(uuid.uuid4()),
                    "query_text": query_text,
                    "decision": {"use_graph": True, "top_k_retrieval": top_k}
                },
                timeout=5.0
            )
            res.raise_for_status()
            data = res.json()
            result = data.get("GRAPH", {})
    except Exception as e:
        logger.warning(f"HTTP call to retrieval service failed: {e}. Falling back to direct mock.")
        import sys
        sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "retrieval")))
        from retrievers.graph_retriever import GraphRetriever
        
        graph = GraphRetriever()
        entities = [w.strip(",.?") for w in query_text.split() if w[0].isupper()] if query_text else []
        res_obj = await graph.entity_traversal_retrieve(entities, top_k=top_k)
        result = res_obj.model_dump()
        
    end_time = dt.datetime.utcnow()
    await update_task_db(task_id, "SUCCESS", result_summary=result, start_time=start_time, end_time=end_time)
    await publish_task_completed(task_id, result)
    return result

async def run_temporal(task_id: str, query_text: str, top_k: int):
    start_time = dt.datetime.utcnow()
    await update_task_db(task_id, "RUNNING", start_time=start_time)
    
    retrieval_url = os.getenv("RETRIEVAL_URL", "http://retrieval-service:8003")
    try:
        async with httpx.AsyncClient() as client:
            res = await client.post(
                f"{retrieval_url}/api/v1/retrieve",
                json={
                    "query_id": str(uuid.uuid4()),
                    "query_text": query_text,
                    "decision": {"use_temporal": True, "top_k_retrieval": top_k}
                },
                timeout=5.0
            )
            res.raise_for_status()
            data = res.json()
            result = data.get("TEMPORAL", {})
    except Exception as e:
        logger.warning(f"HTTP call to retrieval service failed: {e}. Falling back to direct mock.")
        import sys
        sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "retrieval")))
        from retrievers.temporal_retriever import TemporalRetriever
        from retrievers.vector_retriever import VectorRetriever
        
        vector = VectorRetriever()
        temporal = TemporalRetriever(vector_retriever=vector)
        res_obj = await temporal.retrieve(query_text, top_k=top_k)
        result = res_obj.model_dump()
        
    end_time = dt.datetime.utcnow()
    await update_task_db(task_id, "SUCCESS", result_summary=result, start_time=start_time, end_time=end_time)
    await publish_task_completed(task_id, result)
    return result


@celery_app.task(queue="retrieval", bind=True, max_retries=3, default_retry_delay=2)
def execute_bm25_retrieval(self, task_payload: dict) -> dict:
    task_id = task_payload["task_id"]
    query_text = task_payload["query_text"]
    top_k = task_payload.get("top_k", 10)
    try:
        return asyncio.run(run_bm25(task_id, query_text, top_k))
    except Exception as exc:
        asyncio.run(update_task_db(task_id, "FAILED", error_msg=str(exc)))
        raise self.retry(exc=exc, countdown=2**self.request.retries)

@celery_app.task(queue="retrieval", bind=True, max_retries=3, default_retry_delay=2)
def execute_vector_retrieval(self, task_payload: dict) -> dict:
    task_id = task_payload["task_id"]
    query_text = task_payload["query_text"]
    top_k = task_payload.get("top_k", 10)
    try:
        return asyncio.run(run_vector(task_id, query_text, top_k))
    except Exception as exc:
        asyncio.run(update_task_db(task_id, "FAILED", error_msg=str(exc)))
        raise self.retry(exc=exc, countdown=2**self.request.retries)

@celery_app.task(queue="retrieval", bind=True, max_retries=3, default_retry_delay=2)
def execute_graph_retrieval(self, task_payload: dict) -> dict:
    task_id = task_payload["task_id"]
    query_text = task_payload["query_text"]
    top_k = task_payload.get("top_k", 10)
    try:
        return asyncio.run(run_graph(task_id, query_text, top_k))
    except Exception as exc:
        asyncio.run(update_task_db(task_id, "FAILED", error_msg=str(exc)))
        raise self.retry(exc=exc, countdown=2**self.request.retries)

@celery_app.task(queue="retrieval", bind=True, max_retries=3, default_retry_delay=2)
def execute_temporal_retrieval(self, task_payload: dict) -> dict:
    task_id = task_payload["task_id"]
    query_text = task_payload["query_text"]
    top_k = task_payload.get("top_k", 5)
    try:
        return asyncio.run(run_temporal(task_id, query_text, top_k))
    except Exception as exc:
        asyncio.run(update_task_db(task_id, "FAILED", error_msg=str(exc)))
        raise self.retry(exc=exc, countdown=2**self.request.retries)
