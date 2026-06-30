import os
import time
import uuid
import json
from contextlib import asynccontextmanager
from typing import Dict, Any, List
from fastapi import FastAPI, HTTPException, status, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from prometheus_fastapi_instrumentator import Instrumentator
from sqlalchemy.future import select

from shared.db.connection import AsyncSessionLocal, engine
from shared.db.models import Query
from shared.models.query_models import QueryType
from shared.utils.telemetry import setup_telemetry
from shared.utils.cache import CacheClient
from shared.utils.quota import ProviderQuota
from shared.utils.logging import configure_logging, get_logger
from gateway.prompt_builder import PromptBuilder
from gateway.anthropic_client import AnthropicGateway
from shared.kafka.kafka_producer import SharedKafkaProducer

# Configure logging
configure_logging("llm-gateway")
logger = get_logger("llm-gateway-main")

class GenerateRequest(BaseModel):
    query_id: str
    query_text: str
    query_type: str
    documents: List[Dict[str, Any]]
    token_allocation: Dict[str, Any]
    max_tokens: int = 1500

# Globals for gateway client
gateway = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    global gateway
    logger.info("Initializing LLM Gateway...")
    setup_telemetry("llm-gateway")
    
    cache = CacheClient()
    app.state.cache = cache
    app.state.quota = ProviderQuota(cache)

    kafka_producer = SharedKafkaProducer()
    app.state.kafka_producer = kafka_producer
    
    # Initialize Anthropic Client
    gateway = AnthropicGateway()
    
    yield
    
    # Shutdown
    kafka_producer.close()
    await cache.close()
    logger.info("LLM Gateway components shut down clean.")

app = FastAPI(
    title="AARE-X LLM Gateway",
    version="2.0.0",
    lifespan=lifespan
)

@app.post("/generate", response_model=Dict[str, Any])
@app.post("/api/v1/generate", response_model=Dict[str, Any])
async def execute_generation(req: GenerateRequest, request: Request):
    """Formats prompt, invokes LLM with retries, saves response metadata, and publishes events."""
    logger.info("Received generation request", query_id=req.query_id)
    start_time = time.time()
    
    try:
        q_type = QueryType(req.query_type.upper())
    except ValueError:
        q_type = QueryType.FACTUAL
        
    # 1. Build prompt
    prompt = PromptBuilder.build_prompt(
        query=req.query_text,
        documents=req.documents,
        query_type=q_type,
        token_allocation=req.token_allocation
    )
    
    # 2. Provider quota budget: stay inside the Gemini free tier. If exhausted,
    #    degrade gracefully to a grounded mock answer instead of erroring or
    #    burning quota we don't have.
    quota: ProviderQuota = request.app.state.quota
    quota_ok, quota_info = await quota.allow("gemini_gen")
    if quota_ok and not gateway.mock_mode:
        res = await gateway.generate(prompt, max_tokens=req.max_tokens)
        await quota.record("gemini_gen")
    else:
        if not quota_ok:
            logger.warning("Gemini quota budget hit; serving degraded mock", reason=quota_info.get("reason"))
        res = await gateway._generate_mock(prompt)

    # 3. Extract citations (simple check of '[Doc N]' strings present in output)
    import re
    citations = list(set(re.findall(r'\[Doc \d+\]', res["content"])))
    
    # 4. Save response to PostgreSQL queries table (insert into metadata)
    q_uuid = uuid_or_rand(req.query_id)
    async with AsyncSessionLocal() as session:
        try:
            # Fetch existing query
            q_res = await session.execute(
                select(Query).filter(Query.id == q_uuid)
            )
            db_query = q_res.scalars().first()
            if db_query:
                # Merge response details into metadata
                meta = db_query.metadata or {}
                meta["response"] = res["content"]
                meta["llm_latency_ms"] = res["latency_ms"]
                meta["llm_usage"] = res["usage"]
                db_query.metadata = meta
                await session.commit()
        except Exception as e:
            await session.rollback()
            logger.error("Failed to save generation response to queries table", error=str(e))
            
    # 5. Publish to Kafka topic "generation.complete"
    producer: SharedKafkaProducer = request.app.state.kafka_producer
    kafka_payload = {
        "query_id": req.query_id,
        "response": res["content"],
        "citations": citations,
        "usage": res["usage"],
        "latency_ms": res["latency_ms"]
    }
    await producer.publish("generation.complete", kafka_payload, key=req.query_id)
    
    latency = (time.time() - start_time) * 1000.0
    logger.info("Generation complete", query_id=req.query_id, latency_ms=round(latency, 2))
    
    return {
        "response": res["content"],
        "citations": citations,
        "usage": res["usage"],
        "latency_ms": res["latency_ms"]
    }

@app.post("/generate/stream")
@app.post("/api/v1/generate/stream")
async def execute_generation_stream(req: GenerateRequest):
    """SSE streaming generation endpoint fanning text tokens in real time."""
    logger.info("Received streaming generation request", query_id=req.query_id)
    
    try:
        q_type = QueryType(req.query_type.upper())
    except ValueError:
        q_type = QueryType.FACTUAL

    prompt = PromptBuilder.build_prompt(
        query=req.query_text,
        documents=req.documents,
        query_type=q_type,
        token_allocation=req.token_allocation
    )
    
    async def sse_generator():
        try:
            yield f"data: {{\"event\": \"started\", \"query_id\": \"{req.query_id}\"}}\n\n"
            
            async for chunk in gateway.generate_stream(prompt, max_tokens=req.max_tokens):
                # Format as JSON chunk
                payload = json.dumps({"text": chunk})
                yield f"data: {payload}\n\n"
                
            yield "data: {\"event\": \"completed\"}\n\n"
        except Exception as e:
            err_payload = json.dumps({"error": str(e)})
            yield f"data: {err_payload}\n\n"

    return StreamingResponse(sse_generator(), media_type="text/event-stream")

@app.get("/quota", status_code=status.HTTP_200_OK)
@app.get("/api/v1/quota", status_code=status.HTTP_200_OK)
async def quota_status(request: Request):
    """Remaining per-provider free-tier budget (for the UI quota badge / alerts)."""
    quota: ProviderQuota = request.app.state.quota
    return await quota.status()

@app.get("/health", status_code=status.HTTP_200_OK)
@app.get("/api/v1/health", status_code=status.HTTP_200_OK)
def health_check():
    return {
        "status": "ok",
        "checks": {
            "gateway_initialized": gateway is not None,
            "mock_mode": gateway.mock_mode if gateway else True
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
