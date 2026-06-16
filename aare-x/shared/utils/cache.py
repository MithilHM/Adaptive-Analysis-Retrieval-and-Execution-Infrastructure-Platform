import os
import hashlib
import io
from typing import Optional, List, Tuple
from dataclasses import dataclass
import orjson
import redis.asyncio as redis
import numpy as np

from shared.models.query_models import QueryIntent
from shared.models.retrieval_models import RetrievedDocument

@dataclass
class CacheMetrics:
    total_hits: int = 0
    total_misses: int = 0

    @property
    def hit_rate(self) -> float:
        total = self.total_hits + self.total_misses
        return self.total_hits / total if total > 0 else 0.0

    @property
    def miss_rate(self) -> float:
        total = self.total_hits + self.total_misses
        return self.total_misses / total if total > 0 else 0.0

class CacheClient:
    def __init__(self, redis_url: Optional[str] = None):
        url = redis_url or os.getenv("REDIS_URL", "redis://redis:6379/0")
        self.pool = redis.ConnectionPool.from_url(url, max_connections=20)
        self.client = redis.Redis(connection_pool=self.pool)
        self.metrics = CacheMetrics()

    async def close(self):
        await self.client.close()
        await self.pool.disconnect()

    def _hash_text(self, text: str) -> str:
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    async def get_query_cache(self, query_text: str) -> Optional[QueryIntent]:
        sha = self._hash_text(query_text)
        key = f"aarex:query:{sha}"
        data = await self.client.get(key)
        if data:
            self.metrics.total_hits += 1
            # Deserialize using orjson and load into QueryIntent model
            intent_dict = orjson.loads(data)
            return QueryIntent(**intent_dict)
        self.metrics.total_misses += 1
        return None

    async def set_query_cache(self, query_text: str, intent: QueryIntent) -> None:
        sha = self._hash_text(query_text)
        key = f"aarex:query:{sha}"
        data = orjson.dumps(intent.model_dump())
        await self.client.set(key, data, ex=3600)

    async def get_retrieval_cache(self, query_id: str, retrieval_type: str) -> Optional[List[RetrievedDocument]]:
        # Using a hash of query_id + retrieval_type
        val_hash = self._hash_text(f"{query_id}:{retrieval_type}")
        key = f"aarex:retrieval:{val_hash}"
        data = await self.client.get(key)
        if data:
            self.metrics.total_hits += 1
            docs_list = orjson.loads(data)
            return [RetrievedDocument(**doc) for doc in docs_list]
        self.metrics.total_misses += 1
        return None

    async def set_retrieval_cache(self, query_id: str, retrieval_type: str, docs: List[RetrievedDocument]) -> None:
        val_hash = self._hash_text(f"{query_id}:{retrieval_type}")
        key = f"aarex:retrieval:{val_hash}"
        data = orjson.dumps([doc.model_dump() for doc in docs])
        await self.client.set(key, data, ex=1800)

    async def get_embedding(self, text: str) -> Optional[np.ndarray]:
        sha = self._hash_text(text)
        key = f"aarex:embedding:{sha}"
        data = await self.client.get(key)
        if data:
            self.metrics.total_hits += 1
            buffer = io.BytesIO(data)
            return np.load(buffer)
        self.metrics.total_misses += 1
        return None

    async def set_embedding(self, text: str, embedding: np.ndarray) -> None:
        sha = self._hash_text(text)
        key = f"aarex:embedding:{sha}"
        buffer = io.BytesIO()
        np.save(buffer, embedding)
        await self.client.set(key, buffer.getvalue(), ex=86400)

    async def check_rate_limit(self, user_id: str, limit: int = 100) -> Tuple[bool, int]:
        key = f"aarex:rate_limit:{user_id}"
        # Multi exec pipeline for transaction
        pipe = self.client.pipeline()
        pipe.incr(key)
        pipe.expire(key, 60, nx=True)
        res = await pipe.execute()
        current_count = res[0]
        return current_count <= limit, current_count

    async def get_dag_state(self, dag_id: str) -> Optional[dict]:
        key = f"aarex:execution:{dag_id}"
        data = await self.client.get(key)
        if data:
            self.metrics.total_hits += 1
            return orjson.loads(data)
        self.metrics.total_misses += 1
        return None

    async def update_dag_state(self, dag_id: str, state: dict) -> None:
        key = f"aarex:execution:{dag_id}"
        data = orjson.dumps(state)
        await self.client.set(key, data, ex=600)

    async def invalidate_pattern(self, pattern: str) -> int:
        keys = []
        async for key in self.client.scan_iter(match=pattern):
            keys.append(key)
        if keys:
            return await self.client.delete(*keys)
        return 0
