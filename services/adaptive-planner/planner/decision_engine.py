import os
from dataclasses import dataclass, asdict
from typing import Dict, Any, List
from shared.models.query_models import QueryIntent, QueryType

# Heavy CPU models (cross-encoder reranker, NLI verifier) are slow without a GPU.
# Default them OFF and let the planner enable them only for genuinely complex queries,
# keeping the common path ~2-4s instead of 6-17s. Flip via env for full-fidelity runs.
_RERANK_DEFAULT = os.getenv("RERANKING_DEFAULT_ENABLED", "false").lower() == "true"
_VERIFY_DEFAULT = os.getenv("VERIFICATION_DEFAULT_ENABLED", "false").lower() == "true"

@dataclass
class PlannerDecision:
    use_bm25: bool
    use_vector: bool
    use_graph: bool
    use_temporal: bool
    use_cache: bool
    bm25_weight: float
    vector_weight: float
    graph_weight: float
    temporal_weight: float
    top_k_retrieval: int
    enable_reranking: bool
    reranking_model: str
    enable_verification: bool
    verification_threshold: float
    enable_context_compression: bool
    token_budget: int
    estimated_latency_ms: float
    strategy_name: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

class AdaptivePlannerEngine:
    @staticmethod
    def plan(intent: QueryIntent) -> PlannerDecision:
        query_type = intent.classified_type
        complexity = intent.complexity
        
        # 1. RETRIEVAL ACTIVATIONS
        use_cache = True
        use_vector = True # ALWAYS enable vector
        
        use_bm25 = (query_type in [QueryType.FACTUAL, QueryType.CODE]) or (complexity.retrieval_cost != "low")
        use_graph = (query_type in [QueryType.MULTI_HOP, QueryType.RESEARCH, QueryType.ANALYTICAL]) or (complexity.reasoning_depth >= 3)
        use_temporal = (query_type == QueryType.TEMPORAL) or (len(intent.temporal_references) > 0)
        
        # 2. WEIGHT CALCULATIONS (Raw base values)
        w_bm25 = 0.3 if use_bm25 else 0.0
        w_vector = 0.5
        w_graph = 0.3 if use_graph else 0.0
        w_temporal = 0.2 if use_temporal else 0.0
        
        # Boosts
        if use_bm25 and query_type in [QueryType.CODE, QueryType.FACTUAL]:
            w_bm25 = 0.5
            
        if use_graph:
            w_vector = 0.3 # Reduce vector base if graph is active
            if query_type == QueryType.MULTI_HOP:
                w_graph = 0.4
                
        # Normalize weights to sum to 1.0
        total_w = w_bm25 + w_vector + w_graph + w_temporal
        if total_w > 0:
            w_bm25 = float(w_bm25 / total_w)
            w_vector = float(w_vector / total_w)
            w_graph = float(w_graph / total_w)
            w_temporal = float(w_temporal / total_w)
        else:
            w_vector = 1.0
            
        # 3. TOP-K
        # low->5, medium->10, high->20 (MULTI_HOP/RESEARCH always 15)
        if query_type in [QueryType.MULTI_HOP, QueryType.RESEARCH]:
            top_k = 15
        elif complexity.retrieval_cost == "low":
            top_k = 5
        elif complexity.retrieval_cost == "medium":
            top_k = 10
        else:
            top_k = 20
            
        # High-complexity gate: only these queries justify the heavy CPU models.
        high_complexity = (complexity.retrieval_cost == "high") or (complexity.reasoning_depth >= 4)

        # 4. RERANKING (heavy cross-encoder on CPU)
        if _RERANK_DEFAULT:
            enable_reranking = (top_k > 5) or (complexity.retrieval_cost != "low")
        else:
            enable_reranking = high_complexity
        reranking_model = "bge-reranker-base" if complexity.retrieval_cost == "low" else "bge-reranker-large"

        # 5. VERIFICATION (heavy NLI model on CPU)
        verify_candidates = query_type in [QueryType.RESEARCH, QueryType.ANALYTICAL]
        enable_verification = verify_candidates if _VERIFY_DEFAULT else (verify_candidates and high_complexity)
        # Threshold: FACTUAL 0.65, RESEARCH 0.75, ANALYTICAL 0.8
        if query_type == QueryType.FACTUAL:
            verification_threshold = 0.65
        elif query_type == QueryType.RESEARCH:
            verification_threshold = 0.75
        elif query_type == QueryType.ANALYTICAL:
            verification_threshold = 0.8
        else:
            verification_threshold = 0.70 # Default fallback
            
        # 6. CONTEXT COMPRESSION & BUDGETS
        enable_context_compression = complexity.retrieval_cost == "high"
        token_budget = intent.complexity.reasoning_depth * 4000 # Scaling budget with depth

        # 7. STRATEGY NAME
        # low + vector-only = minimal_semantic
        # vector + bm25 = hybrid_retrieval
        # + graph = hybrid_with_graph
        # all active = full_adaptive
        active_count = sum([use_bm25, use_vector, use_graph, use_temporal])
        if use_vector and active_count == 1:
            strategy_name = "minimal_semantic"
        elif use_vector and use_bm25 and not use_graph and not use_temporal:
            strategy_name = "hybrid_retrieval"
        elif use_vector and use_graph and not use_temporal:
            strategy_name = "hybrid_with_graph"
        else:
            strategy_name = "full_adaptive"
            
        # 8. LATENCY ESTIMATE
        # base 200ms + 100ms per extra retriever + 150ms if reranking + 200ms if verification + 50ms if graph
        extra_retrievers = max(0, active_count - 1)
        latency = 200.0
        latency += (extra_retrievers * 100.0)
        if enable_reranking:
            latency += 150.0
        if enable_verification:
            latency += 200.0
        if use_graph:
            latency += 50.0
            
        return PlannerDecision(
            use_bm25=use_bm25,
            use_vector=use_vector,
            use_graph=use_graph,
            use_temporal=use_temporal,
            use_cache=use_cache,
            bm25_weight=round(w_bm25, 4),
            vector_weight=round(w_vector, 4),
            graph_weight=round(w_graph, 4),
            temporal_weight=round(w_temporal, 4),
            top_k_retrieval=top_k,
            enable_reranking=enable_reranking,
            reranking_model=reranking_model,
            enable_verification=enable_verification,
            verification_threshold=verification_threshold,
            enable_context_compression=enable_context_compression,
            token_budget=token_budget,
            estimated_latency_ms=latency,
            strategy_name=strategy_name
        )
