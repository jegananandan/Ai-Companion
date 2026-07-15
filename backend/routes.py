"""
routes.py — FastAPI Route Definitions.
IDBI AI Wealth Companion — Unified Backend

All route handlers live here. Each handler:
  1. Receives the validated Pydantic request body.
  2. Converts it via the SCHEMA BRIDGE to the dict format expected by AICompanion.
  3. Calls the appropriate AICompanion method.
  4. Wraps the result in a standard APIResponse envelope.

SCHEMA BRIDGE
=============
The bridge converts FinancialProfilePayload (frontend format) to the exact
dict expected by AICompanion's FinancialProfile model.

AICompanion expects:
  - customerId (str)
  - name (str)
  - financialHealth (int, 0-100)
  - income (float)
  - expenses (float)
  - savings (float)
  - averageBalance (float)   ← REQUIRED — auto-computed if not provided
  - behavior (str)           ← REQUIRED — auto-inferred if not provided
  - events (list[str])       ← REQUIRED — auto-detected if not provided
  - insights (list[str])     ← auto-generated if not provided
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status

from schemas import (
    AnalyzeRequest,
    APIResponse,
    ExplanationRequest,
    HealthResponse,
    IntelligenceRequest,
    ProcessRequest,
    RecommendationRequest,
    ReplyRequest,
    FinancialProfilePayload,
)

logger = logging.getLogger("backend.routes")

router = APIRouter()


# ─────────────────────────────────────────────────────────────────────────────
# DEPENDENCY — companion singleton
# ─────────────────────────────────────────────────────────────────────────────

def get_companion():
    """FastAPI dependency that returns the shared AICompanion singleton."""
    from app import companion
    return companion


# ─────────────────────────────────────────────────────────────────────────────
# SCHEMA BRIDGE — FinancialProfilePayload → AICompanion dict
# ─────────────────────────────────────────────────────────────────────────────

def _infer_behavior(payload: FinancialProfilePayload) -> str:
    """
    Infer the customer behavioral archetype from their financial data.
    Returns one of the archetypes known to the RecommendationEngine.
    """
    saving_rate = (payload.savings / payload.income * 100) if payload.income > 0 else 0
    has_loans = (payload.loans or 0) > 0
    has_investments = (payload.investments or 0) > 0
    health = float(payload.financialHealth)

    if has_loans and (payload.loans or 0) > payload.income * 3:
        return "Debt Reducer"
    if saving_rate >= 25 and health >= 75:
        return "Wealth Builder"
    if saving_rate >= 15 and not has_loans:
        return "Conservative Saver"
    if saving_rate >= 10:
        return "Balanced Saver"
    if has_investments and not has_loans:
        return "Growth Seeker"
    if saving_rate < 5 and payload.expenses > payload.income * 0.85:
        return "Aggressive Spender"
    return "Balanced Saver"


def _infer_events(payload: FinancialProfilePayload, avg_balance: float) -> list[str]:
    """
    Infer financial event codes from the profile data.
    These match the event codes in ai_companion/conversations/*.json.
    """
    events: list[str] = []
    income = payload.income
    loans = payload.loans or 0
    investments = payload.investments or 0
    health = float(payload.financialHealth)
    saving_rate = (payload.savings / income * 100) if income > 0 else 0

    # Check recentTransactions for salary
    if payload.recentTransactions:
        has_salary = any(
            isinstance(t, dict) and t.get("category", "").lower() in ("salary", "income")
            for t in payload.recentTransactions
        )
        if has_salary:
            events.append("salary_credited")

    # Low balance detection
    if avg_balance < income * 0.30:
        events.append("low_balance")
    # High balance / idle money
    elif avg_balance > income * 5:
        events.append("high_balance")
    elif avg_balance > income * 3 and health >= 55:
        events.append("idle_money")

    # Investment readiness
    if health >= 75 and saving_rate >= 15 and avg_balance > income * 2:
        events.append("investment_ready")

    # Insurance gap
    if not investments and income >= 40000 and health >= 50:
        events.append("insurance_gap_detected")

    # Loan prepayment opportunity
    if loans > 0 and avg_balance > loans * 0.5:
        events.append("loan_prepayment_opportunity")

    # Savings improved (high saving rate)
    if saving_rate >= 20:
        events.append("savings_improved")

    # EMI completed
    if loans == 0 and payload.recentTransactions:
        had_emi = any(
            isinstance(t, dict) and t.get("category", "").lower() == "emi"
            for t in payload.recentTransactions
        )
        if had_emi:
            events.append("emi_completed")

    # Default: salary_credited if no specific event and no other events found
    if not events:
        events.append("salary_credited")

    return events


def _infer_insights(payload: FinancialProfilePayload, events: list[str]) -> list[str]:
    """Generate human-readable insight strings from profile data."""
    insights: list[str] = []
    saving_rate = (payload.savings / payload.income * 100) if payload.income > 0 else 0

    if saving_rate >= 20:
        insights.append(f"Savings improved — saving rate at {saving_rate:.0f}% of income")
    elif saving_rate >= 10:
        insights.append(f"Savings rate at {saving_rate:.0f}% — on track")
    else:
        insights.append(f"Savings rate at {saving_rate:.0f}% — below recommended 20%")

    surplus = payload.income - payload.expenses
    if surplus > 0:
        insights.append(f"Monthly surplus of ₹{surplus:,.0f} available for investments")

    if (payload.loans or 0) == 0 and (payload.investments or 0) > 0:
        insights.append("Debt-free with active investments — excellent financial position")

    if "idle_money" in events:
        insights.append(f"High idle balance detected — consider FD or SIP for better returns")

    if "insurance_gap_detected" in events:
        insights.append("No active insurance detected — protection gap identified")

    return insights[:3]  # Return max 3 insights


def _compute_average_balance(payload: FinancialProfilePayload) -> float:
    """
    Compute average account balance from available data.
    Priority: provided averageBalance > transaction balances > estimated from income/savings.
    """
    if payload.averageBalance is not None:
        return float(payload.averageBalance)

    # Compute from transactions if available
    if payload.recentTransactions:
        balances = [
            t.get("balance_after")
            for t in payload.recentTransactions
            if isinstance(t, dict) and t.get("balance_after") is not None
        ]
        if balances:
            return sum(balances) / len(balances)

    # Estimate: savings accumulated over time + monthly buffer
    # Assumption: avg balance ≈ savings * 4 (4 months of savings accumulated)
    # Plus emergency buffer = 2x monthly expenses
    estimated = (payload.savings * 4) + (payload.expenses * 1.5)
    return max(estimated, payload.income * 0.5)  # At least 50% of income


def bridge_profile(payload: FinancialProfilePayload) -> dict:
    """
    SCHEMA BRIDGE: Convert FinancialProfilePayload → AICompanion dict.

    This is the critical translation layer that fixes the schema mismatch
    between the frontend API format and the AICompanion's internal format.
    """
    avg_balance = _compute_average_balance(payload)

    # Use provided events/behavior/insights or auto-infer them
    events = payload.events if payload.events is not None else _infer_events(payload, avg_balance)
    behavior = payload.behavior if payload.behavior is not None else _infer_behavior(payload)
    insights = payload.insights if payload.insights is not None else _infer_insights(payload, events)

    return {
        "customerId": payload.customerId,
        "name": payload.name,
        "financialHealth": int(round(float(payload.financialHealth))),
        "income": float(payload.income),
        "expenses": float(payload.expenses),
        "savings": float(payload.savings),
        "averageBalance": float(avg_balance),
        "behavior": behavior,
        "events": events,
        "insights": insights,
    }


# ─────────────────────────────────────────────────────────────────────────────
# HELPER — response wrapper
# ─────────────────────────────────────────────────────────────────────────────

def _wrap(data: Any, endpoint: str) -> APIResponse:
    """Wrap an AICompanion result dict in the standard APIResponse envelope."""
    if isinstance(data, dict) and data.get("status") == "error":
        return APIResponse(
            status="error",
            data=None,
            error=data.get("message", "An unknown error occurred."),
            endpoint=endpoint,
        )
    return APIResponse(status="success", data=data, endpoint=endpoint)


# ─────────────────────────────────────────────────────────────────────────────
# INFRASTRUCTURE
# ─────────────────────────────────────────────────────────────────────────────

@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Health Check",
    description="Returns the liveness and readiness status of the API service.",
    tags=["Infrastructure"],
)
def health_check(companion=Depends(get_companion)) -> HealthResponse:
    """Lightweight health-check used by load balancers and monitoring tools."""
    return HealthResponse(
        companion_ready=companion is not None,
        intelligence_ready=True,
    )


# ─────────────────────────────────────────────────────────────────────────────
# CONVERSATION ENDPOINTS
# ─────────────────────────────────────────────────────────────────────────────

@router.post(
    "/process",
    response_model=APIResponse,
    summary="Process Financial Profile",
    description=(
        "Accepts a customer's financial profile and returns the initial AI-generated "
        "conversation message with quick reply options. "
        "Call this when a fresh profile arrives and there is no prior conversation context.\n\n"
        "The endpoint accepts both the frontend format (with `investments`, `loans`, `creditScore`) "
        "and the direct AI format (with `averageBalance`, `behavior`, `events`, `insights`). "
        "Missing fields are auto-computed."
    ),
    tags=["Conversation"],
)
def process_profile(
    body: ProcessRequest,
    companion=Depends(get_companion),
) -> APIResponse:
    """Calls AICompanion.process() with the provided financial profile."""
    try:
        profile_dict = bridge_profile(body.profile)
        result = companion.process(profile_dict)
        logger.info(
            "POST /process | customer=%s | event=%s | nextAction=%s",
            body.profile.customerId,
            result.get("event_type"),
            result.get("nextAction"),
        )
        return _wrap(result, "/process")
    except Exception as exc:
        logger.exception("Unhandled error in POST /process: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {exc}",
        )


@router.post(
    "/reply",
    response_model=APIResponse,
    summary="Process Customer Reply",
    description=(
        "Accepts the customer's quick reply selection along with the current "
        "conversation context. Returns the next AI message, updated context, "
        "and — when appropriate — product recommendations."
    ),
    tags=["Conversation"],
)
def process_reply(
    body: ReplyRequest,
    companion=Depends(get_companion),
) -> APIResponse:
    """Calls AICompanion.reply() to advance the conversation."""
    try:
        profile_dict = bridge_profile(body.profile)
        context_dict = body.context.model_dump()
        result = companion.reply(profile_dict, context_dict, body.customer_reply)
        logger.info(
            "POST /reply | customer=%s | reply=%r | nextAction=%s",
            body.profile.customerId,
            body.customer_reply,
            result.get("nextAction"),
        )
        return _wrap(result, "/reply")
    except Exception as exc:
        logger.exception("Unhandled error in POST /reply: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {exc}",
        )


# ─────────────────────────────────────────────────────────────────────────────
# ANALYTICS ENDPOINTS
# ─────────────────────────────────────────────────────────────────────────────

@router.post(
    "/analyze",
    response_model=APIResponse,
    summary="Analyze Financial Profile",
    description=(
        "Performs a full financial analysis of the customer's profile without "
        "initiating a conversation. Returns detected events, context data, "
        "health tier, and top product recommendations. Ideal for dashboards."
    ),
    tags=["Analytics"],
)
def analyze_profile(
    body: AnalyzeRequest,
    companion=Depends(get_companion),
) -> APIResponse:
    """Calls AICompanion.analyze() for a silent, dashboard-friendly analysis."""
    try:
        profile_dict = bridge_profile(body.profile)
        result = companion.analyze(profile_dict)
        logger.info(
            "POST /analyze | customer=%s | events=%s",
            body.profile.customerId,
            result.get("detected_events"),
        )
        return _wrap(result, "/analyze")
    except Exception as exc:
        logger.exception("Unhandled error in POST /analyze: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {exc}",
        )


# ─────────────────────────────────────────────────────────────────────────────
# RECOMMENDATION ENDPOINTS
# ─────────────────────────────────────────────────────────────────────────────

@router.post(
    "/recommendation",
    response_model=APIResponse,
    summary="Get Product Recommendation",
    description=(
        "Fetches ranked product recommendations for a customer and a specific "
        "triggering event. Optionally includes a personalised AI-generated "
        "explanation for the top recommendation."
    ),
    tags=["Recommendations"],
)
def get_recommendation(
    body: RecommendationRequest,
    companion=Depends(get_companion),
) -> APIResponse:
    """Calls AICompanion.get_recommendation() directly."""
    try:
        profile_dict = bridge_profile(body.profile)
        result = companion.get_recommendation(
            profile_dict,
            event=body.event,
            include_explanation=body.include_explanation,
        )
        logger.info(
            "POST /recommendation | customer=%s | event=%s | recs=%d",
            body.profile.customerId,
            body.event,
            len(result.get("recommendations") or []),
        )
        return _wrap(result, "/recommendation")
    except Exception as exc:
        logger.exception("Unhandled error in POST /recommendation: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {exc}",
        )


@router.post(
    "/explanation",
    response_model=APIResponse,
    summary="Get Full Product Explanation",
    description=(
        "Returns a complete structured explanation for a specific product, "
        "personalised to the customer's profile. Includes headline, body copy, "
        "key benefits, risk disclosure, and confidence note."
    ),
    tags=["Recommendations"],
)
def get_explanation(
    body: ExplanationRequest,
    companion=Depends(get_companion),
) -> APIResponse:
    """Calls AICompanion.get_full_explanation() for a deep-dive product explanation."""
    try:
        profile_dict = bridge_profile(body.profile)
        result = companion.get_full_explanation(
            profile_dict,
            product_id=body.product_id,
            event=body.event,
        )
        logger.info(
            "POST /explanation | customer=%s | product=%s | event=%s",
            body.profile.customerId,
            body.product_id,
            body.event,
        )
        return _wrap(result, "/explanation")
    except Exception as exc:
        logger.exception("Unhandled error in POST /explanation: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {exc}",
        )


# ─────────────────────────────────────────────────────────────────────────────
# FINANCIAL INTELLIGENCE ENDPOINT
# ─────────────────────────────────────────────────────────────────────────────

@router.post(
    "/intelligence/process",
    response_model=APIResponse,
    summary="Process Raw Transactions → Financial Profile",
    description=(
        "Accepts 6 months of raw transaction data and returns a complete "
        "Financial Profile JSON — including income, expenses, savings, health score, "
        "detected events, behavioral archetype, and insights.\n\n"
        "The output Financial Profile can be passed directly to `/process` or `/analyze`."
    ),
    tags=["Financial Intelligence"],
)
def process_transactions(body: IntelligenceRequest) -> APIResponse:
    """
    Process raw transaction data through the Financial Intelligence engine.
    Returns a complete FinancialProfile ready for AI Companion consumption.
    """
    try:
        from intelligence.financial_engine import FinancialEngine
        engine = FinancialEngine()

        transactions_list = [t.model_dump() for t in body.transactions]
        profile = engine.process(
            customer_id=body.customerId,
            name=body.name,
            transactions=transactions_list,
            age=body.age,
        )

        logger.info(
            "POST /intelligence/process | customer=%s | transactions=%d | health=%.0f",
            body.customerId,
            len(body.transactions),
            profile.get("financialHealth", 0),
        )
        return _wrap(profile, "/intelligence/process")
    except ImportError:
        logger.warning("Intelligence module not available — returning estimation")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Financial Intelligence engine not available.",
        )
    except Exception as exc:
        logger.exception("Unhandled error in POST /intelligence/process: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {exc}",
        )
