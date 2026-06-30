"""Shared types + tiny async HTTP / Gemini helpers for the RAG comparison arms."""
import os
import json
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Any, Optional

import aiohttp  # already a dependency (opensearch-py uses it)


# ---- result types ----------------------------------------------------------
@dataclass
class RagContext:
    doc_id: str
    content: str
    title: str = ""
    source: str = ""
    score: float = 0.0

    def to_llm_doc(self) -> Dict[str, Any]:
        # Shape expected by llm-gateway's PromptBuilder.
        return {"doc_id": self.doc_id, "content": self.content, "title": self.title, "source": self.source}


@dataclass
class RagResult:
    arm: str                       # stable id, e.g. "conventional"
    label: str                     # human-facing label
    answer: str = ""
    contexts: List[RagContext] = field(default_factory=list)
    retrieval_latency_ms: float = 0.0
    generation_latency_ms: float = 0.0
    total_latency_ms: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    citations: List[str] = field(default_factory=list)
    error: Optional[str] = None
    extra: Dict[str, Any] = field(default_factory=dict)    # arm-specific notes
    metrics: Dict[str, Any] = field(default_factory=dict)  # judge scores, filled later

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["num_contexts"] = len(self.contexts)
        for k in ("retrieval_latency_ms", "generation_latency_ms", "total_latency_ms"):
            d[k] = round(getattr(self, k), 1)
        return d


def contexts_from_documents(docs) -> List[RagContext]:
    """Convert shared RetrievedDocument objects into RagContext."""
    out: List[RagContext] = []
    for d in docs or []:
        meta = getattr(d, "metadata", {}) or {}
        out.append(RagContext(
            doc_id=getattr(d, "doc_id", "") or "",
            content=(getattr(d, "content", "") or ""),
            title=meta.get("title", "") or "",
            source=meta.get("source", "") or "",
            score=float(getattr(d, "score", 0.0) or 0.0),
        ))
    return out


# ---- HTTP helpers -----------------------------------------------------------
async def post_json(url: str, payload: dict, timeout: float = 30.0) -> Optional[dict]:
    """POST JSON via aiohttp; returns parsed dict or None on failure."""
    try:
        timeout_cfg = aiohttp.ClientTimeout(total=timeout)
        async with aiohttp.ClientSession(timeout=timeout_cfg) as session:
            async with session.post(url, json=payload) as resp:
                resp.raise_for_status()
                return await resp.json()
    except Exception as e:
        print(f"[rag] post_json {url} failed: {e}")
        return None


# ---- Gemini JSON helper (for tree-search + LLM-as-judge) --------------------
_GEMINI_KEY = os.getenv("GEMINI_API_KEY", "")
_GEMINI_MODEL = os.getenv("GEMINI_JUDGE_MODEL", "gemini-2.5-flash-lite")
_GEMINI_URL = f"https://generativelanguage.googleapis.com/v1beta/models/{_GEMINI_MODEL}:generateContent"


def gemini_available() -> bool:
    k = _GEMINI_KEY
    return bool(k) and "your_gemini" not in k.lower() and len(k.strip()) > 5


async def gemini_json(system: str, user: str, max_tokens: int = 256, timeout: float = 30.0) -> Optional[Any]:
    """Call Gemini and parse a JSON response. Returns None if unavailable/failed."""
    if not gemini_available():
        return None
    payload = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"parts": [{"text": user}]}],
        "generationConfig": {"responseMimeType": "application/json", "maxOutputTokens": max_tokens},
    }
    data = await post_json(f"{_GEMINI_URL}?key={_GEMINI_KEY}", payload, timeout=timeout)
    if not data:
        return None
    try:
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        return json.loads(text)
    except Exception as e:
        print(f"[rag] gemini_json parse failed: {e}")
        return None
