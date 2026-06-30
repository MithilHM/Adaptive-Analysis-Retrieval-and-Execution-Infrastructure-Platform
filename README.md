# AARE-X v2

Adaptive Retrieval and Execution engine (AARE) version 2. A monorepo for a production-grade multi-agent RAG reasoning engine.

## Architecture Overview

AARE-X v2 is a microservice-based RAG orchestration system designed to adaptively plan and execute retrieval and generation queries. It classifies queries dynamically to build a custom Directed Acyclic Graph (DAG) of execution nodes (BM25 search, Vector search, Knowledge Graph traversal, Temporal filtering, Cross-Encoder reranking, LLM verification, context compression, and generation).

### Services Directory

- **`api-gateway`** (Port 8000): Gateway for request routing, authorization, rate limiting, and Server-Sent Events (SSE) tracking.
- **`query-intelligence`** (Port 8001): Query classification and spaCy entity extraction layer.
- **`adaptive-planner`** (Port 8002): DAG planner creating ReactFlow-compatible execution structures.
- **`retrieval`** (Port 8003): Unified orchestrator for BM25, Vector, Graph, and Temporal retrieval.
- **`ranking-fusion`** (Port 8004): Reciprocal Rank Fusion (RRF) and Cross-Encoder reranking service.
- **`verification`** (Port 8005): Confidence scoring, contradiction checking, and query retry orchestrator.
- **`context-optimizer`** (Port 8006): Smart context window selector and sentence compressor.
- **`llm-gateway`** (Port 8007): Anthropic client proxy.
- **`execution-runtime`** (Celery workers): Celery-based parallel task execution queue.
- **`frontend`** (Port 3001): Dark industrial dashboard built in Next.js.

## Quick Start

### 1. Requirements
- Docker and Docker Compose
- Python 3.11+
- Node.js 20+ (optional for local frontend run)

### 2. Startup
Copy the env example file and start the Docker Compose stack:
```bash
cp .env.example .env
docker compose up --build -d
```

### 3. Verify Health
Check API gateway health:
```bash
curl http://localhost:8000/api/v1/health
```
