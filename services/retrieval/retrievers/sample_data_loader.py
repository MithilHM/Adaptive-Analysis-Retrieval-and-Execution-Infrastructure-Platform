import uuid
from datetime import datetime, timedelta
from typing import List

# Simple static tech articles to index for testing/demo purposes
MOCK_ARTICLES = [
    {
        "title": "Introduction to Vector Databases",
        "content": "Vector databases store embeddings, which are numerical representations of data. They allow fast similarity searches on high-dimensional spaces using metrics like cosine similarity or L2 distance. Examples include Milvus, Pinecone, FAISS, and pgvector.",
        "domain": "tech",
        "source": "Wikipedia",
        "doc_type": "article"
    },
    {
        "title": "Distributed Key-Value Caches like Redis",
        "content": "Redis is an in-memory key-value database commonly used for caching. It supports data structures such as strings, hashes, lists, sets, sorted sets, and hyperloglogs. Redis offers high throughput and low sub-millisecond latencies.",
        "domain": "tech",
        "source": "Wikipedia",
        "doc_type": "documentation"
    },
    {
        "title": "SQL vs NoSQL Databases: Postgres and Neo4j",
        "content": "PostgreSQL is a powerful object-relational SQL database supporting JSONB columns and pgvector. Neo4j is a Graph NoSQL database that represents data as nodes and relationships, which is excellent for modeling complex entity links.",
        "domain": "tech",
        "source": "MDN",
        "doc_type": "article"
    },
    {
        "title": "Retrieval Augmented Generation (RAG) Systems",
        "content": "RAG is a technique to improve LLM generation by retrieving context documents from a vector or graph database. The prompt is augmented with relevant retrieved docs, forcing the model to cite specific references and reduce hallucination.",
        "domain": "tech",
        "source": "Google Research",
        "doc_type": "paper"
    },
    {
        "title": "Latest News in Artificial Intelligence (2026)",
        "content": "Recent developments in 2026 indicate massive progress in agentic workflows, multi-modal reasoning, and self-correcting retrieval-augmented generation. New context window extensions permit up to 1 million token budgets for reasoning.",
        "domain": "tech",
        "source": "TechCrunch",
        "doc_type": "news"
    }
]

async def seed_sample_data(bm25_retriever, vector_retriever, graph_retriever) -> int:
    """Seeds mock articles into BM25, Vector, and Graph stores."""
    count = 0
    now = datetime.utcnow()
    
    for idx, art in enumerate(MOCK_ARTICLES):
        doc_id = str(uuid.uuid4())
        
        # Create timestamps with slight variations for temporal testing (news is latest)
        if art["doc_type"] == "news":
            created_at = now
        else:
            created_at = now - timedelta(days=idx * 5)
            
        doc = {
            "doc_id": doc_id,
            "title": art["title"],
            "content": art["content"],
            "domain": art["domain"],
            "source": art["source"],
            "doc_type": art["doc_type"],
            "created_at": created_at.isoformat(),
            "updated_at": created_at.isoformat()
        }
        
        # Index to BM25
        await bm25_retriever.index_document(doc)
        
        # Index to Vector (this adds to FAISS index)
        await vector_retriever.index_document(doc_id, art["content"], {
            "title": art["title"],
            "source": art["source"],
            "domain": art["domain"],
            "doc_type": art["doc_type"]
        })
        
        # Index to Graph (extract mock entities)
        # E.g. Entity: Vector Databases, SQL, NoSQL, Redis, RAG
        mock_entities = []
        if "Vector" in art["content"]:
            mock_entities.append(("Vector Databases", "PRODUCT"))
        if "Redis" in art["content"]:
            mock_entities.append(("Redis", "PRODUCT"))
        if "Postgres" in art["content"]:
            mock_entities.append(("PostgreSQL", "PRODUCT"))
        if "Neo4j" in art["content"]:
            mock_entities.append(("Neo4j", "PRODUCT"))
        if "RAG" in art["content"]:
            mock_entities.append(("RAG", "TECHNIQUE"))
            
        await graph_retriever.index_document_with_entities(doc, mock_entities)
        count += 1
        
    return count
