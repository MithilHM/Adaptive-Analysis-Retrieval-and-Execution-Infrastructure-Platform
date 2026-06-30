import os
import asyncio
from typing import List, Optional
import numpy as np

from shared.models.retrieval_models import RetrievedDocument

class CrossEncoderReranker:
    def __init__(self, model_name: Optional[str] = None):
        self.model_name = model_name or os.getenv("RERANKER_MODEL", "cross-encoder/ms-marco-MiniLM-L-6-v2")
        self.model = None
        self.connected = False
        # Lazy load: the ~260 MB cross-encoder is only loaded on first actual rerank,
        # so the service starts instantly and never pays the cost when the planner
        # leaves reranking off (the default on no-GPU machines).
        self._load_attempted = False

    def _ensure_loaded(self):
        if self._load_attempted:
            return
        self._load_attempted = True
        try:
            from sentence_transformers import CrossEncoder
            self.model = CrossEncoder(self.model_name)
            self.connected = True
            print(f"Loaded CrossEncoder model '{self.model_name}' successfully.")
        except Exception as e:
            print(f"Failed to load CrossEncoder model: {e}. Operating in mock/keyword similarity mode.")
            self.model = None
            self.connected = False

    def rerank(self, query: str, documents: List[RetrievedDocument], top_k: int = 10) -> List[RetrievedDocument]:
        if not documents:
            return []
        self._ensure_loaded()
            
        start_positions = {doc.doc_id: idx for idx, doc in enumerate(documents)}
        
        # 1. Compute Rerank Scores
        scored_docs = []
        
        if self.connected and self.model:
            try:
                pairs = [[query, doc.content] for doc in documents]
                # Run batched inference to avoid OOM
                scores = self.model.predict(pairs, batch_size=16, show_progress_bar=False)
                
                for idx, doc in enumerate(documents):
                    # Ensure score is float
                    score = float(scores[idx])
                    doc.metadata["rerank_score"] = score
                    # Store original score if not already present
                    if "rrf_score" not in doc.metadata:
                        doc.metadata["rrf_score"] = doc.score
                    doc.score = score
                    scored_docs.append(doc)
            except Exception as e:
                print(f"CrossEncoder prediction failed: {e}. Falling back to mock reranker.")
                self.connected = False
                
        if not self.connected or not self.model:
            # Fallback mock reranking based on simple substring/keyword match counts
            q_words = set(query.lower().split())
            for doc in documents:
                c_words = set(doc.content.lower().split())
                score = len(q_words.intersection(c_words)) * 0.1
                doc.metadata["rerank_score"] = score
                if "rrf_score" not in doc.metadata:
                    doc.metadata["rrf_score"] = doc.score
                doc.score = score
                scored_docs.append(doc)

        # 2. Sort descending by rerank score
        scored_docs.sort(key=lambda x: x.score, reverse=True)
        top_docs = scored_docs[:top_k]
        
        # 3. Log improvement ratio: average position delta
        # delta = original_idx - new_idx
        # Positive delta means the document moved UP (improved in rank)
        deltas = []
        for new_idx, doc in enumerate(top_docs):
            original_idx = start_positions.get(doc.doc_id, new_idx)
            deltas.append(original_idx - new_idx)
            doc.metadata["rank_delta"] = original_idx - new_idx
            
        avg_delta = float(np.mean(deltas)) if deltas else 0.0
        print(f"[RERANKER] Complete. Avg rank improvement delta: {avg_delta:.2f} positions.")
        
        return top_docs

    async def rerank_async(self, query: str, documents: List[RetrievedDocument], top_k: int = 10) -> List[RetrievedDocument]:
        # Wrap CPU-bound inference in thread pool executor
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            self.rerank,
            query,
            documents,
            top_k
        )
