# AARE-X v2 — Solo Builder Implementation Plan
## Phased Build with Antigravity IDE & Gemini Prompts

> **One person. ~119 hours of work. Sequenced for maximum momentum.**
> Original guide was designed for two roles (IBE + ASF). This plan merges them into a single sequential build track, reordered so every dependency lands before it's needed. Each phase includes the exact prompt to paste — one for **Antigravity IDE** (code generation + file creation) and a **Gemini** prompt (for architecture reasoning, debugging, or design decisions where you need a thinking partner before writing code).

---

## HOW TO USE THIS PLAN

- **Antigravity IDE prompt** → paste directly into Firebase Studio / Google Antigravity to generate code
- **Gemini prompt** → use in Gemini Advanced or as a Gemini API call when you're stuck, need a design decision, or want to validate your approach before executing
- Work phases **strictly in order** — each phase's output is the input to the next
- Budget ~6-8 hours per sitting; rest between phases
- Always `docker compose up` at the end of each phase and verify `/health` endpoints before moving on

---

## PHASE 0 — REPO & ENVIRONMENT (Day 1 | ~4 hrs)

**Goal:** Working monorepo, all shared models, full Docker Compose stack running locally.

### Step 0.1 — Monorepo Scaffold

**🤖 Antigravity IDE Prompt:**
```
Create a production-grade monorepo for a platform called AARE-X v2.
Use this exact directory structure:

aare-x/
├── services/
│   ├── api-gateway/
│   ├── query-intelligence/
│   ├── adaptive-planner/
│   ├── retrieval/
│   ├── ranking-fusion/
│   ├── verification/
│   ├── context-optimizer/
│   ├── llm-gateway/
│   └── execution-runtime/
├── frontend/
├── infra/
│   ├── docker/
│   ├── k8s/
│   └── monitoring/
├── shared/
│   ├── models/
│   ├── utils/
│   └── proto/
├── tests/
│   ├── unit/
│   ├── integration/
│   └── load/
├── benchmarks/
├── docker-compose.yml
├── docker-compose.dev.yml
├── Makefile
├── .github/workflows/
└── README.md

Initialize a git repo, create a Python 3.11 virtual environment at the root, and generate a Makefile with targets: install, lint, test, build, up, down, logs.

Add a .env.example with all these variables (no real values):
DATABASE_URL, REDIS_URL, OPENSEARCH_URL, NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD, KAFKA_BOOTSTRAP_SERVERS, ANTHROPIC_API_KEY, RERANKER_MODEL, EMBEDDING_MODEL, JWT_SECRET_KEY, JWT_ALGORITHM, JWT_EXPIRE_MINUTES, OTEL_EXPORTER_OTLP_ENDPOINT, OTEL_SERVICE_NAME, DEV_MODE, RL_PLANNER_ENABLED, SEMANTIC_CACHE_ENABLED, QUERY_INTELLIGENCE_URL, ADAPTIVE_PLANNER_URL, RETRIEVAL_URL, RANKING_FUSION_URL, VERIFICATION_URL, CONTEXT_OPTIMIZER_URL, LLM_GATEWAY_URL

Generate a comprehensive README.md with architecture overview, quick start, and service map.
```

---

### Step 0.2 — Shared Pydantic Models

**🤖 Antigravity IDE Prompt:**
```
In the aare-x/shared/models/ directory, create all shared Pydantic v2 models used across services.

Create these files:

1. query_models.py:
   - QueryRequest: query_text, user_id, token_budget (int, default 8000), latency_budget_ms (int, default 2000), metadata (dict)
   - QueryType enum: FACTUAL, COMPARATIVE, RESEARCH, SUMMARIZATION, ANALYTICAL, MULTI_HOP, TEMPORAL, CODE
   - QueryComplexity: semantic_complexity (float 0-1), retrieval_cost (Literal["low","medium","high"]), reasoning_depth (int 1-5)
   - QueryIntent: query_id (UUID), original_text, classified_type (QueryType), complexity (QueryComplexity), entities (list[str]), domains (list[str]), temporal_references (list[str])

2. dag_models.py:
   - NodeType enum: RETRIEVE_BM25, RETRIEVE_VECTOR, RETRIEVE_GRAPH, RETRIEVE_TEMPORAL, RERANK, VERIFY, COMPRESS, GENERATE, CACHE_CHECK, CACHE_WRITE
   - DAGNode: node_id (str), node_type (NodeType), dependencies (list[str]), config (dict), status (Literal["pending","running","done","failed"])
   - ExecutionDAG: dag_id (UUID), query_id (UUID), nodes (list[DAGNode]), planner_strategy (str), created_at, status

3. retrieval_models.py:
   - RetrievalType enum: BM25, VECTOR, GRAPH, TEMPORAL, CACHE
   - RetrievedDocument: doc_id (str), content (str), score (float), retrieval_type (RetrievalType), metadata (dict), timestamp (datetime | None)
   - RetrievalResult: query_id (UUID), retrieval_type, documents (list[RetrievedDocument]), latency_ms (float), total_candidates (int)

4. verification_models.py:
   - VerificationResult: query_id (UUID), confidence_score (float 0-1), source_agreement (float 0-1), contradiction_detected (bool), retry_triggered (bool), citations (list[str])

5. execution_models.py:
   - TaskStatus enum: PENDING, QUEUED, RUNNING, SUCCESS, FAILED, RETRYING
   - ExecutionTask: task_id (UUID), dag_node_id (str), status (TaskStatus), started_at, completed_at, error_msg (str | None), result (dict | None)
   - WorkerMetrics: worker_id (str), queue_depth (int), tasks_processed (int), avg_latency_ms (float)

Use Pydantic v2 syntax with model_config. Add __all__ exports in __init__.py.
```

---

### Step 0.3 — Docker Compose

**🤖 Antigravity IDE Prompt:**
```
Create a production-ready docker-compose.yml for aare-x with ALL infrastructure and application services.

Infrastructure services:
- postgres:16 on port 5432 — db "aarex", user "aarex", password from env, with healthcheck
- redis:7-alpine on port 6379 — maxmemory 512mb, maxmemory-policy allkeys-lru, with healthcheck
- opensearch:2.11.0 on port 9200 — single node, security disabled for dev, healthcheck on /_cluster/health
- neo4j:5-community on port 7474 (HTTP) and 7687 (bolt) — APOC plugin enabled, healthcheck
- kafka:3.6 (confluentinc/cp-kafka) on port 9092 with zookeeper on 2181
- prometheus on port 9090 — config from ./infra/monitoring/prometheus.yml
- grafana on port 3000 — provisioned dashboards from ./infra/monitoring/dashboards/
- jaeger all-in-one on port 16686 (UI) and 4317 (OTLP gRPC)

Application services (build context pointing to their Dockerfile):
- api-gateway on port 8000 — depends on postgres, redis
- query-intelligence on port 8001 — depends on postgres
- adaptive-planner on port 8002 — depends on postgres, redis
- retrieval-service on port 8003 — depends on postgres, opensearch, neo4j
- ranking-fusion on port 8004
- verification-service on port 8005
- context-optimizer on port 8006
- llm-gateway on port 8007
- execution-worker (3 replicas) — depends on kafka, redis
- frontend on port 3001

Add:
- Shared "aarex-network" bridge network
- Named volumes: postgres_data, redis_data, opensearch_data, neo4j_data, grafana_data
- docker-compose.dev.yml override with hot-reload volume mounts for all Python services
- Health checks for every infrastructure service

Also create infra/monitoring/prometheus.yml with scrape configs for all 8 application services at their /metrics endpoints.
```

**✅ Phase 0 Gate:** Run `docker compose up` — all infrastructure containers must reach healthy state before continuing.

---

## PHASE 1 — DATA LAYER (Day 1-2 | ~6 hrs)

**Goal:** Database schema, Redis cache client, and shared observability utilities wired and tested.

### Step 1.1 — PostgreSQL Schema

**🤖 Antigravity IDE Prompt:**
```
In services/api-gateway/migrations/, set up Alembic with async SQLAlchemy (asyncpg driver). Read DATABASE_URL from environment.

Create migration 001_initial_schema.py creating these tables:

1. queries: id (UUID PK), query_text (TEXT NOT NULL), query_type (VARCHAR 50), semantic_complexity (FLOAT), retrieval_cost (VARCHAR 20), reasoning_depth (INT), entities (JSONB default '[]'), domains (JSONB default '[]'), temporal_references (JSONB default '[]'), token_budget (INT default 8000), latency_budget_ms (INT default 2000), user_id (VARCHAR 255), created_at (TIMESTAMPTZ default now()), updated_at (TIMESTAMPTZ)

2. execution_dags: id (UUID PK), query_id (UUID FK→queries.id CASCADE), dag_json (JSONB NOT NULL), planner_strategy (VARCHAR 100), status (VARCHAR 20 default 'pending'), total_nodes (INT), started_at (TIMESTAMPTZ), completed_at (TIMESTAMPTZ), created_at (TIMESTAMPTZ default now())

3. retrieval_results: id (UUID PK), query_id (UUID FK→queries.id CASCADE), retrieval_type (VARCHAR 20), documents (JSONB NOT NULL default '[]'), total_candidates (INT), latency_ms (FLOAT), created_at (TIMESTAMPTZ default now())

4. verification_logs: id (UUID PK), query_id (UUID FK→queries.id CASCADE), confidence_score (FLOAT), source_agreement (FLOAT), contradiction_detected (BOOLEAN default false), retry_triggered (BOOLEAN default false), retry_count (INT default 0), citations (JSONB default '[]'), created_at (TIMESTAMPTZ default now())

5. execution_tasks: id (UUID PK), dag_id (UUID FK→execution_dags.id CASCADE), dag_node_id (VARCHAR 100), node_type (VARCHAR 50), status (VARCHAR 20 default 'pending'), started_at (TIMESTAMPTZ), completed_at (TIMESTAMPTZ), latency_ms (FLOAT), error_msg (TEXT), result_summary (JSONB), worker_id (VARCHAR 100), created_at (TIMESTAMPTZ default now())

6. planner_decisions: id (UUID PK), query_id (UUID FK→queries.id), retrieval_strategies (JSONB), reranking_enabled (BOOLEAN), verification_enabled (BOOLEAN), cache_hit (BOOLEAN), token_allocation (JSONB), cost_estimate (FLOAT), latency_estimate_ms (FLOAT), created_at (TIMESTAMPTZ default now())

7. document_embeddings: id (UUID PK), doc_id (VARCHAR), content (TEXT), embedding (vector(384)), metadata (JSONB), created_at (TIMESTAMPTZ). Add ivfflat index: CREATE INDEX ON document_embeddings USING ivfflat (embedding vector_cosine_ops) WITH (lists=100)

8. rl_model_state: id (UUID PK), arm_name (VARCHAR), a_matrix (JSONB), b_vector (JSONB), sample_count (INT), updated_at (TIMESTAMPTZ)

9. audit_logs: id (UUID PK), user_id (VARCHAR), action (VARCHAR), resource_id (VARCHAR), ip_address (VARCHAR), metadata (JSONB), created_at (TIMESTAMPTZ)

Add indexes: queries(user_id), queries(created_at DESC), queries(query_type), execution_dags(query_id), execution_dags(status), retrieval_results(query_id), execution_tasks(dag_id), execution_tasks(status).

Also create shared/db/connection.py with async SQLAlchemy engine, session factory, and get_db() FastAPI dependency.
```

---

### Step 1.2 — Redis Cache Client

**🤖 Antigravity IDE Prompt:**
```
In shared/utils/cache.py, create a production Redis cache client for AARE-X.

Use redis-py async client. Read REDIS_URL from environment. Connection pool max_connections=20. Serialize with orjson.

Namespaces and TTLs:
- "aarex:query:{sha256_hash}" → semantic query cache, TTL 3600s → stores QueryIntent JSON
- "aarex:retrieval:{hash}" → retrieval results, TTL 1800s → stores list[RetrievedDocument] JSON
- "aarex:embedding:{text_hash}" → numpy array as bytes, TTL 86400s
- "aarex:rate_limit:{user_id}" → rate limit counter, TTL 60s
- "aarex:execution:{dag_id}" → live DAG state, TTL 600s

CacheClient class with these async methods:
- get_query_cache(query_text: str) → QueryIntent | None
- set_query_cache(query_text: str, intent: QueryIntent) → None
- get_retrieval_cache(query_id: str, retrieval_type: str) → list[RetrievedDocument] | None
- set_retrieval_cache(query_id: str, retrieval_type: str, docs: list) → None
- get_embedding(text: str) → np.ndarray | None
- set_embedding(text: str, embedding: np.ndarray) → None
- check_rate_limit(user_id: str, limit: int = 100) → tuple[bool, int]
- get_dag_state(dag_id: str) → dict | None
- update_dag_state(dag_id: str, state: dict) → None
- invalidate_pattern(pattern: str) → int

Add CacheMetrics dataclass tracking hit_rate, miss_rate, total_hits, total_misses — update on every get call.
```

---

### Step 1.3 — Shared Observability Utilities

**🤖 Antigravity IDE Prompt:**
```
Create two shared utility modules for AARE-X:

FILE 1: shared/utils/telemetry.py
- setup_telemetry(service_name: str, service_version: str = "2.0.0") — reads OTEL_EXPORTER_OTLP_ENDPOINT, configures OTLPSpanExporter (gRPC), BatchSpanProcessor, sets resource with service.name/version/deployment.environment
- get_tracer(name: str) → Tracer
- trace_async(span_name: str, attributes: dict = None) — async decorator wrapping execution in a span, records exceptions automatically
- add_span_attributes(attributes: dict) → None
- record_exception(exc: Exception, attributes: dict = None) → None

FILE 2: shared/utils/metrics.py
Prometheus metrics (exported via /metrics endpoint):
- aarex_query_duration_seconds (Histogram, labels: query_type, status)
- aarex_retrieval_latency_seconds (Histogram, labels: retrieval_type)
- aarex_dag_nodes_total (Counter, labels: node_type, status)
- aarex_verification_retries_total (Counter, labels: reason)
- aarex_cache_operations_total (Counter, labels: operation, result)
- aarex_token_usage_total (Counter, labels: stage)
- aarex_active_workers (Gauge, labels: worker_type)

FILE 3: shared/utils/logging.py
- configure_logging(service_name: str, log_level: str = "INFO", json_output: bool = True) using structlog
- Processor chain: add_log_level → add_logger_name → ISO8601 timestamp → service_name → request_id from contextvars → trace_id from OTEL span → JSONRenderer (prod) or ConsoleRenderer (dev)
- get_logger(name: str) → BoundLogger
- request_context ContextVar storing {request_id, user_id, query_id}
- set_request_context() and clear_request_context() helpers
```

**Gemini Prompt (use if you want to validate your DB design first):**
```
I'm building AARE-X v2, an adaptive retrieval and execution platform. My PostgreSQL schema has these tables: queries, execution_dags, execution_tasks, retrieval_results, verification_logs, planner_decisions, document_embeddings (pgvector), rl_model_state, audit_logs.

The hot query path is: INSERT into queries → INSERT into execution_dags → parallel INSERTs into execution_tasks → UPDATE task statuses as workers complete → INSERT into retrieval_results and verification_logs.

Questions:
1. Is there a locking or race condition risk when multiple Celery workers try to update execution_tasks for the same dag_id simultaneously?
2. Should I use JSONB for dag_json in execution_dags, or would a separate dag_nodes join table perform better at scale?
3. For the pgvector ivfflat index with lists=100, at what approximate vector count does this index become the right choice vs HNSW?
Give me specific, opinionated answers for a single-developer building MVP speed.
```

**✅ Phase 1 Gate:** Run `alembic upgrade head` — all tables created. Redis healthcheck passes. Run `python -c "from shared.models import *; print('Models OK')"`.

---

## PHASE 2 — API GATEWAY (Day 2-3 | ~5 hrs)

**Goal:** Fully functional FastAPI gateway with JWT auth, rate limiting, Kafka publishing, and SSE streaming.

### Step 2.1 — FastAPI Gateway Core

**🤖 Antigravity IDE Prompt:**
```
Build a production FastAPI API Gateway for AARE-X in services/api-gateway/.

Create main.py with:
- FastAPI app titled "AARE-X API Gateway" version "2.0.0"
- Lifespan context manager for startup/shutdown (DB, Redis, OTEL init)
- CORS middleware for configured origins
- RequestID middleware adding X-Request-ID to every response
- Structured JSON logging middleware: method, path, status_code, latency_ms, request_id, user_id
- GZip middleware for responses > 1000 bytes
- Global exception handler returning RFC 7807 problem detail format

Create routers/query_router.py with:

POST /api/v1/query
  Body: QueryRequest | Auth: JWT Bearer | Rate limit: 100 req/min per user
  - Create query record in PostgreSQL
  - Publish to Kafka "query.submitted"
  - Return: {query_id, status: "queued", estimated_latency_ms}
  - OTel span: "query.submit"

GET /api/v1/execution/{query_id}
  Auth: JWT Bearer
  - Fetch ExecutionDAG + all tasks from DB
  - Cache in Redis 30s
  - Return full execution state with node statuses

GET /api/v1/execution/{query_id}/stream
  Server-Sent Events — stream DAG node completion events
  - Use Redis pub/sub on channel "aarex:execution:{query_id}"

GET /api/v1/metrics — Prometheus metrics text format (no auth)
GET /api/v1/health — check DB, Redis, Kafka. Return {status, checks, version}

Create auth/jwt.py:
- Settings from env: JWT_SECRET_KEY, JWT_ALGORITHM (HS256), JWT_EXPIRE_MINUTES (60)
- TokenData: user_id, email, roles, exp
- create_access_token(user_id, email, roles) → str
- verify_token(token) → TokenData — 401 if invalid/expired
- JWTBearer class (HTTPBearer subclass)
- get_current_user FastAPI dependency

Create auth/rbac.py:
- Role enum: ADMIN, ANALYST, DEVELOPER, READONLY
- Permission enum: QUERY_SUBMIT, QUERY_READ, METRICS_READ, ADMIN_ACCESS, SYSTEM_CONFIG
- ROLE_PERMISSIONS dict
- require_permission(permission) FastAPI dependency — 403 if not met

Create middleware/rate_limiter.py:
- Redis sliding window rate limiter
- Returns 429 with Retry-After header

Also add POST /api/v1/auth/token (DEV_MODE only) — accepts username/password, returns signed JWT.

requirements.txt: fastapi, uvicorn[standard], sqlalchemy[asyncio], asyncpg, redis, python-jose[cryptography], kafka-python, opentelemetry-sdk, opentelemetry-exporter-otlp, prometheus-fastapi-instrumentator, pydantic-settings, orjson, httpx, structlog
```

**✅ Phase 2 Gate:** `curl http://localhost:8000/api/v1/health` returns `{"status": "ok"}`. Get a dev JWT from `/api/v1/auth/token` and verify a POST to `/api/v1/query` returns `queued`.

---

## PHASE 3 — QUERY INTELLIGENCE (Day 2-4 | ~8 hrs)

**Goal:** Working classifier that takes raw query text and emits structured QueryIntent to Kafka.

**Gemini Prompt (use before coding — this helps you avoid a bad zero-shot architecture decision):**
```
I'm building a query classifier for a RAG system. The 8 classes are: FACTUAL, COMPARATIVE, RESEARCH, SUMMARIZATION, ANALYTICAL, MULTI_HOP, TEMPORAL, CODE.

My plan is zero-shot classification using prototype embeddings with sentence-transformers/all-MiniLM-L6-v2. I embed 3 representative sentences per class and classify a new query by cosine similarity to the nearest prototype centroid.

Is this approach robust enough for production, or will it fail on short ambiguous queries? What are the top 3 failure modes I should handle defensively? Should I use the centroid or nearest-neighbor? Would a sklearn LogisticRegression on top of embeddings be better? I need to implement this alone in a day — give me the pragmatic trade-offs.
```

**🤖 Antigravity IDE Prompt:**
```
Build the Query Intelligence Layer in services/query-intelligence/.

Create classifiers/query_classifier.py using sentence-transformers "sentence-transformers/all-MiniLM-L6-v2":

Prototype sentences per class (embed at startup, compute centroid):
FACTUAL: ["What is the capital of France?", "When was Python created?", "How many planets are in the solar system?"]
COMPARATIVE: ["Compare REST vs GraphQL", "What are the differences between Redis and Memcached?", "Python vs JavaScript for AI"]
RESEARCH: ["Explain the latest advances in transformer architectures", "Survey of retrieval augmented generation methods"]
SUMMARIZATION: ["Summarize the key points about BERT", "Give me an overview of Kubernetes networking"]
ANALYTICAL: ["Analyze the performance tradeoffs of different indexing strategies", "What factors affect LLM hallucination rates?"]
MULTI_HOP: ["Who founded the company that created the first transformer model?", "What programming language powers most LLM APIs?"]
TEMPORAL: ["What happened in AI in 2024?", "Latest news on GPT models", "Recent developments in vector databases"]
CODE: ["Write a Python function to parse JSON", "How do I implement BM25 in Python?", "Dockerfile for a FastAPI app"]

classify_query_type(query: str) → tuple[QueryType, float]:
  - Cosine similarity vs all centroids → argmax
  - Fall back to FACTUAL if max_similarity < 0.4

Create classifiers/complexity_scorer.py:
QueryComplexityScorer.score(query: str, query_type: QueryType) → QueryComplexity:
  - semantic_complexity (0-1): query length + clause count + entity count (spaCy) + question word variety
  - retrieval_cost: "low" if <0.4, "medium" if <0.7, else "high"
  - reasoning_depth 1-5: FACTUAL→max 2, COMPARATIVE/ANALYTICAL→2-4, MULTI_HOP/RESEARCH→4-5

Create extractors/entity_extractor.py using spaCy en_core_web_sm:
EntityExtractor.extract(query: str) → dict:
  - entities: [(text, label)] filtered to ORG, PERSON, PRODUCT, DATE, GPE
  - domains: inferred list (tech/science/history/business/code) from entity types + keyword matching
  - temporal_references: dates, relative times ("last year", "recent"), named periods

Create main.py:
POST /api/v1/classify — Body: {query_text, query_id} → returns QueryIntent, publishes to Kafka "query.classified"
GET /api/v1/health

Load all models in lifespan. Log model load times with structlog.
Add Dockerfile: FROM python:3.11-slim. Include: RUN python -m spacy download en_core_web_sm

requirements.txt: fastapi, uvicorn, sentence-transformers, spacy, kafka-python, opentelemetry-sdk, pydantic, numpy, scikit-learn, structlog
```

**✅ Phase 3 Gate:** `curl -X POST http://localhost:8001/api/v1/classify -d '{"query_text":"Compare vector databases","query_id":"test-1"}'` returns `QueryIntent` with `classified_type: "COMPARATIVE"`.

---

## PHASE 4 — ADAPTIVE PLANNER + DAG ENGINE (Day 4-6 | ~12 hrs)

**Goal:** Service that consumes classified queries from Kafka, generates dynamic execution DAGs, stores them, and exposes ReactFlow-compatible visualization data.

**Gemini Prompt (architecture check before building DAG logic):**
```
I'm building an adaptive query planner for a RAG system called AARE-X. Given a QueryIntent, it outputs an ExecutionDAG specifying which retrievers to run (BM25, vector, graph, temporal), whether to rerank, whether to verify, and estimated latency.

The rule-based decision logic I'm implementing:
- Always enable vector retrieval
- Enable BM25 if query_type is FACTUAL or CODE, or retrieval_cost != "low"
- Enable graph if query_type is MULTI_HOP, RESEARCH, or ANALYTICAL, or reasoning_depth >= 3
- Enable temporal if query_type == TEMPORAL or temporal_references exist
- 4 named strategies: minimal_semantic, hybrid_retrieval, hybrid_with_graph, full_adaptive

Later I plan to layer a contextual bandit (LinUCB) on top to learn better strategy selection from feedback.

Two questions:
1. Is this rule ordering correct, or am I likely to over-trigger full_adaptive unnecessarily? What edge case am I missing?
2. For the DAG serialization: I'm using NetworkX internally and storing the DAG as JSONB in PostgreSQL. When I deserialize for execution, should I rebuild the NetworkX graph or parse directly from the JSONB node list? What's more reliable for topological sort at runtime?
```

**🤖 Antigravity IDE Prompt:**
```
Build the Adaptive Planner service in services/adaptive-planner/.

Create planner/decision_engine.py:

PlannerDecision dataclass with fields:
use_bm25, use_vector, use_graph, use_temporal, use_cache (all bool), bm25_weight, vector_weight, graph_weight, temporal_weight (all float), top_k_retrieval (int), enable_reranking (bool), reranking_model (str), enable_verification (bool), verification_threshold (float), enable_context_compression (bool), token_budget (int), estimated_latency_ms (float), strategy_name (str)

AdaptivePlannerEngine.plan(intent: QueryIntent) → PlannerDecision implementing:

RETRIEVAL STRATEGY SELECTION:
- ALWAYS enable vector
- Enable BM25 if: query_type in [FACTUAL, CODE] OR retrieval_cost != "low"
- Enable graph if: query_type in [MULTI_HOP, RESEARCH, ANALYTICAL] OR reasoning_depth >= 3
- Enable temporal if: query_type == TEMPORAL OR temporal_references is non-empty
- Always enable cache check

WEIGHTS (normalize to sum=1.0):
- BM25 base 0.3 (boost to 0.5 for CODE/FACTUAL)
- Vector base 0.5 (reduce to 0.3 if graph enabled)
- Graph 0.3 when enabled (boost to 0.4 for MULTI_HOP)
- Temporal 0.2 always

TOP-K: low→5, medium→10, high→20 (MULTI_HOP/RESEARCH always 15)
RERANKING: enable if top_k>5 OR complexity!="low". Model: bge-reranker-base (low), bge-reranker-large (medium/high)
VERIFICATION: enable if RESEARCH or ANALYTICAL. Threshold: FACTUAL 0.65, RESEARCH 0.75, ANALYTICAL 0.8
STRATEGIES: vector-only+low="minimal_semantic", vector+BM25="hybrid_retrieval", +graph="hybrid_with_graph", all="full_adaptive"
LATENCY ESTIMATE: base 200ms + 100ms per extra retriever + 150ms if reranking + 200ms if verification + 50ms if graph

Create planner/dag_builder.py using NetworkX:

DAGBuilder.build_dag(query_id, decision) → ExecutionDAG:

Node construction rules:
1. ALWAYS first: n_cache_check (CACHE_CHECK, no deps)
2. PARALLEL retrieval nodes (all depend on cache_check only):
   - n_retrieve_bm25 if use_bm25 (config: top_k, weight)
   - n_retrieve_vector if use_vector (config: top_k, weight, model: "all-MiniLM-L6-v2")
   - n_retrieve_graph if use_graph (config: top_k, weight, max_hops: 2)
   - n_retrieve_temporal if use_temporal (config: top_k: 5, weight, recency_days: 30)
3. n_fusion (RERANK type, depends on ALL active retrieval nodes, config: method: "RRF", weights dict)
4. n_rerank if enable_reranking (depends on n_fusion, config: model, top_k)
5. n_verify if enable_verification (depends on n_rerank or n_fusion, config: threshold, max_retries: 2)
6. n_compress (COMPRESS, depends on n_verify→n_rerank→n_fusion fallback chain, config: token_budget)
7. n_generate (GENERATE, depends on n_compress, config: model: "claude-sonnet-4-20250514", max_tokens: 1500)
8. n_cache_write (CACHE_WRITE, parallel to n_generate, depends on n_compress, config: ttl: 1800)

After building NetworkX graph:
- Validate: no cycles (assert is_dag)
- Validate: all nodes reachable from n_cache_check
- Compute critical_path (longest path) and add to dag metadata
- Serialize to ExecutionDAG Pydantic model

Also implement visualize_dag(dag) → dict returning React Flow nodes/edges JSON. Color by status: pending=gray, running=cyan, done=green, failed=red.

Create main.py:
- Kafka consumer (background asyncio task) on "query.classified" → plan → save to DB → publish to "dag.created"
- POST /api/v1/plan — Body: QueryIntent → synchronous planning → returns {dag_id, dag, decision}
- GET /api/v1/plan/{query_id} — retrieve plan + decision + execution status
- GET /api/v1/plan/{query_id}/visualize — ReactFlow compatible {nodes, edges}
- GET /api/v1/strategies — aggregated strategy usage from planner_decisions table
- GET /api/v1/health

Prometheus metrics:
- aarex_planner_decisions_total (Counter, labels: strategy_name, query_type)
- aarex_planner_latency_ms (Histogram)
- aarex_dag_node_count (Histogram)
```

**✅ Phase 4 Gate:** POST a test QueryIntent to `/api/v1/plan`, verify you get a valid ExecutionDAG JSON back. Hit `/visualize` and confirm it returns ReactFlow-compatible nodes/edges.

---

## PHASE 5 — RETRIEVAL INFRASTRUCTURE (Day 5-7 | ~10 hrs)

**Goal:** All four retrievers (BM25, Vector, Graph, Temporal) + unified orchestrator — all returning `RetrievalResult`.

**Gemini Prompt (FAISS threading gotcha — read before writing):**
```
I'm building a vector retriever using FAISS IndexFlatIP in a FastAPI async service. Multiple concurrent requests will call search() on the same FAISS index.

Problem: FAISS is not thread-safe for concurrent writes, but I only write at index load time and then only search at request time.

Question: Is concurrent read-only access to a FAISS index safe in Python? Do I need a threading.Lock for searches? What's the right pattern if I also need to support background re-indexing of new documents without blocking searches?
```

**🤖 Antigravity IDE Prompt:**
```
Build the full retrieval infrastructure in services/retrieval/.

FILE 1: retrievers/bm25_retriever.py using opensearch-py async:
Index name: "aarex_documents"
Mapping fields: doc_id (keyword), content (text, english analyzer), title (text), source (keyword), domain (keyword), doc_type (keyword), created_at (date), updated_at (date)

BM25Retriever class:
- async setup_index() — create index if missing, BM25 k1=1.5 b=0.75
- async index_document(doc: dict) → str — upsert
- async bulk_index(docs: list[dict]) → dict — uses helpers.bulk
- async retrieve(query: str, top_k: int = 10, filters: dict = None) → RetrievalResult — multi_match on content+title
- async retrieve_with_highlighting(query: str, top_k: int) → list[dict]
- async delete_document(doc_id: str) → bool

Also create retrievers/sample_data_loader.py:
- Load 500 tech articles via Wikipedia API (topics: AI, databases, distributed systems, cloud computing)
- Bulk index on service startup if index is empty
- This enables demo functionality without external data

FILE 2: retrievers/vector_retriever.py:
EmbeddingModel singleton using "sentence-transformers/all-MiniLM-L6-v2" (384 dims):
- encode(texts: list[str], batch_size=32) → np.ndarray
- encode_single(text: str) → np.ndarray — check Redis cache first

FAISSIndex class (IndexFlatIP, cosine with normalized vectors):
- doc_id_map: dict[int, str] mapping FAISS positions to doc_ids
- add_documents(docs: list[dict]) — encode, normalize (L2), add to index
- search(query: str, top_k: int) → list[tuple[str, float]]
- save_index(path: str), load_index(path: str)

VectorRetriever class:
- async setup() — load FAISS from pgvector data or build from scratch
- async index_document(doc_id, content, metadata) — encode → store in pgvector → add to FAISS → cache embedding
- async retrieve(query: str, top_k: int = 10) → RetrievalResult — encode query → FAISS search → hydrate from PostgreSQL
- async retrieve_with_metadata_filter(query, top_k, domain=None, doc_type=None) → RetrievalResult

FILE 3: retrievers/graph_retriever.py using neo4j async driver:
Graph schema:
- Nodes: (:Document {doc_id, title, domain, content_summary}), (:Entity {name, type, canonical_name}), (:Topic {name, description})
- Rels: (Document)-[:MENTIONS {weight}]->(Entity), (Document)-[:ABOUT]->(Topic), (Entity)-[:RELATED_TO {strength}]->(Entity), (Document)-[:CITES]->(Document)

GraphRetriever class:
- async setup() — create constraints/indexes (UNIQUE on Document.doc_id, Entity.canonical_name; INDEX on Entity.name, Topic.name)
- async index_document_with_entities(doc, entities: list[tuple[str,str]]) — MERGE nodes, create relationships
- async entity_traversal_retrieve(query_entities, top_k=10, max_hops=2) → RetrievalResult — find docs via entity graph, 0.5 penalty per hop
- async relationship_path_retrieve(entity_a, entity_b) → list[dict]
- async get_entity_neighborhood(entity_name, depth=2) → dict
All Cypher queries must use parameterized queries only (no string interpolation).
Include graph_seeder.py to auto-create entity relationships from indexed documents.

FILE 4: retrievers/temporal_retriever.py:
TemporalRetriever class:
- async retrieve(query, top_k=5, recency_days=30) → RetrievalResult:
  1. Vector search top 50 candidates
  2. recency_score = exp(-days_old / 7) where 7 = half_life days
  3. final_score = 0.6 * vector_sim + 0.4 * recency_score
  4. Return top_k by final_score
- async retrieve_by_date_range(query, start_date, end_date, top_k) → RetrievalResult
- async get_freshest_documents(domain=None, limit=10) → list[RetrievedDocument]

FreshnessScorer.score(created_at, half_life_days=7.0) → float (exponential decay)

FILE 5: orchestrator.py:
RetrievalOrchestrator.orchestrate(query_text, decision: PlannerDecision) → dict[RetrievalType, RetrievalResult]:
- Fan out to active retrievers using asyncio.gather
- Cancel any retriever exceeding latency_budget * 0.5 via asyncio.wait_for
- Emit OTEL spans per retriever

Create main.py:
- POST /api/v1/retrieve — {query_id, query_text, decision} → runs orchestrator
- GET /api/v1/retrieve/{query_id} — get cached results
- POST /api/v1/retrieve/inspect — side-by-side retriever outputs for frontend inspector
- GET /api/v1/health
```

**✅ Phase 5 Gate:** POST to `/api/v1/retrieve/inspect` with a test query — confirm you get results from at least BM25 and vector retrievers (graph and temporal may be empty until seeded).

---

## PHASE 6 — RANKING FUSION ENGINE (Day 6-8 | ~8 hrs)

**Goal:** RRF fusion + cross-encoder reranking service that takes multi-source results and returns a unified ranked list.

**🤖 Antigravity IDE Prompt:**
```
Build the Ranking Fusion Engine in services/ranking-fusion/.

FILE 1: fusion/rrf_fusion.py:
ReciprocRankFusion.fuse(results: dict[RetrievalType, RetrievalResult], weights: dict[RetrievalType, float], top_k: int = 20) → list[RetrievedDocument]:
Algorithm:
1. Rank documents 1..N per source
2. RRF score for doc d = sum over sources: weights[s] / (60 + rank_s(d))  [k=60]
3. Combine scores across sources (same doc in multiple sources: sum contributions)
4. Sort by combined score descending
5. Return top_k with final_score and provenance metadata (which sources contributed, per-source RRF component)

FILE 2: reranking/cross_encoder_reranker.py:
CrossEncoderReranker:
- Load model at startup from RERANKER_MODEL env (default: "cross-encoder/ms-marco-MiniLM-L-6-v2")
- rerank(query: str, documents: list[RetrievedDocument], top_k: int = 10) → list[RetrievedDocument]:
  1. Build (query, content) pairs
  2. Score all pairs (batched, batch_size=16) — avoid OOM
  3. Sort descending, return top_k with rerank_score in metadata
  4. Log improvement_ratio = avg position change vs original
- async rerank_async(...) — wrap with run_in_executor for CPU-bound inference

FILE 3: fusion/dynamic_weighter.py:
DynamicWeighter.adjust_weights(base_weights, intent, retrieval_results) → dict:
Rules:
- BM25 result count < 3: reduce BM25 weight 50%, redistribute to vector
- Graph result count == 0: remove graph weight, redistribute proportionally
- query_type == CODE: boost BM25 20%
- query_type == TEMPORAL: boost temporal 30%
- Always normalize to sum=1.0

Create main.py:
POST /api/v1/fuse
  Body: {query_id, query_text, retrieval_results: dict, weights: dict, enable_reranking: bool, top_k: int}
  - Run DynamicWeighter to adjust weights
  - Run RRF fusion
  - If enable_reranking: run CrossEncoderReranker
  - Return: {fused_documents, fusion_stats, reranking_stats}

POST /api/v1/rerank — direct reranking endpoint
GET /api/v1/health

Prometheus metrics:
- aarex_reranker_improvement (Histogram)
- aarex_fusion_sources_count (Histogram)
- aarex_reranker_latency_ms (Histogram)
```

**✅ Phase 6 Gate:** Feed it mock retrieval results from 3 sources and verify RRF scores are being calculated and the reranker changes rank order.

---

## PHASE 7 — VERIFICATION ENGINE (Day 7-9 | ~8 hrs)

**Goal:** Confidence scoring, contradiction detection, automatic retry triggering, and citation validation.

**Gemini Prompt (NLI model selection check):**
```
I'm building a contradiction detector for a RAG verification layer. My plan: use "cross-encoder/nli-deberta-v3-small" to run pairwise NLI on top-5 retrieved documents. For each pair I check if the label is CONTRADICTION with score > 0.7.

Problem: with 5 docs, that's C(5,2)=10 pairs. At inference time this adds 10 cross-encoder forward passes.

Questions:
1. Is cross-encoder/nli-deberta-v3-small fast enough for this in real-time (target <200ms total for this step)? Or should I use a lighter model?
2. Is pairwise comparison the right architecture, or is there a better approach for detecting factual inconsistency across a document set?
3. If I can only pick one: confidence scoring OR contradiction detection — which adds more value to a production RAG system and why?
```

**🤖 Antigravity IDE Prompt:**
```
Build the Verification Engine in services/verification/.

FILE 1: scoring/confidence_scorer.py:
ConfidenceScorer.score(query: str, documents: list[RetrievedDocument]) → dict:
1. retrieval_confidence: weighted avg of document scores, normalized 0-1
2. source_agreement: cosine similarity between top-3 doc embeddings (high >0.7 = consistent, low <0.4 = contradictory)
3. coverage_score: extract entities from query via spaCy → check presence in top docs → coverage = matched/total
4. final_confidence = 0.4 * retrieval_confidence + 0.4 * source_agreement + 0.2 * coverage_score
Returns: {confidence, retrieval_confidence, source_agreement, coverage_score, entity_coverage: dict[str, bool]}

FILE 2: detection/contradiction_detector.py using "cross-encoder/nli-deberta-v3-small":
ContradictionDetector.detect(documents: list[RetrievedDocument], top_n: int = 5) → dict:
1. Take top_n docs
2. For each pair: run NLI → check CONTRADICTION label score > 0.7
3. Return: {contradiction_detected: bool, contradicting_pairs: list[tuple[doc_id_a, doc_id_b, score]], contradiction_summary: str}
Run inference in executor thread pool to avoid blocking async event loop.

FILE 3: retry/retrieval_retry.py:
RetrievalRetryStrategy.should_retry(confidence_result: dict, retry_count: int) → tuple[bool, dict]:
- Retry if confidence < threshold AND retry_count < 2
- retry 1: increase top_k by 50%, boost_low_scoring_sources=True
- retry 2: enable_graph=True regardless of original plan, top_k *= 2
Returns: (should_retry: bool, retry_config: dict)

FILE 4: citation/citation_validator.py:
CitationValidator.validate(query: str, generated_response: str, source_documents: list[RetrievedDocument]) → dict:
For each factual claim in response (split by sentence):
1. Find best-matching source document by semantic similarity
2. Compute grounding_score (0-1)
3. Flag claims with grounding_score < 0.5 as "unsupported"
Returns: {overall_grounding: float, citations: list[{claim, source_doc_id, grounding_score}], unsupported_claims: list[str]}

Create main.py:
POST /api/v1/verify
  Body: {query_id, query_text, documents, retry_count: int}
  - Run confidence scoring + contradiction detection
  - Determine retry
  - Save to verification_logs table
  - Publish to "verification.complete" OR "retrieval.retry" Kafka topic
  - Return: VerificationResult + optional retry_config

POST /api/v1/validate-citations — {query_id, response, sources}
GET /api/v1/health
```

**✅ Phase 7 Gate:** POST a set of semantically similar docs → confidence should be high. POST contradictory docs → contradiction_detected should be true.

---

## PHASE 8 — CONTEXT OPTIMIZER + LLM GATEWAY (Day 8-10 | ~6 hrs)

**Goal:** Token-budget-aware context selection and the final LLM generation layer with streaming support.

**🤖 Antigravity IDE Prompt:**
```
Build Context Optimizer and LLM Gateway services.

SERVICE 1: services/context-optimizer/

optimizer/chunk_selector.py:
SmartChunkSelector.select(documents, query, token_budget, target_diversity=0.7) → list[RetrievedDocument]:
MMR algorithm:
1. Score all docs for query relevance (cosine similarity of sentence-transformer embeddings)
2. Iteratively select: score = lambda * relevance - (1-lambda) * max_sim_to_already_selected
   where lambda = 1 - target_diversity (default → lambda=0.3)
3. Stop when token_budget exhausted (estimate: len(content.split()) * 1.3 = tokens)
4. Return in relevance order

optimizer/context_compressor.py:
ContextCompressor.compress(documents, query, max_tokens) → list[RetrievedDocument]:
Pass 1 — Extractive sentence selection:
  - Split each doc into sentences
  - score = query_relevance * 0.7 + position_score * 0.3 (first sentence=1.0, decreases linearly)
  - Keep top sentences until ~50% of original content
Pass 2 — Duplicate elimination:
  - Embed retained sentences, remove if cosine_similarity > 0.9 to any already-selected
Return docs with compressed content + metadata: {original_tokens, compressed_tokens, compression_ratio}

optimizer/token_budget_allocator.py:
TokenBudgetAllocator.allocate(total_budget, documents, query_type) → dict:
FACTUAL: {context: 0.6, instructions: 0.15, output: 0.25}
COMPARATIVE: {context: 0.55, instructions: 0.2, output: 0.25}
RESEARCH: {context: 0.65, instructions: 0.15, output: 0.20}
CODE: {context: 0.5, instructions: 0.15, output: 0.35}
Returns: {context_tokens, instruction_tokens, output_tokens, allocated_documents, per_doc_budget}

main.py: POST /api/v1/optimize — {query_id, query_text, query_type, documents, token_budget} → runs all three optimizers → returns {optimized_documents, token_allocation, compression_stats}

---

SERVICE 2: services/llm-gateway/

gateway/prompt_builder.py:
PromptBuilder.build_prompt(query, documents, query_type, token_allocation) → dict:
System: "You are AARE-X, a precise AI assistant that only answers based on provided context. Always cite sources using [Doc N] notation. If context doesn't contain enough information, say so explicitly."

Format by type:
FACTUAL: concise Q&A, max 2 paragraphs
COMPARATIVE: structured comparison, markdown table if >3 items
RESEARCH: "Key Findings", "Details", "Limitations" sections
ANALYTICAL: step-by-step reasoning chain
CODE: code block first, then explanation
MULTI_HOP: "Step 1: ... Step 2: ... Therefore: ..."

Context: number docs [Doc 1], [Doc 2], include source metadata.
Returns: {system: str, user: str, estimated_tokens: int}

gateway/anthropic_client.py using anthropic Python SDK:
AnthropicGateway (model: "claude-sonnet-4-20250514"):
- async generate(prompt, max_tokens=1500, stream=False) → dict: {content, usage: {input_tokens, output_tokens}, latency_ms, model}
- async generate_stream(prompt, max_tokens) → AsyncGenerator[str, None]
- async generate_with_retry(prompt, max_tokens, max_retries=3): exponential backoff with jitter on 429 errors

main.py:
POST /api/v1/generate — {query_id, prompt, max_tokens, stream: bool}
  - Build prompt, generate, publish to "generation.complete" Kafka topic
  - Save to queries table
  - Return: {response, citations, usage, latency_ms}
POST /api/v1/generate/stream — SSE streaming endpoint
GET /api/v1/health

Prometheus metrics: aarex_llm_tokens_total (Counter, labels: direction), aarex_llm_latency_ms (Histogram), aarex_llm_requests_total (Counter, labels: status)
```

**✅ Phase 8 Gate:** POST a prompt with 3 documents to `/api/v1/generate` — verify you get a grounded response with [Doc N] citations.

---

## PHASE 9 — EXECUTION RUNTIME (Day 7-10 | ~10 hrs)

**Goal:** Celery distributed workers that execute DAG nodes in topologically-correct parallel order, with circuit breaker and dead letter queue.

**Gemini Prompt (Celery chord gotcha — read before building DAGExecutor):**
```
I'm implementing a DAG executor using Celery. My plan:
1. Topologically sort DAG nodes into levels
2. For each level, dispatch all tasks as a Celery group()
3. Use a chord to wait for all group tasks and then trigger the next level

Problem I'm anticipating: Celery chord callbacks sometimes fail silently if any task in the group raises an exception. Also I've read that chord state can get desynced with the result backend.

Questions:
1. What's the most reliable pattern for sequencing Celery task levels where each level must fully complete before the next? Should I use chord, or poll task states via AsyncResult, or use Kafka events as the sync mechanism?
2. I'm storing task state in PostgreSQL (not just Celery's Redis result backend). Is it safe to rely on PostgreSQL as the authoritative state source and poll it to determine when a level is complete?
3. What's the right retry strategy if one node in a level fails — fail the whole DAG immediately, or let other nodes in the same level complete first?
```

**🤖 Antigravity IDE Prompt:**
```
Build the distributed execution runtime in services/execution-runtime/.

FILE 1: celery_app.py:
Celery config:
- broker_url = REDIS_URL, result_backend = REDIS_URL
- task_serializer="json", result_serializer="json", accept_content=["json"]
- timezone="UTC", task_acks_late=True, worker_prefetch_multiplier=1, task_reject_on_worker_lost=True
- result_extended=True

Task queues: "retrieval", "reranking", "verification", "generation", "default"

FILE 2: workers/retrieval_tasks.py:
@celery_app.task(queue="retrieval", bind=True, max_retries=3, default_retry_delay=2)
def execute_bm25_retrieval(self, task_payload: dict) → dict:
- Call retrieval service BM25 endpoint via httpx
- Update execution_tasks status in PostgreSQL
- On failure: self.retry(exc=exc, countdown=2**self.request.retries)
- Publish result to Kafka "task.completed"
- Return task result

Implement same pattern for: execute_vector_retrieval, execute_graph_retrieval, execute_temporal_retrieval

FILE 3: workers/reranking_tasks.py, workers/verification_tasks.py, workers/generation_tasks.py:
Same pattern — queue-specific, bind=True, max_retries=2, publishes to "task.completed"

FILE 4: dag_executor.py:
DAGExecutor class:
async execute_dag(dag: ExecutionDAG) → dict:
Algorithm:
1. Topological sort → group nodes into execution levels
   Level 0: no deps (n_cache_check)
   Level 1: only depend on level 0 (all retrieval nodes — run in PARALLEL)
   Level 2: depend on level 1 (n_fusion)
   etc.
2. For each level: dispatch all node tasks in parallel using Celery group()
3. Poll PostgreSQL execution_tasks table to detect level completion (don't rely solely on Celery)
4. On any node failure: mark DAG failed, route to DLQ
5. Pass results forward to next level via Redis state key

async get_dag_status(dag_id: str) → dict:
- Aggregate task statuses from execution_tasks
- Return live DAG state with per-node status + timestamps

FILE 5: circuit_breaker.py:
CircuitBreaker class — States: CLOSED, OPEN, HALF_OPEN
- failure_threshold: 5 failures in 60s → OPEN
- recovery_timeout: 30s in OPEN → HALF_OPEN
- Store state in Redis to share across workers
- async call(service_name, func, *args) → Any — raises CircuitBreakerOpenError if OPEN

FILE 6: dead_letter_handler.py:
- Subscribe to Kafka "task.failed.dlq"
- Log failure details to PostgreSQL
- Emit structured log for monitoring

Expose Flower-compatible metrics endpoint for worker monitoring.

Also create shared/kafka/kafka_producer.py:
KafkaProducer singleton (kafka-python):
- 9 topics as defined in AARE-X spec with serialized schemas
- async publish(topic, message, key=None) — add event_id (UUID), schema_version "1.0", service_name

And shared/kafka/kafka_consumer.py:
BaseKafkaConsumer — manual offset commit, consumer group "{service_name}-group"
async start(handler: callable) — poll loop, commit only on success, log topic/partition/offset/lag

And shared/kafka/topic_admin.py:
create_all_topics() — idempotent creation of all 9 topics (3 partitions, retention 7 days)
```

**✅ Phase 9 Gate:** Start 3 execution workers. Submit a full query pipeline via the API Gateway. Watch all Celery tasks execute in order. Verify execution_tasks table shows correct status progression.

---

## PHASE 10 — OBSERVABILITY STACK (Day 9-11 | ~8 hrs)

**Goal:** Three Grafana dashboards live, Prometheus scraping all services, structured logs flowing to stdout, Jaeger traces visible.

**🤖 Antigravity IDE Prompt:**
```
Create the full observability configuration for AARE-X in infra/monitoring/.

FILE 1: prometheus.yml
global: scrape_interval 15s, evaluation_interval 15s
scrape_configs for all 8 services at /metrics endpoints:
api-gateway:8000, query-intelligence:8001, adaptive-planner:8002, retrieval:8003, ranking-fusion:8004, verification:8005, context-optimizer:8006, llm-gateway:8007
Also scrape: redis-exporter:9121, postgres-exporter:9187

FILE 2: infra/monitoring/dashboards/runtime_analytics.json (Grafana dashboard JSON):
Title: "AARE-X Runtime Analytics"
Panels:
- Query Rate (queries/sec) — time series
- P50/P95/P99 query latency — time series with percentile lines
- Active DAG executions — stat panel
- Worker utilization by type — bar gauge
- Kafka consumer lag per topic — time series
- Celery queue depth by queue — bar chart
- Task retry rate — time series
- Circuit breaker state per service — table
- Error rate by service — time series

FILE 3: infra/monitoring/dashboards/retrieval_quality.json:
Title: "AARE-X Retrieval Quality"
Panels:
- Strategy usage distribution — pie chart
- Retrieval source distribution — stacked bar
- Avg confidence score over time — time series with threshold lines at 0.65 and 0.75
- Verification retry rate — time series
- Contradiction detection rate — time series
- Cache hit rate by type — gauge panels
- Reranker position delta — histogram
- Source agreement distribution — histogram

FILE 4: infra/monitoring/dashboards/cost_monitoring.json:
Title: "AARE-X Cost Monitoring"
Panels:
- Total LLM tokens/hr (input vs output) — stacked area
- Token cost estimate ($) — stat panel at $3/M input, $15/M output
- Embedding compute/hr — time series
- Context compression savings (tokens saved) — stat panel
- Token efficiency (output/input ratio) — gauge
- Cost per query type — bar chart
- Cache savings (tokens avoided) — stat panel
- P95 LLM latency — time series

FILE 5: infra/monitoring/grafana_provisioning/datasources/prometheus.yml
FILE 6: infra/monitoring/grafana_provisioning/dashboards/dashboards.yml — auto-provision all 3 dashboards

FILE 7: prometheus_rules.yml with alerting rules:
- High latency: P95 > 5s for 2 minutes
- High error rate: error_rate > 5% for 1 minute
- Queue depth > 1000 for 5 minutes
- Avg confidence < 0.5 for 10 minutes
```

**✅ Phase 10 Gate:** Open Grafana at `localhost:3000`, verify all 3 dashboards load. Open Jaeger at `localhost:16686` and find at least one trace from a query you submitted.

---

## PHASE 11 — FRONTEND UI (Day 10-14 | ~12 hrs)

**Goal:** Query Workbench, DAG Viewer, Retrieval Inspector, Verification Panel — all connected to live backend via SSE.

**Gemini Prompt (ReactFlow performance — check before building large DAG viz):**
```
I'm building a DAG visualization with ReactFlow for an AI execution pipeline. The DAG has 8-12 nodes maximum. Nodes animate (pulsing border, animated edges) when their status is "running". Status updates arrive via SSE every 500ms.

Questions:
1. For 8-12 nodes with SSE-driven status updates, should I update node styles via React state on every SSE event, or debounce? At what node count does ReactFlow performance degrade noticeably?
2. What's the recommended pattern for animating edge strokes in ReactFlow for "active" edges without triggering full re-renders?
3. My DAG layout algorithm: should I use ReactFlow's built-in dagre layout, or the ELK layout, for a top-to-bottom hierarchical DAG? Which is more reliable for deterministic positioning?
```

**🤖 Antigravity IDE Prompt:**
```
Build the AARE-X frontend in Next.js 14 (App Router) with TypeScript, Tailwind CSS, and shadcn/ui.

Install: reactflow, recharts, @tanstack/react-query, zustand, lucide-react, framer-motion, eventsource-parser

DESIGN SYSTEM (tailwind.config.ts):
Dark industrial / terminal aesthetic:
- Background: #0A0B0D
- Surface: #111318
- Border: #1E2028
- Accent (execution active): #00D4FF
- Success (node complete): #00FF88
- Warning (retrying): #FFB800
- Error (failed): #FF4444
- Text primary: #E8EAED, secondary: #8B9099
- Fonts: JetBrains Mono (code/data), Inter (prose)

APP LAYOUT (app/layout.tsx):
- Top nav: "AARE-X v2" logo, nav links (Workbench / Inspector / Benchmarks / Docs), system status green/red dot
- Left sidebar: Recent queries list with QueryType badges, quick stats (queries today, avg latency, cache hit %)
- Bottom status bar: Kafka consumer lag, active worker count, queue depth
- All from Zustand store, polling /api/v1/health every 10s

CUSTOM UI COMPONENTS (components/ui/):
- StatusBadge: maps task status → colored badge with pulsing dot for "running"
- MetricCard: metric name, value, trend arrow, sparkline (recharts)
- ExecutionTimeline: horizontal timeline of DAG stages with latency in ms
- ConfidenceBar: animated progress bar, color changes at 0.65 (warning) and 0.75 (good)
- RetrievalSourceTag: colored tag per BM25/Vector/Graph/Temporal source

PAGE 1: app/workbench/page.tsx (PRIMARY PAGE — execution visualization, NOT a chatbot)

3-panel layout:
LEFT (30%) — Query Input:
- Large monospace textarea
- "Advanced Options" accordion: token budget slider (1K-32K), latency budget slider (500ms-10s), force retriever checkboxes (BM25/Vector/Graph/Temporal), verification toggle
- EXECUTE button (cyan, with spinner during execution)
- Last 10 queries list with QueryType badges

CENTER (40%) — Live DAG Execution Viewer (ReactFlow):
Node styles by type:
- cache_check: blue rectangle
- BM25/Vector/Graph/Temporal: purple circle with icon
- fusion: orange diamond
- reranking: teal hexagon
- verification: amber shield
- compress: green triangle
- generate: cyan star
Animated stroke on edges when source node is "running". Node border pulses cyan when status="running". Green glow when "done". Red when "failed".
Connect to SSE endpoint GET /api/v1/execution/{query_id}/stream — update node statuses in real-time.

RIGHT (30%) — Live Result Panel:
- Query classification card: type badge, complexity bar, reasoning depth, entities list
- Strategy card: strategy name, estimated latency, node count
- Generated response (markdown rendered, citations highlighted)
- Token usage: input/output/total, cost estimate

PAGE 2: app/inspector/page.tsx — Retrieval Inspector

Side-by-side view with 4 columns (BM25 / Vector / Graph / Temporal):
- Each column: top 5 retrieved documents with score badge and retrieval type tag
- After fusion: merged results list with RRF score breakdown (which sources contributed)
- Before/after reranking diff: show position changes with colored delta badges (▲3, ▼1)
- Document hover: shows full content in a side drawer

PAGE 3: app/verification/page.tsx — Verification Panel

Two sections:
TOP: Confidence overview:
  - ConfidenceBar for overall confidence, source_agreement, coverage_score with animated fill
  - Entity coverage grid: each query entity → green check or red X based on presence in retrieved docs

BOTTOM: Contradiction panel (if detected):
  - Contradicting pairs shown as highlighted doc excerpts side by side
  - Grounding score per generated sentence with citation linkback
  - If retry was triggered: show retry reason, retry_count, new top_k used

All pages: connect via @tanstack/react-query, polling or SSE. Wrap API calls in a lib/api.ts client pointing to NEXT_PUBLIC_API_URL env variable.
```

**✅ Phase 11 Gate:** Open `localhost:3001/workbench`, submit a query, and watch the DAG animate to completion with real status updates from SSE.

---

## PHASE 12 — INTEGRATION + END-TO-END TESTING (Day 13-15 | ~8 hrs)

**🤖 Antigravity IDE Prompt:**
```
Create a comprehensive test suite for AARE-X in tests/.

FILE 1: tests/unit/test_planner.py:
- test_factual_query_selects_bm25_and_vector: assert use_bm25=True for FACTUAL query
- test_multihop_enables_graph: assert use_graph=True for MULTI_HOP query
- test_temporal_activates_for_temporal_query: assert use_temporal=True
- test_weights_sum_to_one: for all query types, assert sum(weights)==1.0
- test_dag_has_no_cycles: build DAG for each query type, verify NetworkX is_dag()==True
- test_all_nodes_reachable: verify every node reachable from n_cache_check
- test_low_complexity_top_k: assert top_k==5 for low complexity query

FILE 2: tests/unit/test_retrieval.py:
- test_bm25_retriever_returns_retrieval_result: mock opensearch response, verify RetrievalResult schema
- test_vector_retriever_normalizes_embeddings: verify FAISS search uses normalized vectors
- test_temporal_recency_score: verify exp(-0/7)=1.0 for today, exp(-7/7)≈0.37 for 7-day-old doc
- test_rrf_fusion_combines_sources: three sources with overlapping docs → verify combined scoring
- test_cross_encoder_changes_ranking: create docs where cross-encoder would rerank vs keyword similarity

FILE 3: tests/unit/test_verification.py:
- test_confidence_below_threshold_triggers_retry: confidence=0.5 < threshold=0.65 → should_retry=True
- test_high_source_agreement: similar docs → source_agreement > 0.7
- test_contradiction_detected_for_opposing_claims: mock NLI returning CONTRADICTION → flag raised
- test_retry_increases_top_k: first retry → top_k * 1.5, second retry → top_k * 2

FILE 4: tests/integration/test_full_pipeline.py:
Uses docker-compose test profile with a mocked LLM gateway that returns fixed responses.
- test_query_to_dag_creation: POST query → verify QueryIntent published to Kafka → DAG created in DB
- test_retrieval_orchestration: submit classified query → verify all active retrievers called
- test_verification_retry_loop: inject low-confidence result → verify retrieval.retry published
- test_end_to_end_factual_query: full pipeline, FACTUAL query → response with [Doc N] citations
- test_end_to_end_comparative_query: COMPARATIVE query → table-formatted response
- test_cache_hit_on_repeat_query: same query twice → second response uses cache (latency < 100ms)
- test_sse_stream_delivers_node_events: subscribe to SSE → verify events arrive for each completed node

FILE 5: tests/load/locustfile.py:
from locust import HttpUser, task, between

class AarexUser(HttpUser):
  wait_time = between(1, 3)
  
  @task(3)
  def submit_factual_query(self):
    # POST to /api/v1/query with FACTUAL query text
    
  @task(1)
  def submit_comparative_query(self):
    # POST comparative query
    
  @task(1)  
  def get_execution_status(self):
    # GET /api/v1/execution/{cached_query_id}

Target: 50 concurrent users, verify P95 < 5000ms, error rate < 1%.

Create a test fixtures file: tests/fixtures/sample_queries.py with 20 queries covering all 8 QueryTypes with expected classifications.
```

**✅ Phase 12 Gate:** `pytest tests/unit/ -v` all green. `pytest tests/integration/ -v` all green. Locust at 50 users: P95 < 5s, error rate < 1%.

---

## PHASE 13 — DOCKER + K8s + CI/CD (Day 14-16 | ~8 hrs)

**🤖 Antigravity IDE Prompt:**
```
Create production Dockerfiles and Kubernetes manifests for AARE-X.

DOCKERFILES — create for each service in infra/docker/:

Pattern for all Python services (e.g., Dockerfile.api-gateway):
FROM python:3.11-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends gcc && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd -m appuser && chown -R appuser:appuser /app
USER appuser
HEALTHCHECK --interval=30s --timeout=5s CMD curl -f http://localhost:${PORT}/api/v1/health || exit 1
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "${PORT}"]

Special cases:
- query-intelligence Dockerfile: ADD RUN python -m spacy download en_core_web_sm
- verification Dockerfile: include sentence-transformers model download in build
- execution-runtime Dockerfile: CMD is "celery -A celery_app worker --queues=retrieval,reranking,verification,generation --concurrency=4"
- frontend Dockerfile: FROM node:20-alpine, npm ci, npm run build, CMD ["node", "server.js"]

KUBERNETES MANIFESTS in infra/k8s/:

namespace.yaml: aarex-production
configmaps/app-config.yaml: all non-secret env vars
secrets/app-secrets.yaml: template with placeholder values

deployments/ — one per service:
- Each: 2 replicas (3 for api-gateway), resource requests: cpu 250m/memory 512Mi, limits: cpu 1000m/memory 1Gi
- liveness probe: GET /api/v1/health, initialDelaySeconds 30, periodSeconds 10
- readiness probe: same, initialDelaySeconds 15, periodSeconds 5
- execution-worker: 3 replicas, no liveness HTTP probe (use process check instead)

services/ — ClusterIP for all internal services, LoadBalancer for api-gateway

hpa/ — HorizontalPodAutoscaler for api-gateway (min 2, max 8, CPU 70%), execution-worker (min 3, max 12, CPU 80%)

ingress/ingress.yaml: route /api/v1/* to api-gateway, / to frontend

Also create a deploy script: infra/k8s/deploy.sh that applies in order: namespace → configmaps → secrets → deployments → services → hpa → ingress

GITHUB ACTIONS (.github/workflows/):

ci.yml (runs on PR and push to main):
jobs:
- lint: Python 3.11, ruff check + mypy services/ shared/, npm run lint for frontend
- unit-tests: pytest tests/unit/ --cov=services --cov=shared --cov-fail-under=75, upload to Codecov
- integration-tests: needs unit-tests, docker compose up (test profile), poll /health, pytest tests/integration/ --timeout=120, tear down
- build: needs [lint, unit-tests], docker build all images, Trivy scan (fail on HIGH/CRITICAL)

cd.yml (push to main only, after ci.yml):
- deploy-staging: build+push to GHCR with SHA+staging tag, update k8s manifests, kubectl apply staging, smoke tests
- deploy-prod: needs staging, requires manual approval (environment: production), rolling update, monitor 5 min, auto-rollback if error_rate > 5%

Also create .github/pull_request_template.md with: Description, Type of change, Testing done, Services affected, Performance impact, Screenshots (frontend).
```

**✅ Phase 13 Gate:** `docker compose build` all services succeed. GitHub Actions CI passes on a test PR.

---

## PHASE 14 — BENCHMARKING FRAMEWORK (Day 15-17 | ~6 hrs)

**🤖 Antigravity IDE Prompt:**
```
Build the retrieval benchmarking framework in benchmarks/.

FILE 1: benchmarks/datasets/dataset_loader.py:
BenchmarkQuery dataclass: {query_id, question, gold_answer, supporting_docs, query_type}
DatasetLoader class:
- load_hotpotqa(split="validation", limit=500) — from HuggingFace hotpot_qa, map to MULTI_HOP
- load_msmarco(split="validation", limit=1000) — from ms_marco, infer QueryType
- load_natural_questions(limit=500) — from natural_questions, map to FACTUAL

FILE 2: benchmarks/metrics/retrieval_metrics.py:
RetrievalMetricsCalculator:
- recall_at_k(retrieved_ids, relevant_ids, k) → float: |relevant ∩ retrieved[:k]| / |relevant|
- precision_at_k(retrieved_ids, relevant_ids, k) → float: |relevant ∩ retrieved[:k]| / k
- ndcg_at_k(retrieved_ids, relevance_grades: dict[str, float], k) → float: NDCG formula
- mrr(retrieved_ids, relevant_ids) → float: 1 / position_of_first_relevant
- evaluate_system(system_name, queries, retrieval_fn, k_values=[1,3,5,10]) → BenchmarkResult

FILE 3: benchmarks/runner.py:
BenchmarkRunner.run_comparison(dataset, k=10) → ComparisonResult:
Compare 3 strategies:
1. "vector_only" — only VectorRetriever
2. "hybrid" — BM25 + Vector with RRF (equal weights)
3. "adaptive_full" — full AARE-X pipeline (planner decides)

For each query: run retrieval, compute all metrics.
Return side-by-side table + paired t-test for statistical significance.
Save to benchmarks/results/{timestamp}_{dataset_name}.json

FILE 4: benchmarks/ui/benchmark_app.py — Streamlit app:
- Comparison table: Recall@K | Precision@K | NDCG | MRR for each strategy
- Bar chart: strategy comparison
- Per-query-type breakdown
- Improvement % of adaptive_full vs vector_only
- Export to CSV button

FILE 5: benchmarks/README.md with sample results table (fill with realistic numbers: adaptive_full beats vector_only by ~15-25% on NDCG@10 on HotpotQA).
```

**✅ Phase 14 Gate:** Run `python benchmarks/runner.py` on 100 NQ samples. adaptive_full should outperform vector_only on NDCG@10. Export the results CSV.

---

## PHASE 15 — STRETCH FEATURES (Day 17-20 | open-ended)

### 15.1 — Semantic Cache

**🤖 Antigravity IDE Prompt:**
```
Implement semantic caching in shared/utils/semantic_cache.py.

SemanticCache class using FAISS IndexFlatIP (in-memory, persist to disk):
Cache entry: {embedding: np.ndarray, query_id: str, result_summary: dict, cached_at: datetime}
TTL: 2 hours (companion Redis key for expiry). Max 10,000 entries (LRU eviction).

async semantic_lookup(query: str) → CacheEntry | None:
  - Embed query
  - Search FAISS for nearest neighbor
  - If cosine_similarity > 0.92: return cached entry
  - Else: return None (miss)

async semantic_store(query: str, result: dict) → None:
  - Embed, add to FAISS, store companion Redis TTL key

async get_cache_stats() → dict: {hit_rate, size, avg_similarity_of_hits}

On cache hit: log {similarity_score, original_query, matched_query} via structlog
Integrate into API Gateway: check semantic cache BEFORE publishing to Kafka "query.submitted"
```

### 15.2 — RL-based Planner (LinUCB Bandit)

**Gemini Prompt (validate LinUCB approach before implementing):**
```
I want to add a contextual bandit to my RAG query planner to learn better retrieval strategy selection. I have 4 arms: minimal_semantic, hybrid_retrieval, hybrid_with_graph, full_adaptive.

Context vector per query: [query_type (one-hot 8), semantic_complexity, retrieval_cost (one-hot 3), reasoning_depth] = 13 features.

Reward signal: 0.4 * confidence_score + 0.3 * (1 - normalized_latency) + 0.2 * (1.0 if no retry, 0.5 if 1 retry, 0.0 if 2 retries) + 0.1 * cache_efficiency

I'm using LinUCB (Linear UCB) with alpha=0.5.

Questions:
1. With 13 context features and 4 arms, how many samples do I need before the bandit meaningfully outperforms my rule-based planner? Is 1000 samples realistic to see improvement?
2. My features have very different scales (one-hot 0/1 vs float 0-1 vs int 1-5). Should I normalize before passing to LinUCB?
3. What's the simplest way to implement the A/B harness — 80% bandit, 20% rule-based? Coin flip at request time, or alternating?
```

**🤖 Antigravity IDE Prompt:**
```
Build the RL-based planner improvement in services/adaptive-planner/rl/.

RetrievalStrategyBandit class (LinUCB algorithm):
Arms: [minimal_semantic, hybrid_retrieval, hybrid_with_graph, full_adaptive]
Context features: [query_type one-hot (8), semantic_complexity (float), retrieval_cost one-hot (3), reasoning_depth (int)] = 13 features

LinUCB:
- Per arm: A matrix (13x13, initialized as identity), b vector (13x1, initialized as zeros)
- UCB score for arm a = theta_a^T * context + alpha * sqrt(context^T * A_a^{-1} * context)
  where theta_a = A_a^{-1} * b_a, alpha = 0.5

select_strategy(context_features: np.ndarray) → str:
  - Compute UCB score for all arms
  - Return arm with highest UCB

update(arm: str, context: np.ndarray, reward: float) → None:
  - A_arm += context @ context.T
  - b_arm += reward * context

Reward: 0.4 * confidence + 0.3 * (1 - normalized_latency) + 0.2 * user_rating + 0.1 * cache_efficiency
(user_rating: no retry=1.0, 1 retry=0.5, 2 retries=0.0)

Persistence:
- Serialize A matrices and b vectors as lists → store in rl_model_state PostgreSQL table
- Load on startup, save every 100 updates

A/B harness in planner service:
- RL_PLANNER_ENABLED flag (default False until 1000 samples)
- When enabled: 80% bandit, 20% rule-based (random coin flip per request)
- Log: {arm_selected, reward, is_rl_or_rule_based, sample_count}

Add endpoint GET /api/v1/plan/rl-stats → {arm_statistics, total_samples, exploration_rate, is_active}
```

---

## SOLO BUILDER SEQUENCE SUMMARY

| Phase | What You Build | Est. Hours | Critical Gate |
|---|---|---|---|
| 0 | Monorepo + Models + Docker Compose | 4 | All infra containers healthy |
| 1 | PostgreSQL schema + Redis + Observability utils | 6 | Alembic migrations run clean |
| 2 | API Gateway + JWT + Rate Limiting | 5 | `/health` returns OK, JWT flow works |
| 3 | Query Intelligence (classifier + entity extractor) | 8 | Classifies COMPARATIVE correctly |
| 4 | Adaptive Planner + DAG Engine | 12 | DAG built, visualize endpoint returns ReactFlow JSON |
| 5 | All 4 Retrievers + Orchestrator | 10 | BM25 + Vector return results for a test query |
| 6 | RRF Fusion + Cross-Encoder Reranking | 8 | Reranker changes ordering, fusion combines 3 sources |
| 7 | Verification Engine | 8 | Retry triggers on low confidence |
| 8 | Context Optimizer + LLM Gateway | 6 | End-to-end response with [Doc N] citations |
| 9 | Celery Workers + Kafka + Circuit Breaker | 10 | Full pipeline executes via workers |
| 10 | Grafana Dashboards + Prometheus + Logging | 8 | 3 dashboards live, Jaeger traces visible |
| 11 | Frontend UI (Workbench + Inspector + Verification) | 12 | DAG animates in real-time via SSE |
| 12 | Integration + Load Tests | 8 | All tests green, P95 < 5s at 50 users |
| 13 | Dockerfiles + K8s + CI/CD | 8 | CI passes, images build cleanly |
| 14 | Benchmarking Framework | 6 | adaptive_full beats vector_only on NDCG@10 |
| 15 | Semantic Cache + RL Planner | open | Bandit selects strategies from live feedback |
| **TOTAL** | | **~119 hrs** | |

---

## COMMON PITFALLS (SOLO EDITION)

| Pitfall | Solution |
|---|---|
| FAISS not thread-safe for writes | Use threading.Lock around index.add(); reads are safe |
| spaCy model missing in Docker | Add `RUN python -m spacy download en_core_web_sm` in Dockerfile |
| Celery chord silent failures | Always check task state from PostgreSQL, not only Celery result backend |
| OpenSearch single-node yellow health | Set `number_of_replicas: 0` in index settings |
| pgvector HNSW slow for <1M vectors | Use IVFFlat with lists=100, build index AFTER bulk insert |
| Neo4j APOC plugin not loading | Set `NEO4J_PLUGINS=["apoc"]` in env and wait 60s for container |
| Cross-encoder OOM on large batches | Batch in chunks of 16, run in executor thread pool |
| ReactFlow re-renders on SSE | Debounce SSE updates at 200ms; use useCallback for node/edge memos |
| Kafka consumer offset lag | Commit offset manually AFTER successful processing only |
| JWT secret mismatch between services | Source all secrets from same .env file via docker-compose env_file |

---

*AARE-X v2 Solo Build Plan — adapted from two-person guide for single-developer execution*
*Use Antigravity IDE for code generation. Use Gemini for architecture decisions and debugging dead-ends.*
