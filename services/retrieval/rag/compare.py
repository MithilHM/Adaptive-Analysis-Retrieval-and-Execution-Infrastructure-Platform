"""Orchestrate the multi-architecture RAG comparison: run arms in parallel,
score each with the reference-free RAG triad, and pick a winner."""
import asyncio
from typing import Dict, Any, List

from rag.arms import ConventionalRAG, HybridRerankRAG, GraphRAG, PageIndexRAG
from rag.base import RagResult
from rag.generation import judge_triad

# Which arms to run, by id. Lets the caller subset (e.g. ?arms=conventional,pageindex).
ALL_ARMS = ["conventional", "hybrid_rerank", "graph", "pageindex"]


def _build_arms(retrievers: Dict[str, Any], selected: List[str]):
    bm25 = retrievers.get("bm25")
    vector = retrievers.get("vector")
    graph = retrievers.get("graph")
    catalog = {
        "conventional": lambda: ConventionalRAG(vector),
        "hybrid_rerank": lambda: HybridRerankRAG(bm25, vector),
        "graph": lambda: GraphRAG(graph),
        "pageindex": lambda: PageIndexRAG(vector),
    }
    return [catalog[a]() for a in selected if a in catalog]


async def _run_one(arm, query_text: str, query_type: str, top_k: int) -> RagResult:
    try:
        return await arm.run(query_text, query_type, top_k=top_k)
    except Exception as e:  # never let one arm sink the comparison
        return RagResult(arm=arm.arm, label=arm.label, error=str(e))


async def _judge_one(result: RagResult, query_text: str) -> RagResult:
    if result.error:
        return result
    result.metrics = await judge_triad(query_text, result.answer, result.contexts)
    return result


async def run_comparison(query_text: str, retrievers: Dict[str, Any], query_type: str = "RESEARCH",
                         top_k: int = 5, arms: List[str] = None) -> Dict[str, Any]:
    """Run the selected RAG arms on one query and return a comparison payload."""
    selected = [a for a in (arms or ALL_ARMS) if a in ALL_ARMS]
    arm_objs = _build_arms(retrievers, selected)

    # 1) Run all arms concurrently (each does its own retrieve + generate).
    results: List[RagResult] = await asyncio.gather(
        *[_run_one(a, query_text, query_type, top_k) for a in arm_objs]
    )
    # 2) Judge all arms concurrently with the reference-free RAG triad.
    results = await asyncio.gather(*[_judge_one(r, query_text) for r in results])

    payload = [r.to_dict() for r in results]

    # 3) Winner = highest triad average among arms that produced an answer.
    def _score(d):
        m = d.get("metrics") or {}
        return m.get("triad_avg") if isinstance(m.get("triad_avg"), (int, float)) else -1.0

    ranked = sorted([d for d in payload if d.get("answer")], key=_score, reverse=True)
    winner = ranked[0]["arm"] if ranked and _score(ranked[0]) >= 0 else None

    return {
        "query_text": query_text,
        "query_type": query_type,
        "top_k": top_k,
        "arms": payload,
        "winner": winner,
        "metric_framework": "RAG triad (reference-free): faithfulness, answer_relevance, context_relevance",
    }
