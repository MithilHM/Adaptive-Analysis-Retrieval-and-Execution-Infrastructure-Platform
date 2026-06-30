import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, Boolean, Text, DateTime, ForeignKey, UUID, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from shared.db.connection import Base

class Query(Base):
    __tablename__ = 'queries'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    query_text = Column(Text, nullable=False)
    query_type = Column(String(50), nullable=True)
    semantic_complexity = Column(Float, nullable=True)
    retrieval_cost = Column(String(20), nullable=True)
    reasoning_depth = Column(Integer, nullable=True)
    entities = Column(JSONB, server_default='[]', nullable=True)
    domains = Column(JSONB, server_default='[]', nullable=True)
    temporal_references = Column(JSONB, server_default='[]', nullable=True)
    token_budget = Column(Integer, server_default='8000', nullable=True)
    latency_budget_ms = Column(Integer, server_default='2000', nullable=True)
    user_id = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=True)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), nullable=True)

    dags = relationship("DBExecutionDAG", back_populates="query", cascade="all, delete-orphan")

class DBExecutionDAG(Base):
    __tablename__ = 'execution_dags'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    query_id = Column(UUID(as_uuid=True), ForeignKey('queries.id', ondelete='CASCADE'), nullable=False)
    dag_json = Column(JSONB, nullable=False)
    planner_strategy = Column(String(100), nullable=True)
    status = Column(String(20), server_default='pending', nullable=True)
    total_nodes = Column(Integer, nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=True)

    query = relationship("Query", back_populates="dags")
    tasks = relationship("DBExecutionTask", back_populates="dag", cascade="all, delete-orphan")

class DBExecutionTask(Base):
    __tablename__ = 'execution_tasks'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    dag_id = Column(UUID(as_uuid=True), ForeignKey('execution_dags.id', ondelete='CASCADE'), nullable=False)
    dag_node_id = Column(String(100), nullable=True)
    node_type = Column(String(50), nullable=True)
    status = Column(String(20), server_default='pending', nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    latency_ms = Column(Float, nullable=True)
    error_msg = Column(Text, nullable=True)
    result_summary = Column(JSONB, nullable=True)
    worker_id = Column(String(100), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=True)

    dag = relationship("DBExecutionDAG", back_populates="tasks")

class DBPlannerDecision(Base):
    __tablename__ = 'planner_decisions'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    query_id = Column(UUID(as_uuid=True), ForeignKey('queries.id'), nullable=False)
    retrieval_strategies = Column(JSONB, nullable=True)
    reranking_enabled = Column(Boolean, nullable=True)
    verification_enabled = Column(Boolean, nullable=True)
    cache_hit = Column(Boolean, nullable=True)
    token_allocation = Column(JSONB, nullable=True)
    cost_estimate = Column(Float, nullable=True)
    latency_estimate_ms = Column(Float, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=True)
