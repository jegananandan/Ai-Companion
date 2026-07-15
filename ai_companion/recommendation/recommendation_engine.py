"""
recommendation_engine.py — Product Matching and Recommendation Engine.

This engine selects the best-matching banking products for a customer based on:
    - Their financial profile (income, savings, balance, health score).
    - The event that triggered the conversation.
    - Product eligibility rules (minimum health, behavior tags, event tags).
    - A multi-factor scoring algorithm that produces a confidence score.

Design:
    - Products are loaded from products.json.
    - Scoring is deterministic and explainable — no black-box ML.
    - Recommendations are ranked by score and capped at 2 per session.
    - Every recommendation includes a personalised explanation.
"""

from __future__ import annotations
import json
import logging
import math
from pathlib import Path
from typing import Optional

from models.schemas import FinancialProfile, ProductRecommendation
from services.explanation_engine import ExplanationEngine

logger = logging.getLogger(__name__)

# Path to the products catalog
PRODUCTS_FILE = Path(__file__).parent.parent / "recommendation" / "products.json"

# Maximum products to recommend per session
MAX_RECOMMENDATIONS = 2


class RecommendationEngine:
    """
    Scores and selects the best-matching banking products for a given customer.

    Scoring factors:
    1. Event relevance: Is this product relevant to the triggering event?
    2. Behavior match: Does the product suit the customer's financial archetype?
    3. Health score eligibility: Does the customer meet the minimum health threshold?
    4. Financial capacity: Can the customer afford the suggested amount?
    5. Savings rate bonus: Higher savers get higher scores for investment products.

    Usage:
        engine = RecommendationEngine()
        recs = engine.get_recommendations(profile, event="salary_credited")
    """

    def __init__(self):
        """Load the product catalog and initialize the explanation engine."""
        self._products: list[dict] = self._load_products()
        self._explanation_engine = ExplanationEngine()

    def _load_products(self) -> list[dict]:
        """Load product definitions from products.json."""
        try:
            with open(PRODUCTS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            products = data.get("products", [])
            logger.info(f"Loaded {len(products)} products from catalog")
            return products
        except (FileNotFoundError, json.JSONDecodeError) as exc:
            logger.error(f"Failed to load products: {exc}")
            return []

    def get_recommendations(
        self,
        profile: FinancialProfile,
        event: str,
        max_results: int = MAX_RECOMMENDATIONS,
    ) -> list[ProductRecommendation]:
        """
        Get top product recommendations for a customer based on their profile and event.

        Args:
            profile: The customer's financial profile.
            event: The financial event code that triggered the recommendation.
            max_results: Maximum number of recommendations to return.

        Returns:
            List of ProductRecommendation objects, sorted by confidence score descending.
        """
        scored: list[tuple[float, dict]] = []

        for product in self._products:
            # Check eligibility
            if not self._is_eligible(profile, product):
                logger.debug(f"Product {product['product_id']} ineligible for customer {profile.customerId}")
                continue

            # Score the product
            score = self._score_product(profile, product, event)
            scored.append((score, product))
            logger.debug(f"Product {product['product_id']} scored {score:.3f}")

        # Sort by score descending
        scored.sort(key=lambda x: x[0], reverse=True)

        # Build recommendation objects for top N products
        recommendations = []
        for score, product in scored[:max_results]:
            rec = self._build_recommendation(product, profile, score, event)
            recommendations.append(rec)

        logger.info(
            f"Generated {len(recommendations)} recommendations for "
            f"customer {profile.customerId} on event '{event}'"
        )
        return recommendations

    def get_top_recommendation(
        self, profile: FinancialProfile, event: str
    ) -> Optional[ProductRecommendation]:
        """
        Get only the single best recommendation for a customer.

        Args:
            profile: The customer's financial profile.
            event: The triggering event code.

        Returns:
            The highest-scoring ProductRecommendation, or None if none qualify.
        """
        recs = self.get_recommendations(profile, event, max_results=1)
        return recs[0] if recs else None

    # ──────────────────────────────────────────────
    # ELIGIBILITY CHECK
    # ──────────────────────────────────────────────

    def _is_eligible(self, profile: FinancialProfile, product: dict) -> bool:
        """
        Check if a customer meets the minimum requirements for a product.

        Eligibility rules:
        1. Customer's financial health must meet product's minimum threshold.
        2. Customer must have enough surplus to afford the suggested amount.

        Args:
            profile: The customer's financial profile.
            product: The product definition dictionary.

        Returns:
            True if the customer is eligible.
        """
        min_health = product.get("min_health_score", 0)
        if profile.financialHealth < min_health:
            return False

        # For investment products, customer needs a positive surplus
        if product.get("category") in ("Investment", "Savings"):
            min_investment = product.get("min_amount", 500)
            if profile.surplus < min_investment:
                return False

        return True

    # ──────────────────────────────────────────────
    # SCORING ALGORITHM
    # ──────────────────────────────────────────────

    def _score_product(
        self, profile: FinancialProfile, product: dict, event: str
    ) -> float:
        """
        Score a product for a specific customer on a 0.0–1.0 scale.

        Scoring components (weighted sum):
        - Event relevance (40%): Product is tagged for this event type.
        - Behavior match (25%): Product suits customer's financial archetype.
        - Health score fit (20%): Product confidence relative to health score.
        - Capacity match (15%): Customer's surplus vs product's suggested amount.

        Args:
            profile: Customer financial profile.
            product: Product definition.
            event: Triggering event code.

        Returns:
            Confidence score between 0.0 and 1.0.
        """
        base_confidence = float(product.get("confidence_base", 0.75))

        # Component 1: Event relevance (0.0 or 1.0)
        event_score = 1.0 if event in product.get("ideal_for_events", []) else 0.4

        # Component 2: Behavior match (0.0, 0.5, or 1.0)
        ideal_behaviors = [b.lower() for b in product.get("ideal_for_behaviors", [])]
        customer_behavior = profile.behavior.lower()
        behavior_score = 1.0 if customer_behavior in ideal_behaviors else 0.5
        # Partial match — check if any word matches
        if behavior_score < 1.0:
            for b in ideal_behaviors:
                if any(word in b for word in customer_behavior.split()):
                    behavior_score = 0.75
                    break

        # Component 3: Health score fit
        min_health = product.get("min_health_score", 0)
        health_headroom = profile.financialHealth - min_health
        health_score = min(1.0, health_headroom / 50.0 + 0.5)

        # Component 4: Capacity match
        suggested = self._calculate_suggested_amount(profile, product)
        capacity_ratio = min(1.0, profile.surplus / max(1, suggested))
        capacity_score = min(1.0, capacity_ratio)

        # Weighted combination
        raw_score = (
            event_score * 0.40
            + behavior_score * 0.25
            + health_score * 0.20
            + capacity_score * 0.15
        )

        # Apply base confidence modifier
        final_score = raw_score * base_confidence + (1 - base_confidence) * raw_score * 0.5
        return round(min(1.0, final_score), 4)

    # ──────────────────────────────────────────────
    # AMOUNT CALCULATION
    # ──────────────────────────────────────────────

    def _calculate_suggested_amount(
        self, profile: FinancialProfile, product: dict
    ) -> float:
        """
        Calculate the suggested investment/deposit amount based on customer profile.

        Rules:
        - RD: 20% of surplus, min ₹500
        - FD: 40% of idle balance, min ₹10,000
        - SIP: 12% of income, min ₹500
        - Insurance: 1% of income, min ₹300
        - Emergency Fund: 5% of income, min ₹1,000
        - Auto Sweep: 50% of idle balance, min ₹25,000
        - Loan Prepayment: 30% of surplus lump sum

        Args:
            profile: Customer financial profile.
            product: Product definition.

        Returns:
            Suggested amount in INR.
        """
        product_id = product.get("product_id", "")
        surplus = profile.surplus
        idle = max(0, profile.averageBalance - profile.income * 2)
        min_amount = product.get("min_amount", 500)
        max_amount = product.get("max_amount", 1000000)

        amount_map = {
            "RD_001": max(min_amount, round(surplus * 0.20, -2)),
            "FD_001": max(min_amount, round(idle * 0.40, -3)),
            "SIP_001": max(min_amount, round(profile.income * 0.12, -2)),
            "INS_001": max(min_amount, round(profile.income * 0.01, -2)),
            "EMF_001": max(min_amount, round(profile.expenses * 3 / 12, -2)),
            "AS_001": max(min_amount, round(idle * 0.50, -3)),
            "LP_001": max(min_amount, round(surplus * 3, -3)),
        }

        suggested = amount_map.get(product_id, max(min_amount, round(surplus * 0.15, -2)))
        return min(suggested, max_amount)

    # ──────────────────────────────────────────────
    # RECOMMENDATION BUILDER
    # ──────────────────────────────────────────────

    def _build_recommendation(
        self,
        product: dict,
        profile: FinancialProfile,
        score: float,
        event: str,
    ) -> ProductRecommendation:
        """
        Construct a fully-formed ProductRecommendation from a scored product.

        Args:
            product: The product definition dictionary.
            profile: The customer's financial profile.
            score: The computed confidence score.
            event: The triggering event.

        Returns:
            ProductRecommendation with all fields populated.
        """
        suggested_amount = self._calculate_suggested_amount(profile, product)

        # Build confidence label
        confidence_label = self._confidence_label(score)

        # Build personalised why_recommended text from template
        why_template = product.get("why_template", "This product suits your profile.")
        why_recommended = self._fill_why_template(why_template, profile, product, suggested_amount)

        # Build why_it_matches_customer
        why_matches = self._build_why_matches(profile, product, event, suggested_amount, score)

        rec = ProductRecommendation(
            product_id=product["product_id"],
            product_name=product["product_name"],
            category=product["category"],
            why_recommended=why_recommended,
            benefits=product.get("benefits", []),
            suggested_amount=suggested_amount,
            risk_level=product.get("risk_level", "Low"),
            estimated_return_pct=float(product.get("typical_return_pct", 6.0)),
            confidence_score=score,
            confidence_label=confidence_label,
            why_it_matches_customer=why_matches,
        )

        return rec

    def _fill_why_template(
        self,
        template: str,
        profile: FinancialProfile,
        product: dict,
        suggested_amount: float,
    ) -> str:
        """Fill the why_template string with real values."""
        idle = max(0, profile.averageBalance - profile.income * 2)
        context = {
            "name": profile.name,
            "behavior": profile.behavior,
            "financialHealth": profile.financialHealth,
            "income": f"{profile.income:,.0f}",
            "surplus": f"{profile.surplus:,.0f}",
            "averageBalance": f"{profile.averageBalance:,.0f}",
            "saving_rate": f"{profile.saving_rate:.0f}",
            "idle_amount": f"{idle:,.0f}",
            "suggested_amount": f"{suggested_amount:,.0f}",
            "return_pct": product.get("typical_return_pct", 6.0),
            "multiplier": round(product.get("typical_return_pct", 6.0) / 3.5, 1),
            "event_context": "recent financial activity",
            "loan_type": "Home Loan",
            "interest_rate": 8.5,
        }

        class SafeDict(dict):
            def __missing__(self, key):
                return f"{{{key}}}"

        try:
            return template.format_map(SafeDict(context))
        except Exception:
            return template

    def _build_why_matches(
        self,
        profile: FinancialProfile,
        product: dict,
        event: str,
        suggested_amount: float,
        score: float,
    ) -> str:
        """
        Build a personalised explanation of why this product matches this customer.

        Generates 2–3 sentences connecting customer data to product suitability.
        """
        tier = profile.health_tier
        saving_rate = profile.saving_rate

        reasons = []

        # Reason 1: Financial health fit
        if tier in ("excellent", "good"):
            reasons.append(
                f"Your financial health score of {profile.financialHealth}/100 qualifies you for this product."
            )
        else:
            reasons.append(
                f"This product is designed for customers at your financial stage (health: {profile.financialHealth}/100)."
            )

        # Reason 2: Event-specific reason
        event_reasons = {
            "salary_credited": "Your salary just arrived — the ideal time to put money to work immediately.",
            "savings_improved": f"Your improving savings rate of {saving_rate:.0f}% shows readiness for this.",
            "idle_money": f"You have idle funds of ₹{max(0, profile.averageBalance - profile.income * 2):,.0f} that this product can optimize.",
            "emi_completed": "Your freed-up EMI amount is the perfect size for this product.",
            "investment_ready": "Your consistent saving behavior signals you're ready for this step.",
            "low_balance": "This product builds the financial buffer you currently need.",
            "financial_health_drop": "This product directly addresses the key factor affecting your score.",
            "spending_reduced": "Your reduced spending has created the perfect surplus for this investment.",
        }
        reasons.append(event_reasons.get(event, "This matches your current financial situation."))

        # Reason 3: Confidence-based statement
        if score >= 0.85:
            reasons.append(f"This is an excellent match — {int(score * 100)}% confidence based on your complete profile.")
        elif score >= 0.70:
            reasons.append(f"This is a solid match — {int(score * 100)}% confidence for your profile.")
        else:
            reasons.append(f"Worth considering — {int(score * 100)}% match with your current financial profile.")

        return " ".join(reasons[:2])  # Keep it concise — max 2 sentences

    @staticmethod
    def _confidence_label(score: float) -> str:
        """Map confidence score to a human-readable label."""
        if score >= 0.90:
            return "Excellent match for your profile"
        elif score >= 0.75:
            return "Good match for your profile"
        elif score >= 0.60:
            return "Worth considering for your situation"
        else:
            return "You might find this useful"
