"""initial schema

Revision ID: 001_initial_schema
Revises: 
Create Date: 2026-06-15 12:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '001_initial_schema'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Enable pgvector extension
    op.execute("CREATE EXTENSION IF NOT EXISTS vector;")

    # 1. Queries Table
    op.create_table(
        'queries',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('query_text', sa.Text(), nullable=False),
        sa.Column('query_type', sa.String(length=50), nullable=True),
        sa.Column('semantic_complexity', sa.Float(), nullable=True),
        sa.Column('retrieval_cost', sa.String(length=20), nullable=True),
        sa.Column('reasoning_depth', sa.Integer(), nullable=True),
        sa.Column('entities', postgresql.JSONB(astext_type=sa.Text()), server_default='[]', nullable=True),
        sa.Column('domains', postgresql.JSONB(astext_type=sa.Text()), server_default='[]', nullable=True),
        sa.Column('temporal_references', postgresql.JSONB(astext_type=sa.Text()), server_default='[]', nullable=True),
        sa.Column('token_budget', sa.Integer(), server_default='8000', nullable=True),
        sa.Column('latency_budget_ms', sa.Integer(), server_default='2000', nullable=True),
        sa.Column('user_id', sa.String(length=255), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_queries_user_id', 'queries', ['user_id'])
    op.create_index('ix_queries_created_at_desc', 'queries', [sa.text('created_at DESC')])
    op.create_index('ix_queries_query_type', 'queries', ['query_type'])

    # 2. Execution DAGs Table
    op.create_table(
        'execution_dags',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('query_id', sa.UUID(), nullable=False),
        sa.Column('dag_json', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('planner_strategy', sa.String(length=100), nullable=True),
        sa.Column('status', sa.String(length=20), server_default='pending', nullable=True),
        sa.Column('total_nodes', sa.Integer(), nullable=True),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.ForeignKeyConstraint(['query_id'], ['queries.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_execution_dags_query_id', 'execution_dags', ['query_id'])
    op.create_index('ix_execution_dags_status', 'execution_dags', ['status'])

    # 3. Retrieval Results Table
    op.create_table(
        'retrieval_results',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('query_id', sa.UUID(), nullable=False),
        sa.Column('retrieval_type', sa.String(length=20), nullable=True),
        sa.Column('documents', postgresql.JSONB(astext_type=sa.Text()), server_default='[]', nullable=False),
        sa.Column('total_candidates', sa.Integer(), nullable=True),
        sa.Column('latency_ms', sa.Float(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.ForeignKeyConstraint(['query_id'], ['queries.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_retrieval_results_query_id', 'retrieval_results', ['query_id'])

    # 4. Verification Logs Table
    op.create_table(
        'verification_logs',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('query_id', sa.UUID(), nullable=False),
        sa.Column('confidence_score', sa.Float(), nullable=True),
        sa.Column('source_agreement', sa.Float(), nullable=True),
        sa.Column('contradiction_detected', sa.Boolean(), server_default='false', nullable=True),
        sa.Column('retry_triggered', sa.Boolean(), server_default='false', nullable=True),
        sa.Column('retry_count', sa.Integer(), server_default='0', nullable=True),
        sa.Column('citations', postgresql.JSONB(astext_type=sa.Text()), server_default='[]', nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.ForeignKeyConstraint(['query_id'], ['queries.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )

    # 5. Execution Tasks Table
    op.create_table(
        'execution_tasks',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('dag_id', sa.UUID(), nullable=False),
        sa.Column('dag_node_id', sa.String(length=100), nullable=True),
        sa.Column('node_type', sa.String(length=50), nullable=True),
        sa.Column('status', sa.String(length=20), server_default='pending', nullable=True),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('latency_ms', sa.Float(), nullable=True),
        sa.Column('error_msg', sa.Text(), nullable=True),
        sa.Column('result_summary', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('worker_id', sa.String(length=100), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.ForeignKeyConstraint(['dag_id'], ['execution_dags.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_execution_tasks_dag_id', 'execution_tasks', ['dag_id'])
    op.create_index('ix_execution_tasks_status', 'execution_tasks', ['status'])

    # 6. Planner Decisions Table
    op.create_table(
        'planner_decisions',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('query_id', sa.UUID(), nullable=False),
        sa.Column('retrieval_strategies', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('reranking_enabled', sa.Boolean(), nullable=True),
        sa.Column('verification_enabled', sa.Boolean(), nullable=True),
        sa.Column('cache_hit', sa.Boolean(), nullable=True),
        sa.Column('token_allocation', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('cost_estimate', sa.Float(), nullable=True),
        sa.Column('latency_estimate_ms', sa.Float(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.ForeignKeyConstraint(['query_id'], ['queries.id']),
        sa.PrimaryKeyConstraint('id')
    )

    # 7. Document Embeddings Table
    op.create_table(
        'document_embeddings',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('doc_id', sa.String(), nullable=True),
        sa.Column('content', sa.Text(), nullable=True),
        # embedding (vector(768)) is added below via raw SQL — pgvector's type
        # isn't a stock SQLAlchemy type, so we add the column with the real type.
        # Dimension is 768 to match the Gemini embeddings (gemini-embedding-001,
        # outputDimensionality=768) used by the retrieval/query-intelligence services.
        sa.Column('metadata', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    # Add the pgvector column with its native type
    op.execute("ALTER TABLE document_embeddings ADD COLUMN embedding vector(768);")
    # Add IVFFlat index
    op.execute("CREATE INDEX ON document_embeddings USING ivfflat (embedding vector_cosine_ops) WITH (lists=100);")

    # 8. RL Model State Table
    op.create_table(
        'rl_model_state',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('arm_name', sa.String(), nullable=True),
        sa.Column('a_matrix', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('b_vector', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('sample_count', sa.Integer(), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )

    # 9. Audit Logs Table
    op.create_table(
        'audit_logs',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('user_id', sa.String(), nullable=True),
        sa.Column('action', sa.String(), nullable=True),
        sa.Column('resource_id', sa.String(), nullable=True),
        sa.Column('ip_address', sa.String(), nullable=True),
        sa.Column('metadata', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )


def downgrade() -> None:
    op.drop_table('audit_logs')
    op.drop_table('rl_model_state')
    op.drop_table('document_embeddings')
    op.drop_table('planner_decisions')
    op.drop_table('execution_tasks')
    op.drop_table('verification_logs')
    op.drop_table('retrieval_results')
    op.drop_table('execution_dags')
    op.drop_table('queries')
