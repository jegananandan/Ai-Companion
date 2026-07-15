"""
app.py — FastAPI Application Entry Point.
IDBI AI Wealth Companion — Unified Backend

This module:
  1. Creates the FastAPI application with full OpenAPI metadata.
  2. Configures CORS middleware for cross-origin front-end access.
  3. Instantiates the AICompanion singleton (once, at startup).
  4. Registers all routers from routes.py.
  5. Attaches global exception handlers for clean error responses.

Run with (from project root IDBI_AI_Wealth_Companion/):
    uvicorn backend.app:app --host 0.0.0.0 --port 8000 --reload

Or from backend/ directory:
    uvicorn app:app --host 0.0.0.0 --port 8000 --reload
"""

from __future__ import annotations

import logging
import os
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

# ─────────────────────────────────────────────────────────────────────────────
# PATH SETUP — make ai_companion and intelligence importable from project root
# ─────────────────────────────────────────────────────────────────────────────

# Project layout:
#   IDBI_AI_Wealth_Companion/        ← PROJECT_ROOT
#   ├── ai_companion/
#   │   └── main.py
#   ├── intelligence/
#   │   └── financial_engine.py
#   ├── frontend/
#   └── backend/
#       └── app.py   ← this file
#
# We add the project root (parent of backend/) to sys.path so that
# `from ai_companion.main import AICompanion` and
# `from intelligence.financial_engine import FinancialEngine` resolve correctly.

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = Path(__file__).resolve().parent

# Project root → ai_companion/ and intelligence/ are importable
sys.path.insert(0, str(PROJECT_ROOT))
# Backend dir → routes.py, schemas.py are importable as top-level modules
sys.path.insert(0, str(BACKEND_DIR))

from ai_companion.main import AICompanion  # noqa: E402

# ─────────────────────────────────────────────────────────────────────────────
# LOGGING
# ─────────────────────────────────────────────────────────────────────────────

log_level = os.getenv("LOG_LEVEL", "INFO").upper()
logging.basicConfig(
    level=getattr(logging, log_level, logging.INFO),
    format="%(asctime)s | %(name)s | %(levelname)s | %(message)s",
    handlers=[logging.StreamHandler()],
)
logger = logging.getLogger("backend.app")

# ─────────────────────────────────────────────────────────────────────────────
# COMPANION SINGLETON
# ─────────────────────────────────────────────────────────────────────────────

logger.info("Loading AICompanion engines …")
_start = time.perf_counter()
companion = AICompanion()
logger.info("AICompanion ready in %.2fs", time.perf_counter() - _start)


# ─────────────────────────────────────────────────────────────────────────────
# LIFESPAN (startup / shutdown hooks)
# ─────────────────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Log a clean startup and shutdown banner."""
    logger.info("=" * 60)
    logger.info("  IDBI AI Wealth Companion API  —  starting up")
    logger.info("  Project root : %s", PROJECT_ROOT)
    logger.info("  Companion    : %s", companion.__class__.__name__)
    logger.info("  Swagger UI   : http://localhost:8000/docs")
    logger.info("  ReDoc        : http://localhost:8000/redoc")
    logger.info("=" * 60)
    yield
    logger.info("IDBI AI Wealth Companion API — shutting down.")


# ─────────────────────────────────────────────────────────────────────────────
# FASTAPI APPLICATION
# ─────────────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="IDBI AI Wealth Companion API",
    description=(
        "## 🏦 IDBI AI Wealth Companion\n\n"
        "A proactive, context-aware banking AI assistant that analyzes customer "
        "financial behaviour and recommends suitable IDBI banking products.\n\n"
        "### Core Endpoints\n"
        "- `POST /process` — Analyse a fresh financial profile → initial AI message\n"
        "- `POST /reply` — Advance conversation with a customer quick reply\n"
        "- `POST /analyze` — Silent financial analysis for dashboards\n"
        "- `POST /recommendation` — Direct product recommendation retrieval\n"
        "- `POST /explanation` — Deep-dive explanation for a specific product\n"
        "- `GET  /health` — Liveness / readiness check\n\n"
        "### Financial Intelligence Endpoints\n"
        "- `POST /intelligence/process` — Process 6 months of raw transactions → Financial Profile JSON\n"
    ),
    version="1.0.0",
    contact={
        "name": "IDBI AI Wealth Companion — Hackathon Team",
        "email": "team@idbi-hackathon.example.com",
    },
    license_info={"name": "Proprietary — IDBI Innovate Hackathon 2026"},
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

# ─────────────────────────────────────────────────────────────────────────────
# CORS MIDDLEWARE
# ─────────────────────────────────────────────────────────────────────────────

_raw_origins = os.getenv("ALLOWED_ORIGINS", "*")
allowed_origins: list[str] = (
    [o.strip() for o in _raw_origins.split(",")]
    if _raw_origins != "*"
    else ["*"]
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─────────────────────────────────────────────────────────────────────────────
# REQUEST TIMING MIDDLEWARE
# ─────────────────────────────────────────────────────────────────────────────

@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    """Attach X-Process-Time header (milliseconds) to every response."""
    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - start) * 1_000
    response.headers["X-Process-Time"] = f"{elapsed_ms:.2f}ms"
    return response


# ─────────────────────────────────────────────────────────────────────────────
# GLOBAL EXCEPTION HANDLERS
# ─────────────────────────────────────────────────────────────────────────────

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Catch-all for any unhandled exceptions — returns clean JSON."""
    logger.exception("Unhandled exception on %s %s: %s", request.method, request.url, exc)
    return JSONResponse(
        status_code=500,
        content={
            "status": "error",
            "data": None,
            "error": f"Internal server error: {type(exc).__name__}: {exc}",
            "endpoint": str(request.url.path),
        },
    )


# ─────────────────────────────────────────────────────────────────────────────
# ROUTER REGISTRATION
# ─────────────────────────────────────────────────────────────────────────────

from routes import router  # noqa: E402  (must be after app is created)
app.include_router(router)

# Serve frontend as static files if the directory exists
frontend_path = PROJECT_ROOT / "frontend"
if frontend_path.exists():
    app.mount("/ui", StaticFiles(directory=str(frontend_path), html=True), name="frontend")
    logger.info("Frontend served at /ui")
