from shared.models.query_models import QueryComplexity, QueryType

class QueryComplexityScorer:
    @staticmethod
    def score(query: str, query_type: QueryType, num_entities: int = 0) -> QueryComplexity:
        # Heuristics for scoring
        words = query.split()
        word_count = len(words)
        
        # 1. Length score (normalized to max 30 words)
        len_score = min(1.0, word_count / 30.0)
        
        # 2. Conjunctions/Clause indicators
        clause_keywords = ["and", "but", "or", "because", "although", "which", "who", "where", "how", "since", "if"]
        clause_count = query.count(",") + query.count(";") + sum(1 for k in clause_keywords if f" {k} " in f" {query.lower()} ")
        clause_score = min(1.0, clause_count / 5.0)
        
        # 3. Entity score (normalized to max 5 entities)
        entity_score = min(1.0, num_entities / 5.0)
        
        # 4. Question/Command word variety
        variety_keywords = ["what", "how", "why", "who", "when", "where", "compare", "analyze", "explain", "summarize", "write"]
        variety_count = sum(1 for v in variety_keywords if v in query.lower())
        variety_score = min(1.0, variety_count / 3.0)
        
        # Weighted semantic complexity (0.0 to 1.0)
        semantic_complexity = (0.3 * len_score) + (0.3 * clause_score) + (0.2 * entity_score) + (0.2 * variety_score)
        semantic_complexity = max(0.0, min(1.0, float(semantic_complexity)))
        
        # Retrieval cost mapping
        if semantic_complexity < 0.4:
            retrieval_cost = "low"
        elif semantic_complexity < 0.7:
            retrieval_cost = "medium"
        else:
            retrieval_cost = "high"
            
        # Reasoning depth mapping (1 to 5)
        if query_type == QueryType.FACTUAL:
            reasoning_depth = 1 if semantic_complexity < 0.5 else 2
        elif query_type in (QueryType.COMPARATIVE, QueryType.ANALYTICAL):
            reasoning_depth = 2 + int(semantic_complexity * 2) # maps to 2, 3, or 4
        elif query_type in (QueryType.MULTI_HOP, QueryType.RESEARCH):
            reasoning_depth = 4 if semantic_complexity < 0.6 else 5
        elif query_type == QueryType.CODE:
            reasoning_depth = 3
        elif query_type == QueryType.SUMMARIZATION:
            reasoning_depth = 2
        else: # Temporal
            reasoning_depth = 2 if semantic_complexity < 0.5 else 3
            
        return QueryComplexity(
            semantic_complexity=round(semantic_complexity, 2),
            retrieval_cost=retrieval_cost,
            reasoning_depth=reasoning_depth
        )
