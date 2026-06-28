import numpy as np
from shared.utils.embeddings import GeminiEmbedder
from shared.models.query_models import QueryType

class QueryClassifier:
    def __init__(self, model_name: str = None):
        # Embeddings come from the Gemini API (shared, in-process memoized) instead
        # of a local sentence-transformer, so this service no longer loads ~0.4 GB
        # of model weights at startup.
        self.embedder = GeminiEmbedder()

        # Prototype sentences for centroid calculations
        self.prototypes = {
            QueryType.FACTUAL: [
                "What is the capital of France?", 
                "When was Python created?", 
                "How many planets are in the solar system?"
            ],
            QueryType.COMPARATIVE: [
                "Compare REST vs GraphQL", 
                "What are the differences between Redis and Memcached?", 
                "Python vs JavaScript for AI"
            ],
            QueryType.RESEARCH: [
                "Explain the latest advances in transformer architectures", 
                "Survey of retrieval augmented generation methods"
            ],
            QueryType.SUMMARIZATION: [
                "Summarize the key points about BERT", 
                "Give me an overview of Kubernetes networking"
            ],
            QueryType.ANALYTICAL: [
                "Analyze the performance tradeoffs of different indexing strategies", 
                "What factors affect LLM hallucination rates?"
            ],
            QueryType.MULTI_HOP: [
                "Who founded the company that created the first transformer model?", 
                "What programming language powers most LLM APIs?"
            ],
            QueryType.TEMPORAL: [
                "What happened in AI in 2024?", 
                "Latest news on GPT models", 
                "Recent developments in vector databases"
            ],
            QueryType.CODE: [
                "Write a Python function to parse JSON", 
                "How do I implement BM25 in Python?", 
                "Dockerfile for a FastAPI app"
            ]
        }
        self.centroids = {}
        self._precompute_centroids()

    def _precompute_centroids(self):
        for q_type, sentences in self.prototypes.items():
            embeddings = self.embedder.embed_batch_sync(sentences)
            # Compute centroid vector (mean across sentences)
            centroid = np.mean(embeddings, axis=0)
            self.centroids[q_type] = centroid

    def _cosine_similarity(self, v1: np.ndarray, v2: np.ndarray) -> float:
        norm_v1 = np.linalg.norm(v1)
        norm_v2 = np.linalg.norm(v2)
        if norm_v1 == 0 or norm_v2 == 0:
            return 0.0
        return float(np.dot(v1, v2) / (norm_v1 * norm_v2))

    def classify_query_type(self, query: str) -> tuple[QueryType, float]:
        query_emb = self.embedder.embed_sync(query)
        
        best_type = QueryType.FACTUAL
        max_similarity = -1.0
        
        for q_type, centroid in self.centroids.items():
            sim = self._cosine_similarity(query_emb, centroid)
            if sim > max_similarity:
                max_similarity = sim
                best_type = q_type
                
        # Fallback if below similarity threshold
        if max_similarity < 0.4:
            return QueryType.FACTUAL, max_similarity
            
        return best_type, max_similarity
