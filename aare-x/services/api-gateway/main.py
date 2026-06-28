import os
import time
import uuid
from contextlib import asynccontextmanager
from typing import Dict, Any
from fastapi import FastAPI, Request, Response, status, HTTPException
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from prometheus_fastapi_instrumentator import Instrumentator
from sqlalchemy.future import select

from shared.db.connection import engine
from shared.utils.telemetry import setup_telemetry
from shared.utils.cache import CacheClient
from shared.utils.logging import configure_logging, get_logger, set_request_context, clear_request_context
from shared.kafka.kafka_producer import SharedKafkaProducer
from routers.query_router import router as query_router
from auth.jwt import create_access_token

# Configure structured logging
configure_logging("api-gateway")
logger = get_logger("api-gateway-main")

@asynccontextmanager
async def lifespan(app: FastAPI):
    # --- Startup ---
    logger.info("Initializing API Gateway lifecycle...")
    
    # 1. Setup OpenTelemetry telemetry
    setup_telemetry("api-gateway")
    
    # 2. Setup Redis Cache
    cache = CacheClient()
    app.state.cache = cache
    
    # 3. Setup Kafka Producer
    kafka_producer = SharedKafkaProducer()
    app.state.kafka_producer = kafka_producer
    
    logger.info("API Gateway lifecycle initialized successfully.")
    yield
    
    # --- Shutdown ---
    logger.info("Shutting down API Gateway lifecycle...")
    await cache.close()
    kafka_producer.close()
    logger.info("API Gateway components shut down clean.")

app = FastAPI(
    title="AARE-X API Gateway",
    version="2.0.0",
    lifespan=lifespan
)

# CORS Middleware
origins = ["*"]  # In production, restrict this to trusted frontend domains
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# GZip Middleware
app.add_middleware(GZipMiddleware, minimum_size=1000)

# Load Shedding Middleware
@app.middleware("http")
async def load_shedding_middleware(request: Request, call_next):
    # In a real system, we'd check Celery queue depths via Redis.
    # For demonstration, we'll check a simple Redis counter for active requests.
    try:
        cache = getattr(request.app.state, 'cache', None)
        if cache and cache.client:
            active_requests = await cache.client.incr("aarex:active_requests")
            
            # Shed load if more than 500 concurrent requests are active
            if active_requests > 500:
                await cache.client.decr("aarex:active_requests")
                return JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    content={"detail": "Service overloaded. Please try again later."},
                    headers={"Retry-After": "5"}
                )
            
            response = await call_next(request)
            await cache.client.decr("aarex:active_requests")
            return response
    except Exception:
        # Failsafe if Redis drops, don't crash the request
        try:
            if getattr(request.app.state, 'cache', None):
                await request.app.state.cache.client.decr("aarex:active_requests")
        except Exception:
            pass
            
    return await call_next(request)

# Request ID & Structured Logging Middleware
@app.middleware("http")
async def logging_and_request_id_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    request.state.request_id = request_id

    # Extract user identity from token if present for logging context
    user_id = "anonymous"
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        try:
            from jose import jwt
            from auth.jwt import SECRET_KEY, ALGORITHM
            token = auth_header.split(" ")[1]
            payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
            user_id = payload.get("user_id", "anonymous")
        except Exception:
            pass

    set_request_context(request_id=request_id, user_id=user_id)
    
    start_time = time.time()
    response: Response = await call_next(request)
    latency_ms = (time.time() - start_time) * 1000
    
    # Add Request ID header to response
    response.headers["X-Request-ID"] = request_id
    
    # Log requests
    logger.info(
        "http_request_processed",
        method=request.method,
        path=request.url.path,
        status_code=response.status_code,
        latency_ms=round(latency_ms, 2),
        user_id=user_id
    )
    
    clear_request_context()
    return response

# RFC 7807 Problem Details global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    request_id = getattr(request.state, "request_id", "unknown")
    
    if isinstance(exc, HTTPException):
        status_code = exc.status_code
        detail = exc.detail
        title = "HTTP Request Error"
    else:
        status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
        detail = str(exc)
        title = "Internal Server Error"
        
    logger.error("unhandled_exception", error=detail, request_id=request_id, status_code=status_code)
    
    problem_details = {
        "type": "about:blank",
        "title": title,
        "status": status_code,
        "detail": detail,
        "instance": request.url.path,
        "request_id": request_id
    }
    
    return JSONResponse(
        status_code=status_code,
        content=problem_details,
        headers={"Content-Type": "application/problem+json"}
    )

# Include core query routes
app.include_router(query_router)

# Health endpoint checking DB, Redis, and Kafka dependencies
@app.get("/health", status_code=status.HTTP_200_OK)
@app.get("/api/v1/health", status_code=status.HTTP_200_OK)
async def health_check(request: Request):
    checks = {}
    
    # 1. Check DB connection
    try:
        async with engine.connect() as conn:
            await conn.execute(select(1))
        checks["database"] = "healthy"
    except Exception as e:
        checks["database"] = f"unhealthy: {str(e)}"
        
    # 2. Check Redis connection
    try:
        cache: CacheClient = request.app.state.cache
        await cache.client.ping()
        checks["redis"] = "healthy"
    except Exception as e:
        checks["redis"] = f"unhealthy: {str(e)}"
        
    # 3. Check Kafka connection
    try:
        producer: SharedKafkaProducer = request.app.state.kafka_producer
        if producer._producer is not None or os.getenv("DEV_MODE", "false").lower() == "true":
            checks["kafka"] = "healthy"
        else:
            checks["kafka"] = "unhealthy"
    except Exception as e:
        checks["kafka"] = f"unhealthy: {str(e)}"
        
    overall_status = "ok" if all(v == "healthy" for v in checks.values()) else "degraded"
    
    return {
        "status": overall_status,
        "checks": checks,
        "version": "2.0.0"
    }

# Token Generation endpoint (DEV_MODE only)
@app.post("/api/v1/auth/token", response_model=Dict[str, Any])
async def get_token(body: Dict[str, str]):
    dev_mode = os.getenv("DEV_MODE", "false").lower() == "true"
    if not dev_mode:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Token endpoint only available in DEV_MODE"
        )
        
    username = body.get("username", "developer")
    password = body.get("password")
    
    # Simple hardcoded check for dev sandbox
    if username == "admin" and password == "admin":
        roles = ["ADMIN"]
    else:
        roles = ["DEVELOPER", "ANALYST"]
        
    token = create_access_token(user_id=username, email=f"{username}@aarex.io", roles=roles)
    return {
        "access_token": token,
        "token_type": "bearer"
    }

# Setup Prometheus instrumentation
Instrumentator().instrument(app).expose(app, endpoint="/metrics")
