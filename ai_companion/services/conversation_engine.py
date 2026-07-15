"""
conversation_engine.py — Conversation Selection and Flow Engine.

This engine selects the correct conversation flow JSON based on the detected event,
fills message templates with real customer data, and manages conversation phases.

Design:
    - Loads conversation flow files from the conversations/ directory.
    - Selects the appropriate phase based on the customer's last quick reply.
    - Fills all {template} placeholders with real values from context data.
    - Returns a fully-formed AIResponse object ready for the API layer.
"""

from __future__ import annotations
import json
import logging
import re
from pathlib import Path

from models.schemas import (
    FinancialProfile,
    AIResponse,
    ConversationContext,
    EventDetectionResult,
)

logger = logging.getLogger(__name__)

# Absolute path to the conversations directory
CONVERSATIONS_DIR = Path(__file__).parent.parent / "conversations"


class ConversationEngine:
    """
    Manages conversation flow selection, template filling, and phase progression.

    The engine works in three steps:
    1. LOAD: Find and load the conversation flow file for the detected event.
    2. SELECT: Find the correct phase based on the customer's last quick reply.
    3. RENDER: Fill all {placeholder} values with real context data.

    Usage:
        engine = ConversationEngine()
        response = engine.get_response(profile, detection_result, context)
    """

    def __init__(self):
        """Load all conversation flows from the conversations/ directory."""
        self._conversations: dict[str, dict] = {}
        self._load_all_conversations()

    def _load_all_conversations(self) -> None:
        """
        Loads all conversation JSON files from the conversations/ directory.
        Files are keyed by their event name (filename without .json).
        """
        if not CONVERSATIONS_DIR.exists():
            logger.error(f"Conversations directory not found: {CONVERSATIONS_DIR}")
            return

        for filepath in CONVERSATIONS_DIR.glob("*.json"):
            event_name = filepath.stem  # filename without extension
            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self._conversations[event_name] = data
                logger.debug(f"Loaded conversation flow: {event_name}")
            except (json.JSONDecodeError, OSError) as exc:
                logger.error(f"Failed to load conversation '{filepath.name}': {exc}")

        logger.info(f"Loaded {len(self._conversations)} conversation flows")

    def get_response(
        self,
        profile: FinancialProfile,
        detection_result: EventDetectionResult,
        context: ConversationContext | None = None,
    ) -> AIResponse:
        """
        Generate the appropriate AI response based on detected event and conversation context.

        Args:
            profile: The customer's financial profile.
            detection_result: Output from the ContextEngine with detected events.
            context: Optional current conversation context (phase, last reply).

        Returns:
            AIResponse: A fully-formed response ready for the frontend.
        """
        if not detection_result.should_engage:
            return self._silent_response(profile)

        event = detection_result.primary_event
        context_data = detection_result.context_data

        # Retrieve the conversation flow for this event
        conversation = self._conversations.get(event)
        if not conversation:
            logger.warning(f"No conversation flow found for event: {event}")
            return self._generic_fallback(profile, event, context_data)

        # Determine which phase to render
        phase_data = self._select_phase(conversation, context)

        if not phase_data:
            logger.warning(f"No matching phase found for event '{event}', context: {context}")
            return self._render_fallback(conversation, context_data, event)

        # Render the phase into an AIResponse
        return self._render_phase(phase_data, context_data, event, conversation)

    def _select_phase(
        self,
        conversation: dict,
        context: ConversationContext | None,
    ) -> dict | None:
        """
        Select the appropriate conversation phase based on the current context.

        Logic:
        - If no context (first message), select phase 1.
        - If context has a last_reply, find the phase whose condition matches that reply.
        - Falls back to phase 1 if no match is found.

        Args:
            conversation: The full conversation flow dictionary.
            context: Current conversation context.

        Returns:
            The matching phase dictionary, or None if no match.
        """
        phases: list[dict] = conversation.get("phases", [])

        # No context means first message — use phase 1 with "always" condition
        if not context or not context.last_reply:
            for phase in phases:
                if phase.get("phase") == 1 and phase.get("condition") == "always":
                    return phase
            # Fallback to first phase
            return phases[0] if phases else None

        # Match phase based on last customer reply
        last_reply = context.last_reply
        for phase in phases:
            condition = phase.get("condition", "")
            if self._condition_matches(condition, last_reply):
                return phase

        # No match found — stay on phase 1 as fallback
        for phase in phases:
            if phase.get("phase") == 1:
                return phase

        return phases[0] if phases else None

    def _condition_matches(self, condition: str, last_reply: str) -> bool:
        """
        Check if a phase condition matches the customer's last quick reply.

        Conditions take forms like:
        - "always" — matches any reply (only for phase 1)
        - "user_selected == 'Plan This Month'" — exact match
        - "user_selected in ['Option1', 'Option2']" — multi-match

        Args:
            condition: The condition string from the conversation JSON.
            last_reply: The customer's last selected quick reply.

        Returns:
            True if the condition matches the last reply.
        """
        if condition == "always":
            return False  # 'always' is only for phase 1 initial message

        # Handle: user_selected == 'value'
        eq_match = re.search(r"user_selected\s*==\s*'([^']+)'", condition)
        if eq_match:
            expected = eq_match.group(1)
            return last_reply.strip() == expected.strip()

        # Handle: user_selected in ['val1', 'val2', ...]
        in_match = re.search(r"user_selected\s+in\s+\[([^\]]+)\]", condition)
        if in_match:
            values_str = in_match.group(1)
            values = re.findall(r"'([^']+)'", values_str)
            return last_reply.strip() in [v.strip() for v in values]

        return False

    def _render_phase(
        self,
        phase: dict,
        context_data: dict,
        event: str,
        conversation: dict,
    ) -> AIResponse:
        """
        Fill the phase template with real values and build an AIResponse.

        Args:
            phase: The selected phase dictionary.
            context_data: Variables for template filling.
            event: The event code.
            conversation: The full conversation flow (for metadata).

        Returns:
            AIResponse with all fields populated.
        """
        # Fill message template with context data (safe — missing keys become empty string)
        raw_message = phase.get("message_template", "")
        message = self._fill_template(raw_message, context_data)

        quick_replies = phase.get("quickReplies", [])
        recommendation_available = phase.get("recommendationAvailable", False)
        confidence = float(phase.get("confidence", 0.85))
        next_action = phase.get("nextAction", "await_reply")
        phase_number = int(phase.get("phase", 1))
        tone = conversation.get("tone", "neutral")

        return AIResponse(
            message=message,
            quickReplies=quick_replies,
            recommendationAvailable=recommendation_available,
            recommendations=None,  # Filled by recommendation engine if needed
            confidence=confidence,
            nextAction=next_action,
            event_type=event,
            tone=tone,
            phase=phase_number,
        )

    def _fill_template(self, template: str, context_data: dict) -> str:
        """
        Replace all {placeholder} tokens in a template string with values.

        Uses Python's str.format_map with a defaultdict-like fallback so
        unknown keys don't raise errors — they are left empty.

        Args:
            template: String with {placeholder} tokens.
            context_data: Dictionary of values to substitute.

        Returns:
            Rendered string with placeholders replaced.
        """
        class SafeDict(dict):
            """Returns empty string for missing keys instead of raising KeyError."""
            def __missing__(self, key: str) -> str:
                return f"{{{key}}}"  # Return the original placeholder if missing

        try:
            return template.format_map(SafeDict(context_data))
        except Exception as exc:
            logger.warning(f"Template fill error: {exc} | Template: {template[:80]}")
            return template

    def _render_fallback(
        self, conversation: dict, context_data: dict, event: str
    ) -> AIResponse:
        """
        Render the fallback message from the conversation flow file.

        Used when no phase matches the current context.
        """
        fallback_msg = conversation.get("fallback_message", "How can I help you today?")
        fallback_replies = conversation.get("fallback_quickReplies", ["Show Details", "Maybe Later"])

        message = self._fill_template(fallback_msg, context_data)
        tone = conversation.get("tone", "neutral")

        return AIResponse(
            message=message,
            quickReplies=fallback_replies,
            recommendationAvailable=False,
            confidence=0.75,
            nextAction="await_reply",
            event_type=event,
            tone=tone,
            phase=1,
        )

    def _generic_fallback(
        self, profile: FinancialProfile, event: str, context_data: dict
    ) -> AIResponse:
        """
        Generic fallback when no conversation flow file exists for an event.
        """
        return AIResponse(
            message=f"Hi {profile.name}, I noticed some activity in your account. Would you like to review your financial summary?",
            quickReplies=["Show Summary", "Maybe Later"],
            recommendationAvailable=False,
            confidence=0.6,
            nextAction="await_reply",
            event_type=event,
            tone="neutral",
            phase=1,
        )

    def _silent_response(self, profile: FinancialProfile) -> AIResponse:
        """
        Returns a silent (no-message) response when no event is detected.
        The AI should NOT initiate a conversation when nothing is happening.
        """
        return AIResponse(
            message="",
            quickReplies=[],
            recommendationAvailable=False,
            confidence=1.0,
            nextAction="silent",
            event_type=None,
            tone="neutral",
            phase=0,
        )

    def list_available_events(self) -> list[str]:
        """Returns a list of all event codes with available conversation flows."""
        return sorted(self._conversations.keys())
