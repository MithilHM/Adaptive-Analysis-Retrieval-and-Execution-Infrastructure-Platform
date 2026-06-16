from typing import List, Optional
import numpy as np

from shared.models.retrieval_models import RetrievedDocument

class SmartChunkSelector:
    def __init__(self, embedder=None):
        self.embedder = embedder
        if self.embedder is None:
            try:
                from sentence_transformers import SentenceTransformer
                self.embedder = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
            except Exception:
                self.embedder = None

    def select(
        self,
        documents: List[RetrievedDocument],
        query: str,
        token_budget: int,
        target_diversity: float = 0.7
    ) -> List[RetrievedDocument]:
        if not documents:
            return []

        # Convert target diversity to lambda parameter
        # MMR: lambda * sim1 - (1 - lambda) * sim2
        lam = float(1.0 - target_diversity)

        # 1. Compute token counts and query relevance scores
        doc_tokens = []
        for doc in documents:
            # Token budget estimate: count words * 1.3
            words = doc.content.split()
            tokens = int(len(words) * 1.3)
            doc_tokens.append(tokens)

        # Compute embeddings for query and documents
        relevance_scores = []
        doc_embs = []
        
        if self.embedder:
            try:
                q_emb = self.embedder.encode(query)
                q_norm = np.linalg.norm(q_emb)
                if q_norm == 0:
                    q_norm = 1.0
                norm_q_emb = q_emb / q_norm
                
                doc_contents = [doc.content for doc in documents]
                doc_embs = self.embedder.encode(doc_contents)
                doc_norms = np.linalg.norm(doc_embs, axis=1, keepdims=True)
                doc_norms[doc_norms == 0] = 1.0
                norm_doc_embs = doc_embs / doc_norms
                
                relevance_scores = list(np.dot(norm_doc_embs, norm_sent_emb_placeholder(norm_q_emb)))
            except Exception as e:
                print(f"MMR embedding query failed: {e}")
                relevance_scores = [doc.score for doc in documents]
        else:
            relevance_scores = [doc.score for doc in documents]

        # 2. MMR Selection Loop
        selected_indices = []
        remaining_indices = list(range(len(documents)))
        accumulated_tokens = 0

        # Choose the first document (highest relevance score)
        if remaining_indices:
            first_idx = int(np.argmax(relevance_scores))
            selected_indices.append(first_idx)
            remaining_indices.remove(first_idx)
            accumulated_tokens += doc_tokens[first_idx]

        while remaining_indices and accumulated_tokens < token_budget:
            best_mmr_score = -999.0
            best_mmr_idx = -1
            
            for idx in remaining_indices:
                rel = relevance_scores[idx]
                
                # Compute maximum similarity to already selected documents
                max_sim = 0.0
                if self.embedder and len(doc_embs) > 0:
                    try:
                        # Extract normalization
                        emb_idx = doc_embs[idx]
                        emb_idx_norm = np.linalg.norm(emb_idx)
                        if emb_idx_norm == 0:
                            emb_idx_norm = 1.0
                        norm_emb_idx = emb_idx / emb_idx_norm
                        
                        selected_embs = [doc_embs[s_idx] for s_idx in selected_indices]
                        sel_norms = np.linalg.norm(selected_embs, axis=1, keepdims=True)
                        sel_norms[sel_norms == 0] = 1.0
                        norm_selected_embs = selected_embs / sel_norms
                        
                        sims = np.dot(norm_selected_embs, norm_emb_idx)
                        max_sim = float(np.max(sims))
                    except Exception:
                        pass
                
                # MMR Score formula
                mmr_score = (lam * rel) - ((1.0 - lam) * max_sim)
                if mmr_score > best_mmr_score:
                    best_mmr_score = mmr_score
                    best_mmr_idx = idx
            
            if best_mmr_idx != -1:
                # Check token limit
                if accumulated_tokens + doc_tokens[best_mmr_idx] <= token_budget or not selected_indices:
                    selected_indices.append(best_mmr_idx)
                    accumulated_tokens += doc_tokens[best_mmr_idx]
                remaining_indices.remove(best_mmr_idx)
            else:
                break

        # 3. Sort selected documents in relevance order
        selected_docs = [documents[idx] for idx in selected_indices]
        selected_docs.sort(key=lambda x: x.score, reverse=True)
        return selected_docs

def norm_sent_emb_placeholder(emb):
    return emb
