import asyncio
from typing import Dict, List, Any, Optional
from shared.models.retrieval_models import RetrievalResult, RetrievalType
from shared.utils.telemetry import get_tracer
from services.retrieval.retrievers.bm25_retriever import BM25Retriever
from services.retrieval.retrievers.vector_retriever import VectorRetriever
from services.retrieval.retrievers.graph_retriever import GraphRetriever
from services.retrieval.retrievers.temporal_retriever import TemporalRetriever

tracer = get_tracer("retrieval-orchestrator")

class RetrievalOrchestrator:
    def __init__(
        self,
        bm25: BM25Retriever,
        vector: VectorRetriever,
        graph: GraphRetriever,
        temporal: TemporalRetriever
    ):
        self.bm25 = bm25
        self.vector = vector
        self.graph = graph
        self.temporal = temporal

    async def orchestrate(
        self,
        query_text: str,
        decision: Any, # PlannerDecision-like object or dict
        latency_budget_ms: float = 2000.0
    ) -> Dict[RetrievalType, RetrievalResult]:
        # Compute timeout: 50% of the overall query latency budget
        timeout_sec = (latency_budget_ms * 0.5) / 1000.0
        
        # Determine active retrievers from planner decisions
        # decision can be a PlannerDecision object or a dict
        use_bm25 = getattr(decision, "use_bm25", False) or (isinstance(decision, dict) and decision.get("use_bm25", False))
        use_vector = getattr(decision, "use_vector", False) or (isinstance(decision, dict) and decision.get("use_vector", False))
        use_graph = getattr(decision, "use_graph", False) or (isinstance(decision, dict) and decision.get("use_graph", False))
        use_temporal = getattr(decision, "use_temporal", False) or (isinstance(decision, dict) and decision.get("use_temporal", False))
        
        top_k = getattr(decision, "top_k_retrieval", 10) or (isinstance(decision, dict) and decision.get("top_k_retrieval", 10))
        graph_weight = getattr(decision, "graph_weight", 0.3) or (isinstance(decision, dict) and decision.get("graph_weight", 0.3))

        tasks = {}
        
        if use_bm25:
            tasks[RetrievalType.BM25] = self._run_retriever(
                "bm25", self.bm25.retrieve(query_text, top_k=top_k), timeout_sec
            )
        if use_vector:
            tasks[RetrievalType.VECTOR] = self._run_retriever(
                "vector", self.vector.retrieve(query_text, top_k=top_k), timeout_sec
            )
        if use_graph:
            # Graph retrieval needs query entities. We can extract mock entities by splits,
            # or do a simple noun/entity extraction. For mock orchestration, we split query by space and take title words.
            entities = [w.strip(",.?") for w in query_text.split() if w[0].isupper()] if query_text else []
            tasks[RetrievalType.GRAPH] = self._run_retriever(
                "graph", self.graph.entity_traversal_retrieve(entities, top_k=top_k), timeout_sec
            )
        if use_temporal:
            tasks[RetrievalType.TEMPORAL] = self._run_retriever(
                "temporal", self.temporal.retrieve(query_text, top_k=top_k), timeout_sec
            )

        if not tasks:
            # Fallback to vector search if nothing active
            tasks[RetrievalType.VECTOR] = self._run_retriever(
                "vector", self.vector.retrieve(query_text, top_k=top_k), timeout_sec
            )

        # Run all active retrievers in parallel
        keys = list(tasks.keys())
        coroutines = list(tasks.values())
        
        results = await asyncio.gather(*coroutines, return_exceptions=True)
        
        orchestration_result = {}
        for key, res in zip(keys, results):
            if isinstance(res, Exception):
                print(f"Retriever '{key}' failed or timed out: {res}")
                # Return empty fallback RetrievalResult for this retriever
                import uuid
                orchestration_result[key] = RetrievalResult(
                    query_id=uuid.uuid4(),
                    retrieval_type=key,
                    documents=[],
                    latency_ms=0.0,
                    total_candidates=0
                )
            else:
                orchestration_result[key] = res
                
        return orchestration_result

    async def _run_retriever(self, name: str, coro, timeout: float) -> RetrievalResult:
        with tracer.start_as_current_span(f"retrieval.{name}") as span:
            span.set_attribute("timeout_limit", timeout)
            # Cancel task if it exceeds timeout limit
            return await asyncio.wait_for(coro, timeout=timeout)
