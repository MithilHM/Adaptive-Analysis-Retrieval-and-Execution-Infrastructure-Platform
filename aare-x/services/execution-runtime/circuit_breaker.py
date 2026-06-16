import os
import time
import asyncio
from redis import Redis
from shared.utils.logging import get_logger

logger = get_logger("circuit-breaker")

class CircuitBreakerOpenError(Exception):
    def __init__(self, service_name: str, message: str = "Circuit breaker is open"):
        self.service_name = service_name
        self.message = f"{message} for service {service_name}"
        super().__init__(self.message)

class CircuitBreaker:
    def __init__(self, failure_threshold: int = 5, recovery_timeout: int = 30, window_secs: int = 60):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.window_secs = window_secs
        
        redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
        try:
            self.redis = Redis.from_url(redis_url, decode_responses=True)
            # test ping
            self.redis.ping()
            self.connected = True
            print("CircuitBreaker Redis connection established.")
        except Exception as e:
            logger.warning(f"Failed to connect Redis for CircuitBreaker: {e}. Running in local mock mode.")
            self.redis = None
            self.connected = False
            
        self._mock_state = {}

    def _get_state_keys(self, service_name: str):
        return (
            f"cb:{service_name}:state",
            f"cb:{service_name}:failures",
            f"cb:{service_name}:last_change"
        )

    def get_status(self, service_name: str) -> str:
        if not self.connected or not self.redis:
            m_state = self._mock_state.setdefault(service_name, {"state": "CLOSED", "failures": [], "last_state_change": 0.0})
            self._check_half_open_mock(service_name, m_state)
            return m_state["state"]

        state_key, failures_key, change_key = self._get_state_keys(service_name)
        try:
            state = self.redis.get(state_key) or "CLOSED"
            
            if state == "OPEN":
                last_change = float(self.redis.get(change_key) or 0.0)
                if time.time() - last_change > self.recovery_timeout:
                    self.redis.set(state_key, "HALF_OPEN")
                    self.redis.set(change_key, time.time())
                    state = "HALF_OPEN"
                    logger.info("Circuit breaker state changed to HALF_OPEN", service=service_name)
            return state
        except Exception as e:
            logger.warning(f"CircuitBreaker Redis status check failed: {e}. Falling back to mock state.")
            m_state = self._mock_state.setdefault(service_name, {"state": "CLOSED", "failures": [], "last_state_change": 0.0})
            self._check_half_open_mock(service_name, m_state)
            return m_state["state"]

    def _check_half_open_mock(self, service_name: str, m_state: dict):
        if m_state["state"] == "OPEN":
            if time.time() - m_state["last_state_change"] > self.recovery_timeout:
                m_state["state"] = "HALF_OPEN"
                m_state["last_state_change"] = time.time()
                logger.info("Mock circuit breaker state changed to HALF_OPEN", service=service_name)

    def record_success(self, service_name: str):
        logger.debug("Recording success for service", service=service_name)
        if not self.connected or not self.redis:
            m_state = self._mock_state.setdefault(service_name, {"state": "CLOSED", "failures": [], "last_state_change": 0.0})
            if m_state["state"] == "HALF_OPEN":
                m_state["state"] = "CLOSED"
                m_state["failures"] = []
                m_state["last_state_change"] = time.time()
                logger.info("Mock circuit breaker reset to CLOSED after success in HALF_OPEN", service=service_name)
            return

        state_key, failures_key, change_key = self._get_state_keys(service_name)
        try:
            state = self.redis.get(state_key) or "CLOSED"
            if state == "HALF_OPEN":
                self.redis.set(state_key, "CLOSED")
                self.redis.delete(failures_key)
                self.redis.set(change_key, time.time())
                logger.info("Circuit breaker reset to CLOSED after success in HALF_OPEN", service=service_name)
        except Exception as e:
            logger.warning(f"CircuitBreaker Redis record_success failed: {e}")

    def record_failure(self, service_name: str):
        logger.warning("Recording failure for service", service=service_name)
        now = time.time()
        
        if not self.connected or not self.redis:
            m_state = self._mock_state.setdefault(service_name, {"state": "CLOSED", "failures": [], "last_state_change": 0.0})
            m_state["failures"] = [f for f in m_state["failures"] if now - f < self.window_secs]
            m_state["failures"].append(now)
            
            if m_state["state"] == "HALF_OPEN" or len(m_state["failures"]) >= self.failure_threshold:
                m_state["state"] = "OPEN"
                m_state["last_state_change"] = now
                logger.error("Mock circuit breaker tripped to OPEN", service=service_name, failures=len(m_state["failures"]))
            return

        state_key, failures_key, change_key = self._get_state_keys(service_name)
        try:
            state = self.redis.get(state_key) or "CLOSED"
            
            pipe = self.redis.pipeline()
            pipe.zremrangebyscore(failures_key, 0, now - self.window_secs)
            pipe.zadd(failures_key, {str(now): now})
            pipe.zcard(failures_key)
            res = pipe.execute()
            failure_count = res[2]
            
            if state == "HALF_OPEN" or failure_count >= self.failure_threshold:
                self.redis.set(state_key, "OPEN")
                self.redis.set(change_key, now)
                logger.error("Circuit breaker tripped to OPEN", service=service_name, failures=failure_count)
        except Exception as e:
            logger.warning(f"CircuitBreaker Redis record_failure failed: {e}")

    async def call(self, service_name: str, func, *args, **kwargs):
        state = self.get_status(service_name)
        if state == "OPEN":
            raise CircuitBreakerOpenError(service_name)
            
        try:
            if asyncio.iscoroutinefunction(func):
                result = await func(*args, **kwargs)
            else:
                result = func(*args, **kwargs)
            
            self.record_success(service_name)
            return result
        except Exception as e:
            self.record_failure(service_name)
            raise e
