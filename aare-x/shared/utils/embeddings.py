"""Shared text embedder backed by the Gemini embeddings REST API.

Why this exists: the project used to load `sentence-transformers/all-MiniLM-L6-v2`
in-process inside both the retrieval and query-intelligence services (~0.4-0.8 GB RAM
each, slow cold start on a no-GPU machine). We offload that to the Gemini embeddings
API so vector search stays local in FAISS but the embedding step is a cheap HTTP call.

Mirrors the LLM gateway's approach (see gateway/anthropic_client.py): plain `urllib`,
no SDK dependency, blocking call wrapped in a thread for async callers.

Offline / no-key resilience: if GEMINI_API_KEY is absent or a call fails, we fall back
to a deterministic feature-hash embedding (lexical, not semantic) at the SAME dimension
so the FAISS index never sees a dimension mismatch. The real path (key present) uses
Gemini; the fallback only keeps the service from crashing without a network/key.
"""
import os
import io
import json
import time
import asyncio
import hashlib
import re
import threading
import urllib.request
import urllib.error
from collections import OrderedDict
from typing import List, Optional

import numpy as np

# Single source of truth for vector dimension across FAISS, pgvector, and the
# Redis semantic-cache index. gemini-embedding-001 supports Matryoshka output
# dimensionality; 768 is a good size/quality balance and keeps indexes small.
EMBED_DIM: int = int(os.getenv("EMBEDDING_DIM", "768"))

_GEMINI_EMBED_MODEL = os.getenv("GEMINI_EMBED_MODEL", "gemini-embedding-001")
_GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
_TOKEN_RE = re.compile(r"[a-z0-9]+")

# Client-side pacing so a burst of ingest embeddings doesn't trip the free-tier
# rate limit (the cause of the 503/connection-drop fallbacks during ingestion).
_EMBED_RPM = int(os.getenv("GEMINI_EMBED_RPM", "60"))
_MAX_RETRIES = int(os.getenv("GEMINI_EMBED_MAX_RETRIES", "4"))


def _looks_like_real_key(key: str) -> bool:
    return bool(key) and "your_gemini" not in key.lower() and len(key.strip()) > 5


class GeminiEmbedder:
    """Process-wide singleton embedder. Thread-safe lazy init."""

    _instance: Optional["GeminiEmbedder"] = None
    _lock = threading.Lock()

    def __new__(cls, *args, **kwargs):
        with cls._lock:
            if cls._instance is None:
                inst = super().__new__(cls)
                inst._init()
                cls._instance = inst
        return cls._instance

    def _init(self) -> None:
        self.api_key = os.getenv("GEMINI_API_KEY", "")
        self.model = _GEMINI_EMBED_MODEL
        self.dim = EMBED_DIM
        self.mock = not _looks_like_real_key(self.api_key)
        # Small in-process LRU so repeated identical text (e.g. the same query
        # embedded for both classification and retrieval) hits at most one API call.
        self._memo: "OrderedDict[str, np.ndarray]" = OrderedDict()
        self._memo_max = 512
        self._memo_lock = threading.Lock()
        # Process-wide pacing: minimum interval between API calls.
        self._min_interval = 60.0 / max(1, _EMBED_RPM)
        self._last_call = 0.0
        self._pace_lock = threading.Lock()
        if self.mock:
            print(
                f"GeminiEmbedder: no valid GEMINI_API_KEY -> deterministic local "
                f"fallback embeddings (dim={self.dim}, NON-semantic)."
            )
        else:
            print(f"GeminiEmbedder: live via {self.model} (dim={self.dim}).")

    # ---- caching helpers -------------------------------------------------
    @staticmethod
    def _key(text: str) -> str:
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    def _memo_get(self, text: str) -> Optional[np.ndarray]:
        k = self._key(text)
        with self._memo_lock:
            v = self._memo.get(k)
            if v is not None:
                self._memo.move_to_end(k)
            return v

    def _memo_put(self, text: str, vec: np.ndarray) -> None:
        k = self._key(text)
        with self._memo_lock:
            self._memo[k] = vec
            self._memo.move_to_end(k)
            while len(self._memo) > self._memo_max:
                self._memo.popitem(last=False)

    # ---- fallback --------------------------------------------------------
    def _fallback_vec(self, text: str) -> np.ndarray:
        """Deterministic feature-hashing embedding at self.dim.

        Lexical, not semantic, but it gives non-zero cosine overlap for shared
        tokens so offline vector search degrades gracefully instead of to noise.
        Stable across processes (uses md5, not Python's salted hash()).
        """
        vec = np.zeros(self.dim, dtype=np.float32)
        for tok in _TOKEN_RE.findall(text.lower()):
            h = int.from_bytes(hashlib.md5(tok.encode("utf-8")).digest()[:4], "big")
            vec[h % self.dim] += 1.0
        norm = np.linalg.norm(vec)
        return vec / norm if norm else vec

    # ---- gemini calls ----------------------------------------------------
    def _pace(self) -> None:
        """Block until at least _min_interval has elapsed since the last API call."""
        with self._pace_lock:
            wait = self._min_interval - (time.monotonic() - self._last_call)
            if wait > 0:
                time.sleep(wait)
            self._last_call = time.monotonic()

    def _post_json(self, url: str, payload: dict, timeout: int) -> Optional[dict]:
        """POST with pacing + exponential-backoff retry on transient errors
        (429 rate limit, 5xx, connection drops). Returns None if all retries fail."""
        body = json.dumps(payload).encode("utf-8")
        for attempt in range(_MAX_RETRIES):
            self._pace()
            try:
                req = urllib.request.Request(
                    url, data=body, headers={"Content-Type": "application/json"}, method="POST"
                )
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    return json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as e:
                transient = e.code in (429, 500, 502, 503, 504)
                if not transient or attempt == _MAX_RETRIES - 1:
                    print(f"GeminiEmbedder HTTP {e.code} (attempt {attempt + 1}); giving up -> fallback.")
                    return None
            except Exception as e:
                if attempt == _MAX_RETRIES - 1:
                    print(f"GeminiEmbedder request failed ({e}); giving up -> fallback.")
                    return None
            time.sleep(min(8.0, 0.5 * (2 ** attempt)))  # backoff: 0.5,1,2,4s
        return None

    def _embed_one_sync(self, text: str) -> np.ndarray:
        if self.mock:
            return self._fallback_vec(text)
        url = f"{_GEMINI_BASE}/{self.model}:embedContent?key={self.api_key}"
        payload = {
            "model": f"models/{self.model}",
            "content": {"parts": [{"text": text[:8000]}]},
            "outputDimensionality": self.dim,
        }
        data = self._post_json(url, payload, timeout=30)
        values = (data or {}).get("embedding", {}).get("values", [])
        if not values:
            return self._fallback_vec(text)
        return np.asarray(values, dtype=np.float32)

    def _embed_batch_sync(self, texts: List[str]) -> np.ndarray:
        if self.mock or not texts:
            return np.vstack([self._fallback_vec(t) for t in texts]) if texts else np.zeros((0, self.dim), np.float32)
        url = f"{_GEMINI_BASE}/{self.model}:batchEmbedContents?key={self.api_key}"
        payload = {
            "requests": [
                {
                    "model": f"models/{self.model}",
                    "content": {"parts": [{"text": t[:8000]}]},
                    "outputDimensionality": self.dim,
                }
                for t in texts
            ]
        }
        data = self._post_json(url, payload, timeout=60)
        out = []
        embeddings = (data or {}).get("embeddings", [])
        for i, t in enumerate(texts):
            vals = embeddings[i].get("values", []) if i < len(embeddings) else []
            out.append(np.asarray(vals, dtype=np.float32) if vals else self._fallback_vec(t))
        return np.vstack(out)

    # ---- public sync API -------------------------------------------------
    def embed_sync(self, text: str) -> np.ndarray:
        cached = self._memo_get(text)
        if cached is not None:
            return cached
        try:
            vec = self._embed_one_sync(text)
        except Exception as e:  # network/HTTP/JSON errors -> graceful fallback
            print(f"GeminiEmbedder embed_sync failed: {e}. Using fallback.")
            vec = self._fallback_vec(text)
        self._memo_put(text, vec)
        return vec

    def embed_batch_sync(self, texts: List[str]) -> np.ndarray:
        try:
            return self._embed_batch_sync(texts)
        except Exception as e:
            print(f"GeminiEmbedder embed_batch_sync failed: {e}. Per-item fallback.")
            return np.vstack([self._fallback_vec(t) for t in texts]) if texts else np.zeros((0, self.dim), np.float32)

    # ---- public async API ------------------------------------------------
    async def embed(self, text: str) -> np.ndarray:
        cached = self._memo_get(text)
        if cached is not None:
            return cached
        return await asyncio.to_thread(self.embed_sync, text)

    async def embed_batch(self, texts: List[str]) -> np.ndarray:
        return await asyncio.to_thread(self.embed_batch_sync, texts)


def serialize_embedding(vec: np.ndarray) -> bytes:
    buf = io.BytesIO()
    np.save(buf, vec)
    return buf.getvalue()
