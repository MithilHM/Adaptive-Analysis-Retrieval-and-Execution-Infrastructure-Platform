from enum import Enum
from uuid import UUID
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, ConfigDict

class TaskStatus(str, Enum):
    PENDING = "PENDING"
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    RETRYING = "RETRYING"

class ExecutionTask(BaseModel):
    model_config = ConfigDict(use_enum_values=True)
    
    task_id: UUID
    dag_node_id: str
    status: TaskStatus = TaskStatus.PENDING
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_msg: Optional[str] = None
    result: Optional[dict] = None

class WorkerMetrics(BaseModel):
    worker_id: str
    queue_depth: int
    tasks_processed: int
    avg_latency_ms: float
