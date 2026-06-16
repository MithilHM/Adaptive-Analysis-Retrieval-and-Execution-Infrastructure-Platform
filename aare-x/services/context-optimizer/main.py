import time
from contextlib import asynccontextmanager
from typing import Dict, Any, List
from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel
from prometheus_fastapi_instrumentator import Instrumentator

from shared.models.query_models import QueryType
from shared.models.retrieval_models import RetrievedDocument
from shared.utils.telemetry import setup_telemetry
from shared.utils.logging import configure_logging, get_logger
from optimizer.chunk_selector import SmartChunkSelector
from optimizer.context_compressor import ContextCompressor
from optimizer.token_budget_allocator import TokenBudgetAllocator

# Configure logging
configure_logging("context-optimizer")
logger = get_logger("context-optimizer-main")

class OptimizeRequest(BaseModel):
    query_id: str
    query_text: str
    query_type: str
    documents: List[RetrievedDocument]
    token_budget: int = 8000

# Globals for models loaded during lifespan
selector = None
compressor = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    global selector, compressor
    logger.info("Initializing Context Optimizer models...")
    setup_telemetry("context-optimizer-service")
    
    # Initialize components
    selector = SmartChunkSelector()
    compressor = ContextCompressor(embedder=selector.embedder)
    
    yield
    logger.info("Context Optimizer components shut down clean.")

app = FastAPI(
    title="AARE-X Context Optimizer",
    version="2.0.0",
    lifespan=lifespan
)

@app.post("/optimize", response_model=Dict[str, Any])
@app.post("/api/v1/optimize", response_model=Dict[str, Any])
async def execute_optimization(req: OptimizeRequest):
    """diversifies document inputs using MMR, compresses text, and allocates token budgets."""
    logger.info("Received context optimization request", query_id=req.query_id, doc_count=len(req.documents))
    start_time = time.time()
    
    try:
        q_type = QueryType(req.query_type.upper())
    except ValueError:
        q_type = QueryType.FACTUAL
        
    # 1. smart selection (MMR)
    selected_docs = selector.select(
        documents=req.documents,
        query=req.query_text,
        token_budget=req.token_budget
    )
    
    # 2. sentence compression
    # Compress only if initial count is substantial or budget is low
    compressed_docs = compressor.compress(
        documents=selected_docs,
        query=req.query_text,
        max_tokens=req.token_budget
    )
    
    # 3. Token budget allocation
    allocation = TokenBudgetAllocator.allocate(
        total_budget=req.token_budget,
        documents=compressed_docs,
        query_type=q_type
    )
    
    # Extract compression ratios
    orig_sum = sum(doc.metadata.get("compression", {}).get("original_tokens", 0) for doc in compressed_docs)
    comp_sum = sum(doc.metadata.get("compression", {}).get("compressed_tokens", 0) for doc in compressed_docs)
    savings_ratio = float(comp_sum / orig_sum) if orig_sum > 0 else 1.0
    
    latency = (time.time() - start_time) * 1000.0
    logger.info("Context optimization complete", query_id=req.query_id, latency_ms=round(latency, 2))
    
    return {
        "optimized_documents": allocation["allocated_documents"],
        "token_allocation": {
            "context_tokens": allocation["context_tokens"],
            "instruction_tokens": allocation["instruction_tokens"],
            "output_tokens": allocation["output_tokens"],
            "per_doc_budget": allocation["per_doc_budget"]
        },
        "compression_stats": {
            "original_tokens": orig_sum,
            "compressed_tokens": comp_sum,
            "savings_ratio": round(savings_ratio, 4)
        }
    }

@app.get("/health", status_code=status.HTTP_200_OK)
@app.get("/api/v1/health", status_code=status.HTTP_200_OK)
def health_check():
    return {
        "status": "ok",
        "checks": {
            "selector_ready": selector is not None,
            "compressor_ready": compressor is not None
        },
        "version": "2.0.0"
    }

# Setup Prometheus
Instrumentator().instrument(app).expose(app, endpoint="/metrics")
