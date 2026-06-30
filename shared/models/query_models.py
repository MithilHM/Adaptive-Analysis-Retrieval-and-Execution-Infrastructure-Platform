from enum import Enum
from typing import Literal, Optional
from uuid import UUID
from pydantic import BaseModel, Field, ConfigDict

class QueryType(str, Enum):
    FACTUAL = "FACTUAL"
    COMPARATIVE = "COMPARATIVE"
    RESEARCH = "RESEARCH"
    SUMMARIZATION = "SUMMARIZATION"
    ANALYTICAL = "ANALYTICAL"
    MULTI_HOP = "MULTI_HOP"
    TEMPORAL = "TEMPORAL"
    CODE = "CODE"

class QueryComplexity(BaseModel):
    model_config = ConfigDict(frozen=True)
    
    semantic_complexity: float = Field(..., ge=0.0, le=1.0)
    retrieval_cost: Literal["low", "medium", "high"]
    reasoning_depth: int = Field(..., ge=1, le=5)

class QueryRequest(BaseModel):
    query_text: str
    # Identity comes from the JWT (token_data.user_id) at the gateway; the client
    # doesn't send it. Optional so submissions without a body user_id validate.
    user_id: Optional[str] = None
    token_budget: int = 8000
    latency_budget_ms: int = 2000
    metadata: dict = Field(default_factory=dict)

class QueryIntent(BaseModel):
    query_id: UUID
    original_text: str
    classified_type: QueryType
    complexity: QueryComplexity
    entities: list[str] = Field(default_factory=list)
    domains: list[str] = Field(default_factory=list)
    temporal_references: list[str] = Field(default_factory=list)
