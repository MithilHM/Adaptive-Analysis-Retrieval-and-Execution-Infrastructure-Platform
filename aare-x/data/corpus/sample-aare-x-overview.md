# AARE-X Platform Overview

AARE-X (Adaptive Autonomous Retrieval Engine) is a multi-path retrieval system.
It routes each query across three complementary search strategies and fuses the
strongest evidence into a single grounded answer.

## Retrieval strategies

- **BM25 keyword search** runs on OpenSearch. It excels at exact term matches and
  rare keywords but has no semantic understanding.
- **Dense vector search** uses sentence-transformer embeddings (all-MiniLM-L6-v2)
  stored in a FAISS index. It captures semantic similarity even when wording differs.
- **Knowledge graph traversal** runs on Neo4j. It links entities through MENTIONS and
  RELATED_TO relationships, which is powerful for multi-hop, relational questions.

## Fusion and verification

Results from each retriever are combined with Reciprocal Rank Fusion (RRF) and then
reranked with a cross-encoder (ms-marco-MiniLM-L-6-v2). A verification stage scores
confidence, detects contradictions between sources, and can trigger a retrieval retry.

## Context optimization and generation

Before generation, the context optimizer selects the most relevant chunks using Maximal
Marginal Relevance, compresses them, and allocates a token budget. The LLM gateway then
synthesizes the final answer and cites the documents it relied on.

This sample file exists so you can confirm real ingestion works end to end. Replace the
files in this folder with your own documents and re-run ingestion.
