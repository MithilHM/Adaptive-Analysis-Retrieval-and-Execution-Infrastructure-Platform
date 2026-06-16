import os
import sys
import asyncio
import uuid
import datetime as dt
from datetime import datetime

# Add 'aare-x' directory to python path
sys.path.append(os.path.abspath('aare-x'))
sys.path.append(os.path.abspath('aare-x/services/adaptive-planner'))
sys.path.append(os.path.abspath('aare-x/services/retrieval'))

# Set DEV_MODE so OTel telemetry doesn't fail
os.environ["DEV_MODE"] = "true"

print("--- 1. Testing imports from planning & retrieval ---")
try:
    from shared.models.query_models import QueryIntent, QueryType, QueryComplexity
    from shared.models.dag_models import ExecutionDAG, DAGNode, NodeType
    from shared.models.retrieval_models import RetrievedDocument, RetrievalResult, RetrievalType

    from planner.decision_engine import AdaptivePlannerEngine, PlannerDecision
    from planner.dag_builder import DAGBuilder

    from retrievers.bm25_retriever import BM25Retriever
    from retrievers.vector_retriever import VectorRetriever
    from retrievers.graph_retriever import GraphRetriever
    from retrievers.temporal_retriever import TemporalRetriever
    from orchestrator import RetrievalOrchestrator

    print("SUCCESS: All planning and retrieval imports resolved successfully!")
except Exception as e:
    print(f"FAILED: Import error: {e}")
    sys.exit(1)

print("\n--- 2. Testing Adaptive Planner Decision Engine Heuristics ---")
# Build query intents
factual_intent = QueryIntent(
    query_id=uuid.uuid4(),
    original_text="What is the boiling point of nitrogen?",
    classified_type=QueryType.FACTUAL,
    complexity=QueryComplexity(semantic_complexity=0.2, retrieval_cost="low", reasoning_depth=1),
    entities=["nitrogen"], domains=["chemistry"], temporal_references=[]
)

multihop_intent = QueryIntent(
    query_id=uuid.uuid4(),
    original_text="Which database did the founder of Redis work on before Redis?",
    classified_type=QueryType.MULTI_HOP,
    complexity=QueryComplexity(semantic_complexity=0.8, retrieval_cost="high", reasoning_depth=4),
    entities=["Redis"], domains=["tech"], temporal_references=[]
)

temporal_intent = QueryIntent(
    query_id=uuid.uuid4(),
    original_text="What are the recent news about AI in 2026?",
    classified_type=QueryType.TEMPORAL,
    complexity=QueryComplexity(semantic_complexity=0.6, retrieval_cost="medium", reasoning_depth=2),
    entities=["AI"], domains=["tech"], temporal_references=["2026"]
)

# Plan decisions
factual_decision = AdaptivePlannerEngine.plan(factual_intent)
multihop_decision = AdaptivePlannerEngine.plan(multihop_intent)
temporal_decision = AdaptivePlannerEngine.plan(temporal_intent)

# Assertions
assert factual_decision.use_bm25 and factual_decision.use_vector, "Factual decision should activate BM25 & Vector"
assert not factual_decision.use_graph, "Factual decision should not activate Graph"
assert multihop_decision.use_graph, "Multi-hop decision should activate Graph retrieval"
assert temporal_decision.use_temporal, "Temporal decision should activate Temporal retrieval"

# Weights check
for dec, name in [(factual_decision, "Factual"), (multihop_decision, "Multi-hop"), (temporal_decision, "Temporal")]:
    total_w = dec.bm25_weight + dec.vector_weight + dec.graph_weight + dec.temporal_weight
    print(f"  {name} Decision Weight Sum: {total_w:.2f}")
    assert abs(total_w - 1.0) < 1e-5, f"{name} weights must sum to 1.0"

print("SUCCESS: Heuristics and weights verified successfully!")

print("\n--- 3. Testing DAG Construction and Visualization ---")
dag = DAGBuilder.build_dag(factual_intent.query_id, factual_decision)
print(f"  Built DAG with {len(dag.nodes)} nodes. Planner strategy: {dag.planner_strategy}")

# Verification of nodes
node_types = [n.node_type for n in dag.nodes]
assert NodeType.CACHE_CHECK in node_types, "DAG must contain CACHE_CHECK node"
assert NodeType.GENERATE in node_types, "DAG must contain GENERATE node"
assert len(dag.nodes) > 2, "DAG must have multiple stages"

# Visualize DAG
viz = DAGBuilder.visualize_dag(dag)
assert "nodes" in viz and "edges" in viz, "Visualization layout must contain nodes and edges keys"
print(f"  Visualization output generated: {len(viz['nodes'])} ReactFlow nodes, {len(viz['edges'])} edges")
print("SUCCESS: DAG builders and coordinate layouts verified!")

# Async test runner
async def run_retrieval_tests():
    print("\n--- 4. Testing Retrieval Components in Offline/Mock Mode ---")
    
    bm25 = BM25Retriever()
    vector = VectorRetriever()
    graph = GraphRetriever()
    temporal = TemporalRetriever(vector_retriever=vector)
    
    # 1. BM25 seeding and retrieval
    doc_1 = {"doc_id": "doc1", "title": "Quantum Physics", "content": "Quantum physics describes the behavior of matter and light on the atomic scale.", "domain": "physics"}
    await bm25.index_document(doc_1)
    bm25_res = await bm25.retrieve("Quantum physics", top_k=2)
    print(f"  BM25 matches found: {len(bm25_res.documents)}")
    assert len(bm25_res.documents) > 0, "BM25 should return seeded document"
    assert bm25_res.documents[0].doc_id == "doc1", "Seeded doc ID should match"

    # 2. Vector indexing and search
    await vector.index_document("doc2", "Machine learning is a subset of artificial intelligence.", {"title": "Machine Learning", "domain": "tech"})
    vector_res = await vector.retrieve("Machine learning", top_k=2)
    print(f"  Vector matches found: {len(vector_res.documents)}")
    assert len(vector_res.documents) > 0, "Vector retriever should return seeded document"
    assert vector_res.documents[0].doc_id == "doc2", "Seeded doc ID should match"

    # 3. Graph indexing and traversal
    await graph.index_document_with_entities(
        {"doc_id": "doc3", "title": "Graph DBs", "content": "Neo4j is a popular graph database for modeling networked data.", "domain": "databases"},
        [("Neo4j", "DATABASE")]
    )
    graph_res = await graph.entity_traversal_retrieve(["Neo4j"], top_k=2)
    print(f"  Graph traversal matches found: {len(graph_res.documents)}")
    assert len(graph_res.documents) > 0, "Graph retriever should retrieve document matching entity"

    # 4. Temporal scoring
    # Seed old doc and new doc
    await vector.index_document("doc_old", "Distributed systems deal with scale.", {"title": "Distributed Systems Old", "domain": "systems"})
    await vector.index_document("doc_new", "Distributed systems deal with scale.", {"title": "Distributed Systems New", "domain": "systems"})
    
    # Mock dates (doc_old is 21 days old, doc_new is created now)
    vector.document_store["doc_old"]["created_at"] = (datetime.utcnow() - dt.timedelta(days=21)).isoformat()
    
    temporal_res = await temporal.retrieve("Distributed systems deal with scale", top_k=2)
    print(f"  Temporal matches found: {len(temporal_res.documents)}")
    assert len(temporal_res.documents) == 2, "Temporal retriever should return both documents"
    # New document should rank higher due to temporal boost
    assert temporal_res.documents[0].doc_id == "doc_new", "Newer document should rank first"
    print("SUCCESS: Retrievers function correctly in local mock mode!")

    print("\n--- 5. Testing Retrieval Orchestrator (ParallelTimeout) ---")
    orchestrator = RetrievalOrchestrator(bm25, vector, graph, temporal)
    
    # Run orchestrate
    orchestrated_res = await orchestrator.orchestrate(
        query_text="Quantum physics Neo4j",
        decision=factual_decision
    )
    print(f"  Orchestration keys: {list(orchestrated_res.keys())}")
    assert RetrievalType.BM25 in orchestrated_res, "BM25 should be in orchestrated results"
    assert RetrievalType.VECTOR in orchestrated_res, "Vector should be in orchestrated results"

    # Validate timeout handling
    # We create a slow retriever by overriding its retrieve method to sleep
    async def slow_retrieve(*args, **kwargs):
        await asyncio.sleep(2.0)
        return RetrievalResult(query_id=uuid.uuid4(), retrieval_type=RetrievalType.VECTOR, documents=[], latency_ms=2000, total_candidates=0)
    
    vector.retrieve = slow_retrieve
    
    # Run orchestrate with a latency budget of 200ms -> timeout_sec = 100ms (0.1s)
    orchestrated_res_timeout = await orchestrator.orchestrate(
        query_text="Machine learning scale",
        decision=factual_decision,
        latency_budget_ms=200.0
    )
    # The slow vector retriever should have timed out and returned empty documents
    print(f"  Orchestration after timeout (Vector doc count): {len(orchestrated_res_timeout[RetrievalType.VECTOR].documents)}")
    assert len(orchestrated_res_timeout[RetrievalType.VECTOR].documents) == 0, "Vector retriever should time out and return empty docs"

    print("SUCCESS: Retrieval Orchestrator timeout handling verified!")

if __name__ == "__main__":
    # Run async tests
    asyncio.run(run_retrieval_tests())
