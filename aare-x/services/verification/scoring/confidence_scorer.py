import math
from typing import List, Dict, Any
import numpy as np

from shared.models.retrieval_models import RetrievedDocument

class ConfidenceScorer:
    def __init__(self, embedder=None, nlp=None):
        self.embedder = embedder
        self.nlp = nlp
        
        # Lazy loading if not supplied
        if self.embedder is None:
            try:
                from sentence_transformers import SentenceTransformer
                self.embedder = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
            except Exception:
                self.embedder = None
                
        if self.nlp is None:
            try:
                import spacy
                self.nlp = spacy.load("en_core_web_sm")
            except Exception:
                self.nlp = None

    def score(self, query: str, documents: List[RetrievedDocument]) -> Dict[str, Any]:
        if not documents:
            return {
                "confidence": 0.0,
                "retrieval_confidence": 0.0,
                "source_agreement": 0.0,
                "coverage_score": 0.0,
                "entity_coverage": {}
            }

        # 1. Retrieval confidence calculation
        raw_scores = [doc.score for doc in documents]
        avg_score = float(np.mean(raw_scores))
        
        # Check if RRF scoring is used (typically has small values e.g. < 0.15)
        is_rrf = any(doc.metadata and "provenance" in doc.metadata for doc in documents)
        if is_rrf:
            # Sigmoid normalization: maps average RRF score to 0-1 range
            retrieval_confidence = float(1.0 / (1.0 + math.exp(-30.0 * (avg_score - 0.04))))
        else:
            retrieval_confidence = float(np.clip(avg_score, 0.0, 1.0))

        # 2. Source agreement calculation (semantic similarity between top-3 documents)
        source_agreement = 1.0
        top_docs = documents[:3]
        if len(top_docs) >= 2 and self.embedder:
            try:
                contents = [doc.content for doc in top_docs]
                embs = self.embedder.encode(contents)
                
                # Normalize L2
                norms = np.linalg.norm(embs, axis=1, keepdims=True)
                norms[norms == 0] = 1.0
                norm_embs = embs / norms
                
                # Compute pairwise cosine similarities
                sims = []
                for i in range(len(top_docs)):
                    for j in range(i + 1, len(top_docs)):
                        sim = float(np.dot(norm_embs[i], norm_embs[j]))
                        sims.append(sim)
                source_agreement = float(np.mean(sims)) if sims else 1.0
            except Exception as e:
                print(f"Failed to calculate semantic source agreement: {e}")
                source_agreement = 0.5
        elif len(top_docs) >= 2:
            source_agreement = 0.5

        # 3. Coverage score calculation (entity overlap between query and top docs)
        coverage_score = 1.0
        entity_coverage = {}
        
        if self.nlp:
            try:
                # Extract entities from query
                q_doc = self.nlp(query)
                query_entities = [ent.text.lower() for ent in q_doc.ents if ent.label_ in {"ORG", "PERSON", "PRODUCT", "GPE"}]
                
                # Deduplicate
                query_entities = list(set(query_entities))
                
                if query_entities:
                    matched_count = 0
                    combined_docs_text = " ".join([d.content.lower() for d in documents[:5]])
                    
                    for ent in query_entities:
                        has_match = ent in combined_docs_text
                        entity_coverage[ent] = has_match
                        if has_match:
                            matched_count += 1
                            
                    coverage_score = float(matched_count / len(query_entities))
            except Exception as e:
                print(f"Failed to calculate entity coverage: {e}")
                coverage_score = 0.5
                
        # 4. Final confidence weighted sum
        final_confidence = (0.4 * retrieval_confidence) + (0.4 * source_agreement) + (0.2 * coverage_score)
        final_confidence = max(0.0, min(1.0, float(final_confidence)))

        return {
            "confidence": round(final_confidence, 4),
            "retrieval_confidence": round(retrieval_confidence, 4),
            "source_agreement": round(source_agreement, 4),
            "coverage_score": round(coverage_score, 4),
            "entity_coverage": entity_coverage
        }
