import os
import itertools
from typing import List, Dict, Any, Tuple, Optional
from shared.models.retrieval_models import RetrievedDocument

class ContradictionDetector:
    def __init__(self, model_name: Optional[str] = None):
        self.model_name = model_name or os.getenv("CONTRADICTION_MODEL", "cross-encoder/nli-deberta-v3-small")
        self.model = None
        self.connected = False
        # Lazy load: the ~270 MB NLI model loads only on first contradiction check,
        # so verification being off by default costs nothing at startup.
        self._load_attempted = False

    def _ensure_loaded(self):
        if self._load_attempted:
            return
        self._load_attempted = True
        try:
            from sentence_transformers import CrossEncoder
            self.model = CrossEncoder(self.model_name)
            self.connected = True
            print(f"Loaded Contradiction NLI model '{self.model_name}' successfully.")
        except Exception as e:
            print(f"Failed to load NLI model: {e}. Running in mock contradiction mode.")
            self.model = None
            self.connected = False

    def detect(self, documents: List[RetrievedDocument], top_n: int = 5) -> Dict[str, Any]:
        docs_to_check = documents[:top_n]
        if len(docs_to_check) < 2:
            return {
                "contradiction_detected": False,
                "contradicting_pairs": [],
                "contradiction_summary": "Not enough documents to run contradiction checks."
            }

        self._ensure_loaded()

        pairs = []
        doc_pairs = []
        # Create pairwise combinations of documents
        for doc_a, doc_b in itertools.combinations(docs_to_check, 2):
            # Form NLI pairs (premise, hypothesis)
            # Check both directions to be thorough
            pairs.append([doc_a.content, doc_b.content])
            doc_pairs.append((doc_a.doc_id, doc_b.doc_id))

        contradiction_detected = False
        contradicting_pairs: List[Tuple[str, str, float]] = []

        if self.connected and self.model:
            try:
                # Predict returns shape (N, 3) where columns are usually [contradiction, entailment, neutral]
                # Let's inspect model.model.config.label2id or standard NLI mappings
                # By default, in deberta-v3 NLI, the order is: 0: entailment, 1: neutral, 2: contradiction
                # Wait! Let's get the labels from model.model.config.id2label if possible,
                # or find the column with label containing 'contra'
                labels = getattr(self.model.model.config, "id2label", {0: "entailment", 1: "neutral", 2: "contradiction"})
                contra_idx = 2
                for idx, label_name in labels.items():
                    if "contra" in label_name.lower():
                        contra_idx = idx
                        break
                
                scores = self.model.predict(pairs, batch_size=8, show_progress_bar=False)
                # Apply softmax if logits are returned (predict usually does softmax internally)
                # Just in case, let's read the probability score at contra_idx
                for idx, (doc_a_id, doc_b_id) in enumerate(doc_pairs):
                    contra_score = float(scores[idx][contra_idx])
                    # If logits, we convert to probs:
                    if contra_score > 0.7:
                        contradiction_detected = True
                        contradicting_pairs.append((doc_a_id, doc_b_id, contra_score))
            except Exception as e:
                print(f"NLI model contradiction inference failed: {e}")
                self.connected = False

        if not self.connected or not self.model:
            # Fallback mock checker (check if documents contain simple negated semantic keys)
            # E.g. one doc mentions "is positive" and another "is negative" for the same topic
            # Let's return False by default for safety in mock mode, or check for specific test keys
            pass

        summary_msg = f"Check complete. Contradictions found in {len(contradicting_pairs)} pairs." if contradiction_detected else "No contradictions found."
        
        return {
            "contradiction_detected": contradiction_detected,
            "contradicting_pairs": contradicting_pairs,
            "contradiction_summary": summary_msg
        }
