from enum import Enum
from typing import Literal
from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict

class NodeType(str, Enum):
    RETRIEVE_BM25 = "RETRIEVE_BM25"
    RETRIEVE_VECTOR = "RETRIEVE_VECTOR"
    RETRIEVE_GRAPH = "RETRIEVE_GRAPH"
    RETRIEVE_TEMPORAL = "RETRIEVE_TEMPORAL"
    RERANK = "RERANK"
    VERIFY = "VERIFY"
    COMPRESS = "COMPRESS"
    GENERATE = "GENERATE"
    CACHE_CHECK = "CACHE_CHECK"
    CACHE_WRITE = "CACHE_WRITE"

class DAGNode(BaseModel):
    model_config = ConfigDict(use_enum_values=True)
    
    node_id: str
    node_type: NodeType
    dependencies: list[str] = Field(default_factory=list)
    config: dict = Field(default_factory=dict)
    status: Literal["pending", "running", "done", "failed"] = "pending"

class ExecutionDAG(BaseModel):
    model_config = ConfigDict(use_enum_values=True)
    
    dag_id: UUID
    query_id: UUID
    nodes: list[DAGNode]
    planner_strategy: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    status: Literal["pending", "running", "done", "failed"] = "pending"
