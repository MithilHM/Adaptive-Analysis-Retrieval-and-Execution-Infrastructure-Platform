import time
import uuid
from fastapi import Request, HTTPException, status
from shared.utils.cache import CacheClient
from auth.jwt import TokenData

class RateLimiter:
    def __init__(self, limit: int = 100, window_secs: int = 60):
        self.limit = limit
        self.window_secs = window_secs

    async def check_rate_limit(self, request: Request, token_data: TokenData) -> None:
        # We retrieve the shared CacheClient from request state
        cache: CacheClient = request.app.state.cache
        user_id = token_data.user_id
        key = f"aarex:rate_limit:{user_id}"
        
        now = time.time()
        clear_before = now - self.window_secs
        member_id = f"{now}:{uuid.uuid4()}"

        # Redis transaction pipeline for sliding window
        pipe = cache.client.pipeline()
        pipe.zremrangebyscore(key, 0, clear_before)
        pipe.zcard(key)
        pipe.zadd(key, {member_id: now})
        pipe.expire(key, self.window_secs + 10)
        
        res = await pipe.execute()
        current_count = res[1]

        if current_count >= self.limit:
            # Get the oldest timestamp in the current window to estimate retry after
            oldest = await cache.client.zrange(key, 0, 0, withscores=True)
            retry_after = 1
            if oldest:
                oldest_score = oldest[0][1]
                retry_after = max(1, int(self.window_secs - (now - oldest_score)))
                
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded",
                headers={"Retry-After": str(retry_after)}
            )
