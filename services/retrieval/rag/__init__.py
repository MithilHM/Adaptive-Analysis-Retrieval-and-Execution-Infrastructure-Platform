"""Multi-architecture RAG comparison.

When the planner prefers vector retrieval, we fan a query across several RAG
*architectures* (Conventional, Hybrid+Rerank, Knowledge-Graph, PageIndex/vectorless),
run each for real, and score them with the industry-standard reference-free RAG
triad (faithfulness / answer-relevance / context-relevance, via Gemini-as-judge)
plus operational metrics. See rag/compare.py for the orchestrator.
"""
