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

logger = get_logger("verification-tasks")

from workers.retrieval_tasks import update_task_db, publish_task_completed

async def run_verification(task_id: str, query_text: str, documents: list, retry_count: int, threshold: float):
    start_time = dt.datetime.utcnow()
    await update_task_db(task_id, "RUNNING", start_time=start_time)
    
    verify_url = os.getenv("VERIFICATION_URL", "http://verification-service:8005")
    try:
        async with httpx.AsyncClient() as client:
            res = await client.post(
                f"{verify_url}/api/v1/verify",
                json={
                    "query_id": str(uuid.uuid4()),
                    "query_text": query_text,
                    "documents": documents,
                    "retry_count": retry_count,
                    "threshold": threshold
                },
                timeout=5.0
            )
            res.raise_for_status()
            result = res.json()
    except Exception as e:
        logger.warning(f"HTTP call to verification failed: {e}. Falling back to direct mock.")
        # Local mock
        import sys
        sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "verification")))
        from shared.models.retrieval_models import RetrievedDocument
        from scoring.confidence_scorer import ConfidenceScorer
        from detection.contradiction_detector import ContradictionDetector
        from retry.retrieval_retry import RetrievalRetryStrategy
        
        parsed_docs = [RetrievedDocument(**doc) for doc in documents]
        scorer = ConfidenceScorer()
        detector = ContradictionDetector()
        
        conf_res = scorer.score(query_text, parsed_docs)
        contra_res = detector.detect(parsed_docs)
        
        if contra_res["contradiction_detected"]:
            conf_res["confidence"] = max(0.0, conf_res["confidence"] - 0.2)
            
        should_retry, retry_config = RetrievalRetryStrategy.should_retry(
            confidence_result=conf_res,
            retry_count=retry_count,
            threshold=threshold
        )
        
        result = {
            "query_id": str(uuid.uuid4()),
            "confidence_score": conf_res["confidence"],
            "source_agreement": conf_res["source_agreement"],
            "contradiction_detected": contra_res["contradiction_detected"],
            "retry_triggered": should_retry,
            "retry_config": retry_config
        }

    end_time = dt.datetime.utcnow()
    await update_task_db(task_id, "SUCCESS", result_summary=result, start_time=start_time, end_time=end_time)
    await publish_task_completed(task_id, result)
    return result

async def run_citation_validation(task_id: str, query_id: str, response: str, sources: list):
    start_time = dt.datetime.utcnow()
    await update_task_db(task_id, "RUNNING", start_time=start_time)
    
    verify_url = os.getenv("VERIFICATION_URL", "http://verification-service:8005")
    try:
        async with httpx.AsyncClient() as client:
            res = await client.post(
                f"{verify_url}/api/v1/validate-citations",
                json={
                    "query_id": query_id,
                    "response": response,
                    "sources": sources
                },
                timeout=5.0
            )
            res.raise_for_status()
            result = res.json()
    except Exception as e:
        logger.warning(f"HTTP call to citation validation failed: {e}. Falling back to direct mock.")
        import sys
        sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "verification")))
        from shared.models.retrieval_models import RetrievedDocument
        from citation.citation_validator import CitationValidator
        
        validator = CitationValidator()
        parsed_sources = [RetrievedDocument(**d) for d in sources]
        result = validator.validate(query_id, response, parsed_sources)

    end_time = dt.datetime.utcnow()
    await update_task_db(task_id, "SUCCESS", result_summary=result, start_time=start_time, end_time=end_time)
    await publish_task_completed(task_id, result)
    return result


@celery_app.task(queue="verification", bind=True, max_retries=2, default_retry_delay=2)
def execute_verification(self, task_payload: dict) -> dict:
    task_id = task_payload["task_id"]
    query_text = task_payload["query_text"]
    documents = task_payload["documents"]
    retry_count = task_payload.get("retry_count", 0)
    threshold = task_payload.get("threshold", 0.65)
    try:
        return asyncio.run(run_verification(task_id, query_text, documents, retry_count, threshold))
    except Exception as exc:
        asyncio.run(update_task_db(task_id, "FAILED", error_msg=str(exc)))
        raise self.retry(exc=exc, countdown=2**self.request.retries)

@celery_app.task(queue="verification", bind=True, max_retries=2, default_retry_delay=2)
def execute_citation_validation(self, task_payload: dict) -> dict:
    task_id = task_payload["task_id"]
    query_id = task_payload["query_id"]
    response = task_payload["response"]
    sources = task_payload["sources"]
    try:
        return asyncio.run(run_citation_validation(task_id, query_id, response, sources))
    except Exception as exc:
        asyncio.run(update_task_db(task_id, "FAILED", error_msg=str(exc)))
        raise self.retry(exc=exc, countdown=2**self.request.retries)
