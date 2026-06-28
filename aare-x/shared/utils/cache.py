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
from shared.utils.embeddings import EMBED_DIM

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
        # App-level cache / rate-limit counters prefer CACHE_REDIS_URL (e.g. Upstash);
        # falls back to REDIS_URL (the local broker) so out-of-box runs stay all-local.
        # The Celery broker deliberately uses REDIS_URL directly (not this client) to
        # keep its high-frequency polling off the metered managed Redis.
        url = redis_url or os.getenv("CACHE_REDIS_URL") or os.getenv("REDIS_URL", "redis://redis:6379/0")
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

    async def create_semantic_index(self):
        try:
            from redis.commands.search.field import VectorField, TextField
            from redis.commands.search.indexDefinition import IndexDefinition, IndexType
            schema = (
                TextField("query_text"),
                TextField("dag_result"),
                VectorField("embedding", "FLAT", {"TYPE": "FLOAT32", "DIM": EMBED_DIM, "DISTANCE_METRIC": "COSINE"}),
            )
            await self.client.ft("idx:semantic_queries").create_index(
                schema, definition=IndexDefinition(prefix=["aarex:semantic:"], index_type=IndexType.HASH)
            )
        except Exception:
            # Index might already exist
            pass

    async def get_semantic_cache(self, embedding: np.ndarray, threshold: float = 0.95) -> Optional[dict]:
        try:
            from redis.commands.search.query import Query
            query = (
                Query("*=>[KNN 1 @embedding $vec AS score]")
                .sort_by("score")
                .return_fields("query_text", "dag_result", "score")
                .dialect(2)
            )
            res = await self.client.ft("idx:semantic_queries").search(
                query, query_params={"vec": embedding.astype(np.float32).tobytes()}
            )
            if res.docs:
                score = float(res.docs[0].score)
                # Redis COSINE distance is 1 - cosine_similarity. So threshold 0.95 means distance <= 0.05
                if score <= (1.0 - threshold):
                    self.metrics.total_hits += 1
                    return orjson.loads(res.docs[0].dag_result)
        except Exception as e:
            pass
        self.metrics.total_misses += 1
        return None

    async def set_semantic_cache(self, query_id: str, query_text: str, embedding: np.ndarray, dag_result: dict) -> None:
        key = f"aarex:semantic:{query_id}"
        mapping = {
            "query_text": query_text,
            "dag_result": orjson.dumps(dag_result),
            "embedding": embedding.astype(np.float32).tobytes()
        }
        await self.client.hset(key, mapping=mapping)
        # Random jitter to prevent cache stampedes (e.g. 1 hour TTL +- 5 mins)
        import random
        ttl = 3600 + random.randint(-300, 300)
        await self.client.expire(key, ttl)
