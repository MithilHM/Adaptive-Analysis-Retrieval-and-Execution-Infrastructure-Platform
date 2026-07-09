import os
import threading
import asyncio
from contextlib import asynccontextmanager
from typing import Dict, Any
from fastapi import FastAPI, HTTPException, status, Request
from prometheus_fastapi_instrumentator import Instrumentator

from shared.models.dag_models import ExecutionDAG
from shared.utils.telemetry import setup_telemetry
from shared.utils.logging import configure_logging, get_logger
from shared.kafka.kafka_consumer import BaseKafkaConsumer
from dag_executor import DAGExecutor
from dead_letter_handler import DeadLetterHandler

configure_logging("execution-runtime")
logger = get_logger("execution-runtime-main")

dlq_handler = None
dlq_task = None
celery_thread = None
dag_consumer = None
dag_consumer_task = None


async def handle_dag_created(payload: dict):
    """Bridge: consume 'dag.created' from the planner and execute the DAG end-to-end."""
    data = payload.get("data", payload)
    try:
        dag = ExecutionDAG(**data)
    except Exception as e:
        logger.error("Could not parse dag.created payload", error=str(e))
        return
    logger.info("Executing DAG from dag.created event", dag_id=str(dag.dag_id), query_id=str(dag.query_id))
    try:
        await executor.execute_dag(dag)
    except Exception as e:
        logger.error("DAG execution failed", dag_id=str(dag.dag_id), error=str(e))

@asynccontextmanager
async def lifespan(app: FastAPI):
    global dlq_handler, dlq_task, celery_thread, dag_consumer, dag_consumer_task
    logger.info("Initializing Execution Runtime service...")
    setup_telemetry("execution-runtime")

    # Start DeadLetterHandler consumer
    dlq_handler = DeadLetterHandler()
    dlq_task = asyncio.create_task(dlq_handler.start())

    # Start dag.created consumer (planner -> execution bridge)
    dag_consumer = BaseKafkaConsumer(topic="dag.created", service_name="execution-runtime-dag")
    dag_consumer_task = asyncio.create_task(dag_consumer.start(handle_dag_created))
    
    # Start Celery worker in background thread (optional, run only if broker connects)
    try:
        # Check if Redis is connectable first
        import socket
        from urllib.parse import urlparse
        redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
        parsed = urlparse(redis_url)
        host = parsed.hostname or "localhost"
        port = parsed.port or 6379
        
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(1.0)
        s.connect((host, port))
        s.close()
        
        # Connection succeeded, start worker
        from celery_app import celery_app
        def start_worker():
            logger.info("Starting background Celery worker thread...")
            # Celery 5.x embedded-worker API. The old celery.bin.worker.worker(app=...)
            # was removed. Disable gossip/mingle/heartbeat (single embedded worker) and
            # signal handlers (we're not on the main thread).
            w = celery_app.Worker(
                loglevel="info",
                pool="threads",
                concurrency=4,
                without_gossip=True,
                without_mingle=True,
                without_heartbeat=True,
                install_signal_handlers=False,
            )
            w.start()
            
        celery_thread = threading.Thread(target=start_worker, daemon=True)
        celery_thread.start()
    except Exception as e:
        logger.warning(f"Redis not available or error checking connection. Skipping background Celery worker: {e}")
        
    yield
    
    logger.info("Shutting down Execution Runtime service...")
    if dlq_handler:
        dlq_handler.stop()
    if dlq_task:
        dlq_task.cancel()
        try:
            await dlq_task
        except asyncio.CancelledError:
            pass
    if dag_consumer:
        dag_consumer.stop()
    if dag_consumer_task:
        dag_consumer_task.cancel()
        try:
            await dag_consumer_task
        except asyncio.CancelledError:
            pass

    logger.info("Execution Runtime service shut down clean.")

app = FastAPI(
    title="AARE-X Execution Runtime Service",
    version="2.0.0",
    lifespan=lifespan
)

executor = DAGExecutor()

@app.post("/execute", response_model=Dict[str, Any])
@app.post("/api/v1/execute", response_model=Dict[str, Any])
async def execute_dag_pipeline(dag: dict):
    logger.info("Received DAG execution request", query_id=dag.get("query_id"))
    try:
        parsed_dag = ExecutionDAG(**dag)
        res = await executor.execute_dag(parsed_dag)
        return res
    except Exception as e:
        logger.error("Failed to execute DAG", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"DAG execution failed: {str(e)}"
        )

@app.get("/execution/{dag_id}", response_model=Dict[str, Any])
@app.get("/api/v1/execution/{dag_id}", response_model=Dict[str, Any])
async def get_execution_status(dag_id: str):
    logger.info("Received DAG status request", dag_id=dag_id)
    res = await executor.get_dag_status(dag_id)
    if "error" in res:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=res["error"]
        )
    return res

@app.get("/health", status_code=status.HTTP_200_OK)
@app.get("/api/v1/health", status_code=status.HTTP_200_OK)
def health_check():
    return {
        "status": "ok",
        "checks": {
            "executor_initialized": executor is not None,
            "dlq_active": dlq_handler is not None
        },
        "version": "2.0.0"
    }

Instrumentator().instrument(app).expose(app, endpoint="/metrics")
