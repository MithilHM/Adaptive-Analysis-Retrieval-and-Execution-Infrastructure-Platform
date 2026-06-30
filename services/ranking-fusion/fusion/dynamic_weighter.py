from typing import Dict, Any
from shared.models.query_models import QueryIntent, QueryType
from shared.models.retrieval_models import RetrievalType

class DynamicWeighter:
    @staticmethod
    def adjust_weights(
        base_weights: Dict[str, float],
        intent: QueryIntent,
        retrieval_results: Dict[str, Any] # dict mapping source to RetrievalResult-like dict/object
    ) -> Dict[RetrievalType, float]:
        # Convert base_weights keys to RetrievalType enums
        weights = {}
        for k, v in base_weights.items():
            try:
                # Handle string and enum keys
                r_type = RetrievalType(k) if isinstance(k, str) else k
                weights[r_type] = float(v)
            except ValueError:
                continue

        # Get document counts per source
        doc_counts = {}
        for k, res in retrieval_results.items():
            r_type = RetrievalType(k) if isinstance(k, str) else k
            
            # Retrieve documents list from result object or dict
            docs = []
            if isinstance(res, dict):
                docs = res.get("documents", [])
            else:
                docs = getattr(res, "documents", [])
                
            doc_counts[r_type] = len(docs)

        # Apply Rule 1: BM25 count < 3 -> reduce BM25 weight by 50%, redistribute to vector
        if RetrievalType.BM25 in weights and doc_counts.get(RetrievalType.BM25, 0) < 3:
            reduction = weights[RetrievalType.BM25] * 0.5
            weights[RetrievalType.BM25] -= reduction
            if RetrievalType.VECTOR in weights:
                weights[RetrievalType.VECTOR] += reduction
                
        # Apply Rule 2: Graph result count == 0 -> remove graph weight, redistribute proportionally
        if RetrievalType.GRAPH in weights and doc_counts.get(RetrievalType.GRAPH, 0) == 0:
            removed_w = weights[RetrievalType.GRAPH]
            weights[RetrievalType.GRAPH] = 0.0
            
            # Redistribute to remaining active weights
            remaining_sum = sum(w for r, w in weights.items() if r != RetrievalType.GRAPH)
            if remaining_sum > 0:
                for r in weights:
                    if r != RetrievalType.GRAPH:
                        weights[r] += float((weights[r] / remaining_sum) * removed_w)
            else:
                if RetrievalType.VECTOR in weights:
                    weights[RetrievalType.VECTOR] = 1.0

        # Apply Rule 3: query_type == CODE -> boost BM25 by 20%
        if intent.classified_type == QueryType.CODE and RetrievalType.BM25 in weights:
            weights[RetrievalType.BM25] *= 1.2

        # Apply Rule 4: query_type == TEMPORAL -> boost temporal by 30%
        if intent.classified_type == QueryType.TEMPORAL and RetrievalType.TEMPORAL in weights:
            weights[RetrievalType.TEMPORAL] *= 1.3

        # Apply Rule 5: Normalize to sum = 1.0
        total_w = sum(weights.values())
        if total_w > 0:
            weights = {r: float(w / total_w) for r, w in weights.items()}
        else:
            weights = {RetrievalType.VECTOR: 1.0}

        return weights
