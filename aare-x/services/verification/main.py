import os
import time
import uuid
from contextlib import asynccontextmanager
from typing import Dict, Any, List
from fastapi import FastAPI, HTTPException, status, Request
from pydantic import BaseModel
from prometheus_fastapi_instrumentator import Instrumentator

from shared.db.connection import AsyncSessionLocal, engine
from shared.db.models import Query, DBExecutionDAG, DBExecutionTask
from shared.models.query_models import QueryIntent
from shared.models.retrieval_models import RetrievedDocument
from shared.models.verification_models import VerificationResult
from shared.utils.telemetry import setup_telemetry
from shared.utils.cache import CacheClient
from shared.utils.logging import configure_logging, get_logger
from scoring.confidence_scorer import ConfidenceScorer
from detection.contradiction_detector import ContradictionDetector
from retry.retrieval_retry import RetrievalRetryStrategy
from citation.citation_validator import CitationValidator
from shared.kafka.kafka_producer import SharedKafkaProducer

# Configure logging
configure_logging("verification")
logger = get_logger("verification-main")

class VerifyRequest(BaseModel):
    query_id: str
    query_text: str
    documents: List[RetrievedDocument]
    retry_count: int = 0
    threshold: float = 0.65

class CitationRequest(BaseModel):
    query_id: str
    response: str
    sources: List[RetrievedDocument]

# Globals for models
confidence_scorer = None
contradiction_detector = None
citation_validator = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    global confidence_scorer, contradiction_detector, citation_validator
    logger.info("Initializing Verification service models...")
    setup_telemetry("verification-service")
    
    cache = CacheClient()
    app.state.cache = cache
    
    kafka_producer = SharedKafkaProducer()
    app.state.kafka_producer = kafka_producer
    
    # Initialize components
    confidence_scorer = ConfidenceScorer()
    contradiction_detector = ContradictionDetector()
    citation_validator = CitationValidator()
    
    yield
    
    # Shutdown
    kafka_producer.close()
    await cache.close()
    logger.info("Verification service components shut down clean.")

app = FastAPI(
    title="AARE-X Verification Engine",
    version="2.0.0",
    lifespan=lifespan
)

@app.post("/verify", response_model=Dict[str, Any])
@app.post("/api/v1/verify", response_model=Dict[str, Any])
async def execute_verification(req: VerifyRequest, request: Request):
    """Calculates confidence scores, checks contradictions, and determines retry triggers."""
    logger.info("Received verification request", query_id=req.query_id)
    start_time = time.time()
    
    # 1. Run Confidence Scorer
    conf_res = confidence_scorer.score(req.query_text, req.documents)
    
    # 2. Run Contradiction Detector
    contra_res = contradiction_detector.detect(req.documents)
    
    # Check if contradiction forces a low confidence
    if contra_res["contradiction_detected"]:
        # Penalty for contradiction
        conf_res["confidence"] = max(0.0, conf_res["confidence"] - 0.2)
        
    # 3. Determine if we should retry
    should_retry, retry_config = RetrievalRetryStrategy.should_retry(
        confidence_result=conf_res,
        retry_count=req.retry_count,
        threshold=req.threshold
    )
    
    q_uuid = uuid_or_rand(req.query_id)
    
    # 4. Save to PostgreSQL database table verification_logs
    async with AsyncSessionLocal() as session:
        try:
            # We insert a row using raw SQL or SQLAlchemy
            # Wait, since verification_logs might be mapped, let's write to it:
            # In alembic migration, verification_logs table is defined as:
            # id (UUID PK), query_id (UUID FK), confidence_score, source_agreement, contradiction_detected, retry_triggered, retry_count, citations
            # Let's create a model for it or execute a simple insert.
            # Executing a simple insert is very reliable and doesn't require importing models that might not be fully linked.
            from sqlalchemy import text
            import json
            
            insert_query = text(
                """
                INSERT INTO verification_logs 
                (id, query_id, confidence_score, source_agreement, contradiction_detected, retry_triggered, retry_count, citations, created_at)
                VALUES (:id, :query_id, :confidence_score, :source_agreement, :contradiction_detected, :retry_triggered, :retry_count, :citations, now())
                """
            )
            await session.execute(
                insert_query,
                {
                    "id": uuid.uuid4(),
                    "query_id": q_uuid,
                    "confidence_score": conf_res["confidence"],
                    "source_agreement": conf_res["source_agreement"],
                    "contradiction_detected": contra_res["contradiction_detected"],
                    "retry_triggered": should_retry,
                    "retry_count": req.retry_count,
                    "citations": json.dumps([d.doc_id for d in req.documents[:3]])
                }
            )
            await session.commit()
        except Exception as e:
            await session.rollback()
            logger.error("Failed to save verification logs to database", error=str(e))

    # 5. Publish to Kafka
    producer: SharedKafkaProducer = request.app.state.kafka_producer
    kafka_payload = {
        "query_id": req.query_id,
        "confidence": conf_res["confidence"],
        "contradiction_detected": contra_res["contradiction_detected"],
        "retry_triggered": should_retry,
        "retry_count": req.retry_count,
        "retry_config": retry_config
    }
    
    if should_retry:
        await producer.publish("retrieval.retry", kafka_payload, key=req.query_id)
    else:
        await producer.publish("verification.complete", kafka_payload, key=req.query_id)

    latency = (time.time() - start_time) * 1000.0
    logger.info("Verification complete", query_id=req.query_id, should_retry=should_retry, latency_ms=round(latency, 2))
    
    return {
        "query_id": req.query_id,
        "confidence_score": conf_res["confidence"],
        "source_agreement": conf_res["source_agreement"],
        "contradiction_detected": contra_res["contradiction_detected"],
        "retry_triggered": should_retry,
        "retry_config": retry_config,
        "latency_ms": latency
    }

@app.post("/validate-citations", response_model=Dict[str, Any])
@app.post("/api/v1/validate-citations", response_model=Dict[str, Any])
async def execute_citation_validation(req: CitationRequest):
    """Validates factual claims in generated response against retrieved sources."""
    logger.info("Received citation validation request", query_id=req.query_id)
    start_time = time.time()
    
    res = citation_validator.validate(
        query=req.query_id,
        generated_response=req.response,
        source_documents=req.sources
    )
    
    latency = (time.time() - start_time) * 1000.0
    res["latency_ms"] = latency
    return res

@app.get("/health", status_code=status.HTTP_200_OK)
@app.get("/api/v1/health", status_code=status.HTTP_200_OK)
def health_check():
    is_scorer_healthy = (confidence_scorer is not None)
    # Detector is ready even before its NLI model is lazily loaded on first use.
    is_detector_healthy = (contradiction_detector is not None)
    is_validator_healthy = (citation_validator is not None)
    
    overall_status = "ok" if (is_scorer_healthy and is_validator_healthy) else "degraded"
    
    return {
        "status": overall_status,
        "checks": {
            "confidence_scorer": is_scorer_healthy,
            "contradiction_detector": is_detector_healthy,
            "citation_validator": is_validator_healthy
        },
        "version": "2.0.0"
    }

def uuid_or_rand(val: str) -> uuid.UUID:
    try:
        return uuid.UUID(val)
    except ValueError:
        return uuid.uuid4()

# Setup Prometheus
Instrumentator().instrument(app).expose(app, endpoint="/metrics")
