"""
context_engine.py — Context Detection Engine for the AI Wealth Companion.

This engine analyzes a customer's FinancialProfile and detects all meaningful
financial events. It computes context variables needed to fill message templates
and ranks events by priority so the most important one is addressed first.

Design:
    - Each event has a detection rule (a callable that checks the profile).
    - Events are sorted by priority (lower number = higher priority).
    - Context data is computed once and passed through the pipeline.
"""

from __future__ import annotations
import logging
from dataclasses import dataclass, field
from typing import Callable

from models.schemas import FinancialProfile, EventDetectionResult

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────
# EVENT PRIORITY REGISTRY
# ─────────────────────────────────────────────

# Maps event_code -> priority (lower = more urgent)
EVENT_PRIORITIES: dict[str, int] = {
    "salary_credited": 1,
    "salary_delayed": 1,
    "low_balance": 1,
    "bill_due": 1,
    "financial_health_drop": 2,
    "emi_completed": 2,
    "high_balance": 2,
    "idle_money": 2,
    "investment_ready": 2,
    "insurance_gap_detected": 2,
    "loan_prepayment_opportunity": 2,
    "savings_improved": 3,
    "financial_health_improved": 3,
    "spending_reduced": 4,
    "shopping_decrease": 4,
    "dining_decrease": 4,
    "shopping_increase": 3,
    "dining_increase": 4,
    "bill_increase": 3,
}


@dataclass
class EventRule:
    """
    Defines a single event detection rule.

    Attributes:
        event_code: The unique string code for this event.
        description: Human-readable description of what this rule detects.
        detector: A callable that takes a FinancialProfile and returns True if the event is active.
        priority: Priority ranking (1 = most urgent, higher = less urgent).
    """
    event_code: str
    description: str
    detector: Callable[[FinancialProfile], bool]
    priority: int = field(default=5)


class ContextEngine:
    """
    Analyzes a FinancialProfile and detects all active financial events.

    This engine is the first step in the AI pipeline. It determines:
    1. Which events have occurred.
    2. What context data (template variables) should be computed.
    3. Which event is the highest priority to address.

    Usage:
        engine = ContextEngine()
        result = engine.detect(profile)
        if result.should_engage:
            primary_event = result.primary_event
    """

    def __init__(self):
        """Initialize the context engine with all event detection rules."""
        self._rules: list[EventRule] = self._build_rules()

    def _build_rules(self) -> list[EventRule]:
        """
        Builds and returns the complete list of event detection rules.
        Each rule is a pure function that inspects the FinancialProfile.
        """
        return [
            # ── High-Priority Events ─────────────────────────────────
            EventRule(
                event_code="salary_credited",
                description="Salary was credited this period",
                detector=lambda p: "salary_credited" in p.events,
                priority=1,
            ),
            EventRule(
                event_code="salary_delayed",
                description="Salary has not been received by expected date",
                detector=lambda p: "salary_delayed" in p.events,
                priority=1,
            ),
            EventRule(
                event_code="low_balance",
                description="Account balance is critically low (below 30% of monthly income)",
                detector=lambda p: p.averageBalance < p.income * 0.30,
                priority=1,
            ),
            EventRule(
                event_code="bill_due",
                description="A bill is due very soon",
                detector=lambda p: "bill_due" in p.events,
                priority=1,
            ),

            # ── Medium-Priority Events ───────────────────────────────
            EventRule(
                event_code="financial_health_drop",
                description="Financial health score dropped by 10+ points",
                detector=lambda p: "financial_health_drop" in p.events,
                priority=2,
            ),
            EventRule(
                event_code="emi_completed",
                description="Last EMI payment has been made",
                detector=lambda p: "emi_completed" in p.events,
                priority=2,
            ),
            EventRule(
                event_code="high_balance",
                description="Balance consistently above 5x monthly income",
                detector=lambda p: p.averageBalance > p.income * 5,
                priority=2,
            ),
            EventRule(
                event_code="idle_money",
                description="Significant idle money in savings account",
                detector=lambda p: (
                    p.averageBalance > p.income * 3
                    and "idle_money" not in p.events  # avoid double-trigger
                    and p.financialHealth >= 55
                ),
                priority=2,
            ),
            EventRule(
                event_code="investment_ready",
                description="Customer profile qualifies for first investment",
                detector=lambda p: (
                    p.financialHealth >= 75
                    and p.saving_rate >= 15
                    and p.averageBalance > p.income * 2
                    and "investment_ready" in p.events
                ),
                priority=2,
            ),
            EventRule(
                event_code="insurance_gap_detected",
                description="No active insurance product detected",
                detector=lambda p: (
                    "insurance_gap_detected" in p.events
                    and p.income >= 40000
                    and p.financialHealth >= 50
                ),
                priority=2,
            ),
            EventRule(
                event_code="loan_prepayment_opportunity",
                description="Customer has enough balance to prepay part of loan",
                detector=lambda p: "loan_prepayment_opportunity" in p.events,
                priority=2,
            ),

            # ── Lower-Priority Events ────────────────────────────────
            EventRule(
                event_code="savings_improved",
                description="Savings rate improved significantly",
                detector=lambda p: (
                    "savings_improved" in [i.lower().split()[0] for i in p.insights]
                    or "savings_improved" in p.events
                    or p.saving_rate >= 20
                ),
                priority=3,
            ),
            EventRule(
                event_code="financial_health_improved",
                description="Financial health score improved this period",
                detector=lambda p: "financial_health_improved" in p.events,
                priority=3,
            ),
            EventRule(
                event_code="shopping_increase",
                description="Shopping expenses increased significantly",
                detector=lambda p: "shopping_increase" in p.events,
                priority=3,
            ),
            EventRule(
                event_code="bill_increase",
                description="Monthly bills have increased",
                detector=lambda p: "bill_increase" in p.events,
                priority=3,
            ),
            EventRule(
                event_code="spending_reduced",
                description="Total spending has reduced meaningfully",
                detector=lambda p: "spending_reduced" in p.events,
                priority=4,
            ),
            EventRule(
                event_code="shopping_decrease",
                description="Shopping expenses reduced significantly",
                detector=lambda p: "shopping_decrease" in p.events,
                priority=4,
            ),
            EventRule(
                event_code="dining_increase",
                description="Dining expenses increased significantly",
                detector=lambda p: "dining_increase" in p.events,
                priority=4,
            ),
            EventRule(
                event_code="dining_decrease",
                description="Dining expenses reduced significantly",
                detector=lambda p: "dining_decrease" in p.events,
                priority=4,
            ),
        ]

    def detect(self, profile: FinancialProfile) -> EventDetectionResult:
        """
        Run all event detection rules against the given profile.

        Args:
            profile: The customer's financial profile.

        Returns:
            EventDetectionResult with all detected events, primary event,
            engagement flag, and computed context data.
        """
        detected: list[tuple[int, str]] = []  # (priority, event_code)

        for rule in self._rules:
            try:
                if rule.detector(profile):
                    detected.append((rule.priority, rule.event_code))
                    logger.debug(f"Event detected: {rule.event_code} (priority={rule.priority})")
            except Exception as exc:
                logger.warning(f"Error evaluating rule '{rule.event_code}': {exc}")

        # Sort by priority (ascending — lower is more urgent)
        detected.sort(key=lambda x: x[0])

        detected_event_codes = [e[1] for e in detected]
        primary_event = detected_event_codes[0] if detected_event_codes else None
        should_engage = len(detected_event_codes) > 0

        # Compute context data for template filling
        context_data = self._compute_context_data(profile, primary_event)

        logger.info(
            f"Customer {profile.customerId} | "
            f"Detected events: {detected_event_codes} | "
            f"Primary: {primary_event}"
        )

        return EventDetectionResult(
            detected_events=detected_event_codes,
            primary_event=primary_event,
            should_engage=should_engage,
            context_data=context_data,
        )

    def _compute_context_data(
        self, profile: FinancialProfile, primary_event: str | None
    ) -> dict:
        """
        Compute all template variables from the financial profile.

        These variables are used to fill message templates with real numbers
        from the customer's profile.

        Args:
            profile: The customer's financial profile.
            primary_event: The highest-priority detected event.

        Returns:
            Dictionary of context variables for template filling.
        """
        surplus = profile.surplus
        emergency_fund_target = round(profile.expenses * 3, -2)
        emergency_monthly = round(emergency_fund_target / 12, -2)
        months_to_goal = max(6, round(emergency_fund_target / max(1, emergency_monthly)))

        # Idle money calculation (balance above 2x income threshold)
        idle_threshold = profile.income * 2
        idle_amount = max(0, profile.averageBalance - idle_threshold)

        # FD suggestion: 40% of idle or surplus balance
        fd_suggestion = max(10000, round(idle_amount * 0.4, -3))

        # RD suggestion: 20% of surplus or minimum viable
        rd_suggestion = max(500, round(surplus * 0.20, -2))

        # SIP suggestion: 10-15% of income
        sip_suggestion = max(500, round(profile.income * 0.12, -2))

        # Estimated savings improvement %
        savings_change_pct = 8  # Default — should be overridden by real insight data

        # Potential FD return
        fd_return_pct = 7.25
        fd_maturity = round(fd_suggestion * (1 + (fd_return_pct / 100) * 1), 2)

        # Auto sweep threshold
        auto_sweep_threshold = round(profile.income * 1.5, -3)

        # SIP 5-year projection at 11.5% CAGR
        sip_5yr = round(sip_suggestion * 12 * 5 * 1.35, -3)

        return {
            # Profile variables
            "name": profile.name,
            "customerId": profile.customerId,
            "income": f"{profile.income:,.0f}",
            "expenses": f"{profile.expenses:,.0f}",
            "savings": f"{profile.savings:,.0f}",
            "averageBalance": f"{profile.averageBalance:,.0f}",
            "financialHealth": profile.financialHealth,
            "behavior": profile.behavior,
            "saving_rate": profile.saving_rate,
            "saving_rate_label": self._saving_rate_label(profile.saving_rate),
            "surplus": f"{surplus:,.0f}",
            "health_tier": profile.health_tier,

            # Event-derived variables
            "primary_event": primary_event or "general",

            # Emergency fund
            "emergency_fund_target": f"{emergency_fund_target:,.0f}",
            "monthly_contribution": f"{emergency_monthly:,.0f}",
            "months_to_goal": months_to_goal,

            # Idle money
            "idle_amount": f"{idle_amount:,.0f}",
            "idle_threshold": f"{idle_threshold:,.0f}",
            "potential_return_pct": 6.5,
            "potential_return_amount": f"{round(idle_amount * 0.065, -2):,.0f}",

            # Product suggestions
            "rd_amount": f"{rd_suggestion:,.0f}",
            "fd_amount": f"{fd_suggestion:,.0f}",
            "sip_amount": f"{sip_suggestion:,.0f}",
            "fd_maturity": f"{fd_maturity:,.0f}",
            "sip_5yr_value": f"{sip_5yr:,.0f}",

            # Savings improvement
            "savings_change_pct": savings_change_pct,

            # Auto sweep
            "auto_sweep_threshold": f"{auto_sweep_threshold:,.0f}",
            "auto_sweep_gain": f"{round(idle_amount * (0.065 - 0.035), -2):,.0f}",

            # Insurance
            "suggested_coverage": "50,00,000",
            "monthly_premium": f"{round(profile.income * 0.01, -2):,.0f}",
            "coverage_amount": "₹50 Lakh",

            # Insights summary
            "insights_summary": "; ".join(profile.insights[:2]) if profile.insights else "No new insights",
            "recommendation_count": 2,
        }

    @staticmethod
    def _saving_rate_label(rate: float) -> str:
        """Returns a qualitative label for a given savings rate percentage."""
        if rate >= 30:
            return "exceptional"
        elif rate >= 20:
            return "excellent"
        elif rate >= 15:
            return "good"
        elif rate >= 10:
            return "average"
        else:
            return "below average"
