import math
import uuid
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
from shared.models.retrieval_models import RetrievalResult, RetrievedDocument, RetrievalType
from services.retrieval.retrievers.vector_retriever import VectorRetriever

class FreshnessScorer:
    @staticmethod
    def score(created_at: datetime, half_life_days: float = 7.0) -> float:
        # Calculate time difference in days
        now = datetime.now(timezone.utc)
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
            
        diff = now - created_at
        days_old = max(0.0, diff.total_seconds() / 86400.0)
        
        # Exponential decay: exp(-days_old * ln(2) / half_life)
        # Simplified: exp(-days_old / half_life_days)
        return float(math.exp(-days_old / half_life_days))

class TemporalRetriever:
    def __init__(self, vector_retriever: VectorRetriever):
        self.vector_retriever = vector_retriever

    async def retrieve(self, query: str, top_k: int = 5, recency_days: int = 30) -> RetrievalResult:
        query_id = uuid.uuid4()
        start_time = datetime.utcnow()

        # 1. Vector search top 50 candidates
        vector_res = await self.vector_retriever.retrieve(query, top_k=50)
        
        scored_docs = []
        for doc in vector_res.documents:
            # 2. Compute recency score
            if doc.timestamp:
                recency_score = FreshnessScorer.score(doc.timestamp, half_life_days=7.0)
            else:
                # Default penalty if timestamp is missing (e.g. 30 days old)
                recency_score = float(math.exp(-recency_days / 7.0))
                
            # 3. Final score = 0.6 * vector_sim + 0.4 * recency_score
            final_score = (0.6 * doc.score) + (0.4 * recency_score)
            
            # Update score and type
            doc.score = final_score
            doc.retrieval_type = RetrievalType.TEMPORAL
            
            scored_docs.append(doc)
            
        # 4. Sort and return top_k
        scored_docs.sort(key=lambda x: x.score, reverse=True)
        top_docs = scored_docs[:top_k]
        
        latency = (datetime.utcnow() - start_time).total_seconds() * 1000.0
        return RetrievalResult(
            query_id=query_id,
            retrieval_type=RetrievalType.TEMPORAL,
            documents=top_docs,
            latency_ms=latency,
            total_candidates=len(scored_docs)
        )

    async def retrieve_by_date_range(
        self, query: str, start_date: datetime, end_date: datetime, top_k: int = 5
    ) -> RetrievalResult:
        query_id = uuid.uuid4()
        start_time = datetime.utcnow()

        # Vector search candidates
        vector_res = await self.vector_retriever.retrieve(query, top_k=100)
        
        filtered_docs = []
        for doc in vector_res.documents:
            if doc.timestamp:
                ts = doc.timestamp
                if ts.tzinfo is not None:
                    ts = ts.replace(tzinfo=None)
                if start_date <= ts <= end_date:
                    doc.retrieval_type = RetrievalType.TEMPORAL
                    filtered_docs.append(doc)

        filtered_docs.sort(key=lambda x: x.score, reverse=True)
        top_docs = filtered_docs[:top_k]
        
        latency = (datetime.utcnow() - start_time).total_seconds() * 1000.0
        return RetrievalResult(
            query_id=query_id,
            retrieval_type=RetrievalType.TEMPORAL,
            documents=top_docs,
            latency_ms=latency,
            total_candidates=len(filtered_docs)
        )

    async def get_freshest_documents(self, domain: Optional[str] = None, limit: int = 10) -> List[RetrievedDocument]:
        # Sort documents in mock store by timestamp
        docs = []
        for doc_id, doc in self.vector_retriever.document_store.items():
            meta = doc.get("metadata", {})
            if domain and meta.get("domain") != domain:
                continue
                
            ts_str = doc.get("created_at")
            ts = datetime.fromisoformat(ts_str) if ts_str else datetime.utcnow()
            
            docs.append(RetrievedDocument(
                doc_id=doc_id,
                content=doc["content"],
                score=1.0, # Flat score for listing
                retrieval_type=RetrievalType.TEMPORAL,
                metadata={
                    "title": meta.get("title", ""),
                    "source": meta.get("source", ""),
                    "domain": meta.get("domain", ""),
                    "doc_type": meta.get("doc_type", "")
                },
                timestamp=ts
            ))
            
        docs.sort(key=lambda x: x.timestamp or datetime.min, reverse=True)
        return docs[:limit]
