import os
import sys
import uuid
import pytest
import sqlite3
import datetime as dt
import asyncio
from httpx import AsyncClient

# Inject mock sqlite URL and dev mode flag
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///test_integration.db"
os.environ["DEV_MODE"] = "true"
os.environ["JWT_SECRET_KEY"] = "supersecretkeythatisverysecureandlong12345!"

# Register UUID adapters
sqlite3.register_adapter(uuid.UUID, str)

_original_connect = sqlite3.connect
def _patched_connect(*args, **kwargs):
    conn = _original_connect(*args, **kwargs)
    conn.create_function("now", 0, lambda: dt.datetime.utcnow().isoformat())
    return conn
sqlite3.connect = _patched_connect

# Setup path resolvers
sys.path.append(os.path.abspath('services/api-gateway'))
sys.path.append(os.path.abspath('.'))

from main import app
from shared.db.connection import engine, Base
from auth.jwt import create_access_token

@pytest.fixture(scope="module")
def anyio_backend():
    return "asyncio"

@pytest.fixture(scope="module", autouse=True)
async def init_database():
    # Setup SQLite schema
    if os.path.exists("test_integration.db"):
        try:
            os.remove("test_integration.db")
        except Exception:
            pass
            
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        
    yield
    
    # Tear down
    if os.path.exists("test_integration.db"):
        for _ in range(5):
            try:
                os.remove("test_integration.db")
                break
            except Exception:
                await asyncio.sleep(0.2)

@pytest.mark.anyio
async def test_auth_token_generation():
    async with AsyncClient(app=app, base_url="http://test") as ac:
        res = await ac.post("/api/v1/auth/token", json={"username": "admin", "password": "admin"})
        assert res.status_code == 200
        data = res.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"

@pytest.mark.anyio
async def test_api_health_check():
    async with AsyncClient(app=app, base_url="http://test") as ac:
        res = await ac.get("/api/v1/health")
        assert res.status_code == 200
        data = res.json()
        assert "status" in data
        assert "checks" in data

@pytest.mark.anyio
async def test_query_submission_and_polling():
    # Generate dev auth token
    token = create_access_token("developer", "dev@aarex.io", ["DEVELOPER", "QUERY_SUBMIT", "QUERY_READ"])
    headers = {"Authorization": f"Bearer {token}"}
    
    async with AsyncClient(app=app, base_url="http://test") as ac:
        # Submit query
        query_payload = {
            "query_text": "Find overlapping user auth scopes in Cognito and OAuth2",
            "token_budget": 8000,
            "latency_budget_ms": 3000,
            "metadata": {"verification_enabled": True}
        }
        res = await ac.post("/api/v1/query", json=query_payload, headers=headers)
        assert res.status_code == 201
        submit_data = res.json()
        assert "query_id" in submit_data
        assert submit_data["status"] == "queued"
        
        q_id = submit_data["query_id"]
        
        # Test Execution status polling (will return 404 since Celery worker is not running in process, which is expected)
        status_res = await ac.get(f"/api/v1/execution/{q_id}", headers=headers)
        assert status_res.status_code in [200, 404]

        # Test SSE Stream connection
        async with ac.stream("GET", f"/api/v1/execution/{q_id}/stream", headers=headers) as response:
            assert response.status_code == 200
            
            # Read first line (should be data: connected)
            lines_iterator = response.iter_lines()
            first_line = await lines_iterator.__anext__()
            assert "data:" in first_line
