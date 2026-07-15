# AI Wealth Companion — FastAPI Backend

A production-ready REST API integration layer that exposes the **AI Wealth Companion** Python module as clean HTTP endpoints.

The backend is intentionally thin — it performs no AI logic of its own.
Its only job is to validate requests, call the `AICompanion` class, and return structured JSON responses.

---

## Project Layout

```
<project_root>/
├── ai_companion/          ← Pre-built AI module (do NOT modify)
│   └── main.py            ← AICompanion class lives here
└── backend/               ← This package
    ├── app.py             ← FastAPI app, singleton, middleware, router
    ├── routes.py          ← All route handlers (6 endpoints)
    ├── schemas.py         ← Pydantic request/response models
    ├── requirements.txt   ← Python dependencies
    ├── .env.example       ← Environment variable template
    └── README.md          ← This file
```

---

## Prerequisites

- Python 3.10 or later
- `pip`

---

## Quick Start

### 1. Install dependencies

Run this from the **`backend/`** directory:

```bash
pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env.example .env
# Edit .env as needed (defaults work for local development)
```

### 3. Start the server

Run from the **project root** (one level above `backend/`) so that the
`ai_companion` package is importable:

```bash
# From <project_root>/
uvicorn backend.app:app --host 0.0.0.0 --port 8000 --reload
```

Or, if you `cd` into `backend/` first:

```bash
cd backend
uvicorn app:app --host 0.0.0.0 --port 8000 --reload
```

### 4. Explore the API

| Interface | URL |
|-----------|-----|
| Swagger UI | http://localhost:8000/docs |
| ReDoc | http://localhost:8000/redoc |
| OpenAPI JSON | http://localhost:8000/openapi.json |

---

## API Reference

All POST endpoints share the same **response envelope**:

```json
{
  "status": "success" | "error",
  "data":   { ... },          // AI output on success
  "error":  "...",            // Human-readable error on failure
  "endpoint": "/process"      // Which route handled the request
}
```

---

### `GET /health`

Liveness / readiness check.

**Response**

```json
{
  "status": "ok",
  "service": "AI Wealth Companion API",
  "version": "1.0.0",
  "companion_ready": true
}
```

---

### `POST /process`

Process a fresh financial profile and return the initial AI conversation message.

**Request body**

```json
{
  "profile": {
    "customerId": "1001",
    "name": "Arun Kumar",
    "financialHealth": 82,
    "income": 60000,
    "expenses": 38000,
    "savings": 150000,
    "investments": 50000,
    "loans": 0,
    "creditScore": 760,
    "age": 32,
    "riskAppetite": "medium"
  }
}
```

**Response `data` shape** — mirrors `AIResponse` from `ai_companion`:

```json
{
  "message": "Great news, Arun! Your salary just landed ...",
  "quickReplies": ["Plan This Month", "Maybe Later"],
  "recommendationAvailable": false,
  "confidence": 0.95,
  "nextAction": "await_reply",
  "event_type": "salary_credited",
  "tone": "celebratory",
  "phase": 1
}
```

---

### `POST /reply`

Advance the conversation when the customer clicks a quick reply button.

**Request body**

```json
{
  "profile": { "customerId": "1001", "name": "Arun Kumar", ... },
  "context": {
    "customerId": "1001",
    "event": "salary_credited",
    "current_phase": 1,
    "last_reply": null,
    "recommendation_shown": false,
    "recommendation_declined": false,
    "session_data": {}
  },
  "customer_reply": "Plan This Month"
}
```

**Response `data` shape** — same `AIResponse` shape as `/process`, with an
optional `recommendations` array when the engine surfaces products.

---

### `POST /analyze`

Silent financial analysis — no conversation initiated.
Ideal for dashboards and admin views.

**Request body**

```json
{
  "profile": { "customerId": "1001", ... }
}
```

**Response `data` shape**

```json
{
  "status": "success",
  "customer": {
    "id": "1001",
    "name": "Arun Kumar",
    "health_score": 82,
    "health_tier": "good",
    "saving_rate": 36.67,
    "behavior": "saver",
    "surplus": 22000
  },
  "detected_events": ["salary_credited"],
  "primary_event": "salary_credited",
  "should_engage": true,
  "top_recommendations": [ ... ],
  "context_data": { ... }
}
```

---

### `POST /recommendation`

Fetch ranked product recommendations for a specific event directly.

**Request body**

```json
{
  "profile": { "customerId": "1001", ... },
  "event": "salary_credited",
  "include_explanation": true
}
```

**Response `data` shape** — `AIResponse` with `recommendations` array populated.

---

### `POST /explanation`

Deep-dive structured explanation for a specific product.

**Request body**

```json
{
  "profile": { "customerId": "1001", ... },
  "product_id": "RD_001",
  "event": "salary_credited"
}
```

**Response `data` shape**

```json
{
  "status": "success",
  "product_id": "RD_001",
  "customer": "Arun Kumar",
  "explanation": {
    "headline": "...",
    "body": "...",
    "benefits": ["...", "..."],
    "risk_disclosure": "...",
    "confidence_note": "..."
  },
  "recommendation": { ... }
}
```

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `HOST` | `0.0.0.0` | Bind host for uvicorn |
| `PORT` | `8000` | Bind port for uvicorn |
| `ENVIRONMENT` | `development` | `development` or `production` |
| `ALLOWED_ORIGINS` | `*` | Comma-separated CORS origins |
| `LOG_LEVEL` | `INFO` | Python log level |

Copy `.env.example` → `.env` and set values before running.

---

## Design Decisions

| Decision | Rationale |
|---|---|
| **Singleton `AICompanion`** | All five engines are initialised once at startup. Re-creating them per-request would add latency and is unnecessary for a stateless rule-based system. |
| **Stateless API** | The conversation context is owned by the client (frontend/session store) and echoed back on every `/reply` call. The server holds no session state. |
| **Standard response envelope** | Every endpoint returns `{ status, data, error, endpoint }` so clients can always parse a consistent shape regardless of success or failure. |
| **Dependency injection** | The `companion` singleton is injected via `Depends(get_companion)` so routes remain testable without global state side-effects. |
| **No AI logic in backend** | The backend is intentionally a thin integration layer. All intelligence lives in `ai_companion/`. |

---

## Running Tests

```bash
# From the project root
pytest backend/ -v --cov=backend
```

---

## Troubleshooting

**`ModuleNotFoundError: No module named 'ai_companion'`**

Make sure you run uvicorn from the **project root** (the directory that
contains both `ai_companion/` and `backend/`), not from inside `backend/`.

```bash
# Correct ✓
uvicorn backend.app:app --reload

# Incorrect ✗  (run from inside backend/)
uvicorn app:app --reload   # will fail unless sys.path is set up manually
```

**`422 Unprocessable Entity`**

This means your request body failed Pydantic validation. Check the `detail`
field in the response for which field failed and why.
