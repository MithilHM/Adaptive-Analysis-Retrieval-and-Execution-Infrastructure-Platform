from typing import Dict, Tuple

class RetrievalRetryStrategy:
    @staticmethod
    def should_retry(
        confidence_result: dict,
        retry_count: int,
        threshold: float = 0.65
    ) -> Tuple[bool, dict]:
        confidence = confidence_result.get("confidence", 1.0)
        
        # Guard: If confidence meets the threshold, or max retries exceeded, do not retry
        if confidence >= threshold or retry_count >= 2:
            return False, {}

        # Construct retry parameters based on current retry iteration
        retry_config = {}
        if retry_count == 0:
            # First Retry: increase top_k by 50%, signal source boost
            retry_config = {
                "top_k_multiplier": 1.5,
                "boost_low_scoring_sources": True,
                "reason": f"Low confidence ({confidence:.4f} < {threshold:.2f}). Triggering first retry."
            }
        elif retry_count == 1:
            # Second Retry: double top_k, enable Knowledge Graph retrieve
            retry_config = {
                "top_k_multiplier": 2.0,
                "enable_graph": True,
                "reason": f"Confidence remains low after retry ({confidence:.4f} < {threshold:.2f}). Triggering second retry with graph retrieval."
            }
            
        return True, retry_config
