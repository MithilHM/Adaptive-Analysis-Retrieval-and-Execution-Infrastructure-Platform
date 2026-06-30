from enum import Enum
from uuid import UUID
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, ConfigDict

class RetrievalType(str, Enum):
    BM25 = "BM25"
    VECTOR = "VECTOR"
    GRAPH = "GRAPH"
    TEMPORAL = "TEMPORAL"
    CACHE = "CACHE"

class RetrievedDocument(BaseModel):
    model_config = ConfigDict(use_enum_values=True)
    
    doc_id: str
    content: str
    score: float
    retrieval_type: RetrievalType
    metadata: dict = Field(default_factory=dict)
    timestamp: Optional[datetime] = None

class RetrievalResult(BaseModel):
    model_config = ConfigDict(use_enum_values=True)
    
    query_id: UUID
    retrieval_type: RetrievalType
    documents: list[RetrievedDocument]
    latency_ms: float
    total_candidates: int
