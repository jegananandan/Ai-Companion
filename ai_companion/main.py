"""
main.py — AI Wealth Companion Entry Point.

This is the main orchestration layer that wires together all engines:
    1. ContextEngine — Detects events from the financial profile.
    2. ConversationEngine — Selects and renders conversation phases.
    3. IntentEngine — Classifies customer quick reply selections.
    4. RecommendationEngine — Scores and selects matching products.
    5. ExplanationEngine — Generates personalised product explanations.

The AICompanion class is the single public API for the entire module.
External systems (FastAPI, Django, Flask) should interact only with this class.

Usage:
    from main import AICompanion
    companion = AICompanion()

    # First message (no prior context):
    response = companion.process(profile_dict)

    # Follow-up with customer reply:
    response = companion.reply(profile_dict, context_dict, customer_reply="Know Why")

    # Get full recommendation with explanation:
    response = companion.get_recommendation(profile_dict, event="salary_credited")
"""

from __future__ import annotations
import json
import logging
import sys
from pathlib import Path
from typing import Any, Optional

# ─────────────────────────────────────────────
# Add project root to Python path for imports
# ─────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))

from models.schemas import (
    AIResponse,
    ConversationContext,
    FinancialProfile,
    EventDetectionResult,
    ProductRecommendation,
)
from services.context_engine import ContextEngine
from services.conversation_engine import ConversationEngine
from services.intent_engine import IntentEngine, IntentCategory
from services.explanation_engine import ExplanationEngine
from recommendation.recommendation_engine import RecommendationEngine

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(name)s | %(levelname)s | %(message)s",
    handlers=[logging.StreamHandler()],
)
logger = logging.getLogger("AICompanion")


class AICompanion:
    """
    The AI Wealth Companion — the main orchestrator for the entire module.

    This class wires together all five engines and exposes a clean public API
    for use by FastAPI, Flask, or any other backend framework.

    Key principles enforced here:
    - The AI only speaks when meaningful events are detected.
    - Recommendations only surface after explicit customer consent.
    - Declined recommendations are never re-shown in the same session.
    - Every product recommendation includes a personalised explanation.
    - All responses are returned as structured JSON (via AIResponse model).

    Usage:
        companion = AICompanion()
        # Initial analysis
        response = companion.process(profile_dict)
        # Customer replied
        response = companion.reply(profile_dict, context_dict, "Know Why")
    """

    def __init__(self):
        """Initialize all engines. This is safe to call once at startup."""
        logger.info("Initializing AI Wealth Companion engines...")
        self._context_engine = ContextEngine()
        self._conversation_engine = ConversationEngine()
        self._intent_engine = IntentEngine()
        self._recommendation_engine = RecommendationEngine()
        self._explanation_engine = ExplanationEngine()
        logger.info("AI Wealth Companion ready.")

    # ─────────────────────────────────────────────
    # PUBLIC API
    # ─────────────────────────────────────────────

    def process(self, profile_data: dict) -> dict:
        """
        Process a customer's financial profile and generate the initial AI response.

        This is called when a fresh financial profile is received — typically after
        a new event is detected by the data module. There is no prior conversation
        context at this point.

        Args:
            profile_data: Dictionary matching the FinancialProfile schema.

        Returns:
            Dictionary representation of AIResponse (JSON-serializable).

        Example:
            response = companion.process({
                "customerId": "1001",
                "name": "Arun",
                "financialHealth": 82,
                "income": 60000,
                ...
            })
        """
        profile = self._validate_profile(profile_data)
        if not profile:
            return self._error_response("Invalid financial profile data.")

        # Step 1: Detect events
        detection_result = self._context_engine.detect(profile)

        if not detection_result.should_engage:
            logger.info(f"No events detected for customer {profile.customerId}. Silent mode.")
            return AIResponse(
                message="",
                quickReplies=[],
                recommendationAvailable=False,
                confidence=1.0,
                nextAction="silent",
                event_type=None,
                tone="neutral",
                phase=0,
            ).model_dump()

        # Step 2: Generate conversation response
        response = self._conversation_engine.get_response(
            profile=profile,
            detection_result=detection_result,
            context=None,  # No prior context for initial message
        )

        logger.info(
            f"Initial response generated for {profile.name} | "
            f"Event: {detection_result.primary_event} | "
            f"Recommendation available: {response.recommendationAvailable}"
        )
        return response.model_dump()

    def reply(
        self,
        profile_data: dict,
        context_data: dict,
        customer_reply: str,
    ) -> dict:
        """
        Process a customer's quick reply and generate the next AI response.

        This is called when the customer clicks a quick reply button.
        The conversation context (current phase, prior reply) is passed in
        from the frontend/session storage.

        Args:
            profile_data: Dictionary matching the FinancialProfile schema.
            context_data: Dictionary matching the ConversationContext schema.
            customer_reply: The text of the quick reply button the customer clicked.

        Returns:
            Dictionary representation of AIResponse (JSON-serializable).

        Example:
            response = companion.reply(
                profile_data=profile_dict,
                context_data={"customerId": "1001", "event": "salary_credited", "current_phase": 1},
                customer_reply="Plan This Month"
            )
        """
        profile = self._validate_profile(profile_data)
        if not profile:
            return self._error_response("Invalid financial profile data.")

        context = self._validate_context(context_data)
        if not context:
            return self._error_response("Invalid conversation context.")

        # Step 1: Classify the customer's intent
        intent_result = self._intent_engine.classify(
            reply=customer_reply, context=context
        )

        # Step 2: Handle decline gracefully
        if intent_result.is_decline:
            decline_message = self._intent_engine.get_graceful_decline_response(profile.name)
            return AIResponse(
                message=decline_message,
                quickReplies=[],
                recommendationAvailable=False,
                confidence=1.0,
                nextAction="close_conversation",
                event_type=context.event,
                tone="warm",
                phase=context.current_phase,
            ).model_dump()

        # Step 3: Update context with customer's reply
        updated_context = intent_result.updated_context

        # Step 4: Check if we should surface a recommendation
        should_recommend = self._intent_engine.should_show_recommendation(
            intent_result=intent_result, context=context
        )

        # Step 5: Generate next conversation response
        detection_result = EventDetectionResult(
            detected_events=[context.event],
            primary_event=context.event,
            should_engage=True,
            context_data=self._context_engine.detect(profile).context_data,
        )

        response = self._conversation_engine.get_response(
            profile=profile,
            detection_result=detection_result,
            context=updated_context,
        )

        # Step 6: Attach recommendations if appropriate
        if should_recommend or intent_result.intent == IntentCategory.ACCEPT_RECOMMENDATION:
            recommendations = self._recommendation_engine.get_recommendations(
                profile=profile, event=context.event
            )
            if recommendations:
                response.recommendations = recommendations
                response.recommendationAvailable = True
                updated_context.recommendation_shown = True

        # Step 7: Handle explanation requests
        if intent_result.is_explanation_request and context.recommendation_shown:
            top_rec = self._recommendation_engine.get_top_recommendation(
                profile=profile, event=context.event
            )
            if top_rec:
                explanation = self._explanation_engine.explain(top_rec, profile)
                response.message = explanation
                response.recommendations = [top_rec]
                response.recommendationAvailable = True
                response.quickReplies = ["Start Now", "Maybe Later"]
                response.nextAction = "show_explanation"

        logger.info(
            f"Reply processed for {profile.name} | "
            f"Intent: {intent_result.intent.value} | "
            f"Recommendations: {len(response.recommendations or [])}"
        )
        return response.model_dump()

    def get_recommendation(
        self,
        profile_data: dict,
        event: str,
        include_explanation: bool = True,
    ) -> dict:
        """
        Get product recommendations for a customer for a specific event.

        This method can be called directly when the frontend needs recommendations
        without going through the full conversation flow.

        Args:
            profile_data: Dictionary matching the FinancialProfile schema.
            event: The event code to get recommendations for.
            include_explanation: Whether to include personalised explanations.

        Returns:
            Dictionary with recommendations and response message.
        """
        profile = self._validate_profile(profile_data)
        if not profile:
            return self._error_response("Invalid financial profile data.")

        recommendations = self._recommendation_engine.get_recommendations(
            profile=profile, event=event
        )

        if not recommendations:
            return AIResponse(
                message=f"I couldn't find a strong product match for your profile right now, {profile.name}. I'll keep looking as your finances evolve!",
                quickReplies=["Keep Monitoring"],
                recommendationAvailable=False,
                confidence=0.5,
                nextAction="close_conversation",
                event_type=event,
                tone="neutral",
                phase=3,
            ).model_dump()

        top_rec = recommendations[0]
        message = self._explanation_engine.explain(top_rec, profile) if include_explanation else (
            f"I recommend {top_rec.product_name} for your profile, {profile.name}. "
            f"Confidence: {int(top_rec.confidence_score * 100)}%."
        )

        return AIResponse(
            message=message,
            quickReplies=["Start Now", "Know Why", "Maybe Later"],
            recommendationAvailable=True,
            recommendations=recommendations,
            confidence=top_rec.confidence_score,
            nextAction="show_recommendation",
            event_type=event,
            tone="opportunity_focused",
            phase=3,
        ).model_dump()

    def get_full_explanation(
        self, profile_data: dict, product_id: str, event: str
    ) -> dict:
        """
        Get a complete structured explanation for a specific product.

        Args:
            profile_data: Customer's financial profile.
            product_id: The product ID to explain (e.g., 'RD_001').
            event: The triggering event.

        Returns:
            Dictionary with headline, body, benefits, risk disclosure, and confidence.
        """
        profile = self._validate_profile(profile_data)
        if not profile:
            return self._error_response("Invalid financial profile data.")

        recommendations = self._recommendation_engine.get_recommendations(
            profile=profile, event=event
        )

        target_rec = next(
            (r for r in recommendations if r.product_id == product_id), None
        )

        if not target_rec:
            # Build a default recommendation for this product
            target_rec = self._build_fallback_rec(product_id, profile)

        if not target_rec:
            return self._error_response(f"Product {product_id} not found in catalog.")

        explanation = self._explanation_engine.build_full_explanation(target_rec, profile)
        return {
            "status": "success",
            "product_id": product_id,
            "customer": profile.name,
            "explanation": explanation,
            "recommendation": target_rec.model_dump(),
        }

    def analyze(self, profile_data: dict) -> dict:
        """
        Perform a full financial analysis of a customer without initiating a conversation.

        Returns a summary of detected events, context data, and top recommendations
        — useful for dashboard/analytics views.

        Args:
            profile_data: Customer's financial profile.

        Returns:
            Dictionary with events, context, health tier, and recommendations.
        """
        profile = self._validate_profile(profile_data)
        if not profile:
            return self._error_response("Invalid financial profile data.")

        detection_result = self._context_engine.detect(profile)
        recommendations = []

        if detection_result.primary_event:
            recommendations = self._recommendation_engine.get_recommendations(
                profile=profile,
                event=detection_result.primary_event,
                max_results=3,
            )

        return {
            "status": "success",
            "customer": {
                "id": profile.customerId,
                "name": profile.name,
                "health_score": profile.financialHealth,
                "health_tier": profile.health_tier,
                "saving_rate": profile.saving_rate,
                "behavior": profile.behavior,
                "surplus": profile.surplus,
            },
            "detected_events": detection_result.detected_events,
            "primary_event": detection_result.primary_event,
            "should_engage": detection_result.should_engage,
            "top_recommendations": [r.model_dump() for r in recommendations],
            "context_data": detection_result.context_data,
        }

    # ─────────────────────────────────────────────
    # PRIVATE HELPERS
    # ─────────────────────────────────────────────

    def _validate_profile(self, profile_data: dict) -> Optional[FinancialProfile]:
        """Validate and parse the profile dictionary into a FinancialProfile model."""
        try:
            return FinancialProfile(**profile_data)
        except Exception as exc:
            logger.error(f"Profile validation failed: {exc}")
            return None

    def _validate_context(self, context_data: dict) -> Optional[ConversationContext]:
        """Validate and parse the context dictionary into a ConversationContext model."""
        try:
            return ConversationContext(**context_data)
        except Exception as exc:
            logger.error(f"Context validation failed: {exc}")
            return None

    def _error_response(self, message: str) -> dict:
        """Return a structured error response."""
        return {
            "status": "error",
            "message": message,
            "quickReplies": [],
            "recommendationAvailable": False,
            "confidence": 0.0,
            "nextAction": "error",
        }

    def _build_fallback_rec(
        self, product_id: str, profile: FinancialProfile
    ) -> Optional[ProductRecommendation]:
        """Build a fallback recommendation for a specific product ID."""
        # Try getting any event that works
        for event in ["salary_credited", "idle_money", "savings_improved"]:
            recs = self._recommendation_engine.get_recommendations(profile, event, max_results=5)
            match = next((r for r in recs if r.product_id == product_id), None)
            if match:
                return match
        return None


# ─────────────────────────────────────────────
# CLI DEMO — run this file directly to see a demo
# ─────────────────────────────────────────────

def run_demo():
    """
    Demonstrates the AI Companion with a sample customer profile.
    Simulates a complete conversation flow including:
    1. Initial analysis
    2. First AI message
    3. Customer reply
    4. Recommendation display
    5. Explanation request
    """
    print("\n" + "="*65)
    print("  AI WEALTH COMPANION -- DEMO")
    print("="*65)

    # Load sample profile
    sample_profile_path = PROJECT_ROOT / "sample_data" / "customer_profile.json"
    with open(sample_profile_path, "r") as f:
        profile = json.load(f)

    companion = AICompanion()

    # -- Step 1: Analyze the profile
    print("\n[STEP 1] Profile Analysis\n" + "-"*45)
    analysis = companion.analyze(profile)
    print(f"Customer    : {analysis['customer']['name']} (ID: {analysis['customer']['id']})")
    print(f"Health Score: {analysis['customer']['health_score']}/100 ({analysis['customer']['health_tier'].upper()})")
    print(f"Saving Rate : {analysis['customer']['saving_rate']}%")
    print(f"Events      : {analysis['detected_events']}")
    print(f"Engage?     : {'Yes' if analysis['should_engage'] else 'No'}")

    # -- Step 2: Initial AI message
    print("\n[STEP 2] Initial AI Message\n" + "-"*45)
    response = companion.process(profile)
    print(f"Message     : {response.get('message', 'N/A')}")
    print(f"Quick Replies: {response.get('quickReplies', [])}")
    print(f"Event       : {response.get('event_type', 'N/A')}")
    print(f"Confidence  : {response.get('confidence', 0):.0%}")

    # -- Step 3: Customer selects "Plan This Month"
    print("\n[STEP 3] Customer clicks 'Plan This Month'\n" + "-"*45)
    context = {
        "customerId": profile["customerId"],
        "event": "salary_credited",
        "current_phase": 1,
        "last_reply": None,
        "recommendation_shown": False,
        "recommendation_declined": False,
        "session_data": {},
    }
    response2 = companion.reply(profile, context, "Plan This Month")
    print(f"Message     : {response2.get('message', 'N/A')}")
    print(f"Quick Replies: {response2.get('quickReplies', [])}")

    # -- Step 4: Customer selects "Show Recommendations"
    print("\n[STEP 4] Customer clicks 'Show Recommendations'\n" + "-"*45)
    context2 = {
        "customerId": profile["customerId"],
        "event": "salary_credited",
        "current_phase": 2,
        "last_reply": "Plan This Month",
        "recommendation_shown": False,
        "recommendation_declined": False,
        "session_data": {},
    }
    response3 = companion.reply(profile, context2, "Show Recommendations")
    print(f"Message     : {response3.get('message', 'N/A')}")
    print(f"Recommendations: {len(response3.get('recommendations') or [])}")
    if response3.get("recommendations"):
        for i, rec in enumerate(response3["recommendations"], 1):
            print(f"\n  [{i}] {rec['product_name']}")
            print(f"      Suggested Amount : Rs.{rec['suggested_amount']:,.0f}")
            print(f"      Risk Level       : {rec['risk_level']}")
            print(f"      Confidence       : {int(rec['confidence_score'] * 100)}% -- {rec['confidence_label']}")
            print(f"      Why Recommended  : {rec['why_recommended'][:80]}...")

    # -- Step 5: Customer asks "Know Why"
    print("\n[STEP 5] Customer clicks 'Know Why'\n" + "-"*45)
    context3 = {
        "customerId": profile["customerId"],
        "event": "salary_credited",
        "current_phase": 3,
        "last_reply": "Show Recommendations",
        "recommendation_shown": True,
        "recommendation_declined": False,
        "session_data": {},
    }
    response4 = companion.reply(profile, context3, "Know Why")
    print(f"Explanation :\n{response4.get('message', 'N/A')}")

    # -- Step 6: Full Recommendation Detail
    print("\n[STEP 6] Full Recommendation for RD_001\n" + "-"*45)
    full = companion.get_full_explanation(profile, "RD_001", "salary_credited")
    if full.get("explanation"):
        exp = full["explanation"]
        print(f"Headline    : {exp.get('headline')}")
        print(f"Body        : {exp.get('body', '')[:120]}...")
        print(f"Risk        : {exp.get('risk_disclosure')}")
        print(f"Confidence  : {exp.get('confidence_note')}")

    print("\n" + "="*65)
    print("  DEMO COMPLETE")
    print("="*65 + "\n")


if __name__ == "__main__":
    run_demo()
