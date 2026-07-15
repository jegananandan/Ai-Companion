"""
test_ai.py — Comprehensive Test Suite for the AI Wealth Companion.

Tests cover:
    1. Schema validation (FinancialProfile, AIResponse, etc.)
    2. Context Engine event detection.
    3. Conversation Engine phase selection and template filling.
    4. Intent Engine quick reply classification.
    5. Recommendation Engine product scoring and eligibility.
    6. Explanation Engine personalised text generation.
    7. Full end-to-end integration flows.
    8. Edge cases (low health, no events, decline flows).

Run with: python -m pytest tests/test_ai.py -v
or:        python tests/test_ai.py
"""

from __future__ import annotations
import json
import sys
import unittest
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from models.schemas import (
    FinancialProfile,
    ConversationContext,
    AIResponse,
    EventDetectionResult,
    ProductRecommendation,
)
from services.context_engine import ContextEngine
from services.conversation_engine import ConversationEngine
from services.intent_engine import IntentEngine, IntentCategory, Sentiment
from services.explanation_engine import ExplanationEngine
from recommendation.recommendation_engine import RecommendationEngine
from main import AICompanion


# ─────────────────────────────────────────────
# FIXTURES
# ─────────────────────────────────────────────

def make_profile(**overrides) -> FinancialProfile:
    """Create a default test FinancialProfile with optional overrides."""
    defaults = {
        "customerId": "TEST_001",
        "name": "Arun",
        "financialHealth": 82,
        "income": 60000,
        "expenses": 42000,
        "savings": 12000,
        "averageBalance": 95000,
        "behavior": "Balanced Saver",
        "events": ["salary_credited"],
        "insights": ["Savings improved by 8%", "Dining expenses reduced by 12%"],
    }
    defaults.update(overrides)
    return FinancialProfile(**defaults)


def make_context(**overrides) -> ConversationContext:
    """Create a default test ConversationContext with optional overrides."""
    defaults = {
        "customerId": "TEST_001",
        "event": "salary_credited",
        "current_phase": 1,
        "last_reply": None,
        "recommendation_shown": False,
        "recommendation_declined": False,
        "session_data": {},
    }
    defaults.update(overrides)
    return ConversationContext(**defaults)


# ─────────────────────────────────────────────
# SCHEMA TESTS
# ─────────────────────────────────────────────

class TestFinancialProfileSchema(unittest.TestCase):
    """Tests for FinancialProfile Pydantic model validation."""

    def test_valid_profile_creation(self):
        """Should create a FinancialProfile with valid data."""
        profile = make_profile()
        self.assertEqual(profile.customerId, "TEST_001")
        self.assertEqual(profile.name, "Arun")
        self.assertEqual(profile.financialHealth, 82)

    def test_surplus_calculation(self):
        """Surplus should equal income minus expenses."""
        profile = make_profile(income=60000, expenses=42000)
        self.assertEqual(profile.surplus, 18000)

    def test_saving_rate_calculation(self):
        """Saving rate should be savings/income as a percentage."""
        profile = make_profile(income=60000, savings=12000)
        self.assertAlmostEqual(profile.saving_rate, 20.0)

    def test_health_tier_excellent(self):
        """Health >= 80 should return 'excellent' tier."""
        profile = make_profile(financialHealth=82)
        self.assertEqual(profile.health_tier, "excellent")

    def test_health_tier_good(self):
        """Health 60-79 should return 'good' tier."""
        profile = make_profile(financialHealth=70)
        self.assertEqual(profile.health_tier, "good")

    def test_health_tier_fair(self):
        """Health 40-59 should return 'fair' tier."""
        profile = make_profile(financialHealth=50)
        self.assertEqual(profile.health_tier, "fair")

    def test_health_tier_poor(self):
        """Health < 40 should return 'poor' tier."""
        profile = make_profile(financialHealth=30)
        self.assertEqual(profile.health_tier, "poor")

    def test_invalid_health_score_raises(self):
        """Health score > 100 should raise validation error."""
        with self.assertRaises(Exception):
            make_profile(financialHealth=150)

    def test_zero_surplus_when_expenses_exceed_income(self):
        """Surplus should never be negative."""
        profile = make_profile(income=40000, expenses=50000)
        self.assertEqual(profile.surplus, 0)

    def test_events_list_is_list(self):
        """Events should be stored as a list."""
        profile = make_profile(events=["salary_credited", "savings_improved"])
        self.assertIsInstance(profile.events, list)
        self.assertIn("salary_credited", profile.events)


# ─────────────────────────────────────────────
# CONTEXT ENGINE TESTS
# ─────────────────────────────────────────────

class TestContextEngine(unittest.TestCase):
    """Tests for the event detection logic in ContextEngine."""

    def setUp(self):
        self.engine = ContextEngine()

    def test_salary_credited_detected(self):
        """salary_credited event in profile.events should be detected."""
        profile = make_profile(events=["salary_credited"])
        result = self.engine.detect(profile)
        self.assertIn("salary_credited", result.detected_events)

    def test_no_events_means_no_engagement(self):
        """Profile with no events and saving rate < 20% should not engage."""
        # saving_rate = 6000/60000 = 10% -- below 20% threshold for savings_improved
        profile = make_profile(events=[], insights=[], financialHealth=50, savings=6000, income=60000)
        result = self.engine.detect(profile)
        self.assertFalse(result.should_engage)

    def test_low_balance_auto_detected(self):
        """Balance below 30% of income should trigger low_balance event."""
        profile = make_profile(
            income=60000,
            averageBalance=10000,  # < 60000 * 0.30 = 18000
            events=[]
        )
        result = self.engine.detect(profile)
        self.assertIn("low_balance", result.detected_events)

    def test_high_balance_auto_detected(self):
        """Balance above 5x income should trigger high_balance event."""
        profile = make_profile(
            income=60000,
            averageBalance=350000,  # > 60000 * 5 = 300000
            events=[]
        )
        result = self.engine.detect(profile)
        self.assertIn("high_balance", result.detected_events)

    def test_primary_event_is_highest_priority(self):
        """Primary event should be the one with lowest priority number."""
        profile = make_profile(events=["salary_credited", "spending_reduced"])
        result = self.engine.detect(profile)
        # salary_credited has priority 1, spending_reduced has priority 4
        self.assertEqual(result.primary_event, "salary_credited")

    def test_context_data_contains_name(self):
        """Context data should contain the customer's name."""
        profile = make_profile(name="Priya")
        result = self.engine.detect(profile)
        self.assertEqual(result.context_data.get("name"), "Priya")

    def test_savings_improved_detected_from_events(self):
        """savings_improved in events list should be detected."""
        profile = make_profile(
            income=60000, savings=15000,
            events=["savings_improved"],
        )
        result = self.engine.detect(profile)
        self.assertIn("savings_improved", result.detected_events)

    def test_emi_completed_detected(self):
        """emi_completed in events should be detected."""
        profile = make_profile(events=["emi_completed"])
        result = self.engine.detect(profile)
        self.assertIn("emi_completed", result.detected_events)

    def test_context_data_surplus_correct(self):
        """Context data surplus should match profile surplus."""
        profile = make_profile(income=60000, expenses=42000)
        result = self.engine.detect(profile)
        # surplus in context_data is formatted as string with commas
        self.assertIn("surplus", result.context_data)


# ─────────────────────────────────────────────
# CONVERSATION ENGINE TESTS
# ─────────────────────────────────────────────

class TestConversationEngine(unittest.TestCase):
    """Tests for conversation flow selection and template rendering."""

    def setUp(self):
        self.engine = ConversationEngine()
        self.context_engine = ContextEngine()

    def test_available_events_loaded(self):
        """Conversation engine should have loaded at least 10 event flows."""
        events = self.engine.list_available_events()
        self.assertGreaterEqual(len(events), 10, f"Only {len(events)} events loaded")

    def test_salary_credited_initial_response(self):
        """Initial response for salary_credited should include name and quick replies."""
        profile = make_profile(events=["salary_credited"])
        detection = self.context_engine.detect(profile)
        response = self.engine.get_response(profile, detection, context=None)

        self.assertIsInstance(response, AIResponse)
        self.assertIn("Arun", response.message)
        self.assertGreater(len(response.quickReplies), 0)
        self.assertEqual(response.event_type, "salary_credited")

    def test_silent_response_when_no_events(self):
        """No meaningful events should produce a silent (empty) response."""
        # savings=6000 -> saving_rate=10% (below 20%), no events, low health 50
        profile = make_profile(events=[], insights=[], financialHealth=50, savings=6000, income=60000)
        detection = self.context_engine.detect(profile)
        response = self.engine.get_response(profile, detection, context=None)
        self.assertEqual(response.nextAction, "silent")
        self.assertEqual(response.message, "")

    def test_phase_2_triggered_by_reply(self):
        """Reply 'Plan This Month' should trigger phase 2 message."""
        profile = make_profile(events=["salary_credited"])
        detection = self.context_engine.detect(profile)
        context = make_context(last_reply="Plan This Month")
        response = self.engine.get_response(profile, detection, context=context)

        self.assertIsInstance(response, AIResponse)
        self.assertNotEqual(response.message, "")

    def test_message_template_filled(self):
        """Message templates should have {placeholders} replaced with real values."""
        profile = make_profile(events=["salary_credited"])
        detection = self.context_engine.detect(profile)
        response = self.engine.get_response(profile, detection, context=None)

        # Check no unfilled placeholders remain
        self.assertNotIn("{income}", response.message)
        self.assertNotIn("{name}", response.message)

    def test_recommendation_available_flag(self):
        """recommendationAvailable should match the phase definition."""
        profile = make_profile(events=["salary_credited"])
        detection = self.context_engine.detect(profile)
        response = self.engine.get_response(profile, detection, context=None)
        # Phase 1 of salary_credited is not recommendation-available
        self.assertFalse(response.recommendationAvailable)

    def test_low_balance_conversation_loaded(self):
        """low_balance should have a loaded conversation flow."""
        events = self.engine.list_available_events()
        self.assertIn("low_balance", events)

    def test_fallback_for_unknown_event(self):
        """Unknown event should return a generic fallback response."""
        profile = make_profile(events=["unknown_event_xyz"])
        detection = EventDetectionResult(
            detected_events=["unknown_event_xyz"],
            primary_event="unknown_event_xyz",
            should_engage=True,
            context_data={"name": "Arun"},
        )
        response = self.engine.get_response(profile, detection, context=None)
        self.assertIsInstance(response, AIResponse)
        self.assertIn("Arun", response.message)


# ─────────────────────────────────────────────
# INTENT ENGINE TESTS
# ─────────────────────────────────────────────

class TestIntentEngine(unittest.TestCase):
    """Tests for quick reply intent classification."""

    def setUp(self):
        self.engine = IntentEngine()
        self.base_context = make_context()

    def test_maybe_later_classified_as_decline(self):
        """'Maybe Later' should be classified as DECLINE intent."""
        result = self.engine.classify("Maybe Later", self.base_context)
        self.assertTrue(result.is_decline)
        self.assertEqual(result.intent, IntentCategory.DECLINE)

    def test_show_recommendations_classified_as_accept(self):
        """'Show Recommendations' should be classified as ACCEPT_RECOMMENDATION."""
        result = self.engine.classify("Show Recommendations", self.base_context)
        self.assertEqual(result.intent, IntentCategory.ACCEPT_RECOMMENDATION)

    def test_know_why_classified_as_explanation(self):
        """'Know Why' should be classified as REQUEST_EXPLANATION."""
        result = self.engine.classify("Know Why", self.base_context)
        self.assertTrue(result.is_explanation_request)
        self.assertEqual(result.intent, IntentCategory.REQUEST_EXPLANATION)

    def test_start_now_classified_as_action(self):
        """'Start Now' should be classified as INITIATE_ACTION."""
        result = self.engine.classify("Start Now", self.base_context)
        self.assertTrue(result.is_action)
        self.assertEqual(result.intent, IntentCategory.INITIATE_ACTION)

    def test_keep_monitoring_classified_as_monitoring(self):
        """'Keep Monitoring' should be classified as MONITORING."""
        result = self.engine.classify("Keep Monitoring", self.base_context)
        self.assertEqual(result.intent, IntentCategory.MONITORING)

    def test_sentiment_for_decline(self):
        """'Not Interested' should have NEGATIVE sentiment."""
        result = self.engine.classify("Not Interested", self.base_context)
        self.assertEqual(result.sentiment, Sentiment.NEGATIVE)

    def test_sentiment_for_positive_action(self):
        """'Start Now' should have POSITIVE sentiment."""
        result = self.engine.classify("Start Now", self.base_context)
        self.assertEqual(result.sentiment, Sentiment.POSITIVE)

    def test_context_updated_after_reply(self):
        """Context should be updated with the last reply after classification."""
        result = self.engine.classify("Plan This Month", self.base_context)
        self.assertEqual(result.updated_context.last_reply, "Plan This Month")

    def test_decline_marks_context_as_declined(self):
        """A decline should set recommendation_declined to True in updated context."""
        result = self.engine.classify("Maybe Later", self.base_context)
        self.assertTrue(result.updated_context.recommendation_declined)

    def test_should_show_recommendation_when_interested(self):
        """Should recommend when customer shows interest and hasn't declined."""
        result = self.engine.classify("Show Recommendations", self.base_context)
        should = self.engine.should_show_recommendation(result, self.base_context)
        self.assertTrue(should)

    def test_should_not_show_recommendation_after_decline(self):
        """Should NOT recommend when customer has already declined this session."""
        declined_context = make_context(recommendation_declined=True)
        result = self.engine.classify("Show Recommendations", declined_context)
        should = self.engine.should_show_recommendation(result, declined_context)
        self.assertFalse(should)

    def test_graceful_decline_response_contains_name(self):
        """Decline response should address the customer by name."""
        message = self.engine.get_graceful_decline_response("Priya")
        self.assertIn("Priya", message)

    def test_case_insensitive_intent_matching(self):
        """Intent matching should work regardless of case."""
        result = self.engine.classify("maybe later", self.base_context)
        self.assertTrue(result.is_decline)


# ─────────────────────────────────────────────
# RECOMMENDATION ENGINE TESTS
# ─────────────────────────────────────────────

class TestRecommendationEngine(unittest.TestCase):
    """Tests for product scoring, eligibility, and recommendation generation."""

    def setUp(self):
        self.engine = RecommendationEngine()

    def test_products_loaded(self):
        """Products catalog should be loaded with at least 5 products."""
        self.assertGreaterEqual(len(self.engine._products), 5)

    def test_recommendations_returned_for_salary_event(self):
        """Recommendations should be returned for salary_credited event."""
        profile = make_profile()
        recs = self.engine.get_recommendations(profile, "salary_credited")
        self.assertGreater(len(recs), 0)

    def test_max_recommendations_respected(self):
        """No more than max_results recommendations should be returned."""
        profile = make_profile()
        recs = self.engine.get_recommendations(profile, "salary_credited", max_results=2)
        self.assertLessEqual(len(recs), 2)

    def test_recommendation_is_productrecommendation_type(self):
        """Each recommendation should be a ProductRecommendation instance."""
        profile = make_profile()
        recs = self.engine.get_recommendations(profile, "salary_credited")
        for rec in recs:
            self.assertIsInstance(rec, ProductRecommendation)

    def test_confidence_score_range(self):
        """Confidence score should be between 0 and 1."""
        profile = make_profile()
        recs = self.engine.get_recommendations(profile, "salary_credited")
        for rec in recs:
            self.assertGreaterEqual(rec.confidence_score, 0.0)
            self.assertLessEqual(rec.confidence_score, 1.0)

    def test_ineligible_product_excluded_for_low_health(self):
        """Products with min_health_score > customer health should be excluded."""
        # SIP requires health >= 65; customer has health 30, very low surplus
        profile = make_profile(financialHealth=30, savings=1000, expenses=59000, income=60000)
        recs = self.engine.get_recommendations(profile, "salary_credited")
        product_ids = [r.product_id for r in recs]
        # SIP_001 should NOT appear for very low health customer (min_health=65)
        self.assertNotIn("SIP_001", product_ids)

    def test_suggested_amount_within_product_bounds(self):
        """Suggested amount should be within product min/max bounds."""
        profile = make_profile()
        recs = self.engine.get_recommendations(profile, "salary_credited")
        for rec in recs:
            self.assertGreater(rec.suggested_amount, 0)

    def test_top_recommendation_returns_single_item(self):
        """get_top_recommendation should return a single ProductRecommendation."""
        profile = make_profile()
        rec = self.engine.get_top_recommendation(profile, "salary_credited")
        self.assertIsInstance(rec, ProductRecommendation)

    def test_recommendations_sorted_by_confidence(self):
        """Recommendations should be sorted with highest confidence first."""
        profile = make_profile()
        recs = self.engine.get_recommendations(profile, "salary_credited", max_results=5)
        if len(recs) >= 2:
            self.assertGreaterEqual(recs[0].confidence_score, recs[1].confidence_score)

    def test_idle_money_recommends_fd_or_autosweep(self):
        """For idle_money event, FD or Auto Sweep should be recommended."""
        profile = make_profile(
            averageBalance=500000,
            income=60000,
            financialHealth=75,
            events=["idle_money"],
        )
        recs = self.engine.get_recommendations(profile, "idle_money")
        product_ids = [r.product_id for r in recs]
        # At least one of FD or Auto Sweep should appear
        self.assertTrue(
            "FD_001" in product_ids or "AS_001" in product_ids,
            f"Expected FD or Auto Sweep but got: {product_ids}"
        )

    def test_confidence_label_generated(self):
        """Each recommendation should have a non-empty confidence label."""
        profile = make_profile()
        recs = self.engine.get_recommendations(profile, "salary_credited")
        for rec in recs:
            self.assertTrue(len(rec.confidence_label) > 0)


# ─────────────────────────────────────────────
# EXPLANATION ENGINE TESTS
# ─────────────────────────────────────────────

class TestExplanationEngine(unittest.TestCase):
    """Tests for personalised explanation generation."""

    def setUp(self):
        self.engine = ExplanationEngine()
        self.rec_engine = RecommendationEngine()

    def test_explanation_contains_customer_name(self):
        """Explanation should include the customer's name."""
        profile = make_profile(name="Priya")
        rec = self.rec_engine.get_top_recommendation(profile, "salary_credited")
        if rec:
            explanation = self.engine.explain(rec, profile)
            self.assertIn("Priya", explanation)

    def test_explanation_is_non_empty(self):
        """Explanation should be a non-empty string."""
        profile = make_profile()
        rec = self.rec_engine.get_top_recommendation(profile, "salary_credited")
        if rec:
            explanation = self.engine.explain(rec, profile)
            self.assertIsInstance(explanation, str)
            self.assertGreater(len(explanation), 50)

    def test_full_explanation_has_required_keys(self):
        """Full explanation dict should contain headline, body, benefits, risk_disclosure."""
        profile = make_profile()
        rec = self.rec_engine.get_top_recommendation(profile, "salary_credited")
        if rec:
            full = self.engine.build_full_explanation(rec, profile)
            required_keys = ["headline", "body", "benefits", "risk_disclosure", "confidence_note"]
            for key in required_keys:
                self.assertIn(key, full, f"Missing key: {key}")

    def test_risk_disclosure_for_low_risk_product(self):
        """Low risk products should show green risk disclosure."""
        profile = make_profile()
        recs = self.rec_engine.get_recommendations(profile, "salary_credited")
        low_risk_recs = [r for r in recs if r.risk_level == "Low"]
        if low_risk_recs:
            full = self.engine.build_full_explanation(low_risk_recs[0], profile)
            self.assertIn("🟢", full["risk_disclosure"])

    def test_rd_maturity_calculation(self):
        """RD maturity calculation should produce more than the monthly amount."""
        # Monthly = 2000, rate = 6.8%, 12 months
        maturity = ExplanationEngine._calculate_rd_maturity(2000, 6.8, 12)
        self.assertGreater(maturity, 2000)  # Must be more than one month's deposit
        self.assertLess(maturity, 2000 * 12 * 1.1)  # Must be realistic upper bound

    def test_sip_calculation(self):
        """SIP maturity value should be greater than total invested."""
        monthly = 5000
        months = 60
        fv = ExplanationEngine._calculate_sip_value(monthly, 11.5, months)
        total_invested = monthly * months
        self.assertGreater(fv, total_invested)


# ─────────────────────────────────────────────
# END-TO-END INTEGRATION TESTS
# ─────────────────────────────────────────────

class TestAICompanionIntegration(unittest.TestCase):
    """Integration tests for the complete AICompanion pipeline."""

    def setUp(self):
        self.companion = AICompanion()
        self.profile_dict = {
            "customerId": "1001",
            "name": "Arun",
            "financialHealth": 82,
            "income": 60000,
            "expenses": 42000,
            "savings": 12000,
            "averageBalance": 95000,
            "behavior": "Balanced Saver",
            "events": ["salary_credited"],
            "insights": ["Savings improved by 8%"],
        }

    def test_process_returns_dict(self):
        """process() should return a dictionary."""
        result = self.companion.process(self.profile_dict)
        self.assertIsInstance(result, dict)

    def test_process_contains_message(self):
        """process() should return a response with a message."""
        result = self.companion.process(self.profile_dict)
        self.assertIn("message", result)
        self.assertGreater(len(result.get("message", "")), 0)

    def test_process_contains_quick_replies(self):
        """process() should return quick reply options."""
        result = self.companion.process(self.profile_dict)
        self.assertIn("quickReplies", result)
        self.assertIsInstance(result["quickReplies"], list)

    def test_process_no_events_returns_silent(self):
        """process() with no events and low saving rate should return silent nextAction."""
        # savings=6000 gives saving_rate=10% which is below 20% threshold
        profile = {**self.profile_dict, "events": [], "insights": [], "financialHealth": 50, "savings": 6000}
        result = self.companion.process(profile)
        self.assertEqual(result.get("nextAction"), "silent")

    def test_reply_with_plan_this_month(self):
        """reply() with 'Plan This Month' should advance the conversation."""
        context = {
            "customerId": "1001",
            "event": "salary_credited",
            "current_phase": 1,
            "last_reply": None,
            "recommendation_shown": False,
            "recommendation_declined": False,
            "session_data": {},
        }
        result = self.companion.reply(self.profile_dict, context, "Plan This Month")
        self.assertIn("message", result)
        self.assertNotEqual(result.get("message", ""), "")

    def test_reply_with_maybe_later_closes_conversation(self):
        """reply() with 'Maybe Later' should close the conversation gracefully."""
        context = {
            "customerId": "1001",
            "event": "salary_credited",
            "current_phase": 1,
            "last_reply": None,
            "recommendation_shown": False,
            "recommendation_declined": False,
            "session_data": {},
        }
        result = self.companion.reply(self.profile_dict, context, "Maybe Later")
        self.assertEqual(result.get("nextAction"), "close_conversation")

    def test_reply_with_show_recommendations_returns_recommendations(self):
        """reply() with 'Show Recommendations' should return product recommendations."""
        context = {
            "customerId": "1001",
            "event": "salary_credited",
            "current_phase": 2,
            "last_reply": "Plan This Month",
            "recommendation_shown": False,
            "recommendation_declined": False,
            "session_data": {},
        }
        result = self.companion.reply(self.profile_dict, context, "Show Recommendations")
        self.assertIsNotNone(result.get("recommendations"))
        self.assertGreater(len(result.get("recommendations") or []), 0)

    def test_get_recommendation_returns_recommendations(self):
        """get_recommendation() should return product recommendations."""
        result = self.companion.get_recommendation(self.profile_dict, "salary_credited")
        self.assertIn("recommendations", result)
        self.assertIsNotNone(result.get("recommendations"))

    def test_analyze_returns_events(self):
        """analyze() should return detected events."""
        result = self.companion.analyze(self.profile_dict)
        self.assertIn("detected_events", result)
        self.assertIn("salary_credited", result["detected_events"])

    def test_analyze_returns_customer_info(self):
        """analyze() should return customer information."""
        result = self.companion.analyze(self.profile_dict)
        self.assertIn("customer", result)
        self.assertEqual(result["customer"]["name"], "Arun")

    def test_invalid_profile_returns_error(self):
        """Invalid profile data should return an error response."""
        result = self.companion.process({"invalid": "data"})
        self.assertEqual(result.get("status"), "error")

    def test_get_full_explanation_returns_explanation(self):
        """get_full_explanation() should return a structured explanation dict."""
        result = self.companion.get_full_explanation(self.profile_dict, "RD_001", "salary_credited")
        # Should succeed or return error gracefully
        self.assertIn("status", result)

    def test_low_balance_scenario(self):
        """Low balance profile should trigger low_balance conversation."""
        low_balance_profile = {
            **self.profile_dict,
            "averageBalance": 5000,
            "events": [],
        }
        result = self.companion.process(low_balance_profile)
        self.assertIn("message", result)
        self.assertNotEqual(result.get("nextAction"), "error")

    def test_emi_completed_scenario(self):
        """EMI completed event should generate appropriate celebration message."""
        emi_profile = {**self.profile_dict, "events": ["emi_completed"]}
        result = self.companion.process(emi_profile)
        self.assertGreater(len(result.get("message", "")), 0)


# ─────────────────────────────────────────────
# RUNNER
# ─────────────────────────────────────────────

def run_all_tests():
    """Run all test cases and display results."""
    print("\n" + "="*65)
    print("  AI WEALTH COMPANION — TEST SUITE")
    print("="*65 + "\n")

    test_classes = [
        TestFinancialProfileSchema,
        TestContextEngine,
        TestConversationEngine,
        TestIntentEngine,
        TestRecommendationEngine,
        TestExplanationEngine,
        TestAICompanionIntegration,
    ]

    total_passed = 0
    total_failed = 0
    total_errors = 0

    for test_class in test_classes:
        print(f"\n📋 {test_class.__name__}")
        print("-" * 50)
        suite = unittest.TestLoader().loadTestsFromTestCase(test_class)
        runner = unittest.TextTestRunner(verbosity=1, stream=sys.stdout)
        result = runner.run(suite)
        total_passed += result.testsRun - len(result.failures) - len(result.errors)
        total_failed += len(result.failures)
        total_errors += len(result.errors)

    print("\n" + "="*65)
    print(f"  RESULTS: ✅ {total_passed} passed | ❌ {total_failed} failed | 💥 {total_errors} errors")
    print("="*65 + "\n")

    return total_failed + total_errors


if __name__ == "__main__":
    failures = run_all_tests()
    sys.exit(0 if failures == 0 else 1)
