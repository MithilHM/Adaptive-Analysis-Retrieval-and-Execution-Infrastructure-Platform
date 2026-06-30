import os
import time
import uuid
from contextlib import asynccontextmanager
from typing import Dict, Any, List
from fastapi import FastAPI, HTTPException, status, Request
from pydantic import BaseModel
from prometheus_fastapi_instrumentator import Instrumentator

from shared.models.retrieval_models import RetrievalResult, RetrievalType
from shared.utils.telemetry import setup_telemetry
from shared.utils.cache import CacheClient
from shared.utils.logging import configure_logging, get_logger
from retrievers.bm25_retriever import BM25Retriever
from retrievers.vector_retriever import VectorRetriever
from retrievers.graph_retriever import GraphRetriever
from retrievers.temporal_retriever import TemporalRetriever
from retrievers.sample_data_loader import seed_sample_data
from orchestrator import RetrievalOrchestrator
from ingestion.document_ingestor import (
    ingest_corpus_directory,
    ingest_document,
    rebuild_in_memory_from_bm25,
    opensearch_doc_count,
)

# Configure logging
configure_logging("retrieval")
logger = get_logger("retrieval-main")

class RetrieveRequest(BaseModel):
    query_id: str
    query_text: str
    decision: Dict[str, Any]
    latency_budget_ms: float = 2000.0

# Globals for retrievers
bm25_retriever = None
vector_retriever = None
graph_retriever = None
temporal_retriever = None
orchestrator = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    global bm25_retriever, vector_retriever, graph_retriever, temporal_retriever, orchestrator
    
    logger.info("Initializing Retrieval service components...")
    setup_telemetry("retrieval-service")
    
    cache = CacheClient()
    app.state.cache = cache
    
    # Instantiate retrievers
    bm25_retriever = BM25Retriever()
    vector_retriever = VectorRetriever(cache_client=cache)
    graph_retriever = GraphRetriever()
    temporal_retriever = TemporalRetriever(vector_retriever=vector_retriever)
    
    # Initialize indexes
    await bm25_retriever.setup_index()
    await vector_retriever.setup()
    await graph_retriever.setup()
    
    # Decide what to index at startup. Priority:
    #   1. Documents already persisted in OpenSearch  -> rebuild in-memory indexes (durable data wins)
    #   2. Files present in the corpus directory       -> ingest them for real
    #   3. Otherwise                                    -> fall back to the 5-article demo seed
    corpus_dir = os.getenv("CORPUS_DIR", "/app/data/corpus")
    existing = await opensearch_doc_count(bm25_retriever)
    if existing > 0:
        logger.info("Found persisted documents in OpenSearch; rebuilding in-memory indexes.", count=existing)
        await rebuild_in_memory_from_bm25(bm25_retriever, vector_retriever, graph_retriever)
    else:
        ingested = await ingest_corpus_directory(bm25_retriever, vector_retriever, graph_retriever, corpus_dir)
        if ingested["chunks"] > 0:
            logger.info("Ingested real corpus at startup.", **ingested)
        else:
            logger.info("No persisted or corpus documents found; seeding demo articles...")
            count = await seed_sample_data(bm25_retriever, vector_retriever, graph_retriever)
            logger.info("Demo documents seeded.", count=count)

    # Create orchestrator
    orchestrator = RetrievalOrchestrator(
        bm25=bm25_retriever,
        vector=vector_retriever,
        graph=graph_retriever,
        temporal=temporal_retriever
    )
    
    yield
    
    # Shutdown
    logger.info("Shutting down Retrieval service...")
    await bm25_retriever.close()
    await graph_retriever.close()
    await cache.close()
    logger.info("Retrieval service components shut down clean.")

app = FastAPI(
    title="AARE-X Retrieval Service",
    version="2.0.0",
    lifespan=lifespan
)

@app.post("/retrieve", response_model=Dict[str, Any])
@app.post("/api/v1/retrieve", response_model=Dict[str, Any])
async def execute_retrieval(req: RetrieveRequest, request: Request):
    """Executes planned retrieval fanning out parallel queries to active retrievers."""
    logger.info("Received retrieval query execution request", query_id=req.query_id)
    start_time = time.time()
    
    # Execute fanned orchestration
    orchestration_results = await orchestrator.orchestrate(
        query_text=req.query_text,
        decision=req.decision,
        latency_budget_ms=req.latency_budget_ms
    )
    
    # Cache results in Redis for 30s
    cache: CacheClient = request.app.state.cache
    for r_type, res in orchestration_results.items():
        try:
            await cache.set_retrieval_cache(req.query_id, r_type.value, res.documents)
        except Exception as e:
            logger.error("Failed to cache retrieval result in Redis", error=str(e))
            
    latency_ms = (time.time() - start_time) * 1000.0
    logger.info("Retrieval execution complete", query_id=req.query_id, latency_ms=round(latency_ms, 2))
    
    # Convert Pydantic models to serializable dicts
    return {
        "query_id": req.query_id,
        "results": {r_type.value: res.model_dump() for r_type, res in orchestration_results.items()},
        "latency_ms": latency_ms
    }

@app.get("/retrieve/{query_id}", response_model=Dict[str, Any])
@app.get("/api/v1/retrieve/{query_id}", response_model=Dict[str, Any])
async def get_cached_retrieval_result(query_id: str, request: Request):
    """Retrieves cached query results from Redis cache."""
    cache: CacheClient = request.app.state.cache
    
    results = {}
    active_types = [RetrievalType.BM25, RetrievalType.VECTOR, RetrievalType.GRAPH, RetrievalType.TEMPORAL]
    for r_type in active_types:
        docs = await cache.get_retrieval_cache(query_id, r_type.value)
        if docs:
            results[r_type.value] = [doc.model_dump() for doc in docs]
            
    if not results:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cached retrieval results not found for this query_id"
        )
        
    return {
        "query_id": query_id,
        "results": results
    }

@app.post("/retrieve/inspect", response_model=Dict[str, Any])
@app.post("/api/v1/retrieve/inspect", response_model=Dict[str, Any])
async def retrieve_inspect_side_by_side(body: Dict[str, Any]):
    """Returns side-by-side retrieval outputs from ALL four retrievers for comparison."""
    query_text = body.get("query_text", "")
    top_k = body.get("top_k", 5)
    
    logger.info("Executing inspection side-by-side search", query_text=query_text)
    
    # Run all 4 retrievers regardless of plans
    bm25_res = await bm25_retriever.retrieve(query_text, top_k=top_k)
    vector_res = await vector_retriever.retrieve(query_text, top_k=top_k)
    
    # Extract mock entities for graph inspect
    entities = [w.strip(",.?") for w in query_text.split() if w[0].isupper()] if query_text else []
    graph_res = await graph_retriever.entity_traversal_retrieve(entities, top_k=top_k)
    
    temporal_res = await temporal_retriever.retrieve(query_text, top_k=top_k)
    
    return {
        "query_text": query_text,
        "results": {
            "BM25": bm25_res.model_dump(),
            "VECTOR": vector_res.model_dump(),
            "GRAPH": graph_res.model_dump(),
            "TEMPORAL": temporal_res.model_dump()
        }
    }

@app.post("/rag/compare", response_model=Dict[str, Any])
@app.post("/api/v1/rag/compare", response_model=Dict[str, Any])
async def rag_compare(body: Dict[str, Any]):
    """Run a query across multiple RAG architectures and score each with the
    reference-free RAG triad (faithfulness / answer-relevance / context-relevance).

    Body: {"query_text": str, "query_type"?: str, "top_k"?: int, "arms"?: [str]}
    """
    from rag.compare import run_comparison, ALL_ARMS
    query_text = (body.get("query_text") or "").strip()
    if not query_text:
        raise HTTPException(status_code=400, detail="query_text is required")
    return await run_comparison(
        query_text=query_text,
        retrievers={"bm25": bm25_retriever, "vector": vector_retriever, "graph": graph_retriever},
        query_type=body.get("query_type", "RESEARCH"),
        top_k=int(body.get("top_k", 5)),
        arms=body.get("arms") or ALL_ARMS,
    )

@app.post("/ingest", response_model=Dict[str, Any])
@app.post("/api/v1/ingest", response_model=Dict[str, Any])
async def ingest_documents(body: Dict[str, Any] = None):
    """Ingest real documents into BM25 + Vector + Graph stores.

    Two modes:
      - Inline text: POST {"title": "...", "content": "..."}  (or a list under "documents")
      - Corpus dir:  POST {} or {"corpus_dir": "/app/data/corpus"} to ingest mounted files
    """
    body = body or {}

    # Mode A: inline document(s)
    docs = body.get("documents")
    if docs is None and body.get("content"):
        docs = [{"title": body.get("title", "Untitled"), "content": body["content"],
                 "source": body.get("source", "api"), "domain": body.get("domain", "user")}]

    if docs:
        total = 0
        results = []
        for d in docs:
            if not d.get("content"):
                continue
            n = await ingest_document(
                bm25_retriever, vector_retriever, graph_retriever,
                title=d.get("title", "Untitled"),
                content=d["content"],
                source=d.get("source", "api"),
                domain=d.get("domain", "user"),
                doc_type=d.get("doc_type", "document"),
            )
            total += n
            results.append({"title": d.get("title", "Untitled"), "chunks": n})
        return {"mode": "inline", "documents": len(results), "chunks": total, "results": results}

    # Mode B: corpus directory
    corpus_dir = body.get("corpus_dir") or os.getenv("CORPUS_DIR", "/app/data/corpus")
    summary = await ingest_corpus_directory(bm25_retriever, vector_retriever, graph_retriever, corpus_dir)
    return {"mode": "corpus", "corpus_dir": corpus_dir, **summary}


@app.get("/health", status_code=status.HTTP_200_OK)
@app.get("/api/v1/health", status_code=status.HTTP_200_OK)
async def health_check(request: Request):
    checks = {
        "bm25_retriever": "healthy" if bm25_retriever is not None else "unhealthy",
        "vector_retriever": "healthy" if vector_retriever is not None else "unhealthy",
        "graph_retriever": "healthy" if graph_retriever is not None else "unhealthy",
        "temporal_retriever": "healthy" if temporal_retriever is not None else "unhealthy"
    }
    
    # Redis check
    try:
        cache: CacheClient = request.app.state.cache
        await cache.client.ping()
        checks["redis"] = "healthy"
    except Exception as e:
        checks["redis"] = f"unhealthy: {str(e)}"
        
    overall_status = "ok" if all(v == "healthy" for v in checks.values()) else "degraded"
    return {
        "status": overall_status,
        "checks": checks
    }

# Prometheus Instrumentator
Instrumentator().instrument(app).expose(app, endpoint="/metrics")
