import re
from typing import List, Dict, Any
import numpy as np

from shared.models.retrieval_models import RetrievedDocument

class ContextCompressor:
    def __init__(self, embedder=None):
        self.embedder = embedder
        if self.embedder is None:
            try:
                from sentence_transformers import SentenceTransformer
                self.embedder = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
            except Exception:
                self.embedder = None

    def compress(self, documents: List[RetrievedDocument], query: str, max_tokens: int) -> List[RetrievedDocument]:
        if not documents:
            return []

        compressed_docs = []
        
        # Embed query once
        q_emb = None
        if self.embedder:
            try:
                q_emb = self.embedder.encode(query)
                q_norm = np.linalg.norm(q_emb)
                if q_norm == 0:
                    q_norm = 1.0
                q_emb = q_emb / q_norm
            except Exception:
                q_emb = None

        for doc in documents:
            # 1. Split document into sentences
            sentences = re.split(r'(?<!\w\.\w.)(?<![A-Z][a-z]\.)(?<=\.|\?)\s', doc.content)
            sentences = [s.strip() for s in sentences if s.strip()]
            
            total_sentences = len(sentences)
            if total_sentences <= 2:
                # Document is too short to compress, keep as is
                orig_tokens = int(len(doc.content.split()) * 1.3)
                doc.metadata["compression"] = {
                    "original_tokens": orig_tokens,
                    "compressed_tokens": orig_tokens,
                    "compression_ratio": 1.0
                }
                compressed_docs.append(doc)
                continue

            # Pass 1 — Sentence selection
            scored_sentences = []
            
            # Embed all sentences in the document
            sent_embs = []
            if self.embedder and q_emb is not None:
                try:
                    sent_embs = self.embedder.encode(sentences)
                    sent_norms = np.linalg.norm(sent_embs, axis=1, keepdims=True)
                    sent_norms[sent_norms == 0] = 1.0
                    norm_sent_embs = sent_embs / sent_norms
                    
                    # Compute similarities
                    sims = np.dot(norm_sent_embs, q_emb)
                except Exception:
                    sims = [0.0] * total_sentences
            else:
                sims = [0.0] * total_sentences

            for idx, sent in enumerate(sentences):
                # Cosine range is [-1, 1], normalize to [0, 1]
                query_relevance = float((sims[idx] + 1.0) / 2.0) if self.embedder else 0.5
                
                # Position score: linear decay from first (1.0) to last (0.0)
                position_score = 1.0 - (idx / (total_sentences - 1))
                
                # Combined score: 0.7 * query_relevance + 0.3 * position_score
                combined_score = (0.7 * query_relevance) + (0.3 * position_score)
                scored_sentences.append((sent, idx, combined_score, sent_embs[idx] if len(sent_embs) > idx else None))

            # Sort sentences by combined score descending
            scored_sentences.sort(key=lambda x: x[2], reverse=True)
            
            # Keep top sentences until length is ~50% of the original content
            retained_sentences = []
            word_limit = len(doc.content.split()) * 0.5
            current_words = 0
            
            # Keep track of index to maintain original sentence ordering in final output
            for sent, orig_idx, score, emb in scored_sentences:
                retained_sentences.append((sent, orig_idx, emb))
                current_words += len(sent.split())
                if current_words >= word_limit:
                    break

            # Pass 2 — Duplicate elimination
            final_retained = []
            for sent, orig_idx, emb in retained_sentences:
                # Check duplicate against already accepted sentences
                is_duplicate = False
                if self.embedder and emb is not None and final_retained:
                    try:
                        emb_norm = np.linalg.norm(emb)
                        if emb_norm == 0:
                            emb_norm = 1.0
                        norm_emb = emb / emb_norm
                        
                        accepted_embs = [item[2] for item in final_retained if item[2] is not None]
                        if accepted_embs:
                            acc_norms = np.linalg.norm(accepted_embs, axis=1, keepdims=True)
                            acc_norms[acc_norms == 0] = 1.0
                            norm_acc_embs = accepted_embs / acc_norms
                            
                            sims = np.dot(norm_acc_embs, norm_emb)
                            if float(np.max(sims)) > 0.90:
                                is_duplicate = True
                    except Exception:
                        pass
                
                if not is_duplicate:
                    final_retained.append((sent, orig_idx, emb))

            # Re-sort sentences based on their original document index to preserve flow
            final_retained.sort(key=lambda x: x[1])
            compressed_content = " ".join([item[0] for item in final_retained])

            # Calculate token savings
            orig_tokens = int(len(doc.content.split()) * 1.3)
            comp_tokens = int(len(compressed_content.split()) * 1.3)
            ratio = float(comp_tokens / orig_tokens) if orig_tokens > 0 else 1.0
            
            meta = doc.metadata.copy() if doc.metadata else {}
            meta["compression"] = {
                "original_tokens": orig_tokens,
                "compressed_tokens": comp_tokens,
                "compression_ratio": round(ratio, 4)
            }

            compressed_docs.append(RetrievedDocument(
                doc_id=doc.doc_id,
                content=compressed_content,
                score=doc.score,
                retrieval_type=doc.retrieval_type,
                metadata=meta,
                timestamp=doc.timestamp
            ))

        return compressed_docs
