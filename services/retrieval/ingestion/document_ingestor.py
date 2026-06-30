"""Real document ingestion pipeline for AARE-X.

Generalizes the demo ``seed_sample_data`` into a pipeline that reads real files
(PDF / Markdown / TXT) from a corpus directory, chunks them, and indexes every
chunk into all three retrieval stores by reusing their existing methods:

  - ``BM25Retriever.index_document(doc)``                (OpenSearch, persisted via volume)
  - ``VectorRetriever.index_document(doc_id, content, metadata)``   (FAISS, in-memory)
  - ``GraphRetriever.index_document_with_entities(doc, entities)``  (Neo4j, persisted)

Because FAISS and the graph/vector hydration stores live in memory, OpenSearch is
treated as the source of truth: ``rebuild_in_memory_from_bm25`` repopulates FAISS and
the graph on startup so ingested documents survive container restarts.
"""

import os
import re
import uuid
from datetime import datetime
from typing import List, Tuple, Dict, Any

from shared.utils.logging import get_logger

logger = get_logger("retrieval-ingestor")

SUPPORTED_EXTENSIONS = {".txt", ".md", ".markdown", ".pdf"}

# --- chunking ---------------------------------------------------------------

def chunk_text(text: str, chunk_size: int = 1000, overlap: int = 150) -> List[str]:
    """Split text into overlapping character windows on paragraph/sentence-ish
    boundaries. Deliberately dependency-free and good enough for RAG chunking."""
    text = re.sub(r"\r\n", "\n", text).strip()
    if not text:
        return []
    if len(text) <= chunk_size:
        return [text]

    chunks: List[str] = []
    start = 0
    n = len(text)
    while start < n:
        end = min(start + chunk_size, n)
        # Try to break on a paragraph or sentence boundary near the end of the window.
        if end < n:
            window = text[start:end]
            for sep in ("\n\n", "\n", ". ", " "):
                idx = window.rfind(sep)
                if idx > chunk_size * 0.5:
                    end = start + idx + len(sep)
                    break
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= n:
            break
        start = max(end - overlap, start + 1)
    return chunks


# --- file readers -----------------------------------------------------------

def _read_pdf(path: str) -> str:
    try:
        from pypdf import PdfReader
    except ImportError:
        logger.error("pypdf not installed; cannot read PDF", path=path)
        return ""
    try:
        reader = PdfReader(path)
        return "\n\n".join((page.extract_text() or "") for page in reader.pages)
    except Exception as e:
        logger.error("Failed to read PDF", path=path, error=str(e))
        return ""


def _read_text(path: str) -> str:
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()
    except Exception as e:
        logger.error("Failed to read text file", path=path, error=str(e))
        return ""


def read_file(path: str) -> str:
    ext = os.path.splitext(path)[1].lower()
    if ext == ".pdf":
        return _read_pdf(path)
    return _read_text(path)


# --- lightweight entity extraction for the graph store ----------------------

_STOPWORDS = {
    "The", "This", "That", "These", "Those", "A", "An", "And", "But", "Or",
    "For", "In", "On", "At", "To", "Of", "It", "Is", "Are", "Was", "Were",
    "We", "I", "You", "They", "He", "She", "If", "When", "While", "Then",
}


def extract_entities(text: str, max_entities: int = 12) -> List[Tuple[str, str]]:
    """Heuristic entity extraction: capitalized tokens / TitleCase phrases.

    Mirrors the approach used by the demo seeder. Swap for spaCy NER later
    (already a dependency in the query-intelligence service) for better quality.
    """
    candidates: Dict[str, int] = {}
    # Match sequences of Capitalized words (e.g. "Vector Database", "OAuth2").
    for match in re.finditer(r"\b([A-Z][A-Za-z0-9]+(?:\s+[A-Z][A-Za-z0-9]+){0,3})\b", text):
        phrase = match.group(1).strip()
        first = phrase.split()[0]
        if first in _STOPWORDS or len(phrase) < 3:
            continue
        candidates[phrase] = candidates.get(phrase, 0) + 1

    ranked = sorted(candidates.items(), key=lambda kv: kv[1], reverse=True)
    return [(name, "CONCEPT") for name, _ in ranked[:max_entities]]


# --- ingestion --------------------------------------------------------------

async def ingest_document(
    bm25_retriever,
    vector_retriever,
    graph_retriever,
    *,
    title: str,
    content: str,
    source: str = "ingested",
    domain: str = "user",
    doc_type: str = "document",
    chunk_size: int = 1000,
    overlap: int = 150,
) -> int:
    """Chunk a single document and index every chunk into all three stores.
    Returns the number of chunks indexed."""
    chunks = chunk_text(content, chunk_size=chunk_size, overlap=overlap)
    now = datetime.utcnow().isoformat()
    count = 0

    for i, chunk in enumerate(chunks):
        doc_id = str(uuid.uuid4())
        chunk_title = title if len(chunks) == 1 else f"{title} (part {i + 1}/{len(chunks)})"
        doc = {
            "doc_id": doc_id,
            "title": chunk_title,
            "content": chunk,
            "domain": domain,
            "source": source,
            "doc_type": doc_type,
            "created_at": now,
            "updated_at": now,
        }

        # 1. BM25 / OpenSearch (source of truth, persisted)
        await bm25_retriever.index_document(dict(doc))

        # 2. Vector / FAISS
        await vector_retriever.index_document(doc_id, chunk, {
            "title": chunk_title,
            "source": source,
            "domain": domain,
            "doc_type": doc_type,
        })

        # 3. Graph / Neo4j
        entities = extract_entities(chunk)
        await graph_retriever.index_document_with_entities(dict(doc), entities)
        count += 1

    logger.info("Ingested document", title=title, chunks=count)
    return count


async def ingest_corpus_directory(
    bm25_retriever,
    vector_retriever,
    graph_retriever,
    corpus_dir: str,
) -> Dict[str, Any]:
    """Walk a directory and ingest every supported file. Returns a summary."""
    if not corpus_dir or not os.path.isdir(corpus_dir):
        logger.warning("Corpus directory not found", corpus_dir=corpus_dir)
        return {"files": 0, "chunks": 0, "documents": []}

    total_chunks = 0
    documents: List[Dict[str, Any]] = []

    for root, _dirs, files in os.walk(corpus_dir):
        for fname in sorted(files):
            ext = os.path.splitext(fname)[1].lower()
            if ext not in SUPPORTED_EXTENSIONS:
                continue
            path = os.path.join(root, fname)
            content = read_file(path)
            if not content.strip():
                logger.warning("Skipping empty/unreadable file", path=path)
                continue
            chunks = await ingest_document(
                bm25_retriever, vector_retriever, graph_retriever,
                title=os.path.splitext(fname)[0],
                content=content,
                source=fname,
            )
            total_chunks += chunks
            documents.append({"file": fname, "chunks": chunks})

    logger.info("Corpus ingestion complete", files=len(documents), chunks=total_chunks)
    return {"files": len(documents), "chunks": total_chunks, "documents": documents}


async def rebuild_in_memory_from_bm25(bm25_retriever, vector_retriever, graph_retriever) -> int:
    """Repopulate the in-memory FAISS index and graph/vector hydration stores from
    OpenSearch (the persisted source of truth) on startup. Returns docs restored.

    FAISS and the vector/graph ``document_store`` dicts are in-memory only, so after a
    restart they would be empty even though OpenSearch still holds the documents. This
    pulls everything back so ingested data behaves as durable.
    """
    if not getattr(bm25_retriever, "connected", False) or bm25_retriever.client is None:
        return 0

    restored = 0
    try:
        # Scroll-free simple fetch: pull up to 10k chunks (plenty for a local setup).
        res = await bm25_retriever.client.search(
            index=bm25_retriever.index_name,
            body={"size": 10000, "query": {"match_all": {}}},
        )
        hits = res.get("hits", {}).get("hits", [])
        for hit in hits:
            src = hit["_source"]
            doc_id = src.get("doc_id") or hit["_id"]
            content = src.get("content", "")
            if not content:
                continue
            metadata = {
                "title": src.get("title", ""),
                "source": src.get("source", ""),
                "domain": src.get("domain", ""),
                "doc_type": src.get("doc_type", ""),
            }
            await vector_retriever.index_document(doc_id, content, metadata)
            await graph_retriever.index_document_with_entities(
                {**src, "doc_id": doc_id}, extract_entities(content)
            )
            restored += 1
        logger.info("Rebuilt in-memory indexes from OpenSearch", documents=restored)
    except Exception as e:
        logger.warning("Could not rebuild in-memory indexes from OpenSearch", error=str(e))
    return restored


async def opensearch_doc_count(bm25_retriever) -> int:
    """How many chunks are already indexed in OpenSearch (0 in mock mode)."""
    if not getattr(bm25_retriever, "connected", False) or bm25_retriever.client is None:
        return 0
    try:
        res = await bm25_retriever.client.count(index=bm25_retriever.index_name)
        return int(res.get("count", 0))
    except Exception:
        return 0
