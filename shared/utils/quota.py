"""Per-provider free-tier quota budget (Phase 6 rate limiting).

Layer 3 of the rate-limiting stack: beyond per-user limits, we budget each *upstream*
provider so a burst can't burn the whole monthly/daily free-tier allowance (e.g. Gemini
free tier ~1,500 req/day). Backed by the app Redis (Upstash) via fixed-window counters
keyed per provider + UTC day and per minute.

Fail-open by design: if Redis is unreachable we ALLOW the call rather than break the demo
(the per-user limiter and circuit breaker still provide protection).
"""
import os
import time
from typing import Tuple, Dict, Any


def _int_env(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default


class ProviderQuota:
    def __init__(self, cache_client):
        # cache_client is a shared.utils.cache.CacheClient (exposes .client = redis.asyncio)
        self.cache = cache_client
        # (daily_cap, per_minute_cap); 0 disables that dimension.
        self.limits: Dict[str, Tuple[int, int]] = {
            "gemini_gen": (_int_env("GEMINI_DAILY_QUOTA", 1400), _int_env("GEMINI_RPM", 14)),
            "gemini_embed": (_int_env("GEMINI_EMBED_DAILY_QUOTA", 1400), _int_env("GEMINI_EMBED_RPM", 60)),
        }

    @staticmethod
    def _keys(provider: str, now: float) -> Tuple[str, str]:
        day = time.strftime("%Y%m%d", time.gmtime(now))
        minute = int(now // 60)
        return f"aarex:quota:{provider}:day:{day}", f"aarex:quota:{provider}:min:{minute}"

    async def allow(self, provider: str) -> Tuple[bool, Dict[str, Any]]:
        daily_cap, rpm_cap = self.limits.get(provider, (0, 0))
        if not daily_cap and not rpm_cap:
            return True, {"provider": provider, "uncapped": True}
        now = time.time()
        day_key, min_key = self._keys(provider, now)
        try:
            day_count = int(await self.cache.client.get(day_key) or 0)
            min_count = int(await self.cache.client.get(min_key) or 0)
        except Exception:
            # Fail-open: don't let a quota-store hiccup take down generation.
            return True, {"provider": provider, "degraded": "quota-store-unavailable"}

        reason = None
        if daily_cap and day_count >= daily_cap:
            reason = "daily_quota_exhausted"
        elif rpm_cap and min_count >= rpm_cap:
            reason = "rate_per_minute_exceeded"
        info = {
            "provider": provider,
            "day_used": day_count,
            "day_cap": daily_cap,
            "day_remaining": max(0, daily_cap - day_count) if daily_cap else None,
            "minute_used": min_count,
            "rpm_cap": rpm_cap,
            "reason": reason,
        }
        return (reason is None), info

    async def record(self, provider: str) -> None:
        if provider not in self.limits:
            return
        now = time.time()
        day_key, min_key = self._keys(provider, now)
        try:
            pipe = self.cache.client.pipeline()
            pipe.incr(day_key)
            pipe.expire(day_key, 90000)  # ~25h, covers the UTC day window
            pipe.incr(min_key)
            pipe.expire(min_key, 120)
            await pipe.execute()
        except Exception:
            pass  # fail-open

    async def status(self) -> Dict[str, Any]:
        """Snapshot of remaining budget for observability (e.g. a UI quota badge)."""
        out: Dict[str, Any] = {}
        now = time.time()
        for provider, (daily_cap, rpm_cap) in self.limits.items():
            day_key, min_key = self._keys(provider, now)
            try:
                day_count = int(await self.cache.client.get(day_key) or 0)
                min_count = int(await self.cache.client.get(min_key) or 0)
            except Exception:
                day_count, min_count = 0, 0
            out[provider] = {
                "day_used": day_count,
                "day_cap": daily_cap,
                "day_remaining": max(0, daily_cap - day_count) if daily_cap else None,
                "minute_used": min_count,
                "rpm_cap": rpm_cap,
            }
        return out
