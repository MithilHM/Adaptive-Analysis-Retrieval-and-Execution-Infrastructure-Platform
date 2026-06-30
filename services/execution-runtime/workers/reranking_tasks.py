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

logger = get_logger("reranking-tasks")

# Import the shared update_task_db
from workers.retrieval_tasks import update_task_db, publish_task_completed

async def run_fusion(task_id: str, query_text: str, retrieval_results: dict, weights: dict, top_k: int):
    start_time = dt.datetime.utcnow()
    await update_task_db(task_id, "RUNNING", start_time=start_time)
    
    fusion_url = os.getenv("RANKING_FUSION_URL", "http://ranking-fusion:8004")
    try:
        async with httpx.AsyncClient() as client:
            # Reconstruct intent for schema validation in gateway
            from shared.models.query_models import QueryIntent, QueryType, QueryComplexity
            mock_intent = QueryIntent(
                query_id=uuid.uuid4(),
                original_text=query_text,
                classified_type=QueryType.FACTUAL,
                complexity=QueryComplexity(semantic_complexity=0.5, retrieval_cost="medium", reasoning_depth=2),
                entities=[], domains=[], temporal_references=[]
            )
            
            res = await client.post(
                f"{fusion_url}/api/v1/fuse",
                json={
                    "query_id": str(uuid.uuid4()),
                    "query_text": query_text,
                    "intent": mock_intent.model_dump(mode="json"),
                    "retrieval_results": retrieval_results,
                    "weights": weights,
                    "enable_reranking": False,
                    "top_k": top_k
                },
                timeout=5.0
            )
            res.raise_for_status()
            result = res.json()
    except Exception as e:
        logger.warning(f"HTTP call to ranking-fusion failed: {e}. Falling back to direct mock.")
        # Direct local fusion
        import sys
        sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "ranking-fusion")))
        from shared.models.query_models import QueryIntent, QueryType, QueryComplexity
        from shared.models.retrieval_models import RetrievedDocument, RetrievalResult, RetrievalType
        from fusion.rrf_fusion import ReciprocRankFusion
        from fusion.dynamic_weighter import DynamicWeighter
        
        mock_intent = QueryIntent(
            query_id=uuid.uuid4(),
            original_text=query_text,
            classified_type=QueryType.FACTUAL,
            complexity=QueryComplexity(semantic_complexity=0.5, retrieval_cost="medium", reasoning_depth=2),
            entities=[], domains=[], temporal_references=[]
        )
        
        parsed_results = {}
        for r_type_str, res in retrieval_results.items():
            try:
                r_type = RetrievalType(r_type_str)
                docs = [RetrievedDocument(**doc) for doc in res.get("documents", [])]
                parsed_results[r_type] = RetrievalResult(
                    query_id=uuid.uuid4(),
                    retrieval_type=r_type,
                    documents=docs,
                    latency_ms=res.get("latency_ms", 0.0),
                    total_candidates=res.get("total_candidates", len(docs))
                )
            except Exception:
                pass
                
        adjusted_weights = DynamicWeighter.adjust_weights(weights, mock_intent, parsed_results)
        fused_docs = ReciprocRankFusion.fuse(parsed_results, adjusted_weights, top_k=top_k)
        
        str_adjusted_weights = {r.value: w for r, w in adjusted_weights.items()}
        result = {
            "fused_documents": [d.model_dump() for d in fused_docs],
            "fusion_stats": {
                "rrf_latency_ms": 1.0,
                "adjusted_weights": str_adjusted_weights,
                "source_counts": {r.value: len(res.documents) for r, res in parsed_results.items()}
            },
            "reranking_stats": {"reranked": False, "rerank_latency_ms": 0.0, "model_name": "none"}
        }

    end_time = dt.datetime.utcnow()
    await update_task_db(task_id, "SUCCESS", result_summary=result, start_time=start_time, end_time=end_time)
    await publish_task_completed(task_id, result)
    return result

async def run_reranking(task_id: str, query_text: str, documents: list, top_k: int):
    start_time = dt.datetime.utcnow()
    await update_task_db(task_id, "RUNNING", start_time=start_time)
    
    fusion_url = os.getenv("RANKING_FUSION_URL", "http://ranking-fusion:8004")
    try:
        async with httpx.AsyncClient() as client:
            res = await client.post(
                f"{fusion_url}/api/v1/rerank",
                json={
                    "query": query_text,
                    "documents": documents,
                    "top_k": top_k
                },
                timeout=10.0
            )
            res.raise_for_status()
            result = res.json()
    except Exception as e:
        logger.warning(f"HTTP call to ranking-fusion rerank failed: {e}. Falling back to direct mock.")
        import sys
        sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "ranking-fusion")))
        from shared.models.retrieval_models import RetrievedDocument
        from reranking.cross_encoder_reranker import CrossEncoderReranker
        
        reranker = CrossEncoderReranker()
        docs = [RetrievedDocument(**d) for d in documents]
        reranked_docs = await reranker.rerank_async(query_text, docs, top_k=top_k)
        result = {
            "reranked_documents": [d.model_dump() for d in reranked_docs],
            "latency_ms": 1.0
        }
        
    end_time = dt.datetime.utcnow()
    await update_task_db(task_id, "SUCCESS", result_summary=result, start_time=start_time, end_time=end_time)
    await publish_task_completed(task_id, result)
    return result


@celery_app.task(queue="reranking", bind=True, max_retries=2, default_retry_delay=2)
def execute_fusion(self, task_payload: dict) -> dict:
    task_id = task_payload["task_id"]
    query_text = task_payload["query_text"]
    retrieval_results = task_payload["retrieval_results"]
    weights = task_payload["weights"]
    top_k = task_payload.get("top_k", 10)
    try:
        return asyncio.run(run_fusion(task_id, query_text, retrieval_results, weights, top_k))
    except Exception as exc:
        asyncio.run(update_task_db(task_id, "FAILED", error_msg=str(exc)))
        raise self.retry(exc=exc, countdown=2**self.request.retries)

@celery_app.task(queue="reranking", bind=True, max_retries=2, default_retry_delay=2)
def execute_reranking(self, task_payload: dict) -> dict:
    task_id = task_payload["task_id"]
    query_text = task_payload["query_text"]
    documents = task_payload["documents"]
    top_k = task_payload.get("top_k", 10)
    try:
        return asyncio.run(run_reranking(task_id, query_text, documents, top_k))
    except Exception as exc:
        asyncio.run(update_task_db(task_id, "FAILED", error_msg=str(exc)))
        raise self.retry(exc=exc, countdown=2**self.request.retries)
