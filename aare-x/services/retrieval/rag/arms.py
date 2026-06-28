"""The RAG architecture arms. Each arm exposes:  async run(query_text, query_type, top_k) -> RagResult.

All arms reuse the already-instantiated retrievers / services — no new infra.
"""
import os
import re
import time
import asyncio
from typing import List, Dict, Any

from rag.base import RagResult, RagContext, contexts_from_documents, post_json, gemini_json, gemini_available
from rag.generation import generate_answer

RANKING_FUSION_URL = os.getenv("RANKING_FUSION_URL", "http://ranking-fusion:8004")
_PART_RE = re.compile(r"\s*\(part\s+\d+\s*/\s*\d+\)\s*$", re.IGNORECASE)


async def _answer(arm: str, label: str, query_text: str, query_type: str,
                  contexts: List[RagContext], retrieval_ms: float, extra: Dict[str, Any] = None) -> RagResult:
    """Shared tail: generate over contexts and assemble a RagResult."""
    gen = await generate_answer(query_text, query_type, contexts)
    return RagResult(
        arm=arm, label=label, answer=gen["answer"], contexts=contexts,
        retrieval_latency_ms=retrieval_ms, generation_latency_ms=gen["latency_ms"],
        total_latency_ms=retrieval_ms + gen["latency_ms"],
        input_tokens=gen["input_tokens"], output_tokens=gen["output_tokens"],
        citations=gen["citations"], extra=extra or {}, error=gen.get("error"),
    )


def _rrf(result_lists: List[list], k: int = 60) -> list:
    """Reciprocal-rank fusion over several ranked document lists."""
    scores: Dict[str, float] = {}
    docmap: Dict[str, Any] = {}
    for docs in result_lists:
        for rank, d in enumerate(docs or []):
            did = getattr(d, "doc_id", None)
            if not did:
                continue
            scores[did] = scores.get(did, 0.0) + 1.0 / (k + rank + 1)
            docmap[did] = d
    return [docmap[i] for i, _ in sorted(scores.items(), key=lambda x: -x[1])]


class ConventionalRAG:
    arm, label = "conventional", "Conventional RAG (vector top-k)"

    def __init__(self, vector):
        self.vector = vector

    async def run(self, query_text, query_type, top_k=5) -> RagResult:
        t = time.time()
        res = await self.vector.retrieve(query_text, top_k=top_k)
        rms = (time.time() - t) * 1000.0
        return await _answer(self.arm, self.label, query_text, query_type,
                             contexts_from_documents(res.documents), rms)


class HybridRerankRAG:
    arm, label = "hybrid_rerank", "Hybrid (BM25+Vector) + Cross-Encoder Rerank"

    def __init__(self, bm25, vector):
        self.bm25, self.vector = bm25, vector

    async def run(self, query_text, query_type, top_k=5) -> RagResult:
        t = time.time()
        bm, vec = await asyncio.gather(
            self.bm25.retrieve(query_text, top_k=top_k * 2),
            self.vector.retrieve(query_text, top_k=top_k * 2),
        )
        fused = _rrf([bm.documents, vec.documents])[: top_k * 2]
        reranked = await self._rerank(query_text, fused, top_k)
        rms = (time.time() - t) * 1000.0
        return await _answer(self.arm, self.label, query_text, query_type,
                             contexts_from_documents(reranked), rms,
                             extra={"fused_candidates": len(fused)})

    async def _rerank(self, query_text, docs, top_k):
        data = await post_json(
            f"{RANKING_FUSION_URL}/api/v1/rerank",
            {"query": query_text, "documents": [d.model_dump() for d in docs], "top_k": top_k},
            timeout=25.0,
        )
        if data and data.get("reranked_documents"):
            from shared.models.retrieval_models import RetrievedDocument
            return [RetrievedDocument(**d) for d in data["reranked_documents"]][:top_k]
        return docs[:top_k]  # graceful fallback: keep fused order


class GraphRAG:
    arm, label = "graph", "Knowledge-Graph RAG (Neo4j traversal)"

    def __init__(self, graph):
        self.graph = graph

    async def run(self, query_text, query_type, top_k=5) -> RagResult:
        t = time.time()
        # Entity seeds: capitalised tokens, else the longest content words.
        ents = [w.strip(",.?:;()") for w in query_text.split() if w[:1].isupper()]
        if not ents:
            ents = sorted(re.findall(r"[A-Za-z]{4,}", query_text), key=len, reverse=True)[:5]
        res = await self.graph.entity_traversal_retrieve(ents, top_k=top_k)
        rms = (time.time() - t) * 1000.0
        return await _answer(self.arm, self.label, query_text, query_type,
                             contexts_from_documents(res.documents), rms, extra={"entities": ents})


class PageIndexRAG:
    """Vectorless, reasoning-based retrieval (PageIndex-style).

    No embeddings: builds a lightweight hierarchical 'table of contents' over the
    ingested documents (one node per source document, with a short excerpt), then
    asks an LLM to *reason* about which sections are relevant to the query and
    navigate to them. Falls back to lexical node scoring if Gemini is unavailable.
    """
    arm, label = "pageindex", "PageIndex (vectorless, reasoning-based)"

    def __init__(self, vector):
        self.vector = vector          # we read its in-memory document_store (chunks + metadata)
        self._tree = None
        self._tree_size = -1

    def _build_tree(self) -> List[Dict[str, Any]]:
        """Group ingested chunks by source document into TOC nodes. Cached until corpus size changes."""
        store = getattr(self.vector, "document_store", {}) or {}
        if self._tree is not None and self._tree_size == len(store):
            return self._tree
        groups: Dict[str, Dict[str, Any]] = {}
        for doc_id, doc in store.items():
            meta = doc.get("metadata", {}) or {}
            base_title = _PART_RE.sub("", meta.get("title", "") or "").strip()
            key = meta.get("source") or base_title or doc_id
            node = groups.setdefault(key, {"key": key, "title": base_title or key, "chunks": []})
            node["chunks"].append((doc_id, doc.get("content", "") or ""))
        tree = []
        for node in groups.values():
            first = node["chunks"][0][1] if node["chunks"] else ""
            node["excerpt"] = " ".join(first.split())[:300]
            tree.append(node)
        self._tree, self._tree_size = tree, len(store)
        return tree

    async def _select_nodes(self, query_text: str, tree: List[Dict[str, Any]], max_nodes: int = 3) -> List[int]:
        toc = "\n".join(f"{i}. {n['title']} — {n['excerpt']}" for i, n in enumerate(tree))
        system = (
            "You navigate a document index by reasoning, not vector similarity. Given a QUESTION and a "
            "table of contents (id. title — excerpt), pick the section ids most likely to CONTAIN THE ANSWER. "
            f'Return ONLY JSON: {{"ids": [<up to {max_nodes} integer ids, most relevant first>]}}'
        )
        out = await gemini_json(system, f"QUESTION:\n{query_text}\n\nTABLE OF CONTENTS:\n{toc}", max_tokens=120)
        ids = (out or {}).get("ids") if isinstance(out, dict) else None
        if ids:
            return [i for i in ids if isinstance(i, int) and 0 <= i < len(tree)][:max_nodes]
        # Lexical fallback (still vectorless): rank nodes by query-word overlap.
        qwords = set(re.findall(r"[a-z0-9]{3,}", query_text.lower()))
        scored = sorted(
            range(len(tree)),
            key=lambda i: len(qwords & set(re.findall(r"[a-z0-9]{3,}", (tree[i]["title"] + " " + tree[i]["excerpt"]).lower()))),
            reverse=True,
        )
        return scored[:max_nodes]

    async def run(self, query_text, query_type, top_k=5) -> RagResult:
        t = time.time()
        tree = self._build_tree()
        if not tree:
            # Nothing ingested yet — degrade to a vector pull so the arm still answers.
            res = await self.vector.retrieve(query_text, top_k=top_k)
            rms = (time.time() - t) * 1000.0
            return await _answer(self.arm, self.label, query_text, query_type,
                                 contexts_from_documents(res.documents), rms,
                                 extra={"note": "empty tree; fell back to vector"})
        node_ids = await self._select_nodes(query_text, tree)
        contexts: List[RagContext] = []
        for ni in node_ids:
            node = tree[ni]
            for doc_id, content in node["chunks"][:max(1, top_k // max(1, len(node_ids)))]:
                contexts.append(RagContext(doc_id=doc_id, content=content, title=node["title"], source=node["key"]))
            if len(contexts) >= top_k:
                break
        contexts = contexts[:top_k]
        rms = (time.time() - t) * 1000.0
        return await _answer(self.arm, self.label, query_text, query_type, contexts, rms,
                             extra={"selected_sections": [tree[i]["title"] for i in node_ids],
                                    "reasoning_based": gemini_available()})
