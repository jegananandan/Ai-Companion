"""
api/index.py — Vercel Serverless Entry Point
IDBI AI Wealth Companion

Vercel's @vercel/python builder expects an ASGI/WSGI app object
exposed at the module level. This file imports the FastAPI app
from backend/ and exposes it as `app` for Vercel to serve.

How Vercel routing works:
  - All API requests (/health, /process, /reply, etc.) → this file
  - Static frontend files (frontend/*.html) → served directly by Vercel CDN

Limitations vs. uvicorn self-hosted:
  - Cold start: ~2-4s on first request (engines initialize once per cold start)
  - Execution timeout: 10s (hobby) / 300s (pro) per request
  - Filesystem: Read-only at runtime (JSON files loaded at import time — OK)
  - No persistent state between invocations (already stateless by design ✅)
"""

import sys
from pathlib import Path

# Add project root (repository root on Vercel = /var/task) to sys.path
# Vercel clones the repo into /var/task, so all packages are available
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

# Import the FastAPI app — this triggers AICompanion engine loading
from backend.app import app  # noqa: F401, E402 — must be last

# Vercel looks for `app` at module level
__all__ = ["app"]
