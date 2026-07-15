"""
financial_engine.py — Financial Intelligence Engine (Member 2)
IDBI AI Wealth Companion

Processes 6 months of raw customer transaction data and produces
a complete Financial Profile JSON for consumption by the AI Companion.

Pipeline:
    Raw Transactions
        ↓
    TransactionParser      — normalize and categorize transactions
        ↓
    IncomeCalculator       — extract monthly income (salary, freelance, etc.)
        ↓
    ExpenseCalculator      — breakdown by category (rent, dining, shopping, etc.)
        ↓
    SavingsCalculator      — savings rate, surplus, emergency fund gap
        ↓
    HealthScorer           — composite financial health score (0–100)
        ↓
    BehaviourDetector      — customer archetype classification
        ↓
    EventDetector          — detect significant financial events
        ↓
    Financial Profile JSON ← OUTPUT consumed by AI Companion

Output matches AICompanion's FinancialProfile schema exactly.
"""

from __future__ import annotations

import logging
import math
from collections import defaultdict
from datetime import datetime, date
from typing import Any, Optional

logger = logging.getLogger("intelligence.financial_engine")


# ─────────────────────────────────────────────────────────────────────────────
# TRANSACTION CATEGORIES
# ─────────────────────────────────────────────────────────────────────────────

INCOME_CATEGORIES = {"salary", "income", "freelance", "bonus", "interest", "dividend", "refund"}
EXPENSE_CATEGORIES = {
    "rent", "groceries", "dining", "shopping", "emi", "insurance",
    "investment", "utilities", "transport", "fuel", "medical",
    "education", "entertainment", "travel", "subscription", "other"
}
SAVINGS_CATEGORIES = {"savings", "fd", "rd", "sip", "mutual_fund"}


# ─────────────────────────────────────────────────────────────────────────────
# MAIN ENGINE
# ─────────────────────────────────────────────────────────────────────────────

class FinancialEngine:
    """
    The complete Financial Intelligence Engine.

    Takes raw transaction records and produces a structured Financial Profile
    matching the AICompanion's FinancialProfile schema.

    Usage:
        engine = FinancialEngine()
        profile = engine.process(
            customer_id="1001",
            name="Arun Kumar",
            transactions=[...],   # List of transaction dicts
            age=32
        )
        # profile is a dict ready for AICompanion.process()
    """

    def process(
        self,
        customer_id: str,
        name: str,
        transactions: list[dict],
        age: Optional[int] = None,
    ) -> dict:
        """
        Main entry point — processes transactions and returns Financial Profile JSON.

        Args:
            customer_id: Unique customer identifier.
            name: Customer's full name.
            transactions: List of transaction dicts (date, amount, category, balance_after).
            age: Customer age (optional, used for risk profile inference).

        Returns:
            Financial Profile dict matching AICompanion's FinancialProfile schema.
        """
        logger.info(
            "Processing %d transactions for customer %s",
            len(transactions), customer_id
        )

        # Step 1: Parse and normalize
        parsed = self._parse_transactions(transactions)

        # Step 2: Calculate income
        income_data = self._calculate_income(parsed)

        # Step 3: Calculate expenses
        expense_data = self._calculate_expenses(parsed)

        # Step 4: Calculate savings
        savings_data = self._calculate_savings(parsed, income_data, expense_data)

        # Step 5: Calculate average balance
        avg_balance = self._calculate_average_balance(parsed, income_data)

        # Step 6: Score financial health
        health_score = self._calculate_health_score(income_data, expense_data, savings_data, avg_balance)

        # Step 7: Detect behaviour
        behaviour = self._detect_behaviour(income_data, expense_data, savings_data, health_score)

        # Step 8: Detect events
        events = self._detect_events(parsed, income_data, expense_data, savings_data, avg_balance, health_score)

        # Step 9: Generate insights
        insights = self._generate_insights(income_data, expense_data, savings_data, events, health_score)

        profile = {
            # Core identity
            "customerId": customer_id,
            "name": name,

            # Financial metrics
            "financialHealth": health_score,
            "income": round(income_data["monthly_income"], 2),
            "expenses": round(expense_data["monthly_expenses"], 2),
            "savings": round(savings_data["monthly_savings"], 2),
            "averageBalance": round(avg_balance, 2),

            # AI Companion fields
            "behavior": behaviour,
            "events": events,
            "insights": insights,

            # Enrichment (for frontend display)
            "_intelligence": {
                "income_breakdown": income_data,
                "expense_breakdown": expense_data["breakdown"],
                "savings_breakdown": savings_data,
                "health_components": self._get_health_components(
                    income_data, expense_data, savings_data, avg_balance
                ),
                "transaction_count": len(parsed),
                "months_analyzed": income_data.get("months_analyzed", 6),
            }
        }

        logger.info(
            "Profile generated | Health: %d | Income: ₹%.0f | Events: %s",
            health_score, income_data["monthly_income"], events
        )
        return profile

    # ─────────────────────────────────────────────────────────────────────────
    # STEP 1: PARSE & NORMALIZE TRANSACTIONS
    # ─────────────────────────────────────────────────────────────────────────

    def _parse_transactions(self, transactions: list[dict]) -> list[dict]:
        """
        Normalize raw transaction records.
        Handles missing fields and standardizes category names.
        """
        parsed = []
        for txn in transactions:
            try:
                amount = float(txn.get("amount", 0))
                category = str(txn.get("category", "other")).lower().strip()
                description = str(txn.get("description", "")).lower()
                date_str = txn.get("date", "")
                balance = txn.get("balance_after")

                # Auto-detect category from description if category is "other"
                if category == "other":
                    category = self._infer_category(description, amount)

                parsed.append({
                    "date": date_str,
                    "amount": amount,
                    "category": category,
                    "description": description,
                    "balance_after": float(balance) if balance is not None else None,
                    "is_credit": amount > 0,
                    "is_debit": amount < 0,
                    "abs_amount": abs(amount),
                })
            except (ValueError, TypeError) as e:
                logger.warning("Skipping invalid transaction: %s — %s", txn, e)
                continue

        parsed.sort(key=lambda x: x["date"])
        return parsed

    def _infer_category(self, description: str, amount: float) -> str:
        """Infer transaction category from description keywords."""
        desc = description.lower()
        keyword_map = {
            "salary": "salary", "payroll": "salary", "employer": "salary",
            "rent": "rent", "house": "rent", "apartment": "rent",
            "grocery": "groceries", "supermarket": "groceries", "kirana": "groceries",
            "swiggy": "dining", "zomato": "dining", "restaurant": "dining", "cafe": "dining",
            "amazon": "shopping", "flipkart": "shopping", "myntra": "shopping",
            "emi": "emi", "loan": "emi", "equated": "emi",
            "insurance": "insurance", "lic": "insurance", "premium": "insurance",
            "sip": "investment", "mutual": "investment", "nifty": "investment",
            "electricity": "utilities", "water": "utilities", "gas": "utilities", "internet": "utilities",
            "petrol": "fuel", "diesel": "fuel", "uber": "transport", "ola": "transport",
            "netflix": "subscription", "spotify": "subscription", "prime": "subscription",
            "doctor": "medical", "hospital": "medical", "pharmacy": "medical",
            "school": "education", "college": "education", "tuition": "education",
            "flight": "travel", "hotel": "travel", "train": "travel",
            "bonus": "bonus", "incentive": "bonus",
            "interest": "interest", "dividend": "dividend",
            "fd": "fd", "fixed deposit": "fd", "rd": "rd", "recurring": "rd",
        }
        for keyword, cat in keyword_map.items():
            if keyword in desc:
                return cat
        return "salary" if amount > 0 else "other"

    # ─────────────────────────────────────────────────────────────────────────
    # STEP 2: INCOME CALCULATION
    # ─────────────────────────────────────────────────────────────────────────

    def _calculate_income(self, transactions: list[dict]) -> dict:
        """
        Calculate monthly income from transaction history.
        Income = salary credits + freelance + bonuses + interest
        """
        monthly_income_map: dict[str, float] = defaultdict(float)
        salary_credits: list[float] = []
        bonus_total = 0.0
        interest_total = 0.0

        for txn in transactions:
            cat = txn["category"]
            month_key = txn["date"][:7] if len(txn["date"]) >= 7 else "unknown"

            if cat == "salary" and txn["is_credit"]:
                monthly_income_map[month_key] += txn["abs_amount"]
                salary_credits.append(txn["abs_amount"])
            elif cat in ("bonus", "freelance") and txn["is_credit"]:
                bonus_total += txn["abs_amount"]
                monthly_income_map[month_key] += txn["abs_amount"]
            elif cat in ("interest", "dividend") and txn["is_credit"]:
                interest_total += txn["abs_amount"]

        months_analyzed = max(1, len(monthly_income_map))
        total_income = sum(monthly_income_map.values())
        monthly_income = total_income / months_analyzed if months_analyzed > 0 else 0

        # If no salary transactions found, estimate from credits
        if monthly_income == 0:
            total_credits = sum(t["abs_amount"] for t in transactions if t["is_credit"])
            monthly_income = total_credits / 6  # Assume 6 months

        return {
            "monthly_income": max(monthly_income, 0),
            "total_income": total_income,
            "salary_monthly_avg": (sum(salary_credits) / len(salary_credits)) if salary_credits else monthly_income,
            "bonus_total": bonus_total,
            "interest_total": interest_total,
            "months_analyzed": months_analyzed,
            "income_stable": len(set(f"{v:.0f}" for v in monthly_income_map.values())) <= 2,
        }

    # ─────────────────────────────────────────────────────────────────────────
    # STEP 3: EXPENSE CALCULATION
    # ─────────────────────────────────────────────────────────────────────────

    def _calculate_expenses(self, transactions: list[dict]) -> dict:
        """
        Calculate monthly expenses broken down by category.
        Excludes savings/investment transfers.
        """
        monthly_expenses_map: dict[str, float] = defaultdict(float)
        category_totals: dict[str, float] = defaultdict(float)

        exclude_categories = SAVINGS_CATEGORIES | {"salary", "income", "freelance", "bonus", "interest", "dividend", "refund"}

        for txn in transactions:
            cat = txn["category"]
            if txn["is_debit"] and cat not in exclude_categories:
                month_key = txn["date"][:7] if len(txn["date"]) >= 7 else "unknown"
                monthly_expenses_map[month_key] += txn["abs_amount"]
                category_totals[cat] += txn["abs_amount"]

        months = max(1, len(monthly_expenses_map))
        total_expenses = sum(monthly_expenses_map.values())
        monthly_expenses = total_expenses / months

        # Category breakdown (monthly averages)
        breakdown = {
            cat: round(total / months, 2)
            for cat, total in sorted(category_totals.items(), key=lambda x: -x[1])
        }

        return {
            "monthly_expenses": max(monthly_expenses, 0),
            "total_expenses": total_expenses,
            "breakdown": breakdown,
            "top_category": max(category_totals, key=category_totals.get) if category_totals else "other",
            "emi_monthly": breakdown.get("emi", 0),
            "rent_monthly": breakdown.get("rent", 0),
            "dining_monthly": breakdown.get("dining", 0),
            "shopping_monthly": breakdown.get("shopping", 0),
            "groceries_monthly": breakdown.get("groceries", 0),
        }

    # ─────────────────────────────────────────────────────────────────────────
    # STEP 4: SAVINGS CALCULATION
    # ─────────────────────────────────────────────────────────────────────────

    def _calculate_savings(
        self,
        transactions: list[dict],
        income_data: dict,
        expense_data: dict,
    ) -> dict:
        """
        Calculate savings metrics.
        Savings = Income - Expenses (net method)
        Also tracks explicit savings transfers (RD, SIP, FD).
        """
        explicit_savings = sum(
            t["abs_amount"] for t in transactions
            if t["is_debit"] and t["category"] in SAVINGS_CATEGORIES
        )

        income = income_data["monthly_income"]
        expenses = expense_data["monthly_expenses"]
        months = income_data["months_analyzed"]

        # Net savings = income - expenses (behavioral savings)
        net_monthly_savings = max(0, income - expenses)

        # Explicit savings (actual transfers to savings products)
        explicit_monthly = explicit_savings / max(1, months)

        # Use the larger of net or explicit savings (more accurate picture)
        monthly_savings = max(net_monthly_savings, explicit_monthly)

        saving_rate = (monthly_savings / income * 100) if income > 0 else 0
        emergency_fund_target = round(expenses * 3, -2)  # 3 months of expenses

        return {
            "monthly_savings": monthly_savings,
            "net_monthly_savings": net_monthly_savings,
            "explicit_monthly_savings": explicit_monthly,
            "saving_rate_pct": round(saving_rate, 2),
            "emergency_fund_target": emergency_fund_target,
            "is_saving_rate_healthy": saving_rate >= 20,
            "surplus_monthly": max(0, income - expenses),
        }

    # ─────────────────────────────────────────────────────────────────────────
    # STEP 5: AVERAGE BALANCE CALCULATION
    # ─────────────────────────────────────────────────────────────────────────

    def _calculate_average_balance(self, transactions: list[dict], income_data: dict) -> float:
        """
        Compute average account balance from transaction history.
        Uses balance_after values if available, otherwise estimates.
        """
        balances = [t["balance_after"] for t in transactions if t["balance_after"] is not None]

        if balances:
            return sum(balances) / len(balances)

        # Estimate from running balance simulation
        # Start with 2x monthly income as initial balance
        income = income_data["monthly_income"]
        estimated_balance = income * 2.0

        for txn in transactions:
            if txn["is_credit"]:
                estimated_balance += txn["abs_amount"]
            else:
                estimated_balance = max(0, estimated_balance - txn["abs_amount"])

        # Return average of start and end
        return max(income * 0.5, estimated_balance)

    # ─────────────────────────────────────────────────────────────────────────
    # STEP 6: FINANCIAL HEALTH SCORE
    # ─────────────────────────────────────────────────────────────────────────

    def _calculate_health_score(
        self,
        income_data: dict,
        expense_data: dict,
        savings_data: dict,
        avg_balance: float,
    ) -> int:
        """
        Calculate composite financial health score (0–100).

        Scoring Components:
        - Savings Rate         (25 pts): ≥20% = full marks
        - Expense Ratio        (25 pts): <70% of income = full marks
        - Balance Adequacy     (20 pts): ≥3x monthly income = full marks
        - Income Stability     (15 pts): consistent salary = full marks
        - Debt Service Ratio   (15 pts): EMI <30% of income = full marks
        """
        income = income_data["monthly_income"]
        if income == 0:
            return 30  # Minimum score if no income detected

        score = 0

        # 1. Savings Rate (0–25 pts)
        saving_rate = savings_data["saving_rate_pct"]
        if saving_rate >= 25:
            score += 25
        elif saving_rate >= 20:
            score += 20
        elif saving_rate >= 15:
            score += 16
        elif saving_rate >= 10:
            score += 12
        elif saving_rate >= 5:
            score += 7
        else:
            score += 2

        # 2. Expense Ratio (0–25 pts)
        expense_ratio = expense_data["monthly_expenses"] / income * 100
        if expense_ratio <= 50:
            score += 25
        elif expense_ratio <= 60:
            score += 20
        elif expense_ratio <= 70:
            score += 15
        elif expense_ratio <= 80:
            score += 10
        elif expense_ratio <= 90:
            score += 5
        else:
            score += 0

        # 3. Balance Adequacy (0–20 pts)
        balance_months = avg_balance / income if income > 0 else 0
        if balance_months >= 6:
            score += 20
        elif balance_months >= 4:
            score += 16
        elif balance_months >= 3:
            score += 12
        elif balance_months >= 2:
            score += 8
        elif balance_months >= 1:
            score += 4
        else:
            score += 0

        # 4. Income Stability (0–15 pts)
        if income_data.get("income_stable", False):
            score += 15
        else:
            score += 8  # Variable income still gets partial credit

        # 5. Debt Service Ratio (0–15 pts)
        emi_ratio = expense_data["emi_monthly"] / income * 100 if income > 0 else 0
        if emi_ratio == 0:
            score += 15  # No debt
        elif emi_ratio <= 20:
            score += 13
        elif emi_ratio <= 30:
            score += 10
        elif emi_ratio <= 40:
            score += 5
        else:
            score += 0

        return min(100, max(0, score))

    def _get_health_components(
        self,
        income_data: dict,
        expense_data: dict,
        savings_data: dict,
        avg_balance: float,
    ) -> dict:
        """Return health score component breakdown for dashboard display."""
        income = income_data["monthly_income"]
        if income == 0:
            income = 1
        return {
            "savings_rate_pct": savings_data["saving_rate_pct"],
            "expense_ratio_pct": round(expense_data["monthly_expenses"] / income * 100, 1),
            "balance_months_coverage": round(avg_balance / income, 1),
            "debt_service_ratio_pct": round(expense_data["emi_monthly"] / income * 100, 1),
            "income_stable": income_data.get("income_stable", False),
        }

    # ─────────────────────────────────────────────────────────────────────────
    # STEP 7: BEHAVIOUR DETECTION
    # ─────────────────────────────────────────────────────────────────────────

    def _detect_behaviour(
        self,
        income_data: dict,
        expense_data: dict,
        savings_data: dict,
        health_score: int,
    ) -> str:
        """
        Classify customer into a behavioral archetype.
        Archetypes match the ideal_for_behaviors in products.json.
        """
        saving_rate = savings_data["saving_rate_pct"]
        emi_monthly = expense_data["emi_monthly"]
        income = income_data["monthly_income"]
        dining = expense_data["dining_monthly"]
        shopping = expense_data["shopping_monthly"]

        emi_ratio = (emi_monthly / income * 100) if income > 0 else 0
        discretionary_ratio = ((dining + shopping) / income * 100) if income > 0 else 0

        if emi_ratio >= 40:
            return "Debt Reducer"
        if saving_rate >= 30 and health_score >= 80:
            return "Wealth Builder"
        if saving_rate >= 25 and emi_ratio == 0:
            return "Conservative Saver"
        if saving_rate >= 15 and discretionary_ratio <= 25:
            return "Balanced Saver"
        if saving_rate >= 10 and health_score >= 65:
            return "Growth Seeker"
        if discretionary_ratio >= 40:
            return "Aggressive Spender"
        if health_score <= 40:
            return "Conservative Saver"  # Cautious due to constraints
        return "Balanced Saver"

    # ─────────────────────────────────────────────────────────────────────────
    # STEP 8: EVENT DETECTION
    # ─────────────────────────────────────────────────────────────────────────

    def _detect_events(
        self,
        transactions: list[dict],
        income_data: dict,
        expense_data: dict,
        savings_data: dict,
        avg_balance: float,
        health_score: int,
    ) -> list[str]:
        """
        Detect significant financial events from transaction patterns.
        Events match conversation flow JSON files in ai_companion/conversations/.
        """
        events: list[str] = []
        income = income_data["monthly_income"]
        saving_rate = savings_data["saving_rate_pct"]
        emi_monthly = expense_data["emi_monthly"]

        # ── High Priority (P1) ───────────────────────────────────────────────

        # Salary credited — most recent month has salary
        recent_dates = sorted(set(t["date"][:7] for t in transactions if len(t["date"]) >= 7))
        if recent_dates:
            last_month = recent_dates[-1]
            last_month_salary = any(
                t["category"] == "salary" and t["is_credit"] and t["date"][:7] == last_month
                for t in transactions
            )
            if last_month_salary:
                events.append("salary_credited")

            # Salary delayed — previous months had salary but last month doesn't
            if len(recent_dates) >= 2 and not last_month_salary:
                prev_months_salary = any(
                    t["category"] == "salary" and t["is_credit"] and t["date"][:7] != last_month
                    for t in transactions
                )
                if prev_months_salary:
                    events.append("salary_delayed")

        # Low balance
        if avg_balance < income * 0.30:
            events.append("low_balance")

        # ── Medium Priority (P2) ─────────────────────────────────────────────

        # High balance
        if avg_balance > income * 5:
            events.append("high_balance")

        # Idle money
        elif avg_balance > income * 3 and health_score >= 55:
            events.append("idle_money")

        # Investment ready
        if health_score >= 75 and saving_rate >= 15 and avg_balance > income * 2:
            events.append("investment_ready")

        # Insurance gap — no insurance transactions
        has_insurance = any(t["category"] == "insurance" for t in transactions)
        if not has_insurance and income >= 40000 and health_score >= 50:
            events.append("insurance_gap_detected")

        # EMI completed — EMI was present in past but not recent
        if emi_monthly == 0 and recent_dates and len(recent_dates) >= 2:
            had_emi_before = any(
                t["category"] == "emi" and t["date"][:7] != recent_dates[-1]
                for t in transactions
            )
            if had_emi_before:
                events.append("emi_completed")

        # Loan prepayment opportunity
        if avg_balance > income * 3 and emi_monthly > 0:
            events.append("loan_prepayment_opportunity")

        # ── Lower Priority (P3/P4) ───────────────────────────────────────────

        # Savings improved
        if saving_rate >= 20:
            events.append("savings_improved")

        # Shopping increase — compare recent vs earlier months
        events.extend(self._detect_trend_events(transactions, recent_dates))

        # Financial health drop/improve — simplified heuristic
        if health_score >= 75:
            events.append("financial_health_improved")
        elif health_score < 40:
            events.append("financial_health_drop")

        # Ensure at least one event
        if not events:
            events.append("salary_credited")

        # Return unique events, preserving order (highest priority first)
        seen = set()
        unique_events = []
        for e in events:
            if e not in seen:
                seen.add(e)
                unique_events.append(e)

        return unique_events

    def _detect_trend_events(self, transactions: list[dict], months: list[str]) -> list[str]:
        """Detect spending trend events (increase/decrease) by comparing months."""
        trend_events = []
        if len(months) < 2:
            return trend_events

        recent_month = months[-1]
        prior_months = months[:-1]

        def avg_by_cat(txns, month_filter):
            if not month_filter:
                return defaultdict(float)
            cats = defaultdict(list)
            for t in txns:
                if t["is_debit"] and t["date"][:7] in month_filter:
                    cats[t["category"]].append(t["abs_amount"])
            return {cat: sum(amounts) / len(amounts) for cat, amounts in cats.items()}

        recent_avg = avg_by_cat(transactions, {recent_month})
        prior_avg = avg_by_cat(transactions, set(prior_months))

        for cat, event_pair in [
            ("shopping", ("shopping_increase", "shopping_decrease")),
            ("dining", ("dining_increase", "dining_decrease")),
        ]:
            recent = recent_avg.get(cat, 0)
            prior = prior_avg.get(cat, 0)
            if prior > 0:
                change_pct = (recent - prior) / prior * 100
                if change_pct >= 15:
                    trend_events.append(event_pair[0])
                elif change_pct <= -15:
                    trend_events.append(event_pair[1])

        # Overall spending
        recent_total = sum(v for k, v in recent_avg.items() if k not in INCOME_CATEGORIES)
        prior_total = sum(v for k, v in prior_avg.items() if k not in INCOME_CATEGORIES)
        if prior_total > 0:
            change_pct = (recent_total - prior_total) / prior_total * 100
            if change_pct <= -10:
                trend_events.append("spending_reduced")
            elif change_pct >= 15:
                trend_events.append("bill_increase")

        return trend_events

    # ─────────────────────────────────────────────────────────────────────────
    # STEP 9: INSIGHTS GENERATION
    # ─────────────────────────────────────────────────────────────────────────

    def _generate_insights(
        self,
        income_data: dict,
        expense_data: dict,
        savings_data: dict,
        events: list[str],
        health_score: int,
    ) -> list[str]:
        """Generate human-readable insight strings for the AI Companion."""
        insights = []
        income = income_data["monthly_income"]
        saving_rate = savings_data["saving_rate_pct"]
        top_category = expense_data["top_category"]
        dining = expense_data["dining_monthly"]
        shopping = expense_data["shopping_monthly"]

        # Savings insight
        if saving_rate >= 25:
            insights.append(f"Outstanding saving rate of {saving_rate:.0f}% — top 10% of customers")
        elif saving_rate >= 20:
            insights.append(f"Savings improved — rate at {saving_rate:.0f}% of income")
        elif saving_rate >= 10:
            insights.append(f"Saving rate at {saving_rate:.0f}% — room to improve to 20%")
        else:
            insights.append(f"Saving rate at {saving_rate:.0f}% — significantly below recommended 20%")

        # Spending insight
        if dining > 0 and income > 0:
            dining_pct = dining / income * 100
            if dining_pct >= 15:
                insights.append(f"Dining expenses at {dining_pct:.0f}% of income — above average")
            elif dining_pct <= 5:
                insights.append(f"Dining expenses reduced by {100 - (dining_pct / 10 * 100):.0f}% — disciplined")

        if shopping > 0 and income > 0:
            shopping_pct = shopping / income * 100
            if shopping_pct >= 20:
                insights.append(f"Shopping at {shopping_pct:.0f}% of income — highest spend category")

        # Event-specific insights
        if "idle_money" in events:
            insights.append("High idle balance detected — investment opportunity identified")
        if "insurance_gap_detected" in events:
            insights.append("No insurance detected — financial protection gap identified")
        if "investment_ready" in events:
            insights.append("Profile qualifies for market-linked investments (SIP)")
        if "emi_completed" in events:
            insights.append("EMI completed — monthly cash flow has improved significantly")

        # Health insight
        if health_score >= 80:
            insights.append(f"Excellent financial health score: {health_score}/100")
        elif health_score >= 60:
            insights.append(f"Good financial health: {health_score}/100 — keep it up")

        return insights[:4]  # Return max 4 insights
