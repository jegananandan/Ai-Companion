"""
schemas.py — FastAPI Request & Response Schemas.
IDBI AI Wealth Companion — Unified Backend

Defines all Pydantic models used for:
  - Request body validation on every endpoint.
  - Standardised API response envelopes.
  - Financial Intelligence input models.

DESIGN NOTE — Schema Bridge
===========================
The backend accepts two profile formats:

1. RICH FORMAT (from real banking systems / frontend):
   Contains raw fields: investments, loans, creditScore, age, riskAppetite,
   recentTransactions, etc. These are processed by the Financial Intelligence
   module first, then bridged into the AI Companion format.

2. AI COMPANION FORMAT (direct):
   Contains: averageBalance, behavior, events, insights — the exact shape
   expected by AICompanion. Use this when the frontend has already processed
   the profile through the /intelligence/process endpoint.

The FinancialProfilePayload accepts BOTH formats via model_config extra="allow".
The schema bridge in routes.py converts to the correct internal format.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


# ─────────────────────────────────────────────────────────────────────────────
# FINANCIAL PROFILE — Unified input (accepts both frontend and AI format)
# ─────────────────────────────────────────────────────────────────────────────

class FinancialProfilePayload(BaseModel):
    """
    Unified customer financial profile — accepts both frontend and AI companion formats.

    REQUIRED fields (always needed):
        customerId, name, financialHealth, income, expenses, savings

    BRIDGE fields (provided by intelligence module OR computed from raw data):
        averageBalance, behavior, events, insights

    OPTIONAL enrichment fields (from real banking systems):
        investments, loans, creditScore, age, riskAppetite, goals, recentTransactions
    """

    # Core identity
    customerId: str = Field(..., description="Unique customer identifier.")
    name: str = Field(..., description="Customer's full name.")

    # Core financial metrics
    financialHealth: float = Field(
        ..., ge=0, le=100, description="Overall financial health score (0–100)."
    )
    income: float = Field(..., gt=0, description="Monthly income in INR.")
    expenses: float = Field(..., ge=0, description="Monthly expenses in INR.")
    savings: float = Field(..., ge=0, description="Monthly savings amount in INR.")

    # AI Companion format fields (filled by intelligence module or provided directly)
    averageBalance: Optional[float] = Field(
        default=None, ge=0,
        description="Average account balance in INR. Auto-computed if not provided."
    )
    behavior: Optional[str] = Field(
        default=None,
        description="Customer behavioral archetype (e.g., 'Balanced Saver'). Auto-inferred if not provided."
    )
    events: Optional[List[str]] = Field(
        default=None,
        description="Detected financial event codes. Auto-detected if not provided."
    )
    insights: Optional[List[str]] = Field(
        default=None,
        description="Human-readable insights. Auto-generated if not provided."
    )

    # Enrichment fields (from banking systems — used by intelligence module)
    investments: Optional[float] = Field(default=None, ge=0, description="Total investments in INR.")
    loans: Optional[float] = Field(default=None, ge=0, description="Total outstanding loans in INR.")
    creditScore: Optional[int] = Field(default=None, ge=300, le=900, description="CIBIL / credit score.")
    age: Optional[int] = Field(default=None, ge=18, description="Customer's age in years.")
    riskAppetite: Optional[str] = Field(
        default=None,
        description="Risk tolerance: 'low', 'medium', or 'high'."
    )
    goals: Optional[List[str]] = Field(
        default=None,
        description="Financial goals (e.g., 'home_purchase', 'retirement')."
    )
    recentTransactions: Optional[List[Dict[str, Any]]] = Field(
        default=None,
        description="Recent transaction records for intelligence processing."
    )

    model_config = {"extra": "allow"}


class ConversationContextPayload(BaseModel):
    """
    The conversation context — stored client-side and echoed back on each /reply call.
    The backend is stateless — all context is owned by the client.
    """

    customerId: str = Field(..., description="Customer ID this context belongs to.")
    event: str = Field(..., description="The triggering event code (e.g., 'salary_credited').")
    current_phase: int = Field(default=0, ge=0, description="Current conversation phase (0–4).")
    last_reply: Optional[str] = Field(default=None, description="Customer's last quick reply text.")
    recommendation_shown: bool = Field(
        default=False, description="Whether a recommendation has been shown."
    )
    recommendation_declined: bool = Field(
        default=False, description="Whether the customer has declined a recommendation."
    )
    session_data: Dict[str, Any] = Field(
        default_factory=dict, description="Arbitrary session key-value store."
    )

    model_config = {"extra": "allow"}


# ─────────────────────────────────────────────────────────────────────────────
# FINANCIAL INTELLIGENCE INPUT — Raw transaction data
# ─────────────────────────────────────────────────────────────────────────────

class TransactionRecord(BaseModel):
    """A single bank transaction record."""
    date: str = Field(..., description="Transaction date (YYYY-MM-DD).")
    amount: float = Field(..., description="Transaction amount in INR (positive=credit, negative=debit).")
    category: str = Field(
        ...,
        description="Category: salary, rent, groceries, dining, shopping, emi, insurance, investment, utilities, other."
    )
    description: Optional[str] = Field(default=None, description="Transaction description.")
    balance_after: Optional[float] = Field(default=None, description="Account balance after transaction.")

    model_config = {"extra": "allow"}


class IntelligenceRequest(BaseModel):
    """Request body for POST /intelligence/process — raw 6-month data."""
    customerId: str = Field(..., description="Unique customer identifier.")
    name: str = Field(..., description="Customer's full name.")
    age: Optional[int] = Field(default=None, ge=18, description="Customer's age.")
    transactions: List[TransactionRecord] = Field(
        ..., min_length=1,
        description="List of transactions (ideally 6 months of data)."
    )

    model_config = {"extra": "allow"}


# ─────────────────────────────────────────────────────────────────────────────
# REQUEST BODIES
# ─────────────────────────────────────────────────────────────────────────────

class ProcessRequest(BaseModel):
    """Request body for POST /process."""
    profile: FinancialProfilePayload = Field(..., description="Customer's financial profile.")


class ReplyRequest(BaseModel):
    """Request body for POST /reply."""
    profile: FinancialProfilePayload = Field(..., description="Customer's financial profile.")
    context: ConversationContextPayload = Field(..., description="Current conversation context.")
    customer_reply: str = Field(
        ..., min_length=1,
        description="The text of the quick reply button the customer clicked."
    )


class AnalyzeRequest(BaseModel):
    """Request body for POST /analyze."""
    profile: FinancialProfilePayload = Field(..., description="Customer's financial profile.")


class RecommendationRequest(BaseModel):
    """Request body for POST /recommendation."""
    profile: FinancialProfilePayload = Field(..., description="Customer's financial profile.")
    event: str = Field(
        ...,
        description="Triggering event code (e.g., 'salary_credited', 'idle_money')."
    )
    include_explanation: bool = Field(
        default=True,
        description="Whether to include a personalised explanation in the response."
    )


class ExplanationRequest(BaseModel):
    """Request body for POST /explanation."""
    profile: FinancialProfilePayload = Field(..., description="Customer's financial profile.")
    product_id: str = Field(..., description="The product ID to explain (e.g., 'RD_001').")
    event: str = Field(..., description="The triggering event code.")


# ─────────────────────────────────────────────────────────────────────────────
# RESPONSE ENVELOPES
# ─────────────────────────────────────────────────────────────────────────────

class APIResponse(BaseModel):
    """
    Standard top-level response envelope for all endpoints.
    Every response from this backend is wrapped in this envelope so clients
    always know where to find status, data, and error details.
    """

    status: str = Field(..., description="'success' or 'error'.")
    data: Optional[Any] = Field(default=None, description="The payload returned by the AI.")
    error: Optional[str] = Field(default=None, description="Human-readable error message.")
    endpoint: Optional[str] = Field(default=None, description="The endpoint that handled the request.")


class HealthResponse(BaseModel):
    """Response body for GET /health."""
    status: str = Field(default="ok", description="Service health status.")
    service: str = Field(default="IDBI AI Wealth Companion API", description="Service name.")
    version: str = Field(default="1.0.0", description="API version.")
    companion_ready: bool = Field(..., description="Whether the AICompanion instance is initialised.")
    intelligence_ready: bool = Field(default=True, description="Whether the Financial Intelligence engine is ready.")
