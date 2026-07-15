"""
schemas.py — Pydantic data models for the AI Wealth Companion.

All input/output data structures are defined here using Pydantic v2 for
runtime validation, serialization, and clean type hints throughout the module.
"""

from __future__ import annotations
from typing import Any, Optional
from pydantic import BaseModel, Field, field_validator


# ─────────────────────────────────────────────
# INPUT MODELS
# ─────────────────────────────────────────────

class FinancialProfile(BaseModel):
    """
    Represents the complete financial profile of a bank customer.
    This is the primary INPUT received from the Member 1 / Data module.
    """
    customerId: str = Field(..., description="Unique customer identifier")
    name: str = Field(..., description="Customer's first name for personalisation")
    financialHealth: int = Field(
        ..., ge=0, le=100,
        description="Composite financial health score (0–100)"
    )
    income: float = Field(..., gt=0, description="Monthly income in INR")
    expenses: float = Field(..., ge=0, description="Monthly expenses in INR")
    savings: float = Field(..., ge=0, description="Monthly savings in INR")
    averageBalance: float = Field(..., ge=0, description="Average account balance in INR")
    behavior: str = Field(
        ...,
        description="Customer behavioral archetype (e.g., 'Balanced Saver', 'Aggressive Spender')"
    )
    events: list[str] = Field(
        default_factory=list,
        description="List of financial event codes detected this period"
    )
    insights: list[str] = Field(
        default_factory=list,
        description="Human-readable insight strings from the analytics module"
    )

    @field_validator("financialHealth")
    @classmethod
    def validate_health_score(cls, v: int) -> int:
        """Ensure financial health is within valid range."""
        if not 0 <= v <= 100:
            raise ValueError("financialHealth must be between 0 and 100")
        return v

    @property
    def surplus(self) -> float:
        """Monthly surplus after expenses (income - expenses)."""
        return max(0, self.income - self.expenses)

    @property
    def saving_rate(self) -> float:
        """Savings as a percentage of income."""
        if self.income == 0:
            return 0.0
        return round((self.savings / self.income) * 100, 2)

    @property
    def health_tier(self) -> str:
        """
        Returns a qualitative tier label based on financial health score.
        Used to calibrate AI tone.
        """
        if self.financialHealth >= 80:
            return "excellent"
        elif self.financialHealth >= 60:
            return "good"
        elif self.financialHealth >= 40:
            return "fair"
        else:
            return "poor"


class ConversationContext(BaseModel):
    """
    Represents the current state of an ongoing conversation with the customer.
    Tracks which phase the conversation is in and what the customer last selected.
    """
    customerId: str
    event: str = Field(..., description="The event that triggered this conversation")
    current_phase: int = Field(default=1, description="Current conversation phase (1, 2, or 3)")
    last_reply: Optional[str] = Field(
        default=None,
        description="The quick reply button the customer last clicked"
    )
    recommendation_shown: bool = Field(
        default=False,
        description="Whether a recommendation has been shown in this session"
    )
    recommendation_declined: bool = Field(
        default=False,
        description="Whether the customer has declined a recommendation this session"
    )
    session_data: dict[str, Any] = Field(
        default_factory=dict,
        description="Additional context data for template filling"
    )


# ─────────────────────────────────────────────
# OUTPUT MODELS
# ─────────────────────────────────────────────

class ProductRecommendation(BaseModel):
    """
    A single bank product recommendation with full explanation context.
    Every recommendation must explain WHY it matches this specific customer.
    """
    product_id: str = Field(..., description="Unique product identifier from the catalog")
    product_name: str = Field(..., description="Human-readable product name")
    category: str = Field(..., description="Product category (e.g., 'Savings', 'Investment', 'Protection')")
    why_recommended: str = Field(..., description="Personalised explanation of WHY this product suits this customer")
    benefits: list[str] = Field(..., description="List of key benefits of this product")
    suggested_amount: float = Field(..., description="Recommended investment/deposit amount in INR")
    risk_level: str = Field(..., description="Risk level: 'Low', 'Medium', or 'High'")
    estimated_return_pct: float = Field(..., description="Expected annual return percentage")
    confidence_score: float = Field(
        ..., ge=0.0, le=1.0,
        description="AI confidence that this product matches the customer (0.0 to 1.0)"
    )
    confidence_label: str = Field(..., description="Human-readable confidence label")
    why_it_matches_customer: str = Field(
        ...,
        description="Specific explanation linking customer profile data to this product"
    )


class AIResponse(BaseModel):
    """
    The complete JSON response returned by the AI Companion for every interaction.
    This is the primary OUTPUT consumed by the frontend/API layer.
    """
    message: str = Field(..., description="The AI's message to display to the customer")
    quickReplies: list[str] = Field(
        default_factory=list,
        description="List of quick reply button labels for the customer to choose from"
    )
    recommendationAvailable: bool = Field(
        default=False,
        description="Whether a product recommendation is available for this response"
    )
    recommendations: Optional[list[ProductRecommendation]] = Field(
        default=None,
        description="Product recommendations (only present if recommendationAvailable is True)"
    )
    confidence: float = Field(
        default=1.0, ge=0.0, le=1.0,
        description="Overall confidence score of this AI response"
    )
    nextAction: str = Field(
        default="await_reply",
        description="Instruction to the frontend about what to do next"
    )
    event_type: Optional[str] = Field(
        default=None,
        description="The financial event type that triggered this conversation"
    )
    tone: Optional[str] = Field(
        default=None,
        description="The tone used in this response (for frontend theming)"
    )
    phase: int = Field(
        default=1,
        description="Current conversation phase number"
    )


class EventDetectionResult(BaseModel):
    """
    Result from the context/event detection engine.
    Captures all detected events sorted by priority.
    """
    detected_events: list[str] = Field(
        default_factory=list,
        description="List of detected event codes in priority order"
    )
    primary_event: Optional[str] = Field(
        default=None,
        description="The highest-priority event that should trigger a conversation"
    )
    should_engage: bool = Field(
        default=False,
        description="Whether the AI should initiate a conversation at all"
    )
    context_data: dict[str, Any] = Field(
        default_factory=dict,
        description="Computed context values for template filling"
    )


class RecommendationRequest(BaseModel):
    """
    Internal request model passed to the Recommendation Engine.
    """
    profile: FinancialProfile
    event: str
    user_reply: Optional[str] = None
    context: Optional[ConversationContext] = None
