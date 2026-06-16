import os
import time
import uuid
from contextlib import asynccontextmanager
from typing import Dict, Any, List
from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, Field
from prometheus_fastapi_instrumentator import Instrumentator

from shared.models.query_models import QueryIntent
from shared.models.retrieval_models import RetrievedDocument, RetrievalResult, RetrievalType
from shared.utils.telemetry import setup_telemetry
from shared.utils.logging import configure_logging, get_logger
from fusion.rrf_fusion import ReciprocRankFusion
from fusion.dynamic_weighter import DynamicWeighter
from reranking.cross_encoder_reranker import CrossEncoderReranker

# Configure logging
configure_logging("ranking-fusion")
logger = get_logger("ranking-fusion-main")

class FuseRequest(BaseModel):
    query_id: str
    query_text: str
    intent: QueryIntent
    retrieval_results: Dict[str, Any] # RetrievalResult-like dicts
    weights: Dict[str, float]
    enable_reranking: bool = False
    top_k: int = 10

class RerankRequest(BaseModel):
    query: str
    documents: List[Dict[str, Any]] # list of RetrievedDocument-like dicts
    top_k: int = 10

# Globals for models
reranker = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    global reranker
    logger.info("Initializing Ranking Fusion service components...")
    setup_telemetry("ranking-fusion")
    
    # Preload CrossEncoder Model
    reranker = CrossEncoderReranker()
    
    yield
    logger.info("Ranking Fusion service components shut down clean.")

app = FastAPI(
    title="AARE-X Ranking Fusion Engine",
    version="2.0.0",
    lifespan=lifespan
)

@app.post("/fuse", response_model=Dict[str, Any])
@app.post("/api/v1/fuse", response_model=Dict[str, Any])
async def execute_fusion(req: FuseRequest):
    """Adjusts weights dynamically, runs RRF fusion, and executes Cross-Encoder reranking."""
    logger.info("Received fusion request", query_id=req.query_id)
    start_time = time.time()
    
    # 1. Parse incoming retrieval results into dictionary of RetrievalResult
    parsed_results = {}
    for r_type_str, res in req.retrieval_results.items():
        try:
            r_type = RetrievalType(r_type_str)
            docs = [RetrievedDocument(**doc) for doc in res.get("documents", [])]
            parsed_results[r_type] = RetrievalResult(
                query_id=uuid_or_rand(req.query_id),
                retrieval_type=r_type,
                documents=docs,
                latency_ms=res.get("latency_ms", 0.0),
                total_candidates=res.get("total_candidates", len(docs))
            )
        except Exception as e:
            logger.error("Failed to parse retrieval result in fusion", source=r_type_str, error=str(e))
            
    # 2. Adjust weights dynamically
    adjusted_weights = DynamicWeighter.adjust_weights(
        base_weights=req.weights,
        intent=req.intent,
        retrieval_results=parsed_results
    )
    
    # 3. Execute Reciprocal Rank Fusion
    rrf_start = time.time()
    fused_docs = ReciprocRankFusion.fuse(
        results=parsed_results,
        weights=adjusted_weights,
        top_k=req.top_k * 2 # Retrieve extra for reranker
    )
    rrf_latency = (time.time() - rrf_start) * 1000.0
    
    # 4. If enabled, run Cross-Encoder reranking
    rerank_start = time.time()
    reranked = False
    if req.enable_reranking and reranker:
        fused_docs = await reranker.rerank_async(
            query=req.query_text,
            documents=fused_docs,
            top_k=req.top_k
        )
        reranked = True
        
    rerank_latency = (time.time() - rerank_start) * 1000.0 if reranked else 0.0
    
    # Limit returned documents to target top_k if not reranked
    if not reranked:
        fused_docs = fused_docs[:req.top_k]
        
    total_latency = (time.time() - start_time) * 1000.0
    logger.info("Fusion processing complete", query_id=req.query_id, latency_ms=round(total_latency, 2))
    
    # Format weights for string serialization in response
    str_adjusted_weights = {r.value: w for r, w in adjusted_weights.items()}
    
    return {
        "fused_documents": [doc.model_dump() for doc in fused_docs],
        "fusion_stats": {
            "rrf_latency_ms": rrf_latency,
            "adjusted_weights": str_adjusted_weights,
            "source_counts": {r.value: len(res.documents) for r, res in parsed_results.items()}
        },
        "reranking_stats": {
            "reranked": reranked,
            "rerank_latency_ms": rerank_latency,
            "model_name": reranker.model_name if reranker else "none"
        }
    }

@app.post("/rerank", response_model=Dict[str, Any])
@app.post("/api/v1/rerank", response_model=Dict[str, Any])
async def execute_direct_rerank(req: RerankRequest):
    """Direct Cross-Encoder reranking endpoint."""
    logger.info("Received direct rerank request", doc_count=len(req.documents))
    start_time = time.time()
    
    # Parse list of document dicts
    docs = [RetrievedDocument(**doc) for doc in req.documents]
    
    if reranker:
        reranked_docs = await reranker.rerank_async(
            query=req.query,
            documents=docs,
            top_k=req.top_k
        )
    else:
        reranked_docs = docs[:req.top_k]
        
    latency = (time.time() - start_time) * 1000.0
    return {
        "reranked_documents": [doc.model_dump() for doc in reranked_docs],
        "latency_ms": latency
    }

@app.get("/health", status_code=status.HTTP_200_OK)
@app.get("/api/v1/health", status_code=status.HTTP_200_OK)
def health_check():
    return {
        "status": "ok",
        "checks": {
            "rerank_model_loaded": reranker is not None and reranker.connected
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
