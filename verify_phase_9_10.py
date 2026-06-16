import os
import sys
import sqlite3
import uuid
import datetime as dt

# Set database URL to sqlite in-memory before any imports
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///test_execution_temp.db"
os.environ["DEV_MODE"] = "true"

# Register UUID adapter for sqlite3
sqlite3.register_adapter(uuid.UUID, str)

# Patch sqlite3.connect to inject the PostgreSQL now() compatibility function
_original_connect = sqlite3.connect
def _patched_connect(*args, **kwargs):
    conn = _original_connect(*args, **kwargs)
    conn.create_function("now", 0, lambda: dt.datetime.utcnow().isoformat())
    return conn
sqlite3.connect = _patched_connect

import asyncio
import json
import yaml
import time

sys.path.append(os.path.abspath('aare-x'))
sys.path.append(os.path.abspath('aare-x/services/execution-runtime'))

print("--- 1. Testing imports from execution-runtime ---")
try:
    from celery_app import celery_app
    from dag_executor import DAGExecutor
    from circuit_breaker import CircuitBreaker, CircuitBreakerOpenError
    from dead_letter_handler import DeadLetterHandler
    from shared.models.dag_models import ExecutionDAG, DAGNode, NodeType
    from shared.models.query_models import QueryIntent, QueryType, QueryComplexity
    
    print("SUCCESS: All execution-runtime imports resolved successfully!")
except Exception as e:
    print(f"FAILED: Import error: {e}")
    sys.exit(1)

async def test_failure():
    raise ValueError("Service error")

async def test_success():
    return "ok"

async def run_async_tests():
    # Set up database schema
    from shared.db.connection import engine, Base
    import shared.db.models
    from sqlalchemy.ext.compiler import compiles
    from sqlalchemy.dialects.postgresql import JSONB

    # Clean up old database file if it exists
    if os.path.exists("test_execution_temp.db"):
        try:
            os.remove("test_execution_temp.db")
        except Exception:
            pass

    @compiles(JSONB, "sqlite")
    def compile_jsonb_sqlite(type_, compiler, **kw):
        return "JSON"

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    print("\n--- 2. Testing Circuit Breaker functionality ---")
    cb = CircuitBreaker(failure_threshold=3, recovery_timeout=1)

    # CLOSED -> OPEN
    for _ in range(3):
        try:
            # Run calls to trigger failure
            await cb.call("test-service", test_failure)
        except ValueError:
            pass
        except Exception as e:
            print(f"Unexpected error: {e}")

    # Next call should raise CircuitBreakerOpenError since failure_threshold is reached
    try:
        await cb.call("test-service", test_success)
        print("FAILED: Circuit breaker did not trip to OPEN!")
        sys.exit(1)
    except CircuitBreakerOpenError:
        print("SUCCESS: Circuit breaker tripped to OPEN on 3 failures!")

    # Wait for recovery timeout to pass
    time.sleep(1.2) # Let it shift to HALF_OPEN
    state = cb.get_status("test-service")
    print(f"  State after timeout: {state}")
    assert state == "HALF_OPEN"

    # Successful call in HALF_OPEN should reset to CLOSED
    res = await cb.call("test-service", test_success)
    assert res == "ok"
    state = cb.get_status("test-service")
    print(f"  State after success: {state}")
    assert state == "CLOSED"
    print("SUCCESS: Circuit breaker state transitions fully verified!")

    print("\n--- 3. Testing DAGExecutor level grouping ---")
    executor = DAGExecutor()

    # Build mock DAG
    nodes = [
        DAGNode(node_id="n_cache_check", node_type=NodeType.CACHE_CHECK, dependencies=[], config={}, status="pending"),
        DAGNode(node_id="n_retrieve_bm25", node_type=NodeType.RETRIEVE_BM25, dependencies=["n_cache_check"], config={}, status="pending"),
        DAGNode(node_id="n_retrieve_vector", node_type=NodeType.RETRIEVE_VECTOR, dependencies=["n_cache_check"], config={}, status="pending"),
        DAGNode(node_id="n_fusion", node_type=NodeType.RERANK, dependencies=["n_retrieve_bm25", "n_retrieve_vector"], config={}, status="pending"),
        DAGNode(node_id="n_compress", node_type=NodeType.COMPRESS, dependencies=["n_fusion"], config={}, status="pending"),
        DAGNode(node_id="n_generate", node_type=NodeType.GENERATE, dependencies=["n_compress"], config={}, status="pending"),
        DAGNode(node_id="n_cache_write", node_type=NodeType.CACHE_WRITE, dependencies=["n_compress"], config={}, status="pending")
    ]

    dag = ExecutionDAG(
        dag_id=uuid.uuid4(),
        query_id=uuid.uuid4(),
        nodes=nodes,
        planner_strategy="hybrid_retrieval",
        status="pending"
    )

    levels = executor._group_into_levels(dag)
    print(f"  Number of execution levels: {len(levels)}")
    for idx, lvl in enumerate(levels):
        print(f"    Level {idx}: {[n.node_id for n in lvl]}")

    assert len(levels) == 5
    print("SUCCESS: Topological grouping correct!")

    print("\n--- 4. Testing End-To-End In-Process DAG Execution ---")
    # Let's seed mock query in DB so that execution can query it
    from shared.db.connection import AsyncSessionLocal
    from sqlalchemy import text
    
    q_id = uuid.uuid4()
    dag_id = uuid.uuid4()
    
    async with AsyncSessionLocal() as session:
        # 1. Seed query
        await session.execute(
            text(
                """
                INSERT INTO queries (id, query_text, query_type, created_at)
                VALUES (:id, :query_text, 'FACTUAL', now())
                """
            ),
            {"id": q_id, "query_text": "What is the capital of Japan?"}
        )
        
        # 2. Seed execution DAG
        await session.execute(
            text(
                """
                INSERT INTO execution_dags (id, query_id, dag_json, planner_strategy, status, created_at)
                VALUES (:id, :query_id, '[]', 'hybrid_retrieval', 'PENDING', now())
                """
            ),
            {"id": dag_id, "query_id": q_id}
        )
        await session.commit()
        
    # Rebuild dag model pointing to database records
    nodes = [
        DAGNode(node_id="n_cache_check", node_type=NodeType.CACHE_CHECK, dependencies=[], config={}, status="pending"),
        DAGNode(node_id="n_retrieve_bm25", node_type=NodeType.RETRIEVE_BM25, dependencies=["n_cache_check"], config={}, status="pending"),
        DAGNode(node_id="n_fusion", node_type=NodeType.RERANK, dependencies=["n_retrieve_bm25"], config={}, status="pending"),
        DAGNode(node_id="n_compress", node_type=NodeType.COMPRESS, dependencies=["n_fusion"], config={}, status="pending"),
        DAGNode(node_id="n_generate", node_type=NodeType.GENERATE, dependencies=["n_compress"], config={}, status="pending")
    ]
    
    dag_obj = ExecutionDAG(
        dag_id=dag_id,
        query_id=q_id,
        nodes=nodes,
        planner_strategy="hybrid_retrieval",
        status="pending"
    )
    
    res = await executor.execute_dag(dag_obj)
    print(f"  DAG execution finished with status: {res['status']}")
    print(f"  Response content: '{res['response']}'")
    assert res["status"] == "SUCCESS"
    assert len(res["response"]) > 0

    # Retrieve status via get_dag_status
    status_res = await executor.get_dag_status(str(dag_id))
    print(f"  Live DAG Status checks: status={status_res['status']}, nodes_count={len(status_res['nodes'])}")
    assert status_res["status"] == "SUCCESS"
    assert len(status_res["nodes"]) == 5
    print("SUCCESS: In-process DAG execution fully verified!")

def run_sync_tests():
    print("\n--- 5. Validating Phase 10 Observability Configs ---")
    # 1. Check prometheus.yml
    p_path = "aare-x/infra/monitoring/prometheus.yml"
    assert os.path.exists(p_path)
    with open(p_path, "r") as f:
        p_cfg = yaml.safe_load(f)
    assert "scrape_configs" in p_cfg
    assert any(j["job_name"] == "redis-exporter" for j in p_cfg["scrape_configs"])
    assert any(j["job_name"] == "postgres-exporter" for j in p_cfg["scrape_configs"])
    print("  prometheus.yml verified successfully!")

    # 2. Check prometheus_rules.yml
    r_path = "aare-x/infra/monitoring/prometheus_rules.yml"
    assert os.path.exists(r_path)
    with open(r_path, "r") as f:
        r_cfg = yaml.safe_load(f)
    assert "groups" in r_cfg
    print("  prometheus_rules.yml verified successfully!")

    # 3. Check Grafana provisioning
    ds_path = "aare-x/infra/monitoring/grafana_provisioning/datasources/prometheus.yml"
    assert os.path.exists(ds_path)
    with open(ds_path, "r") as f:
        ds_cfg = yaml.safe_load(f)
    assert ds_cfg["datasources"][0]["url"] == "http://prometheus:9090"
    print("  Datasource provisioning verified successfully!")

    db_prov_path = "aare-x/infra/monitoring/grafana_provisioning/dashboards/dashboards.yml"
    assert os.path.exists(db_prov_path)
    with open(db_prov_path, "r") as f:
        db_prov_cfg = yaml.safe_load(f)
    assert db_prov_cfg["providers"][0]["options"]["path"] == "/etc/grafana/provisioning/dashboards/files"
    print("  Dashboard provider configuration verified successfully!")

    # 4. Check JSON dashboards
    for dname in ["runtime_analytics.json", "retrieval_quality.json", "cost_monitoring.json"]:
        dpath = f"aare-x/infra/monitoring/dashboards/{dname}"
        assert os.path.exists(dpath)
        with open(dpath, "r") as f:
            d_cfg = json.load(f)
        assert d_cfg["title"] is not None
        print(f"  Dashboard '{dname}' parsed correctly!")

    print("SUCCESS: Observability Stack configuration files are valid and complete!")

if __name__ == "__main__":
    try:
        asyncio.run(run_async_tests())
        run_sync_tests()
        print("\nSUCCESS: All Phase 9 and 10 verification checks passed!")
    finally:
        if os.path.exists("test_execution_temp.db"):
            for _ in range(5):
                try:
                    os.remove("test_execution_temp.db")
                    break
                except Exception:
                    time.sleep(0.2)
