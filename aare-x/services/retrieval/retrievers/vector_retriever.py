import os
import uuid
import threading
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple
import numpy as np
import faiss
from sentence_transformers import SentenceTransformer

from shared.models.retrieval_models import RetrievalResult, RetrievedDocument, RetrievalType

class EmbeddingModel:
    _instance: Optional['EmbeddingModel'] = None
    _lock = threading.Lock()

    def __new__(cls, *args, **kwargs):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(EmbeddingModel, cls).__new__(cls)
                cls._instance.model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
        return cls._instance

    def encode(self, texts: List[str], batch_size: int = 32) -> np.ndarray:
        return self.model.encode(texts, batch_size=batch_size, show_progress_bar=False)

    def encode_single(self, text: str) -> np.ndarray:
        # Check cache first (can layer redis check if passed, otherwise compute directly)
        return self.model.encode(text, show_progress_bar=False)

class FAISSIndex:
    def __init__(self, dimension: int = 384):
        self.dimension = dimension
        self.index = faiss.IndexFlatIP(dimension) # Inner product index
        self.doc_id_map: Dict[int, str] = {}
        self.position = 0
        self.lock = threading.Lock()

    def add_documents(self, docs: List[dict], embeddings: np.ndarray) -> None:
        with self.lock:
            # L2 normalize for cosine similarity
            faiss.normalize_L2(embeddings)
            self.index.add(embeddings)
            
            for idx, doc in enumerate(docs):
                pos = self.position + idx
                self.doc_id_map[pos] = doc["doc_id"]
            self.position += len(docs)

    def search(self, query_vector: np.ndarray, top_k: int) -> List[Tuple[str, float]]:
        # Ensure correct shape
        if len(query_vector.shape) == 1:
            query_vector = np.expand_dims(query_vector, axis=0)
            
        faiss.normalize_L2(query_vector)
        
        # Guard against searching empty index
        if self.index.ntotal == 0:
            return []
            
        top_k = min(top_k, self.index.ntotal)
        scores, indices = self.index.search(query_vector, top_k)
        
        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx in self.doc_id_map:
                results.append((self.doc_id_map[idx], float(score)))
        return results

    def save_index(self, path: str) -> None:
        with self.lock:
            faiss.write_index(self.index, f"{path}.index")
            import json
            with open(f"{path}.map", "w") as f:
                json.dump({str(k): v for k, v in self.doc_id_map.items()}, f)

    def load_index(self, path: str) -> None:
        with self.lock:
            if os.path.exists(f"{path}.index"):
                self.index = faiss.read_index(f"{path}.index")
                import json
                with open(f"{path}.map", "r") as f:
                    data = json.load(f)
                    self.doc_id_map = {int(k): v for k, v in data.items()}
                self.position = len(self.doc_id_map)

class VectorRetriever:
    def __init__(self, db_session=None, cache_client=None):
        self.db = db_session
        self.cache = cache_client
        self.embedder = EmbeddingModel()
        self.faiss_idx = FAISSIndex(dimension=384)
        self.document_store: Dict[str, dict] = {} # Mock fallback db

    async def setup(self) -> None:
        # In a full setup, this would load embeddings from pgvector/PostgreSQL.
        # For solo building sandbox, we initialize empty FAISS or load from file.
        pass

    async def index_document(self, doc_id: str, content: str, metadata: dict) -> None:
        doc = {
            "doc_id": doc_id,
            "content": content,
            "metadata": metadata,
            "created_at": datetime.utcnow().isoformat()
        }
        self.document_store[doc_id] = doc
        
        # 1. Encode
        emb = self.embedder.encode_single(content)
        
        # 2. Add to FAISS index
        self.faiss_idx.add_documents([doc], np.array([emb]))
        
        # 3. Cache embedding if Redis cache is present
        if self.cache:
            try:
                await self.cache.set_embedding(content, emb)
            except Exception as e:
                print(f"Redis cache set_embedding failed: {e}")

    async def retrieve(self, query: str, top_k: int = 10) -> RetrievalResult:
        query_id = uuid.uuid4()
        start_time = datetime.utcnow()
        
        # 1. Check Redis cache for query embedding
        emb = None
        if self.cache:
            try:
                emb = await self.cache.get_embedding(query)
            except Exception as e:
                print(f"Redis cache get_embedding failed: {e}")
                
        if emb is None:
            emb = self.embedder.encode_single(query)
            if self.cache:
                try:
                    await self.cache.set_embedding(query, emb)
                except Exception:
                    pass

        # 2. FAISS search
        search_hits = self.faiss_idx.search(emb, top_k)
        
        # 3. Hydrate
        docs = []
        for doc_id, score in search_hits:
            doc_data = self.document_store.get(doc_id)
            if doc_data:
                meta = doc_data.get("metadata", {})
                docs.append(RetrievedDocument(
                    doc_id=doc_id,
                    content=doc_data["content"],
                    score=score,
                    retrieval_type=RetrievalType.VECTOR,
                    metadata={
                        "title": meta.get("title", ""),
                        "source": meta.get("source", ""),
                        "domain": meta.get("domain", ""),
                        "doc_type": meta.get("doc_type", "")
                    },
                    timestamp=datetime.fromisoformat(doc_data["created_at"]) if "created_at" in doc_data else None
                ))

        latency = (datetime.utcnow() - start_time).total_seconds() * 1000.0
        return RetrievalResult(
            query_id=query_id,
            retrieval_type=RetrievalType.VECTOR,
            documents=docs,
            latency_ms=latency,
            total_candidates=self.faiss_idx.index.ntotal
        )

    async def retrieve_with_metadata_filter(
        self, query: str, top_k: int, domain: Optional[str] = None, doc_type: Optional[str] = None
    ) -> RetrievalResult:
        # Run standard retrieve first, then apply filter on metadata
        res = await self.retrieve(query, top_k=top_k * 2) # Retrieve more to compensate for filtering
        
        filtered_docs = []
        for doc in res.documents:
            if domain and doc.metadata.get("domain") != domain:
                continue
            if doc_type and doc.metadata.get("doc_type") != doc_type:
                continue
            filtered_docs.append(doc)
            
        res.documents = filtered_docs[:top_k]
        return res
