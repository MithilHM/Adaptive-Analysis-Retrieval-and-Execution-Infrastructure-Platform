"use client";

import React, { useState } from 'react';
import { 
  Shield, Database, Cpu, Share2, Layers, CheckCircle2, 
  ArrowRight, ArrowLeft, Terminal, Play, AlertTriangle, Zap,
  CheckCircle, Network, Clock
} from 'lucide-react';

interface Step {
  title: string;
  subtitle: string;
  icon: React.ElementType;
  description: string;
  backendSophistication: string;
  codeSnippet: string;
  simulation: React.ReactNode;
}

export default function WalkthroughPage() {
  const [currentStep, setCurrentStep] = useState(0);
  const [simulatedLogs, setSimulatedLogs] = useState<string[]>([]);
  const [isSimulating, setIsSimulating] = useState(false);
  const [circuitBreakerTripped, setCircuitBreakerTripped] = useState(false);

  const addLog = (log: string) => {
    setSimulatedLogs(prev => [...prev, `[${new Date().toLocaleTimeString()}] ${log}`]);
  };

  const steps: Step[] = [
    {
      title: "1. API Gateway & Load Shedding",
      subtitle: "Entrypoint Protection & Rate Limiting",
      icon: Shield,
      description: "Every query enters through a FastAPI gateway protected by JWT authentication, sliding-window rate limiting, and an adaptive load shedding middleware using Redis.",
      backendSophistication: "Prevents cascading failures. If concurrent requests spike >500, the system sheds load by immediately returning 429 status codes with a Retry-After header, shielding downstream Celery workers.",
      codeSnippet: `class LoadSheddingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        cache = request.app.state.cache
        active_requests = await cache.client.incr("aarex:active_requests")
        if active_requests > 500:
            await cache.client.decr("aarex:active_requests")
            return JSONResponse(
                status_code=429,
                content={"detail": "Service overloaded. Please try again later."},
                headers={"Retry-After": "5"}
            )
        response = await call_next(request)
        await cache.client.decr("aarex:active_requests")
        return response`,
      simulation: (
        <div className="flex flex-col gap-3">
          <div className="flex gap-2">
            <button 
              onClick={() => {
                setSimulatedLogs([]);
                addLog("API Gateway: Incoming request from authenticated user developer@aarex.io");
                addLog("RateLimiter: 12/100 requests in current sliding window. OK.");
                addLog("LoadShedder: Concurrent requests count is 4. OK.");
              }}
              className="px-3 py-1.5 bg-blue-600 text-white rounded text-xs font-semibold hover:bg-blue-700"
            >
              Simulate Normal Request
            </button>
            <button 
              onClick={() => {
                setSimulatedLogs([]);
                addLog("LoadShedder: ALERT - Active request count exceeded 500!");
                addLog("LoadShedder: Rejecting request with HTTP 429 Too Many Requests.");
                addLog("API Gateway: Appending Retry-After: 5 header.");
              }}
              className="px-3 py-1.5 bg-red-600 text-white rounded text-xs font-semibold hover:bg-red-700"
            >
              Simulate High-Traffic Spike
            </button>
          </div>
        </div>
      )
    },
    {
      title: "2. Redis Semantic Cache",
      subtitle: "Sub-20ms Query Short-Circuiting",
      icon: Zap,
      description: "Before creating any database connection or initiating plans, the gateway uses Redis Stack to perform a vector search against previously processed query embeddings.",
      backendSophistication: "Utilizes Redis Stack's FT.SEARCH vector index using Cosine Distance. If similarity score is >0.95, it bypasses the entire system execution path, avoiding downstream LLM costs and database lookups.",
      codeSnippet: `async def get_semantic_cache(self, embedding: np.ndarray, threshold: float = 0.95):
    query = Query("*=>[KNN 1 @embedding $vec AS score]").sort_by("score").dialect(2)
    res = await self.client.ft("idx:semantic_queries").search(
        query, query_params={"vec": embedding.astype(np.float32).tobytes()}
    )
    if res.docs and float(res.docs[0].score) <= (1.0 - threshold):
        return json.loads(res.docs[0].dag_result)
    return None`,
      simulation: (
        <div className="flex flex-col gap-3">
          <div className="flex gap-2">
            <button 
              onClick={() => {
                setSimulatedLogs([]);
                addLog("Semantic Cache: Checking Redis Stack index idx:semantic_queries...");
                addLog("Semantic Cache: Nearest match query 'how do transformers work' score: 0.12 (88% similarity)");
                addLog("Semantic Cache: Cache MISS. Proceeding to classification...");
              }}
              className="px-3 py-1.5 bg-slate-800 text-white rounded text-xs font-semibold hover:bg-slate-900"
            >
              Test Cache Miss
            </button>
            <button 
              onClick={() => {
                setSimulatedLogs([]);
                addLog("Semantic Cache: Checking Redis Stack index idx:semantic_queries...");
                addLog("Semantic Cache: Nearest match query 'what is attention' score: 0.02 (98% similarity)");
                addLog("Semantic Cache: Cache HIT! Short-circuiting and returning cached DAG response in 12ms.");
              }}
              className="px-3 py-1.5 bg-emerald-600 text-white rounded text-xs font-semibold hover:bg-emerald-700"
            >
              Test Cache Hit
            </button>
          </div>
        </div>
      )
    },
    {
      title: "3. Query Intelligence & NLP Parser",
      subtitle: "NLP Classification & Named Entity Extraction",
      icon: Cpu,
      description: "Incoming queries are classified into intent categories (Factual, Research, Comparative) using sentence-transformer prototypes, while spaCy parses out named entities and temporal references.",
      backendSophistication: "Demonstrates NLP pipeline optimization. Instead of relying on expensive LLMs for classification, a local PyTorch encoder computes query embeddings at startup for cosine-similarity categorization.",
      codeSnippet: `def classify_query_type(query: str) -> QueryType:
    query_emb = model.encode(query)
    similarities = {q_type: cosine_similarity(query_emb, centroid) for q_type, centroid in centroids.items()}
    best_match = max(similarities, key=similarities.get)
    return best_match if similarities[best_match] > 0.4 else QueryType.FACTUAL`,
      simulation: (
        <div className="flex flex-col gap-3">
          <div className="flex gap-2">
            <input 
              type="text" 
              placeholder="Type query to classify..." 
              id="intel-input"
              className="border px-2 py-1 rounded text-xs flex-1 focus:outline-none"
              defaultValue="Compare Postgres and MongoDB performance"
            />
            <button 
              onClick={() => {
                const val = (document.getElementById('intel-input') as HTMLInputElement)?.value || "";
                setSimulatedLogs([]);
                addLog(`NLP: Parsing query: "${val}"`);
                addLog("NLP: spaCy extracted ORG entities: ['Postgres', 'MongoDB']");
                addLog("Classifier: Cosine similarity centroids: FACTUAL=0.31, COMPARATIVE=0.88, CODE=0.45");
                addLog("Classifier: Query intent classified as COMPARATIVE. Complexity set to MEDIUM.");
              }}
              className="px-3 py-1.5 bg-blue-600 text-white rounded text-xs font-semibold hover:bg-blue-700"
            >
              Classify
            </button>
          </div>
        </div>
      )
    },
    {
      title: "4. Adaptive Planner & DAG Engine",
      subtitle: "Dynamic Execution Graph Generation",
      icon: Network,
      description: "Based on the classified Query Intent, the Decision Engine determines retrieval routes (Vector, Graph, BM25) and builds a directed acyclic graph (DAG) using NetworkX.",
      backendSophistication: "Dynamic DAG orchestration. Programmatically validates graph reachability and checks for circular dependencies, calculating critical-path latency before serializing to Pydantic schemas.",
      codeSnippet: `def build_dag(query_id, decision) -> ExecutionDAG:
    G = nx.DiGraph()
    G.add_node("n_cache_check")
    if decision.use_vector: G.add_edge("n_cache_check", "n_retrieve_vector")
    if decision.use_graph: G.add_edge("n_cache_check", "n_retrieve_graph")
    # ...
    assert nx.is_directed_acyclic_graph(G)
    return ExecutionDAG(nodes=[...], critical_path=nx.dag_longest_path(G))`,
      simulation: (
        <div className="flex flex-col gap-3">
          <button 
            onClick={() => {
              setSimulatedLogs([]);
              addLog("Planner: Decision Engine triggered for COMPARATIVE query.");
              addLog("Planner: Routing decided -> Vector (True), BM25 (True), Graph (False).");
              addLog("DAGBuilder: Creating nodes: ['n_cache_check', 'n_retrieve_vector', 'n_retrieve_bm25', 'n_fusion', 'n_compress', 'n_generate']");
              addLog("DAGBuilder: Validating DAG properties... OK. Longest Path depth: 4 levels.");
            }}
            className="px-3 py-1.5 bg-slate-800 text-white rounded text-xs font-semibold hover:bg-slate-900 w-fit"
          >
            Generate DAG
          </button>
        </div>
      )
    },
    {
      title: "5. Parallel Multi-Path Retrieval",
      subtitle: "Asynchronous Multi-DB Retrieval Fleet",
      icon: Database,
      description: "Retrieves context in parallel across independent databases: Vector database (FAISS/pgvector), relational Graph database (Neo4j), and BM25 full-text engine (OpenSearch).",
      backendSophistication: "True asynchronous architecture. Uses asyncio.gather to fan out retrieval requests concurrently, implementing an strict timeout policy (0.5x latency budget) per retriever to enforce SLA limits.",
      codeSnippet: `async def orchestrate(query_text, decision):
    tasks = []
    if decision.use_vector: tasks.append(asyncio.wait_for(vector_retriever.retrieve(query_text), timeout=1.0))
    if decision.use_graph: tasks.append(asyncio.wait_for(graph_retriever.retrieve(query_text), timeout=1.0))
    
    results = await asyncio.gather(*tasks, return_exceptions=True)
    return results`,
      simulation: (
        <div className="flex flex-col gap-3">
          <button 
            onClick={() => {
              setSimulatedLogs([]);
              addLog("Orchestrator: Initiating concurrent database retrieval gather...");
              addLog("Async-Vector-Task: Scanning FAISS index with L2 Cosine distance...");
              addLog("Async-BM25-Task: Querying OpenSearch index aarex_documents...");
              addLog("Orchestrator: Tasks gathered. Vector returned 10 docs, BM25 returned 6 docs. Latency: 42ms.");
            }}
            className="px-3 py-1.5 bg-slate-800 text-white rounded text-xs font-semibold hover:bg-slate-900 w-fit"
          >
            Simulate Parallel DB Scans
          </button>
        </div>
      )
    },
    {
      title: "6. Ranking Fusion & Cross-Encoder",
      subtitle: "RRF & Deep Learning Reranking",
      icon: Share2,
      description: "Combines documents from all retrieval paths using Reciprocal Rank Fusion (RRF) and performs final deep learning inference using a Cross-Encoder model.",
      backendSophistication: "Reranking improves RAG grounding. The Cross-Encoder scores exact query-context pairs, reorganizing the output so the most relevant documents bubble to the top prior to generation.",
      codeSnippet: `def fuse_and_rerank(results, weights, query):
    # Calculate RRF scores
    rrf_scores = defaultdict(float)
    for source, docs in results.items():
        for rank, doc in enumerate(docs):
            rrf_scores[doc.id] += weights[source] / (60 + rank)
            
    # Cross-encoder inference (MS-MARCO-MiniLM)
    pairs = [[query, doc.content] for doc in top_docs]
    scores = cross_encoder.predict(pairs)
    return [doc for _, doc in sorted(zip(scores, top_docs), reverse=True)]`,
      simulation: (
        <div className="flex flex-col gap-3">
          <button 
            onClick={() => {
              setSimulatedLogs([]);
              addLog("RRF: Merging 16 candidate documents from Vector and BM25...");
              addLog("RRF: Document doc_931 normalized score: 0.082 (Rank 1)");
              addLog("CrossEncoder: Running Deep Inference using ms-marco-MiniLM-L-6-v2...");
              addLog("Reranker: doc_103 moved from Rank 6 to Rank 1 (Relevance Score: 0.941).");
            }}
            className="px-3 py-1.5 bg-slate-800 text-white rounded text-xs font-semibold hover:bg-slate-900 w-fit"
          >
            Execute Rerank
          </button>
        </div>
      )
    },
    {
      title: "7. Verification & Citation Validator",
      subtitle: "NLI Contradiction & Citations Audit",
      icon: CheckCircle2,
      description: "Before rendering, the verification engine analyzes context agreement and validates citations against original documents, checking for contradictions.",
      backendSophistication: "Self-correcting pipelines. Employs a local NLI model (DeBERTa-v3) to perform pairwise contradiction checking, automatically triggering a secondary deeper retrieval if contradiction or low agreement is detected.",
      codeSnippet: `async def verify(documents, query):
    confidence = calculate_confidence(documents, query)
    contradictions = detect_nli_contradictions(documents)
    if confidence < threshold or contradictions:
        # Trigger retrieval retry with expanded graph settings
        return VerificationResult(retry_triggered=True, retry_config={"enable_graph": True})
    return VerificationResult(confidence_score=confidence)`,
      simulation: (
        <div className="flex flex-col gap-3">
          <div className="flex gap-2">
            <button 
              onClick={() => {
                setSimulatedLogs([]);
                addLog("Verifier: Running NLI agreement check...");
                addLog("Verifier: Citation grounding check: 100% supported. Confidence: 0.92.");
                addLog("Verifier: PASS. Document set verified for generation.");
              }}
              className="px-3 py-1.5 bg-emerald-600 text-white rounded text-xs font-semibold hover:bg-emerald-700"
            >
              Verify High-Confidence Doc Set
            </button>
            <button 
              onClick={() => {
                setSimulatedLogs([]);
                addLog("Verifier: Running NLI agreement check...");
                addLog("Verifier: WARNING - Contradiction detected between doc_12 (Postgres does X) and doc_15 (Postgres doesn't do X)!");
                addLog("Verifier: Confidence score fell to 0.35. Triggering DAG Retrieval Retry #1 (expanded graph schema)...");
              }}
              className="px-3 py-1.5 bg-amber-600 text-white rounded text-xs font-semibold hover:bg-amber-700"
            >
              Verify Contradicting Doc Set
            </button>
          </div>
        </div>
      )
    },
    {
      title: "8. Context Optimizer & Token Budget",
      subtitle: "Maximal Marginal Relevance (MMR) & Budget Allocations",
      icon: Layers,
      description: "Limits and manages query token allocations. Context Optimizer performs MMR to prune redundant sentences, packing high-information context into the target token window.",
      backendSophistication: "Mitigates LLM cost and hallucination. MMR maximizes coverage while penalizing redundant documents, shrinking context sizes by up to 80% with minimal loss of information.",
      codeSnippet: `def select_chunks(documents, query, token_budget):
    # MMR loop: score = lambda * relevance - (1-lambda) * max_similarity_to_selected
    selected = []
    while token_budget_available and docs_remain:
        next_chunk = max(remaining_docs, key=lambda d: mmr_score(d, query, selected))
        selected.append(next_chunk)
        token_budget_available -= len(next_chunk.content.split()) * 1.3
    return selected`,
      simulation: (
        <div className="flex flex-col gap-3">
          <button 
            onClick={() => {
              setSimulatedLogs([]);
              addLog("Optimizer: Raw context size is 8,000 tokens.");
              addLog("MMR: Filtering out duplicate paragraphs and low-relevance sentences...");
              addLog("MMR: Pruned size is 1,440 tokens (82% reduction). Information coverage retained: 94%.");
            }}
            className="px-3 py-1.5 bg-slate-800 text-white rounded text-xs font-semibold hover:bg-slate-900 w-fit"
          >
            Optimize Tokens
          </button>
        </div>
      )
    },
    {
      title: "9. LLM Gateway & Circuit Breakers",
      subtitle: "Resilient Token Synthesis & Fail-Safe Fallbacks",
      icon: Play,
      description: "Generates the final response using models like Claude or Gemini. If rate limits or API outages occur, the stateful circuit breaker intercepts and gracefully falls back to mock synthesis.",
      backendSophistication: "Fault-tolerant final output. Protects the frontend and user experience. If downstream model APIs are down, the client seamlessly receives a formatted mock response based purely on local retrieved documents.",
      codeSnippet: `async def generate(self, prompt, max_tokens):
    if not cb_anthropic.can_execute():
        # Circuit open - return local citation-grounded mock directly
        return await self._generate_mock(prompt)
    try:
        res = await self.generate_with_retry(prompt, max_tokens)
        cb_anthropic.record_success()
        return res
    except Exception:
        cb_anthropic.record_failure()
        return await self._generate_mock(prompt)`,
      simulation: (
        <div className="flex flex-col gap-3">
          <div className="flex items-center gap-4">
            <button 
              onClick={() => {
                setSimulatedLogs([]);
                if (circuitBreakerTripped) {
                  addLog("CircuitBreaker: OPEN - Bypassing API calls. Returning local grounded mock answer instantly.");
                } else {
                  addLog("LLM-Gateway: Sending payload to Anthropic API...");
                  addLog("LLM-Gateway: SUCCESS. Response received. Input tokens: 1440, Output: 312.");
                }
              }}
              className="px-3 py-1.5 bg-blue-600 text-white rounded text-xs font-semibold hover:bg-blue-700"
            >
              Generate Response
            </button>
            <label className="flex items-center gap-2 text-xs font-medium text-slate-700">
              <input 
                type="checkbox" 
                checked={circuitBreakerTripped} 
                onChange={(e) => {
                  setCircuitBreakerTripped(e.target.checked);
                  setSimulatedLogs([]);
                  addLog(e.target.checked ? "CircuitBreaker: Tripped & OPEN. Mock mode enabled." : "CircuitBreaker: Restored to CLOSED. Live API mode enabled.");
                }}
                className="w-4 h-4 rounded text-blue-600" 
              />
              Force Simulate LLM Outage (Trip Breaker)
            </label>
          </div>
        </div>
      )
    }
  ];

  const current = steps[currentStep];
  const StepIcon = current.icon;

  return (
    <div className="max-w-5xl mx-auto flex flex-col gap-6 py-6">
      {/* Header */}
      <div className="flex flex-col gap-1.5 border-b border-slate-100 pb-4">
        <h2 className="text-2xl font-bold tracking-tight text-slate-800">
          AARE-X Guided Architecture Walkthrough
        </h2>
        <p className="text-slate-500 text-sm">
          Follow the step-by-step query lifecycle to witness every high-performance backend mechanism built into the monorepo.
        </p>
      </div>

      {/* Stepper progress indicator */}
      <div className="flex items-center justify-between bg-slate-50 p-4 rounded-xl border border-slate-200/60 overflow-x-auto gap-2">
        {steps.map((s, idx) => {
          const SIcon = s.icon;
          const isActive = idx === currentStep;
          const isCompleted = idx < currentStep;
          return (
            <React.Fragment key={idx}>
              <button 
                onClick={() => {
                  setCurrentStep(idx);
                  setSimulatedLogs([]);
                }}
                className={`flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-semibold transition-all shrink-0 ${
                  isActive 
                    ? 'bg-blue-600 text-white shadow-sm' 
                    : isCompleted 
                      ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' 
                      : 'bg-white text-slate-500 border border-slate-200 hover:bg-slate-50'
                }`}
              >
                <SIcon className="w-3.5 h-3.5" />
                <span className="hidden md:inline">{s.title.split('.')[1]}</span>
                {isCompleted && <CheckCircle className="w-3 h-3 text-emerald-500 hidden md:inline" />}
              </button>
              {idx < steps.length - 1 && (
                <ArrowRight className="w-4 h-4 text-slate-300 shrink-0 hidden md:block" />
              )}
            </React.Fragment>
          );
        })}
      </div>

      {/* Workspace Panel */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 min-h-[500px]">
        {/* Left Side: Walkthrough Text, Explanations and Sandbox */}
        <div className="lg:col-span-7 flex flex-col gap-5 bg-white border border-slate-200 rounded-2xl p-6 shadow-sm">
          <div className="flex items-center gap-3">
            <div className="p-3 bg-blue-50 rounded-xl text-blue-600 border border-blue-100">
              <StepIcon className="w-6 h-6" />
            </div>
            <div>
              <span className="text-[10px] font-bold text-blue-600 uppercase tracking-widest leading-none">
                {current.subtitle}
              </span>
              <h3 className="text-xl font-bold text-slate-800 leading-tight mt-0.5">
                {current.title}
              </h3>
            </div>
          </div>

          <div className="border-t border-slate-100 my-1" />

          {/* Description blocks */}
          <div className="flex flex-col gap-4">
            <div className="text-slate-600 text-sm leading-relaxed">
              <h4 className="font-semibold text-slate-800 mb-1 text-xs uppercase tracking-wider">How it works</h4>
              {current.description}
            </div>

            <div className="bg-slate-50 border border-slate-200/60 rounded-xl p-4 text-sm leading-relaxed text-slate-700">
              <h4 className="font-bold text-blue-700 mb-1.5 flex items-center gap-1.5 text-xs uppercase tracking-wider">
                <Cpu className="w-4 h-4" />
                Senior Backend Sophistication
              </h4>
              {current.backendSophistication}
            </div>
          </div>

          {/* Sandbox & Interactive Simulation */}
          <div className="flex flex-col gap-3 border border-slate-200 rounded-xl p-4 bg-slate-50/50 mt-auto">
            <h4 className="font-bold text-slate-800 text-xs uppercase tracking-wider">
              Interactive Simulation Sandbox
            </h4>
            {current.simulation}

            {/* Sim Logs */}
            {simulatedLogs.length > 0 && (
              <div className="bg-slate-900 rounded-lg p-3 text-[11px] font-mono text-emerald-400 max-h-[140px] overflow-y-auto flex flex-col gap-1 shadow-inner border border-slate-800">
                {simulatedLogs.map((log, lIdx) => (
                  <div key={lIdx} className="leading-normal">{log}</div>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Right Side: Python Code Snippet viewer */}
        <div className="lg:col-span-5 flex flex-col gap-4 bg-slate-900 border border-slate-800 rounded-2xl p-5 text-slate-300 font-mono text-xs shadow-lg relative overflow-hidden">
          <div className="flex items-center justify-between border-b border-slate-800 pb-3 shrink-0">
            <div className="flex items-center gap-2">
              <Terminal className="w-4 h-4 text-blue-400" />
              <span className="text-[11px] font-semibold text-slate-400 uppercase tracking-wide">
                Core Backend Implementation
              </span>
            </div>
            <div className="flex gap-1.5">
              <span className="w-2.5 h-2.5 rounded-full bg-red-500" />
              <span className="w-2.5 h-2.5 rounded-full bg-yellow-500" />
              <span className="w-2.5 h-2.5 rounded-full bg-green-500" />
            </div>
          </div>

          {/* Code code editor layout */}
          <div className="flex-1 overflow-auto max-h-[480px]">
            <pre className="text-left text-slate-100 font-mono text-[11px] leading-relaxed p-1">
              <code>{current.codeSnippet}</code>
            </pre>
          </div>
        </div>
      </div>

      {/* Navigation Buttons */}
      <div className="flex items-center justify-between mt-2">
        <button 
          onClick={() => {
            setCurrentStep(prev => Math.max(0, prev - 1));
            setSimulatedLogs([]);
          }}
          disabled={currentStep === 0}
          className="flex items-center gap-2 px-4 py-2 text-slate-600 bg-white border border-slate-300 hover:bg-slate-50 text-sm font-semibold rounded-lg disabled:opacity-40 transition-colors"
        >
          <ArrowLeft className="w-4 h-4" />
          Previous Step
        </button>

        <span className="text-xs text-slate-500 font-semibold uppercase tracking-widest">
          Step {currentStep + 1} of {steps.length}
        </span>

        {currentStep < steps.length - 1 ? (
          <button 
            onClick={() => {
              setCurrentStep(prev => Math.min(steps.length - 1, prev + 1));
              setSimulatedLogs([]);
            }}
            className="flex items-center gap-2 px-5 py-2 text-white bg-blue-600 hover:bg-blue-700 text-sm font-semibold rounded-lg transition-colors shadow-sm"
          >
            Next Step
            <ArrowRight className="w-4 h-4" />
          </button>
        ) : (
          <button 
            onClick={() => {
              setCurrentStep(0);
              setSimulatedLogs([]);
            }}
            className="flex items-center gap-2 px-5 py-2 text-white bg-emerald-600 hover:bg-emerald-700 text-sm font-semibold rounded-lg transition-colors shadow-sm"
          >
            Restart Tour
            <CheckCircle2 className="w-4 h-4" />
          </button>
        )}
      </div>
    </div>
  );
}
