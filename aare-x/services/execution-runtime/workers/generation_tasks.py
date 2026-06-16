import os
import time
import asyncio
import datetime as dt
import uuid
import httpx
from celery_app import celery_app
from shared.db.connection import AsyncSessionLocal
from sqlalchemy import text
from shared.kafka.kafka_producer import SharedKafkaProducer
from shared.utils.logging import get_logger

logger = get_logger("generation-tasks")

from workers.retrieval_tasks import update_task_db, publish_task_completed

async def run_compression(task_id: str, query_id: str, query_text: str, query_type: str, documents: list, token_budget: int):
    start_time = dt.datetime.utcnow()
    await update_task_db(task_id, "RUNNING", start_time=start_time)
    
    compress_url = os.getenv("CONTEXT_OPTIMIZER_URL", "http://context-optimizer:8006")
    try:
        async with httpx.AsyncClient() as client:
            res = await client.post(
                f"{compress_url}/api/v1/optimize",
                json={
                    "query_id": query_id,
                    "query_text": query_text,
                    "query_type": query_type,
                    "documents": documents,
                    "token_budget": token_budget
                },
                timeout=5.0
            )
            res.raise_for_status()
            result = res.json()
    except Exception as e:
        logger.warning(f"HTTP call to context-optimizer failed: {e}. Falling back to direct mock.")
        # Local mock
        import sys
        sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "context-optimizer")))
        from shared.models.query_models import QueryType
        from shared.models.retrieval_models import RetrievedDocument
        from optimizer.chunk_selector import SmartChunkSelector
        from optimizer.context_compressor import ContextCompressor
        from optimizer.token_budget_allocator import TokenBudgetAllocator
        
        parsed_docs = [RetrievedDocument(**doc) for doc in documents]
        try:
            q_type = QueryType(query_type.upper())
        except ValueError:
            q_type = QueryType.FACTUAL
            
        selector = SmartChunkSelector()
        selected_docs = selector.select(parsed_docs, query_text, token_budget)
        
        compressor = ContextCompressor(embedder=selector.embedder)
        compressed_docs = compressor.compress(selected_docs, query_text, token_budget)
        
        allocation = TokenBudgetAllocator.allocate(token_budget, compressed_docs, q_type)
        
        orig_sum = sum(doc.metadata.get("compression", {}).get("original_tokens", 0) for doc in compressed_docs)
        comp_sum = sum(doc.metadata.get("compression", {}).get("compressed_tokens", 0) for doc in compressed_docs)
        savings_ratio = float(comp_sum / orig_sum) if orig_sum > 0 else 1.0
        
        result = {
            "optimized_documents": [d.model_dump() for d in allocation["allocated_documents"]],
            "token_allocation": {
                "context_tokens": allocation["context_tokens"],
                "instruction_tokens": allocation["instruction_tokens"],
                "output_tokens": allocation["output_tokens"],
                "per_doc_budget": allocation["per_doc_budget"]
            },
            "compression_stats": {
                "original_tokens": orig_sum,
                "compressed_tokens": comp_sum,
                "savings_ratio": round(savings_ratio, 4)
            }
        }

    end_time = dt.datetime.utcnow()
    await update_task_db(task_id, "SUCCESS", result_summary=result, start_time=start_time, end_time=end_time)
    await publish_task_completed(task_id, result)
    return result

async def run_generation(task_id: str, query_id: str, query_text: str, query_type: str, documents: list, token_allocation: dict, max_tokens: int):
    start_time = dt.datetime.utcnow()
    await update_task_db(task_id, "RUNNING", start_time=start_time)
    
    llm_url = os.getenv("LLM_GATEWAY_URL", "http://llm-gateway:8007")
    try:
        async with httpx.AsyncClient() as client:
            res = await client.post(
                f"{llm_url}/api/v1/generate",
                json={
                    "query_id": query_id,
                    "query_text": query_text,
                    "query_type": query_type,
                    "documents": documents,
                    "token_allocation": token_allocation,
                    "max_tokens": max_tokens
                },
                timeout=15.0
            )
            res.raise_for_status()
            result = res.json()
    except Exception as e:
        logger.warning(f"HTTP call to llm-gateway failed: {e}. Falling back to direct mock.")
        import sys
        sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "llm-gateway")))
        from shared.models.query_models import QueryType
        from gateway.prompt_builder import PromptBuilder
        from gateway.anthropic_client import AnthropicGateway
        
        try:
            q_type = QueryType(query_type.upper())
        except ValueError:
            q_type = QueryType.FACTUAL
            
        prompt = PromptBuilder.build_prompt(query_text, documents, q_type, token_allocation)
        gateway = AnthropicGateway()
        res_payload = await gateway.generate(prompt, max_tokens=max_tokens)
        
        import re
        citations = list(set(re.findall(r'\[Doc \d+\]', res_payload["content"])))
        result = {
            "response": res_payload["content"],
            "citations": citations,
            "usage": res_payload["usage"],
            "latency_ms": res_payload["latency_ms"]
        }

    end_time = dt.datetime.utcnow()
    await update_task_db(task_id, "SUCCESS", result_summary=result, start_time=start_time, end_time=end_time)
    await publish_task_completed(task_id, result)
    return result


@celery_app.task(queue="generation", bind=True, max_retries=2, default_retry_delay=2)
def execute_compression(self, task_payload: dict) -> dict:
    task_id = task_payload["task_id"]
    query_id = task_payload["query_id"]
    query_text = task_payload["query_text"]
    query_type = task_payload["query_type"]
    documents = task_payload["documents"]
    token_budget = task_payload.get("token_budget", 8000)
    try:
        return asyncio.run(run_compression(task_id, query_id, query_text, query_type, documents, token_budget))
    except Exception as exc:
        asyncio.run(update_task_db(task_id, "FAILED", error_msg=str(exc)))
        raise self.retry(exc=exc, countdown=2**self.request.retries)

@celery_app.task(queue="generation", bind=True, max_retries=2, default_retry_delay=2)
def execute_generation(self, task_payload: dict) -> dict:
    task_id = task_payload["task_id"]
    query_id = task_payload["query_id"]
    query_text = task_payload["query_text"]
    query_type = task_payload["query_type"]
    documents = task_payload["documents"]
    token_allocation = task_payload["token_allocation"]
    max_tokens = task_payload.get("max_tokens", 1500)
    try:
        return asyncio.run(run_generation(task_id, query_id, query_text, query_type, documents, token_allocation, max_tokens))
    except Exception as exc:
        asyncio.run(update_task_db(task_id, "FAILED", error_msg=str(exc)))
        raise self.retry(exc=exc, countdown=2**self.request.retries)
