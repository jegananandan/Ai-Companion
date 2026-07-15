# 🏦 IDBI AI Wealth Companion

> **AI-powered banking assistant that analyses six months of customer financial behaviour and proactively starts short, context-aware conversations before recommending suitable IDBI banking products.**
>
> Built for **IDBI Innovate Hackathon 2026**.

---

## 📋 Table of Contents
- [Project Overview](#project-overview)
- [System Architecture](#system-architecture)
- [Project Structure](#project-structure)
- [Quick Start](#quick-start)
- [API Reference](#api-reference)
- [Financial Intelligence Engine](#financial-intelligence-engine)
- [AI Companion Engines](#ai-companion-engines)
- [Web Frontend](#web-frontend)
- [Testing](#testing)
- [Design Decisions](#design-decisions)

---

## Project Overview

The IDBI AI Wealth Companion is a **proactive financial AI assistant** that:

1. **Analyses** six months of raw transaction history through the Financial Intelligence Engine
2. **Detects** 19 financial event types (salary credited, idle money, EMI completed, etc.)
3. **Starts** short, empathetic, context-aware conversations — the AI speaks first
4. **Recommends** the right IDBI banking product at the right moment
5. **Explains** every recommendation with personalised numbers and reasoning

### Products Covered

| Product | ID | Risk | Return |
|---------|-----|------|--------|
| Recurring Deposit | `RD_001` | Low | 6.8% p.a. |
| Fixed Deposit | `FD_001` | Low | 7.25% p.a. |
| SIP (Mutual Fund) | `SIP_001` | Medium | ~11.5% p.a. |
| Term Life Insurance | `INS_001` | Low | Protection |
| Emergency Savings Fund | `EMF_001` | Low | 5.5% p.a. |
| Auto Sweep | `AS_001` | Low | 6.5% p.a. |
| Loan Prepayment | `LP_001` | Low | Guaranteed |

---

## System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    IDBI AI Wealth Companion                      │
└─────────────────────────────────────────────────────────────────┘

  Frontend (HTML/CSS/JS)
  ├── Dashboard        → Financial health overview
  ├── AI Chat          → Real-time conversation interface
  └── Intelligence     → Transaction processor UI
          │
          │ HTTP REST
          ▼
  FastAPI Backend (backend/)
  ├── POST /intelligence/process  → Process raw transactions
  ├── POST /process               → Start AI conversation
  ├── POST /reply                 → Advance conversation
  ├── POST /analyze               → Silent financial analysis
  ├── POST /recommendation        → Direct product recommendation
  ├── POST /explanation           → Deep-dive product explanation
  └── GET  /health                → Liveness check
          │
          ├── Schema Bridge (routes.py)
          │     Translates frontend format → AICompanion format
          │     Auto-infers: averageBalance, behavior, events, insights
          │
  ┌───────┴──────────────────┐
  │                          │
  ▼                          ▼
Financial Intelligence    AI Companion (ai_companion/)
Engine (intelligence/)    ├── ContextEngine      → Event detection
├── TransactionParser     ├── ConversationEngine → Phase management
├── IncomeCalculator      ├── IntentEngine       → Quick reply mapping
├── ExpenseCalculator     ├── RecommendationEngine → Product scoring
├── HealthScorer          └── ExplanationEngine  → Personalised text
├── BehaviourDetector
└── EventDetector
          │                          │
          └──────────┬───────────────┘
                     ▼
              Financial Profile JSON
          {customerId, name, financialHealth,
           income, expenses, savings, averageBalance,
           behavior, events, insights}
```

### Conversation Flow

```
Customer Profile → ContextEngine (detect event) → ConversationEngine (select flow)
                                                          │
                                    Phase 1: Proactive opener (AI speaks first)
                                    Phase 2: Insight + hook
                                    Phase 3: Product introduction
                                    Phase 4: Deep dive / recommendation
                                    Phase 5: Call to action
                                          │
                                    Customer clicks quick reply
                                          │
                                    IntentEngine (map reply → intent)
                                          │
                                    RecommendationEngine (score products)
                                          │
                                    ExplanationEngine (personalise text)
```

---

## Project Structure

```
IDBI_AI_Wealth_Companion/
├── README.md                   ← This file
├── requirements.txt            ← Python dependencies
├── .env.example                ← Environment config template
├── docker-compose.yml          ← Docker setup
├── Dockerfile
│
├── backend/                    ← FastAPI REST layer
│   ├── app.py                  ← App factory, middleware, lifespan
│   ├── routes.py               ← 6 endpoints + Schema Bridge
│   └── schemas.py              ← Pydantic request/response models
│
├── ai_companion/               ← AI Companion core (AI engine)
│   ├── main.py                 ← AICompanion orchestrator class
│   ├── models/schemas.py       ← Internal Pydantic models
│   ├── services/
│   │   ├── context_engine.py   ← Financial event detection
│   │   ├── conversation_engine.py ← Phase & template management
│   │   ├── intent_engine.py    ← Quick reply → intent mapping
│   │   └── explanation_engine.py ← Personalised text generation
│   ├── recommendation/
│   │   ├── recommendation_engine.py ← Product scoring algorithm
│   │   └── products.json       ← 7 IDBI product definitions
│   └── conversations/          ← 19 conversation flow JSONs
│       ├── salary_credited.json
│       ├── idle_money.json
│       └── … (17 more)
│
├── intelligence/               ← Financial Intelligence Engine (NEW)
│   ├── __init__.py
│   └── financial_engine.py     ← Full 6-month transaction processor
│
├── frontend/                   ← Web Dashboard (NEW)
│   ├── index.html              ← Financial health dashboard
│   ├── ai.html                 ← AI conversation interface
│   ├── intelligence.html       ← Transaction processing UI
│   ├── style.css               ← Premium dark-mode design system
│   └── api.js                  ← Backend API client
│
├── data/
│   └── sample_transactions.json ← 6-month sample data (Arun Kumar)
│
└── tests/
    ├── test_backend.py         ← 25 API endpoint tests (all pass ✅)
    └── test_intelligence.py    ← 30 intelligence engine tests (all pass ✅)
```

---

## Quick Start

### Prerequisites
- Python 3.10 or later
- pip

### 1. Install dependencies

```bash
# From the project root (IDBI_AI_Wealth_Companion/)
pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env.example .env
# Edit .env as needed (defaults work for local development)
```

### 3. Start the server

```bash
# From project root (IMPORTANT — not from inside backend/)
uvicorn backend.app:app --host 0.0.0.0 --port 8000 --reload
```

### 4. Open the Frontend

Open `frontend/index.html` directly in your browser, or serve it:
```bash
# Simple HTTP server (Python)
python -m http.server 3000 --directory frontend
# Then visit: http://localhost:3000
```

### 5. Explore the API

| Interface | URL |
|-----------|-----|
| **Swagger UI** | http://localhost:8000/docs |
| **ReDoc** | http://localhost:8000/redoc |
| **Health** | http://localhost:8000/health |
| **Frontend** (via API) | http://localhost:8000/ui |

---

## API Reference

All endpoints return a consistent envelope:

```json
{
  "status": "success",
  "data": { ... },
  "error": null,
  "endpoint": "/process"
}
```

### `GET /health`

```bash
curl http://localhost:8000/health
```

### `POST /intelligence/process` ← **New**

Process 6 months of raw transactions → Financial Profile JSON.

```bash
curl -X POST http://localhost:8000/intelligence/process \
  -H "Content-Type: application/json" \
  -d @data/sample_transactions.json
```

### `POST /process`

Start AI conversation from a financial profile.

```bash
curl -X POST http://localhost:8000/process \
  -H "Content-Type: application/json" \
  -d '{
    "profile": {
      "customerId": "1001",
      "name": "Arun Kumar",
      "financialHealth": 78,
      "income": 60000,
      "expenses": 38000,
      "savings": 12000
    }
  }'
```

### `POST /reply`

Advance the conversation with a quick reply.

```bash
curl -X POST http://localhost:8000/reply \
  -H "Content-Type: application/json" \
  -d '{
    "profile": { ... },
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
  }'
```

### `POST /analyze`

Silent analysis for dashboards — no conversation started.

### `POST /recommendation`

Direct product recommendation for a specific event.

### `POST /explanation`

Full structured explanation for a specific product.

---

## Financial Intelligence Engine

The `intelligence/financial_engine.py` processes raw transactions through a **5-stage pipeline**:

| Stage | Class | Output |
|-------|-------|--------|
| 1. Parse | `_parse_transactions()` | Normalised transaction list |
| 2. Income | `_calculate_income()` | Monthly income, stability |
| 3. Expenses | `_calculate_expenses()` | Monthly expenses, by-category breakdown |
| 4. Savings | `_calculate_savings()` | Monthly savings, saving rate % |
| 5. Health Score | `_calculate_health_score()` | Composite score (0–100) |
| 6. Behaviour | `_detect_behaviour()` | Customer archetype |
| 7. Events | `_detect_events()` | Triggered event codes |
| 8. Insights | `_generate_insights()` | Human-readable insight strings |

### Health Score Components

| Component | Max Points | Full Marks When |
|-----------|-----------|-----------------|
| Savings Rate | 25 | ≥ 25% of income |
| Expense Ratio | 25 | < 50% of income |
| Balance Adequacy | 20 | ≥ 6x monthly income |
| Income Stability | 15 | Salary is consistent |
| Debt Service Ratio | 15 | EMI = 0% of income |
| **Total** | **100** | |

---

## AI Companion Engines

### ContextEngine

Detects which financial event to trigger a conversation on. Supports 19 event types:

`salary_credited`, `idle_money`, `high_balance`, `low_balance`, `savings_improved`, `spending_reduced`, `investment_ready`, `emi_completed`, `insurance_gap_detected`, `loan_prepayment_opportunity`, `salary_delayed`, `financial_health_improved`, `financial_health_drop`, `shopping_increase`, `shopping_decrease`, `dining_increase`, `dining_decrease`, `bill_increase`, `bill_due`

### ConversationEngine

Manages 5-phase conversation flows defined in JSON files:
- **Phase 0**: Context detection
- **Phase 1**: Proactive opener (AI speaks first)
- **Phase 2**: Insight deepening
- **Phase 3**: Product introduction
- **Phase 4**: Recommendation + CTA
- **Phase 5**: End / follow-up

### RecommendationEngine

Scores products against the customer profile using:
- Event alignment (does this product fit this trigger event?)
- Behaviour match (does the product suit this archetype?)
- Health threshold (minimum health score required)
- Confidence scoring (0.0 – 1.0)

---

## Web Frontend

Four pages, all calling the live backend:

| Page | File | Purpose |
|------|------|---------|
| Dashboard | `index.html` | Health score ring, metrics, events, recommendations |
| AI Chat | `ai.html` | Real-time conversation with quick replies |
| Intelligence | `intelligence.html` | Upload transactions → process → generate profile |

**Design System**: Dark mode with gold accents, glassmorphism cards, health score SVG rings, animated confidence bars, typing indicators, toast notifications.

---

## Testing

```bash
# Run all tests
python -m pytest tests/ -v

# Run intelligence tests only
python -m pytest tests/test_intelligence.py -v

# Run backend tests only
python -m pytest tests/test_backend.py -v
```

**Results**: 55 tests, all passing ✅

---

## Design Decisions

| Decision | Rationale |
|----------|-----------|
| **Schema Bridge** | Backend accepts both rich frontend format and the minimal AI companion format. The bridge auto-infers missing fields (averageBalance, behavior, events) so the API is backward compatible. |
| **Singleton AICompanion** | All 5 engines are initialised once at startup. Re-creating them per request adds latency unnecessarily. |
| **Stateless API** | Conversation context is owned by the client and echoed back on each `/reply` call. The server holds zero session state — horizontally scalable by design. |
| **Financial Intelligence separate** | The intelligence module is independent so it can be deployed as a separate microservice or run as a batch job. |
| **19 Conversation JSONs** | Each financial event has its own conversation flow JSON for easy editability without touching Python code. |
| **No LLM in core** | The current system is fully rule-based and deterministic — explainable, auditable, and zero-latency. LLM integration is reserved (env vars already present). |

---

## Team

Built for **IDBI Innovate Hackathon 2026**.

- **Member 1** — Frontend (React Native / Web Dashboard)
- **Member 2** — Financial Intelligence Engine (Transaction Processing)
- **Member 3** — AI Companion Engines (Context, Conversation, Intent, Recommendation, Explanation)
- **Member 4** — Backend API (FastAPI, Schema Bridge, Integration)
