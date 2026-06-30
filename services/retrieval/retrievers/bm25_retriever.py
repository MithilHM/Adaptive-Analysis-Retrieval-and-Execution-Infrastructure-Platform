import os
import uuid
from datetime import datetime
from typing import Dict, Any, List, Optional
from opensearchpy import AsyncOpenSearch
from opensearchpy.helpers import async_bulk

from shared.models.retrieval_models import RetrievalResult, RetrievedDocument, RetrievalType

class BM25Retriever:
    def __init__(self, opensearch_url: Optional[str] = None):
        url = opensearch_url or os.getenv("OPENSEARCH_URL", "http://opensearch:9200")
        try:
            self.client = AsyncOpenSearch(
                hosts=[url],
                http_compress=True,
                use_ssl=False,
                verify_certs=False,
                ssl_show_warn=False
            )
            self.connected = True
        except Exception as e:
            print(f"OpenSearch connection failed: {e}. Operating in mock mode.")
            self.client = None
            self.connected = False

        self.index_name = "aarex_documents"
        self.mock_documents = [] # Fallback mock database

    async def setup_index(self) -> None:
        if not self.connected:
            return
            
        try:
            exists = await self.client.indices.exists(index=self.index_name)
            if not exists:
                settings = {
                    "settings": {
                        "index": {
                            "number_of_shards": 1,
                            "number_of_replicas": 0,
                            "similarity": {
                                "default": {
                                    "type": "BM25",
                                    "k1": 1.5,
                                    "b": 0.75
                                }
                            }
                        }
                    },
                    "mappings": {
                        "properties": {
                            "doc_id": {"type": "keyword"},
                            "content": {"type": "text", "analyzer": "english"},
                            "title": {"type": "text"},
                            "source": {"type": "keyword"},
                            "domain": {"type": "keyword"},
                            "doc_type": {"type": "keyword"},
                            "created_at": {"type": "date"},
                            "updated_at": {"type": "date"}
                        }
                    }
                }
                await self.client.indices.create(index=self.index_name, body=settings)
                print(f"Created OpenSearch index '{self.index_name}' successfully.")
        except Exception as e:
            print(f"Failed to create OpenSearch index: {e}. Switching to mock mode.")
            self.connected = False

    async def index_document(self, doc: dict) -> str:
        doc_id = doc.get("doc_id", str(uuid.uuid4()))
        doc["doc_id"] = doc_id
        if "created_at" not in doc:
            doc["created_at"] = datetime.utcnow().isoformat()
        if "updated_at" not in doc:
            doc["updated_at"] = datetime.utcnow().isoformat()

        if self.connected:
            try:
                await self.client.index(
                    index=self.index_name,
                    body=doc,
                    id=doc_id,
                    refresh=True
                )
                return doc_id
            except Exception as e:
                print(f"OpenSearch index failed: {e}. Falling back to mock store.")
                
        # Mock store fallback
        self.mock_documents = [d for d in self.mock_documents if d.get("doc_id") != doc_id]
        self.mock_documents.append(doc)
        return doc_id

    async def bulk_index(self, docs: List[dict]) -> dict:
        prepared_docs = []
        for doc in docs:
            doc_id = doc.get("doc_id", str(uuid.uuid4()))
            doc["doc_id"] = doc_id
            if "created_at" not in doc:
                doc["created_at"] = datetime.utcnow().isoformat()
            if "updated_at" not in doc:
                doc["updated_at"] = datetime.utcnow().isoformat()
            prepared_docs.append(doc)

        if self.connected:
            try:
                actions = [
                    {
                        "_index": self.index_name,
                        "_id": d["doc_id"],
                        "_source": d
                    }
                    for d in prepared_docs
                ]
                success, errors = await async_bulk(self.client, actions)
                return {"success_count": success, "errors": errors}
            except Exception as e:
                print(f"OpenSearch bulk index failed: {e}. Falling back to mock store.")

        # Mock store fallback
        for doc in prepared_docs:
            self.mock_documents = [d for d in self.mock_documents if d.get("doc_id") != doc["doc_id"]]
            self.mock_documents.append(doc)
        return {"success_count": len(prepared_docs), "errors": []}

    async def retrieve(self, query: str, top_k: int = 10, filters: Optional[dict] = None) -> RetrievalResult:
        query_id = uuid.uuid4()
        start_time = datetime.utcnow()

        if self.connected:
            try:
                must_clauses = [
                    {
                        "multi_match": {
                            "query": query,
                            "fields": ["content^1.5", "title^2.0"]
                        }
                    }
                ]
                
                # Apply optional filters
                if filters:
                    for k, v in filters.items():
                        must_clauses.append({"term": {k: v}})

                body = {
                    "size": top_k,
                    "query": {
                        "bool": {
                            "must": must_clauses
                        }
                    }
                }
                
                res = await self.client.search(index=self.index_name, body=body)
                hits = res["hits"]["hits"]
                total_candidates = res["hits"]["total"]["value"]
                
                docs = []
                for hit in hits:
                    source = hit["_source"]
                    docs.append(RetrievedDocument(
                        doc_id=source["doc_id"],
                        content=source["content"],
                        score=float(hit["_score"]),
                        retrieval_type=RetrievalType.BM25,
                        metadata={
                            "title": source.get("title", ""),
                            "source": source.get("source", ""),
                            "domain": source.get("domain", ""),
                            "doc_type": source.get("doc_type", "")
                        },
                        timestamp=datetime.fromisoformat(source["created_at"]) if "created_at" in source else None
                    ))
                    
                latency = (datetime.utcnow() - start_time).total_seconds() * 1000.0
                return RetrievalResult(
                    query_id=query_id,
                    retrieval_type=RetrievalType.BM25,
                    documents=docs,
                    latency_ms=latency,
                    total_candidates=total_candidates
                )
            except Exception as e:
                print(f"OpenSearch search query failed: {e}. Falling back to mock search.")

        # MOCK SEARCH LOGIC
        # Simple token keyword matching logic
        query_words = set(query.lower().split())
        matched_docs = []
        for d in self.mock_documents:
            content_words = set(d["content"].lower().split())
            title_words = set(d["title"].lower().split())
            
            # Simple keyword score
            intersect = query_words.intersection(content_words)
            title_intersect = query_words.intersection(title_words)
            
            score = (len(intersect) * 1.0) + (len(title_intersect) * 2.0)
            if score > 0:
                matched_docs.append((d, score))
                
        # Sort descending
        matched_docs.sort(key=lambda x: x[1], reverse=True)
        top_hits = matched_docs[:top_k]
        
        docs = []
        for d, score in top_hits:
            docs.append(RetrievedDocument(
                doc_id=d["doc_id"],
                content=d["content"],
                score=score,
                retrieval_type=RetrievalType.BM25,
                metadata={
                    "title": d.get("title", ""),
                    "source": d.get("source", ""),
                    "domain": d.get("domain", ""),
                    "doc_type": d.get("doc_type", "")
                },
                timestamp=datetime.fromisoformat(d["created_at"]) if "created_at" in d else None
            ))

        latency = (datetime.utcnow() - start_time).total_seconds() * 1000.0
        return RetrievalResult(
            query_id=query_id,
            retrieval_type=RetrievalType.BM25,
            documents=docs,
            latency_ms=latency,
            total_candidates=len(matched_docs)
        )

    async def retrieve_with_highlighting(self, query: str, top_k: int) -> List[dict]:
        # Minimal wrapper for highlight extraction
        res = await self.retrieve(query, top_k)
        return [{"doc_id": doc.doc_id, "content": doc.content, "score": doc.score} for doc in res.documents]

    async def delete_document(self, doc_id: str) -> bool:
        if self.connected:
            try:
                await self.client.delete(index=self.index_name, id=doc_id)
                return True
            except Exception as e:
                print(f"OpenSearch delete failed: {e}")
                
        # Mock store deletion
        initial_len = len(self.mock_documents)
        self.mock_documents = [d for d in self.mock_documents if d.get("doc_id") != doc_id]
        return len(self.mock_documents) < initial_len

    async def close(self):
        if self.client:
            await self.client.close()
