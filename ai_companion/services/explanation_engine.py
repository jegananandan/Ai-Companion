"""
explanation_engine.py — Personalised Explanation Generator.

This engine generates human-friendly explanations for product recommendations.
It answers the "Know Why?" question by connecting specific product attributes
to the customer's actual financial profile data.

Design:
    - Every explanation is personalised — it uses real numbers from the profile.
    - Explanations have four components:
      1. Why this product (general fit reasoning)
      2. How it works for this customer (personalised numbers)
      3. Benefits (bullet points)
      4. Risk and confidence disclosure (honest, not promotional)
    - All text follows the AI Companion personality guidelines.
"""

from __future__ import annotations
import logging
import math
from typing import Optional

from models.schemas import FinancialProfile, ProductRecommendation

logger = logging.getLogger(__name__)


class ExplanationEngine:
    """
    Generates personalised product explanations tailored to each customer.

    The engine takes a product recommendation and a financial profile,
    then builds a complete explanation that answers:
    - WHY this product suits this customer specifically.
    - WHAT they can expect in terms of returns and risk.
    - HOW MUCH to invest based on their actual income and surplus.

    Usage:
        engine = ExplanationEngine()
        message = engine.explain(recommendation, profile)
    """

    def explain(
        self,
        recommendation: ProductRecommendation,
        profile: FinancialProfile,
    ) -> str:
        """
        Generate a personalised 2–3 sentence explanation for a recommendation.

        Args:
            recommendation: The product recommendation to explain.
            profile: The customer's financial profile.

        Returns:
            A friendly, personalised explanation string.
        """
        product_id = recommendation.product_id

        # Route to the appropriate product-specific explainer
        explainer_map = {
            "RD_001": self._explain_rd,
            "FD_001": self._explain_fd,
            "SIP_001": self._explain_sip,
            "INS_001": self._explain_insurance,
            "EMF_001": self._explain_emergency_fund,
            "AS_001": self._explain_auto_sweep,
            "LP_001": self._explain_loan_prepayment,
        }

        explainer = explainer_map.get(product_id, self._explain_generic)
        return explainer(recommendation, profile)

    def build_full_explanation(
        self,
        recommendation: ProductRecommendation,
        profile: FinancialProfile,
    ) -> dict:
        """
        Build a complete structured explanation object for display.

        Returns a dictionary with all explanation components, suitable
        for rendering a detailed product explanation card in the frontend.

        Args:
            recommendation: The product recommendation.
            profile: The customer's financial profile.

        Returns:
            Dictionary with 'headline', 'body', 'bullets', 'risk_disclosure'.
        """
        body = self.explain(recommendation, profile)
        bullets = self._format_benefits(recommendation.benefits)
        risk_note = self._build_risk_disclosure(recommendation)
        confidence_note = self._build_confidence_note(recommendation.confidence_score)

        return {
            "headline": f"Why {recommendation.product_name} is right for you",
            "body": body,
            "benefits": bullets,
            "risk_disclosure": risk_note,
            "confidence_note": confidence_note,
            "suggested_amount": f"₹{recommendation.suggested_amount:,.0f}",
            "risk_level": recommendation.risk_level,
            "estimated_return": f"{recommendation.estimated_return_pct:.1f}% per annum",
        }

    # ──────────────────────────────────────────────
    # PRODUCT-SPECIFIC EXPLAINERS
    # ──────────────────────────────────────────────

    def _explain_rd(
        self,
        rec: ProductRecommendation,
        profile: FinancialProfile,
    ) -> str:
        """Generates explanation for Recurring Deposit."""
        maturity = self._calculate_rd_maturity(
            monthly=rec.suggested_amount,
            rate=rec.estimated_return_pct,
            months=12
        )
        return (
            f"A Recurring Deposit of ₹{rec.suggested_amount:,.0f}/month fits perfectly with your "
            f"{profile.behavior} style, {profile.name}. "
            f"It automatically moves your surplus into savings, growing it to ₹{maturity:,.0f} "
            f"in 12 months at {rec.estimated_return_pct}% — with zero risk. "
            f"Your confidence match score is {int(rec.confidence_score * 100)}% based on your "
            f"consistent saving pattern and ₹{profile.surplus:,.0f} monthly surplus."
        )

    def _explain_fd(
        self,
        rec: ProductRecommendation,
        profile: FinancialProfile,
    ) -> str:
        """Generates explanation for Fixed Deposit."""
        interest_earned = round(rec.suggested_amount * (rec.estimated_return_pct / 100) * 1, 2)
        savings_rate_comparison = 3.5
        extra_vs_savings = round(rec.estimated_return_pct - savings_rate_comparison, 2)
        return (
            f"Your average balance of ₹{profile.averageBalance:,.0f} is earning only ~3.5% in "
            f"savings, {profile.name}. "
            f"A Fixed Deposit of ₹{rec.suggested_amount:,.0f} would earn {rec.estimated_return_pct}% — "
            f"that's {extra_vs_savings}% more — giving you ₹{interest_earned:,.0f} guaranteed "
            f"interest in 12 months. "
            f"Capital is 100% safe and government-insured up to ₹5 lakh."
        )

    def _explain_sip(
        self,
        rec: ProductRecommendation,
        profile: FinancialProfile,
    ) -> str:
        """Generates explanation for SIP (Mutual Fund)."""
        monthly = rec.suggested_amount
        total_invested_5yr = monthly * 12 * 5
        projected_value = self._calculate_sip_value(monthly, 11.5, 60)
        wealth_created = projected_value - total_invested_5yr
        return (
            f"With your financial health at {profile.financialHealth}/100 and savings rate of "
            f"{profile.saving_rate:.0f}%, you're in an excellent position to invest, {profile.name}. "
            f"A SIP of ₹{monthly:,.0f}/month in a balanced fund could grow to ₹{projected_value:,.0f} "
            f"in 5 years — creating ₹{wealth_created:,.0f} in new wealth. "
            f"SIP uses rupee-cost averaging, so market dips actually work in your favour over time."
        )

    def _explain_insurance(
        self,
        rec: ProductRecommendation,
        profile: FinancialProfile,
    ) -> str:
        """Generates explanation for Term Life Insurance."""
        daily_cost = round(rec.suggested_amount / 30, 1)
        coverage_multiple = round(5000000 / profile.income, 1)
        return (
            f"With an income of ₹{profile.income:,.0f}/month, your family depends on you financially, "
            f"{profile.name}. "
            f"Term insurance of ₹50 Lakh costs just ₹{daily_cost}/day — less than a cup of coffee — "
            f"and provides {coverage_multiple}x your monthly income as a safety net for your loved ones. "
            f"This is the most impactful ₹{rec.suggested_amount:,.0f}/month you can spend."
        )

    def _explain_emergency_fund(
        self,
        rec: ProductRecommendation,
        profile: FinancialProfile,
    ) -> str:
        """Generates explanation for Emergency Savings Fund."""
        target = profile.expenses * 3
        months_to_build = math.ceil(target / max(1, rec.suggested_amount))
        return (
            f"An Emergency Fund of ₹{target:,.0f} (3 months of your expenses) is your financial "
            f"safety net, {profile.name}. "
            f"Starting with just ₹{rec.suggested_amount:,.0f}/month builds this in {months_to_build} months "
            f"while earning 5.5% — higher than a regular savings account. "
            f"This single product eliminates financial stress during salary delays, medical emergencies, "
            f"or unexpected bills."
        )

    def _explain_auto_sweep(
        self,
        rec: ProductRecommendation,
        profile: FinancialProfile,
    ) -> str:
        """Generates explanation for Auto Sweep."""
        idle = max(0, profile.averageBalance - profile.income * 2)
        extra_annual = round(idle * (rec.estimated_return_pct / 100 - 0.035), -2)
        return (
            f"Your savings account balance of ₹{profile.averageBalance:,.0f} is earning 3.5%, "
            f"{profile.name}. "
            f"Auto Sweep automatically moves anything above ₹{profile.income * 1.5:,.0f} into an FD "
            f"at {rec.estimated_return_pct}% — earning you ₹{extra_annual:,.0f} more per year with "
            f"zero effort. "
            f"Your money stays fully accessible — Auto Sweep reverses automatically when you need funds."
        )

    def _explain_loan_prepayment(
        self,
        rec: ProductRecommendation,
        profile: FinancialProfile,
    ) -> str:
        """Generates explanation for Loan Prepayment."""
        return (
            f"Prepaying ₹{rec.suggested_amount:,.0f} on your loan is essentially a guaranteed "
            f"{rec.estimated_return_pct:.1f}% return, {profile.name} — "
            f"because that's the interest rate you avoid paying. "
            f"No investment product can match this level of certainty at this return rate. "
            f"You'd also reduce your loan tenure and become debt-free sooner, significantly "
            f"improving your financial health score."
        )

    def _explain_generic(
        self,
        rec: ProductRecommendation,
        profile: FinancialProfile,
    ) -> str:
        """Generic explanation fallback for any unlisted product."""
        return (
            f"Based on your {profile.behavior} profile and financial health of "
            f"{profile.financialHealth}/100, {rec.product_name} is a strong match for your "
            f"situation, {profile.name}. "
            f"With an estimated return of {rec.estimated_return_pct:.1f}% and {rec.risk_level.lower()} "
            f"risk, it aligns well with your goals. "
            f"My confidence in this recommendation is {int(rec.confidence_score * 100)}%."
        )

    # ──────────────────────────────────────────────
    # HELPER METHODS
    # ──────────────────────────────────────────────

    def _format_benefits(self, benefits: list[str]) -> list[str]:
        """Format benefit strings as concise bullet points."""
        return [f"✅ {b}" for b in benefits[:4]]  # Max 4 benefits displayed

    def _build_risk_disclosure(self, rec: ProductRecommendation) -> str:
        """Generate a risk disclosure message appropriate to the product's risk level."""
        if rec.risk_level == "Low":
            return "🟢 Low Risk — Your capital is protected. Returns are guaranteed."
        elif rec.risk_level == "Medium":
            return (
                "🟡 Medium Risk — Returns vary with market conditions. "
                "Recommended for 3+ year horizon."
            )
        elif rec.risk_level == "High":
            return (
                "🔴 Higher Risk — Potential for higher returns but capital is not guaranteed. "
                "Best for 5+ year horizon."
            )
        return "⚪ Risk level not classified for this product."

    def _build_confidence_note(self, score: float) -> str:
        """Build a human-readable confidence label from the score."""
        pct = int(score * 100)
        if pct >= 90:
            return f"🎯 Excellent match ({pct}% confidence) — Highly recommended for your profile."
        elif pct >= 75:
            return f"👍 Good match ({pct}% confidence) — Recommended for your profile."
        elif pct >= 60:
            return f"💡 Decent match ({pct}% confidence) — Worth considering for your situation."
        else:
            return f"ℹ️ Possible match ({pct}% confidence) — You may find this useful."

    @staticmethod
    def _calculate_rd_maturity(monthly: float, rate: float, months: int) -> float:
        """
        Calculate Recurring Deposit maturity value using compound interest formula.
        Formula: M = P × [(1 + r/n)^(nt) - 1] / (r/n)
        where n=4 (quarterly compounding), r=annual rate.
        """
        r = rate / 100 / 4  # quarterly rate
        n = months / 3  # number of quarters
        if r == 0:
            return monthly * months
        maturity = monthly * ((1 + r) ** n - 1) / r * (1 + r)
        return round(maturity, 2)

    @staticmethod
    def _calculate_sip_value(monthly: float, annual_rate: float, months: int) -> float:
        """
        Calculate SIP maturity value using compound interest formula.
        Formula: FV = P × [((1 + r)^n - 1) / r] × (1 + r)
        where r = monthly rate, n = number of months.
        """
        r = annual_rate / 100 / 12  # monthly rate
        if r == 0:
            return monthly * months
        fv = monthly * (((1 + r) ** months - 1) / r) * (1 + r)
        return round(fv, 2)
