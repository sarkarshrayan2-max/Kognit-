import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.auth import router as auth_router
from app.api.chat import router as chat_router
from app.api.courses import router as courses_router
from app.api.documents import router as doc_router
from app.api.management import router as management_router
from app.core.config import settings
from app.graph.workflow import retriever

logger = logging.getLogger("kognit.gateway")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("[*] Validating KOGNIT configuration...")
    settings.validate_startup_settings()

    logger.info("[*] Initializing KOGNIT services...")
    from app.core.database import init_db

    init_db()

    logger.info("[+] PostgreSQL database ready.")
    logger.info("[+] Qdrant client ready.")
    logger.info("[+] Redis session manager ready.")
    logger.info("[+] KOGNIT API ready.")

    yield

    logger.info("[-] Shutting down KOGNIT API.")


app = FastAPI(
    title="KOGNIT API Gateway",
    version="1.0.0",
    lifespan=lifespan,
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None if settings.is_production else "/redoc",
    openapi_url=None if settings.is_production else "/openapi.json",
)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled exception on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred."},
    )


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault(
        "Referrer-Policy",
        "strict-origin-when-cross-origin",
    )
    response.headers.setdefault(
        "Permissions-Policy",
        "camera=(), microphone=(), geolocation=(), payment=()",
    )
    path = request.url.path
    if path.startswith("/documents/files/"):
        # Allow trusted frontend origins to embed course PDFs inside the preview drawer
        frame_ancestors = " ".join(["'self'", *settings.allowed_origins_list])
        response.headers["Content-Security-Policy"] = f"frame-ancestors {frame_ancestors}"
    else:
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    if path.startswith("/auth") or path.startswith("/chat") or path.startswith("/documents/jobs"):
        response.headers.setdefault("Cache-Control", "no-store")
    if settings.is_production:
        response.headers.setdefault(
            "Strict-Transport-Security",
            "max-age=31536000; includeSubDomains",
        )
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=[
        "GET",
        "POST",
        "PUT",
        "PATCH",
        "DELETE",
        "OPTIONS",
    ],
    allow_headers=[
        "Content-Type",
        "Authorization",
        "X-CSRF-Token",
        "X-Kognit-Scope",
    ],
    expose_headers=[
        "X-RateLimit-Limit",
        "X-RateLimit-Remaining",
        "X-RateLimit-Reset",
        "Retry-After",
    ],
)

app.include_router(auth_router)
app.include_router(chat_router)
app.include_router(doc_router)
app.include_router(courses_router)
app.include_router(management_router)


@app.get(
    "/health",
    tags=["Health"],
)
async def health():
    from app.core.database import engine
    from app.services.session.manager import session_manager

    db_ok = False
    redis_ok = False
    qdrant_ok = False

    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        logger.warning("Health check: PostgreSQL unavailable")

    try:
        redis_ok = bool(session_manager.redis.ping())
    except Exception:
        logger.warning("Health check: Redis unavailable")

    try:
        qdrant_ok = bool(retriever is not None)
    except Exception:
        qdrant_ok = False

    overall = "healthy" if (db_ok and redis_ok and qdrant_ok) else "degraded"
    return {
        "status": overall,
        "service": "kognit-core",
        "postgres_connected": db_ok,
        "redis_connected": redis_ok,
        "qdrant_connected": qdrant_ok,
    }
