"""Generation (via llm-gateway) and the reference-free RAG-triad judge (via Gemini)."""
import os
import time
from typing import List, Dict, Any

from rag.base import RagContext, post_json, gemini_json, gemini_available

LLM_GATEWAY_URL = os.getenv("LLM_GATEWAY_URL", "http://llm-gateway:8007")


async def generate_answer(query_text: str, query_type: str, contexts: List[RagContext],
                          max_tokens: int = 1024, timeout: float = 30.0) -> Dict[str, Any]:
    """Generate a grounded answer over the given contexts using the LLM gateway."""
    documents = [c.to_llm_doc() for c in contexts]
    start = time.time()
    data = await post_json(
        f"{LLM_GATEWAY_URL}/api/v1/generate",
        {
            "query_id": "rag-compare",
            "query_text": query_text,
            "query_type": query_type,
            "documents": documents,
            "token_allocation": {"generation": max_tokens},
            "max_tokens": max_tokens,
        },
        timeout=timeout,
    )
    latency = (time.time() - start) * 1000.0
    if not data:
        return {"answer": "", "citations": [], "input_tokens": 0, "output_tokens": 0,
                "latency_ms": latency, "error": "llm-gateway unreachable"}
    usage = data.get("usage", {}) or {}
    return {
        "answer": data.get("response", "") or "",
        "citations": data.get("citations", []) or [],
        "input_tokens": usage.get("input_tokens", usage.get("prompt_tokens", 0)) or 0,
        "output_tokens": usage.get("output_tokens", usage.get("completion_tokens", 0)) or 0,
        "latency_ms": latency,
    }


_JUDGE_SYSTEM = (
    "You are a strict RAG evaluation judge. You are given a QUESTION, the retrieved "
    "CONTEXT passages, and a generated ANSWER. Score three reference-free metrics in [0,1]:\n"
    "- faithfulness: fraction of the ANSWER's claims that are directly supported by the CONTEXT "
    "(penalise unsupported/hallucinated claims).\n"
    "- answer_relevance: how directly the ANSWER addresses the QUESTION.\n"
    "- context_relevance: how relevant the retrieved CONTEXT is to the QUESTION.\n"
    'Return ONLY JSON: {"faithfulness": <float>, "answer_relevance": <float>, "context_relevance": <float>}'
)


def _clamp01(v):
    try:
        return max(0.0, min(1.0, float(v)))
    except (TypeError, ValueError):
        return None


async def judge_triad(query_text: str, answer: str, contexts: List[RagContext],
                      timeout: float = 30.0) -> Dict[str, Any]:
    """The TruLens/RAGAS reference-free 'RAG triad' via Gemini-as-judge.

    Reference-free => no golden answers needed, so it runs live per query.
    Returns nulls (not an error) when Gemini is unavailable or the answer is empty.
    """
    if not gemini_available() or not answer.strip():
        return {"faithfulness": None, "answer_relevance": None, "context_relevance": None, "skipped": True}
    ctx = "\n\n".join(f"[{i + 1}] {c.content[:800]}" for i, c in enumerate(contexts[:6])) or "(no context retrieved)"
    user = f"QUESTION:\n{query_text}\n\nCONTEXT:\n{ctx}\n\nANSWER:\n{answer}"
    scores = await gemini_json(_JUDGE_SYSTEM, user, max_tokens=200, timeout=timeout)
    if not isinstance(scores, dict):
        return {"faithfulness": None, "answer_relevance": None, "context_relevance": None, "error": "judge failed"}
    triad = {k: _clamp01(scores.get(k)) for k in ("faithfulness", "answer_relevance", "context_relevance")}
    present = [v for v in triad.values() if v is not None]
    triad["triad_avg"] = round(sum(present) / len(present), 4) if present else None
    return triad
