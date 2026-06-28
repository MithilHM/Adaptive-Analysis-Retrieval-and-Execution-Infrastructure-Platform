# AARE-X document corpus

Drop the documents you want the engine to search over into [`corpus/`](corpus/).
Supported formats: `.txt`, `.md` / `.markdown`, `.pdf`.

This folder is mounted into the retrieval service at `/app/data/corpus`
(see `docker-compose.override.yml`).

## How ingestion happens

- **On startup**, the retrieval service:
  1. If OpenSearch already has documents → rebuilds its in-memory indexes from them (your data persists across restarts).
  2. Else if `corpus/` has files → ingests them for real.
  3. Else → falls back to the built-in 5-article demo seed.

- **On demand**, re-ingest after adding files without restarting:
  ```bash
  python scripts/ingest.py            # ingest everything in corpus/
  curl -X POST http://localhost:8003/api/v1/ingest -H "Content-Type: application/json" -d '{}'
  ```

- **Inline**, ingest a single piece of text:
  ```bash
  curl -X POST http://localhost:8003/api/v1/ingest \
    -H "Content-Type: application/json" \
    -d '{"title":"My note","content":"... text to index ..."}'
  ```

Each document is chunked (~1000 chars, 150 overlap), embedded with
`all-MiniLM-L6-v2`, and indexed into BM25 (OpenSearch), Vector (FAISS), and
Graph (Neo4j) stores simultaneously.
