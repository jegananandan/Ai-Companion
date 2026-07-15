"""
intent_engine.py — Quick Reply Intent Detection Engine.

This engine interprets the customer's quick reply button selections and maps
them to structured intents. It handles:
    - Intent classification from quick reply text.
    - Phase progression decisions.
    - Declined / accepted recommendation tracking.
    - Sentiment inference (positive, negative, neutral).

Design:
    - Intent detection is purely based on quick reply labels — no NLP needed.
    - Intent categories drive the conversation flow decisions.
    - The engine is stateless; context is passed in and returned.
"""

from __future__ import annotations
import logging
from dataclasses import dataclass
from enum import Enum, auto

from models.schemas import ConversationContext

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────
# INTENT TAXONOMY
# ─────────────────────────────────────────────

class IntentCategory(str, Enum):
    """
    High-level categories of customer intent.
    These drive the conversation flow and recommendation logic.
    """
    EXPLORE = "explore"              # Customer wants to know more
    ACCEPT_RECOMMENDATION = "accept" # Customer wants to proceed with recommendation
    DECLINE = "decline"              # Customer is not interested right now
    REQUEST_EXPLANATION = "explain"  # Customer wants to know why
    VIEW_DETAILS = "details"         # Customer wants to see data/breakdown
    MONITORING = "monitoring"        # Customer wants passive monitoring
    INITIATE_ACTION = "action"       # Customer wants to take immediate action
    COMPARE = "compare"              # Customer wants to compare options
    UNKNOWN = "unknown"              # Unable to classify


class Sentiment(str, Enum):
    """Customer sentiment inferred from their quick reply choice."""
    POSITIVE = "positive"
    NEUTRAL = "neutral"
    NEGATIVE = "negative"


# ─────────────────────────────────────────────
# INTENT MAPS
# ─────────────────────────────────────────────

# Maps quick reply text → (IntentCategory, Sentiment)
INTENT_MAP: dict[str, tuple[IntentCategory, Sentiment]] = {
    # Explore / Engage
    "plan this month":              (IntentCategory.EXPLORE, Sentiment.POSITIVE),
    "let's explore":                (IntentCategory.EXPLORE, Sentiment.POSITIVE),
    "tell me more":                 (IntentCategory.EXPLORE, Sentiment.POSITIVE),
    "show me how":                  (IntentCategory.EXPLORE, Sentiment.POSITIVE),
    "yes, show me":                 (IntentCategory.EXPLORE, Sentiment.POSITIVE),
    "yes, let's grow it":           (IntentCategory.EXPLORE, Sentiment.POSITIVE),
    "yes, make it count":           (IntentCategory.EXPLORE, Sentiment.POSITIVE),
    "show me what happened":        (IntentCategory.EXPLORE, Sentiment.NEUTRAL),
    "show details":                 (IntentCategory.VIEW_DETAILS, Sentiment.NEUTRAL),
    "show insights":                (IntentCategory.VIEW_DETAILS, Sentiment.NEUTRAL),
    "show impact":                  (IntentCategory.VIEW_DETAILS, Sentiment.NEUTRAL),
    "check balance":                (IntentCategory.VIEW_DETAILS, Sentiment.NEUTRAL),
    "show options":                 (IntentCategory.VIEW_DETAILS, Sentiment.NEUTRAL),
    "show tips":                    (IntentCategory.VIEW_DETAILS, Sentiment.NEUTRAL),
    "give me tips":                 (IntentCategory.VIEW_DETAILS, Sentiment.NEUTRAL),
    "what's next?":                 (IntentCategory.EXPLORE, Sentiment.POSITIVE),

    # Recommendation Accept / Action
    "show recommendations":         (IntentCategory.ACCEPT_RECOMMENDATION, Sentiment.POSITIVE),
    "start now":                    (IntentCategory.INITIATE_ACTION, Sentiment.POSITIVE),
    "invest it":                    (IntentCategory.ACCEPT_RECOMMENDATION, Sentiment.POSITIVE),
    "invest this savings":          (IntentCategory.ACCEPT_RECOMMENDATION, Sentiment.POSITIVE),
    "put it to work":               (IntentCategory.ACCEPT_RECOMMENDATION, Sentiment.POSITIVE),
    "proceed with prepayment":      (IntentCategory.INITIATE_ACTION, Sentiment.POSITIVE),
    "pay now":                      (IntentCategory.INITIATE_ACTION, Sentiment.POSITIVE),
    "get a quote":                  (IntentCategory.INITIATE_ACTION, Sentiment.POSITIVE),
    "show me":                      (IntentCategory.EXPLORE, Sentiment.POSITIVE),
    "help me reduce":               (IntentCategory.ACCEPT_RECOMMENDATION, Sentiment.POSITIVE),
    "help me rebalance":            (IntentCategory.ACCEPT_RECOMMENDATION, Sentiment.POSITIVE),
    "help me adjust":               (IntentCategory.ACCEPT_RECOMMENDATION, Sentiment.POSITIVE),
    "help me budget":               (IntentCategory.ACCEPT_RECOMMENDATION, Sentiment.POSITIVE),
    "show recovery plan":           (IntentCategory.ACCEPT_RECOMMENDATION, Sentiment.POSITIVE),
    "track my progress":            (IntentCategory.ACCEPT_RECOMMENDATION, Sentiment.POSITIVE),

    # Explanation
    "know why":                     (IntentCategory.REQUEST_EXPLANATION, Sentiment.NEUTRAL),
    "know why this works":          (IntentCategory.REQUEST_EXPLANATION, Sentiment.NEUTRAL),
    "how much can i save?":         (IntentCategory.REQUEST_EXPLANATION, Sentiment.NEUTRAL),
    "calculate my need":            (IntentCategory.REQUEST_EXPLANATION, Sentiment.NEUTRAL),
    "know more":                    (IntentCategory.REQUEST_EXPLANATION, Sentiment.NEUTRAL),

    # Compare
    "compare":                      (IntentCategory.COMPARE, Sentiment.NEUTRAL),
    "compare options":              (IntentCategory.COMPARE, Sentiment.NEUTRAL),
    "compare products":             (IntentCategory.COMPARE, Sentiment.NEUTRAL),
    "compare both":                 (IntentCategory.COMPARE, Sentiment.NEUTRAL),
    "show sip options":             (IntentCategory.COMPARE, Sentiment.NEUTRAL),
    "show rd options":              (IntentCategory.COMPARE, Sentiment.NEUTRAL),
    "auto sweep":                   (IntentCategory.ACCEPT_RECOMMENDATION, Sentiment.POSITIVE),
    "fixed deposit":                (IntentCategory.ACCEPT_RECOMMENDATION, Sentiment.POSITIVE),
    "sip":                          (IntentCategory.ACCEPT_RECOMMENDATION, Sentiment.POSITIVE),
    "low risk":                     (IntentCategory.EXPLORE, Sentiment.POSITIVE),
    "medium risk":                  (IntentCategory.EXPLORE, Sentiment.POSITIVE),

    # Monitoring / Passive
    "keep monitoring":              (IntentCategory.MONITORING, Sentiment.NEUTRAL),
    "keep it up":                   (IntentCategory.MONITORING, Sentiment.POSITIVE),
    "good advice":                  (IntentCategory.MONITORING, Sentiment.POSITIVE),
    "i'll do it":                   (IntentCategory.MONITORING, Sentiment.POSITIVE),
    "i'm okay":                     (IntentCategory.MONITORING, Sentiment.NEUTRAL),
    "i'm aware":                    (IntentCategory.MONITORING, Sentiment.NEUTRAL),
    "i'll handle it":               (IntentCategory.MONITORING, Sentiment.NEUTRAL),
    "it's expected":                (IntentCategory.MONITORING, Sentiment.NEUTRAL),
    "it's fine":                    (IntentCategory.MONITORING, Sentiment.NEUTRAL),
    "it's worth it":                (IntentCategory.MONITORING, Sentiment.NEUTRAL),
    "it's a treat":                 (IntentCategory.MONITORING, Sentiment.POSITIVE),
    "that's okay":                  (IntentCategory.MONITORING, Sentiment.NEUTRAL),
    "i have coverage elsewhere":    (IntentCategory.MONITORING, Sentiment.NEUTRAL),
    "set budget":                   (IntentCategory.MONITORING, Sentiment.POSITIVE),
    "set budget alert":             (IntentCategory.MONITORING, Sentiment.POSITIVE),
    "set reminders":                (IntentCategory.MONITORING, Sentiment.POSITIVE),
    "schedule it":                  (IntentCategory.INITIATE_ACTION, Sentiment.NEUTRAL),
    "remind me tomorrow":           (IntentCategory.MONITORING, Sentiment.NEUTRAL),

    # Decline
    "maybe later":                  (IntentCategory.DECLINE, Sentiment.NEUTRAL),
    "not right now":                (IntentCategory.DECLINE, Sentiment.NEUTRAL),
    "not interested":               (IntentCategory.DECLINE, Sentiment.NEGATIVE),
    "not now":                      (IntentCategory.DECLINE, Sentiment.NEUTRAL),
    "no":                           (IntentCategory.DECLINE, Sentiment.NEGATIVE),
    "i'll decide later":            (IntentCategory.DECLINE, Sentiment.NEUTRAL),
}


@dataclass
class IntentResult:
    """
    Result of intent classification for a quick reply selection.

    Attributes:
        raw_reply: The original quick reply string from the customer.
        intent: The classified intent category.
        sentiment: Inferred customer sentiment.
        is_decline: Whether this is a declination (should not push further).
        is_action: Whether this requires immediate action (payment, etc.).
        is_explanation_request: Whether the customer wants to know why.
        is_recommendation_request: Whether the customer is open to recommendations.
        updated_context: The updated conversation context after this reply.
    """
    raw_reply: str
    intent: IntentCategory
    sentiment: Sentiment
    is_decline: bool
    is_action: bool
    is_explanation_request: bool
    is_recommendation_request: bool
    updated_context: ConversationContext


class IntentEngine:
    """
    Classifies customer quick reply selections into structured intents.

    The intent engine is the bridge between the customer's button clicks
    and the conversation/recommendation engines. It ensures:
    - Declined offers are respected and not repeated.
    - Action intents trigger appropriate backend calls.
    - Explanation requests route to the explanation engine.
    - Recommendation requests route to the recommendation engine.

    Usage:
        engine = IntentEngine()
        result = engine.classify(reply="Know Why", context=current_context)
    """

    def classify(
        self, reply: str, context: ConversationContext
    ) -> IntentResult:
        """
        Classify a quick reply selection into a structured intent.

        Args:
            reply: The text of the quick reply button the customer clicked.
            context: The current conversation context.

        Returns:
            IntentResult with full classification and updated context.
        """
        normalized = reply.lower().strip()
        intent, sentiment = INTENT_MAP.get(
            normalized, (IntentCategory.UNKNOWN, Sentiment.NEUTRAL)
        )

        if intent == IntentCategory.UNKNOWN:
            logger.debug(f"Unknown intent for reply: '{reply}' — using EXPLORE as default")
            intent = IntentCategory.EXPLORE
            sentiment = Sentiment.NEUTRAL

        is_decline = intent == IntentCategory.DECLINE
        is_action = intent == IntentCategory.INITIATE_ACTION
        is_explanation = intent == IntentCategory.REQUEST_EXPLANATION
        is_recommendation = intent in (
            IntentCategory.ACCEPT_RECOMMENDATION,
            IntentCategory.EXPLORE,
        )

        # Update context state
        updated_context = ConversationContext(
            customerId=context.customerId,
            event=context.event,
            current_phase=self._next_phase(context.current_phase, is_decline),
            last_reply=reply,
            recommendation_shown=context.recommendation_shown,
            recommendation_declined=(context.recommendation_declined or is_decline),
            session_data=context.session_data,
        )

        logger.debug(
            f"Intent classified: '{reply}' → {intent.value} | "
            f"Sentiment: {sentiment.value} | Decline: {is_decline}"
        )

        return IntentResult(
            raw_reply=reply,
            intent=intent,
            sentiment=sentiment,
            is_decline=is_decline,
            is_action=is_action,
            is_explanation_request=is_explanation,
            is_recommendation_request=is_recommendation,
            updated_context=updated_context,
        )

    @staticmethod
    def _next_phase(current_phase: int, is_decline: bool) -> int:
        """
        Determine next conversation phase.
        Declines do not advance the phase.
        """
        if is_decline:
            return current_phase
        return min(current_phase + 1, 3)

    def get_graceful_decline_response(self, name: str) -> str:
        """
        Returns a graceful response when the customer declines a recommendation.
        Randomly selects from a pool to avoid repetitive messages.

        Args:
            name: Customer's first name for personalization.

        Returns:
            A friendly acknowledgement message.
        """
        responses = [
            f"No problem, {name}! I'll keep monitoring your finances quietly. Let me know if you ever need anything. 😊",
            f"Understood, {name}! I'm always here when you're ready. Take your time!",
            f"That's perfectly fine, {name}. I'll check back if something important comes up. 👍",
            f"No worries, {name}! Your finances are in good shape. I'll keep watch! 🌟",
        ]
        import random
        return random.choice(responses)

    def should_show_recommendation(
        self, intent_result: IntentResult, context: ConversationContext
    ) -> bool:
        """
        Determines whether the recommendation engine should be invoked.

        Rules:
        - Only if customer shows interest (ACCEPT_RECOMMENDATION or EXPLORE).
        - Only if recommendation has not been declined this session.
        - Only if recommendation hasn't already been shown.

        Args:
            intent_result: The classified intent.
            context: Current conversation context.

        Returns:
            True if the recommendation engine should be triggered.
        """
        if context.recommendation_declined:
            return False
        if context.recommendation_shown:
            return False
        if intent_result.is_decline:
            return False
        return intent_result.is_recommendation_request
