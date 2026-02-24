"""
FastAPI application main entry point.
"""
import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
import sentry_sdk
from starlette.middleware.sessions import SessionMiddleware

from app.api.v1 import api_router
from app.core.config import settings
from app.core.database import close_db, init_db
from app.core.redis import close_redis
from app.core.deps import get_current_user_optional

# Configure logging
logging.basicConfig(
    level=settings.log_level,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Configure Sentry if DSN is set
if settings.environment == "production":
    try:
        sentry_sdk.init(
            dsn=settings.sentry_dsn if hasattr(settings, "sentry_dsn") else None,
            traces_sample_rate=0.1,
            profiles_sample_rate=0.1,
        )
    except Exception:
        pass


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """
    Application lifespan handler.

    Manages startup and shutdown events.
    """
    # Startup
    logger.info("Starting RentRadar API...")

    # Initialize database
    try:
        await init_db()
        logger.info("Database initialized")
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")

    # Test Redis connection
    try:
        from app.core.redis import get_redis

        redis_client = await get_redis()
        await redis_client.ping()
        logger.info("Redis connection established")
    except Exception as e:
        logger.warning(f"Redis connection failed: {e}")

    yield

    # Shutdown
    logger.info("Shutting down RentRadar API...")
    await close_db()
    await close_redis()
    logger.info("Shutdown complete")


# Create FastAPI application
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="RentRadar API - Australian rental market intelligence platform",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url=f"/api/{settings.api_version}/openapi.json",
    lifespan=lifespan,
)


# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)


# GZip middleware
app.add_middleware(GZipMiddleware, minimum_size=1000)


# Session middleware
app.add_middleware(
    SessionMiddleware,
    secret_key=settings.jwt_secret,
)


# Include API routers
app.include_router(api_router)


# Root endpoint
@app.get("/", include_in_schema=False)
async def root() -> dict[str, object]:
    """Root endpoint with API information."""
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "api_version": settings.api_version,
        "environment": settings.environment,
        "docs": "/docs",
        "redoc": "/redoc",
    }


# Health check
@app.get("/health")
async def health() -> dict[str, str]:
    """Simple health check endpoint."""
    return {"status": "healthy"}


# Exception handlers
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Global exception handler."""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)

    if settings.environment == "production":
        return JSONResponse(
            status_code=500,
            content={"error": "Internal server error"},
        )

    return JSONResponse(
        status_code=500,
        content={"error": str(exc)},
    )


# 404 handler
@app.exception_handler(404)
async def not_found_handler(request, exc):
    """404 not found handler."""
    return JSONResponse(
        status_code=404,
        content={"error": "Not found", "detail": "The requested resource was not found"},
    )


# Rate limiting middleware (basic implementation)
@app.middleware("http")
async def rate_limit_middleware(request, call_next):
    """Basic rate limiting middleware."""
    # Skip rate limiting for health checks and docs
    if request.url.path in ["/health", "/", "/docs", "/redoc", "/openapi.json"]:
        return await call_next(request)

    # Get user ID from token if available
    from app.core.deps import http_bearer
    from app.core.security import decode_token

    user_id = None
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header[7:]
        payload = decode_token(token)
        if payload:
            user_id = payload.get("sub")

    # If no user, use IP address
    if not user_id:
        user_id = request.client.host if request.client else "anonymous"

    # Check rate limit
    from app.core.redis import get_cache, rate_limit_key

    cache = await get_cache()
    key = rate_limit_key(str(user_id), request.url.path)

    current = await cache.increment(key)

    if current == 1:
        # Set expiry on first request
        await cache.expire(key, settings.rate_limit_period)

    if current > settings.rate_limit_requests:
        return JSONResponse(
            status_code=429,
            content={
                "error": "Too many requests",
                "detail": f"Rate limit exceeded: {settings.rate_limit_requests} requests per {settings.rate_limit_period} seconds",
            },
        )

    return await call_next(request)


# Request logging middleware
@app.middleware("http")
async def request_logging_middleware(request, call_next):
    """Log all requests."""
    import time

    start_time = time.time()

    # Log request
    logger.info(f"{request.method} {request.url.path}")

    response = await call_next(request)

    # Log response time
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = str(process_time)

    logger.debug(
        f"{request.method} {request.url.path} - {response.status_code} - {process_time:.3f}s"
    )

    return response


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
        log_level=settings.log_level.lower(),
    )
