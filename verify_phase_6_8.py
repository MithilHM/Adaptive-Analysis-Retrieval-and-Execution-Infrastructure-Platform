import os
import sys
import asyncio
import uuid
from datetime import datetime

# Add paths to sys.path
sys.path.append(os.path.abspath('aare-x'))
sys.path.append(os.path.abspath('aare-x/services/ranking-fusion'))
sys.path.append(os.path.abspath('aare-x/services/verification'))
sys.path.append(os.path.abspath('aare-x/services/context-optimizer'))
sys.path.append(os.path.abspath('aare-x/services/llm-gateway'))

# Set DEV_MODE so OTel telemetry doesn't fail
os.environ["DEV_MODE"] = "true"

print("--- 1. Testing imports from Phase 6, 7, and 8 ---")
try:
    from shared.models.query_models import QueryIntent, QueryType, QueryComplexity
    from shared.models.retrieval_models import RetrievedDocument, RetrievalResult, RetrievalType
    from shared.models.verification_models import VerificationResult

    # Phase 6
    from fusion.rrf_fusion import ReciprocRankFusion
    from fusion.dynamic_weighter import DynamicWeighter
    from reranking.cross_encoder_reranker import CrossEncoderReranker

    # Phase 7
    from scoring.confidence_scorer import ConfidenceScorer
    from detection.contradiction_detector import ContradictionDetector
    from retry.retrieval_retry import RetrievalRetryStrategy
    from citation.citation_validator import CitationValidator

    # Phase 8
    from optimizer.chunk_selector import SmartChunkSelector
    from optimizer.context_compressor import ContextCompressor
    from optimizer.token_budget_allocator import TokenBudgetAllocator
    
    from gateway.prompt_builder import PromptBuilder
    from gateway.anthropic_client import AnthropicGateway

    print("SUCCESS: All imports resolved successfully!")
except Exception as e:
    print(f"FAILED: Import error: {e}")
    sys.exit(1)

print("\n--- 2. Testing Phase 6: Ranking Fusion and Dynamic Weighting ---")
# Build mock documents
doc_bm25 = RetrievedDocument(doc_id="doc_a", content="Python lists are ordered sequences of items.", score=1.2, retrieval_type=RetrievalType.BM25, metadata={})
doc_vector = RetrievedDocument(doc_id="doc_a", content="Python lists are ordered sequences of items.", score=0.85, retrieval_type=RetrievalType.VECTOR, metadata={})
doc_bm25_b = RetrievedDocument(doc_id="doc_b", content="FastAPI is a modern web framework.", score=0.9, retrieval_type=RetrievalType.BM25, metadata={})

res_bm25 = RetrievalResult(query_id=uuid.uuid4(), retrieval_type=RetrievalType.BM25, documents=[doc_bm25, doc_bm25_b], latency_ms=10.0, total_candidates=2)
res_vector = RetrievalResult(query_id=uuid.uuid4(), retrieval_type=RetrievalType.VECTOR, documents=[doc_vector], latency_ms=15.0, total_candidates=1)

retrieval_results = {
    RetrievalType.BM25: res_bm25,
    RetrievalType.VECTOR: res_vector
}

base_weights = {
    "BM25": 0.5,
    "VECTOR": 0.5,
    "GRAPH": 0.0
}

intent_code = QueryIntent(
    query_id=uuid.uuid4(),
    original_text="Write a Python list example",
    classified_type=QueryType.CODE,
    complexity=QueryComplexity(semantic_complexity=0.4, retrieval_cost="low", reasoning_depth=2),
    entities=["Python", "list"], domains=["tech"], temporal_references=[]
)

# Test DynamicWeighter
adjusted_weights = DynamicWeighter.adjust_weights(
    base_weights=base_weights,
    intent=intent_code,
    retrieval_results=retrieval_results
)
print(f"  Adjusted weights: {adjusted_weights}")
assert abs(sum(adjusted_weights.values()) - 1.0) < 1e-5

# Test RRF Fusion
fused = ReciprocRankFusion.fuse(retrieval_results, adjusted_weights, top_k=2)
print(f"  Fused documents count: {len(fused)}")
assert len(fused) > 0
print(f"  Fused Doc 0 metadata: {fused[0].metadata}")
assert "provenance" in fused[0].metadata

# Test Cross-Encoder Reranker
async def run_rerank():
    reranker = CrossEncoderReranker()
    reranked = await reranker.rerank_async("Python list example", fused, top_k=2)
    print(f"  Reranked doc count: {len(reranked)}")
    assert len(reranked) > 0
    assert "rerank_score" in reranked[0].metadata

print("\n--- 3. Testing Phase 7: Verification (Scoring, Contradiction, Citations) ---")
# Test Confidence Scorer
scorer = ConfidenceScorer()
conf_res = scorer.score("Python lists are sequences", [doc_bm25, doc_bm25_b])
print(f"  Confidence score: {conf_res['confidence']:.4f}")
assert 0.0 <= conf_res["confidence"] <= 1.0

# Test Contradiction Detector (DeBERTa-v3 NLI)
detector = ContradictionDetector()
contra_res = detector.detect([doc_bm25, doc_bm25_b])
print(f"  Contradiction detected: {contra_res['contradiction_detected']}")
assert not contra_res["contradiction_detected"]

# Test Retrieval Retry Strategy
should_retry, retry_config = RetrievalRetryStrategy.should_retry(
    confidence_result={"confidence": 0.5},
    retry_count=0,
    threshold=0.65
)
print(f"  Should retry: {should_retry}, config: {retry_config}")
assert should_retry
assert retry_config["top_k_multiplier"] == 1.5

# Test Citation Validator
validator = CitationValidator()
generated_resp = "Python lists are ordered sequences of items. FastAPI is a modern python framework."
val_res = validator.validate("Python list FastAPI", generated_resp, [doc_bm25, doc_bm25_b])
print(f"  Grounding score: {val_res['overall_grounding']:.4f}")
assert 0.0 <= val_res["overall_grounding"] <= 1.0

print("\n--- 4. Testing Phase 8: Context Optimizer & LLM Prompt/Gateway ---")
# MMR selector
selector = SmartChunkSelector()
selected = selector.select([doc_bm25, doc_bm25_b], "Python lists", token_budget=100)
print(f"  MMR selected doc count: {len(selected)}")
assert len(selected) > 0

# Sentence Context Compressor
compressor = ContextCompressor(embedder=selector.embedder)
compressed = compressor.compress([doc_bm25], "Python lists", max_tokens=100)
print(f"  Compressed document content: '{compressed[0].content}'")
assert "compression" in compressed[0].metadata

# Token Budget Allocator
allocation = TokenBudgetAllocator.allocate(total_budget=4000, documents=compressed, query_type=QueryType.CODE)
print(f"  Token allocation: {allocation}")
assert allocation["context_tokens"] > 0

# Prompt Builder
prompt = PromptBuilder.build_prompt("Python list", compressed, QueryType.CODE, allocation)
print(f"  Estimated prompt tokens: {prompt['estimated_tokens']}")
assert "system" in prompt and "user" in prompt

# Anthropic Gateway
async def run_anthropic():
    gateway = AnthropicGateway()
    # Should work in mock mode since no API key is set
    res = await gateway.generate(prompt, max_tokens=100)
    print(f"  Anthropic response content: '{res['content']}'")
    assert len(res["content"]) > 0
    assert "usage" in res

if __name__ == "__main__":
    loop = asyncio.get_event_loop()
    loop.run_until_complete(run_rerank())
    loop.run_until_complete(run_anthropic())
    print("\nSUCCESS: All Phase 6, 7, and 8 tests completed successfully!")
