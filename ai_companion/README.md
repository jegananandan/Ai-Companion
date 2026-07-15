# 🏦 AI Wealth Companion — Module 3: AI Companion

> **IDBI Bank Hackathon Project**
> *A proactive, context-aware financial AI companion that detects meaningful events, initiates targeted conversations, and recommends banking products — all via clean JSON APIs.*

---

## 📋 Table of Contents

1. [Overview](#overview)
2. [Folder Structure](#folder-structure)
3. [How the AI Works](#how-the-ai-works)
4. [Conversation Flow](#conversation-flow)
5. [Recommendation Flow](#recommendation-flow)
6. [Quick Start](#quick-start)
7. [FastAPI Integration](#fastapi-integration)
8. [API Reference](#api-reference)
9. [Event Types](#event-types)
10. [Product Catalog](#product-catalog)
11. [JSON Formats](#json-formats)
12. [Running Tests](#running-tests)
13. [Architecture Decisions](#architecture-decisions)

---

## Overview

The **AI Wealth Companion** is **not a chatbot**. It is a proactive banking assistant that:

- ✅ **Observes** customer financial behaviour from a structured JSON profile
- ✅ **Detects** meaningful financial events automatically
- ✅ **Initiates** short conversations only when something important happens
- ✅ **Uses quick reply buttons** — customers never need to type
- ✅ **Asks permission** before recommending any banking product
- ✅ **Explains** every recommendation with personalised, data-driven reasoning
- ✅ **Returns all responses as structured JSON** for frontend consumption

---

## Folder Structure

```
ai_companion/
│
├── prompts/
│   ├── system_prompt.txt          # Core AI identity, rules, and constraints
│   └── personality.md             # Tone, voice, emotional intelligence guidelines
│
├── conversations/                 # 17+ event-specific conversation flow JSONs
│   ├── salary_credited.json
│   ├── savings_improved.json
│   ├── shopping_increase.json
│   ├── shopping_decrease.json
│   ├── low_balance.json
│   ├── high_balance.json
│   ├── idle_money.json
│   ├── salary_delayed.json
│   ├── emi_completed.json
│   ├── investment_ready.json
│   ├── bill_increase.json
│   ├── bill_due.json
│   ├── spending_reduced.json
│   ├── dining_increase.json
│   ├── dining_decrease.json
│   ├── financial_health_drop.json
│   ├── financial_health_improved.json
│   ├── loan_prepayment_opportunity.json
│   └── insurance_gap_detected.json
│
├── recommendation/
│   ├── recommendation_engine.py   # Multi-factor product scoring algorithm
│   ├── products.json              # Complete product catalog with metadata
│   └── __init__.py
│
├── services/
│   ├── conversation_engine.py     # Conversation flow selection & template rendering
│   ├── context_engine.py          # Event detection from financial profile
│   ├── intent_engine.py           # Quick reply intent classification
│   ├── explanation_engine.py      # Personalised product explanation generation
│   └── __init__.py
│
├── models/
│   ├── schemas.py                 # Pydantic v2 data models (input/output validation)
│   └── __init__.py
│
├── sample_data/
│   └── customer_profile.json      # Sample input for testing
│
├── tests/
│   ├── test_ai.py                 # Comprehensive test suite (60+ tests)
│   └── __init__.py
│
├── main.py                        # Main orchestrator + CLI demo
├── requirements.txt
└── README.md
```

---

## How the AI Works

### Pipeline Overview

```
Financial Profile JSON
        │
        ▼
┌─────────────────┐
│  Context Engine  │  ← Detects events, computes template variables
└────────┬────────┘
         │ EventDetectionResult
         ▼
┌──────────────────────┐
│  Conversation Engine │  ← Selects phase, fills templates → AIResponse
└────────┬─────────────┘
         │ AIResponse (message + quickReplies)
         ▼
    [Frontend displays message + buttons]
         │
         │ Customer clicks a button
         ▼
┌──────────────────┐
│   Intent Engine  │  ← Classifies reply as Accept/Decline/Explore/Explain
└────────┬─────────┘
         │
    ┌────┴─────────────────┐
    │                      │
    ▼                      ▼
[Advance Phase]    [Load Recommendations]
                          │
                          ▼
              ┌────────────────────────┐
              │  Recommendation Engine │  ← Scores products against profile
              └────────────┬───────────┘
                           │
                           ▼
              ┌────────────────────────┐
              │  Explanation Engine    │  ← Personalises explanation text
              └────────────┬───────────┘
                           │
                           ▼
              AIResponse (message + recommendations)
```

### Engine Responsibilities

| Engine | File | Responsibility |
|--------|------|----------------|
| **ContextEngine** | `services/context_engine.py` | Detects events from profile; computes template variables |
| **ConversationEngine** | `services/conversation_engine.py` | Selects conversation phase; fills templates; builds AIResponse |
| **IntentEngine** | `services/intent_engine.py` | Classifies quick reply selections into structured intents |
| **RecommendationEngine** | `recommendation/recommendation_engine.py` | Scores and ranks products against customer profile |
| **ExplanationEngine** | `services/explanation_engine.py` | Generates personalised, data-driven product explanations |
| **AICompanion** | `main.py` | Orchestrates all engines; public API for external integration |

---

## Conversation Flow

Each conversation has **3 phases**:

```
Phase 1: OBSERVE & ENGAGE
  → AI detects event and sends initial message
  → Customer clicks a quick reply button

Phase 2: DEEPEN
  → AI provides more context or details
  → May ask permission to recommend a product

Phase 3: RECOMMEND (only if customer consents)
  → AI presents product with personalised explanation
  → Customer can accept, decline, or ask for more details
```

### Conversation JSON Structure

Each event has a JSON file in `conversations/` with this structure:

```json
{
  "event": "salary_credited",
  "trigger_condition": "...",
  "priority": 1,
  "tone": "upbeat",
  "phases": [
    {
      "phase": 1,
      "phase_name": "initial_greeting",
      "condition": "always",
      "message_template": "Your salary of ₹{income} has been credited, {name}! 🎉",
      "quickReplies": ["Plan This Month", "Show Insights", "Maybe Later"],
      "recommendationAvailable": false,
      "confidence": 0.95,
      "nextAction": "await_reply"
    }
  ],
  "fallback_message": "...",
  "fallback_quickReplies": ["..."]
}
```

**Template variables** like `{name}`, `{income}`, `{surplus}` are filled from the customer's financial profile automatically.

---

## Recommendation Flow

```
1. Customer clicks "Show Recommendations"
2. IntentEngine classifies → ACCEPT_RECOMMENDATION intent
3. RecommendationEngine scores all eligible products
4. Products scored on 4 factors:
   a. Event relevance (40%) — Is this product tagged for this event?
   b. Behavior match  (25%) — Does it suit customer's archetype?
   c. Health fit      (20%) — Does customer meet health threshold?
   d. Capacity match  (15%) — Can customer afford it?
5. Top 2 products returned (sorted by confidence score)
6. ExplanationEngine generates personalised explanation for each
7. AIResponse returned with recommendations + message
```

### Recommendation Rules (Enforced)

- ❌ Never recommend without **explicit customer consent**
- ❌ Never recommend more than **2 products per session**
- ❌ Never repeat a recommendation the customer has **declined**
- ✅ Always explain **WHY** this product matches THIS customer
- ✅ Always show **suggested amount** based on real profile data
- ✅ Always show **risk level** and **confidence score**

---

## Quick Start

### 1. Install Dependencies

```bash
cd ai_companion
pip install -r requirements.txt
```

### 2. Run the Demo

```bash
python main.py
```

This runs a full conversation simulation with sample data showing all 5 steps.

### 3. Run Tests

```bash
python tests/test_ai.py
# or
pytest tests/test_ai.py -v
```

---

## FastAPI Integration

Here's how another developer can expose the AI Companion as a REST API:

```python
# api.py — FastAPI integration example
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from main import AICompanion

app = FastAPI(title="AI Wealth Companion API", version="1.0.0")
companion = AICompanion()  # Initialize once at startup


class ProfileRequest(BaseModel):
    customerId: str
    name: str
    financialHealth: int
    income: float
    expenses: float
    savings: float
    averageBalance: float
    behavior: str
    events: list[str] = []
    insights: list[str] = []


class ReplyRequest(BaseModel):
    profile: dict
    context: dict
    customer_reply: str


@app.post("/ai/analyze")
def analyze_profile(request: ProfileRequest):
    """Analyze a customer profile and return detected events + recommendations."""
    return companion.analyze(request.model_dump())


@app.post("/ai/process")
def process_profile(request: ProfileRequest):
    """Process a fresh financial profile and return initial AI message."""
    result = companion.process(request.model_dump())
    if result.get("status") == "error":
        raise HTTPException(status_code=400, detail=result["message"])
    return result


@app.post("/ai/reply")
def process_reply(request: ReplyRequest):
    """Process a customer's quick reply and return next AI response."""
    result = companion.reply(request.profile, request.context, request.customer_reply)
    if result.get("status") == "error":
        raise HTTPException(status_code=400, detail=result["message"])
    return result


@app.post("/ai/recommend")
def get_recommendations(profile: ProfileRequest, event: str):
    """Get product recommendations for a customer event."""
    return companion.get_recommendation(profile.model_dump(), event)


@app.get("/ai/events")
def list_events():
    """List all supported financial event types."""
    from services.conversation_engine import ConversationEngine
    engine = ConversationEngine()
    return {"events": engine.list_available_events()}
```

### Run the API

```bash
pip install fastapi uvicorn
uvicorn api:app --reload --port 8000
```

### API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/ai/process` | Initial analysis and first AI message |
| `POST` | `/ai/reply` | Customer's quick reply → next AI response |
| `POST` | `/ai/recommend` | Get product recommendations directly |
| `POST` | `/ai/analyze` | Full profile analysis (for dashboards) |
| `GET` | `/ai/events` | List supported event types |

---

## API Reference

### `AICompanion.process(profile_data: dict) → dict`

Process a fresh financial profile. Call this when a new profile is received.

**Input:**
```json
{
  "customerId": "1001",
  "name": "Arun",
  "financialHealth": 82,
  "income": 60000,
  "expenses": 42000,
  "savings": 12000,
  "averageBalance": 95000,
  "behavior": "Balanced Saver",
  "events": ["salary_credited"],
  "insights": ["Savings improved by 8%"]
}
```

**Output:**
```json
{
  "message": "Your salary of ₹60,000 has been credited today, Arun! 🎉 Would you like to plan this month's finances?",
  "quickReplies": ["Plan This Month", "Show Insights", "Maybe Later"],
  "recommendationAvailable": false,
  "recommendations": null,
  "confidence": 0.95,
  "nextAction": "await_reply",
  "event_type": "salary_credited",
  "tone": "upbeat",
  "phase": 1
}
```

---

### `AICompanion.reply(profile_data, context_data, customer_reply) → dict`

Process a customer's quick reply button click.

**Context Structure:**
```json
{
  "customerId": "1001",
  "event": "salary_credited",
  "current_phase": 1,
  "last_reply": null,
  "recommendation_shown": false,
  "recommendation_declined": false,
  "session_data": {}
}
```

---

## Event Types

| Event Code | Trigger Condition | Priority |
|------------|------------------|----------|
| `salary_credited` | Salary received | 1 (Highest) |
| `salary_delayed` | Salary not received by expected date | 1 |
| `low_balance` | Balance < 30% of income | 1 |
| `bill_due` | Bill due within 3 days | 1 |
| `financial_health_drop` | Health score dropped 10+ points | 2 |
| `emi_completed` | Last EMI payment made | 2 |
| `high_balance` | Balance > 5x monthly income | 2 |
| `idle_money` | Balance > 3x income, no investments | 2 |
| `investment_ready` | Health ≥ 75, savings ≥ 15%, balance ≥ 2x income | 2 |
| `insurance_gap_detected` | No active insurance, income ≥ ₹40,000 | 2 |
| `loan_prepayment_opportunity` | Balance > 50% of loan outstanding | 2 |
| `savings_improved` | Savings rate improved significantly | 3 |
| `financial_health_improved` | Health score improved | 3 |
| `shopping_increase` | Shopping expenses up ≥ 15% | 3 |
| `bill_increase` | Bills up ≥ 10% | 3 |
| `spending_reduced` | Total expenses down ≥ 10% | 4 |
| `shopping_decrease` | Shopping expenses down ≥ 15% | 4 |
| `dining_increase` | Dining expenses up ≥ 20% | 4 |
| `dining_decrease` | Dining expenses down ≥ 15% | 4 |

---

## Product Catalog

| Product ID | Name | Category | Risk | Typical Return |
|------------|------|----------|------|----------------|
| `RD_001` | Recurring Deposit | Savings | Low | 6.8% |
| `FD_001` | Fixed Deposit | Savings | Low | 7.25% |
| `SIP_001` | SIP (Mutual Fund) | Investment | Medium | 11.5% |
| `INS_001` | Term Life Insurance | Protection | Low | N/A |
| `EMF_001` | Emergency Savings Fund | Safety | Low | 5.5% |
| `AS_001` | Auto Sweep | Optimization | Low | 6.5% |
| `LP_001` | Loan Prepayment | Debt Management | Low | = Loan Rate |

---

## JSON Formats

### AIResponse Schema
```json
{
  "message": "string",
  "quickReplies": ["string"],
  "recommendationAvailable": true,
  "recommendations": [
    {
      "product_id": "RD_001",
      "product_name": "Recurring Deposit",
      "category": "Savings",
      "why_recommended": "string",
      "benefits": ["string"],
      "suggested_amount": 2000.0,
      "risk_level": "Low",
      "estimated_return_pct": 6.8,
      "confidence_score": 0.88,
      "confidence_label": "Good match for your profile",
      "why_it_matches_customer": "string"
    }
  ],
  "confidence": 0.95,
  "nextAction": "await_reply",
  "event_type": "salary_credited",
  "tone": "upbeat",
  "phase": 1
}
```

### nextAction Values

| Value | Frontend Action |
|-------|----------------|
| `await_reply` | Show quick reply buttons, wait for click |
| `close_conversation` | End the conversation session |
| `load_recommendation` | Fetch recommendations from AI |
| `show_recommendation` | Display recommendation card |
| `show_explanation` | Show detailed product explanation |
| `initiate_payment` | Navigate to payment screen |
| `schedule_payment` | Schedule a payment |
| `set_reminder` | Set a push notification reminder |
| `silent` | No conversation — AI is watching quietly |
| `error` | Something went wrong |

---

## Running Tests

```bash
# Run all tests with verbose output
python tests/test_ai.py

# Using pytest (with coverage)
pytest tests/test_ai.py -v --cov=. --cov-report=term-missing

# Run a specific test class
pytest tests/test_ai.py::TestRecommendationEngine -v
```

**Test Coverage:**
- ✅ Schema validation (10 tests)
- ✅ Context Engine event detection (8 tests)
- ✅ Conversation Engine phase selection (8 tests)
- ✅ Intent Engine classification (13 tests)
- ✅ Recommendation Engine scoring (11 tests)
- ✅ Explanation Engine generation (6 tests)
- ✅ End-to-end integration (14 tests)

---

## Architecture Decisions

### Why no LLM in the core pipeline?

The core event detection, conversation selection, and recommendation scoring are entirely **rule-based and deterministic**. This is intentional:

1. **Reliability** — Bank-grade systems need predictable, auditable behavior.
2. **No hallucination** — Recommendations are always backed by real profile data.
3. **Speed** — No API calls needed; sub-millisecond response times.
4. **Privacy** — Customer data never leaves the system.

The `system_prompt.txt` is designed for **optional LLM augmentation** — if you want to connect GPT-4 or Gemini for more dynamic message generation in the future, the prompt is ready.

### Why Pydantic v2?

- Runtime validation of all input/output data.
- Auto-generates JSON schema for API documentation.
- Clean serialization with `.model_dump()`.
- Excellent error messages for debugging.

### Why JSON conversation flows?

- Non-developers (UX writers, product managers) can edit conversation scripts without touching Python code.
- Easy to add new events — just drop a new `.json` file in `conversations/`.
- A/B testing different message variants is trivial.

---

*Built for IDBI Bank Hackathon | AI Wealth Companion — Module 3: AI Companion*
*Python 3.10+ | Pydantic v2 | FastAPI compatible*
