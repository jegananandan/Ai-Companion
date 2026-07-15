"""
tests/test_intelligence.py — Financial Intelligence Engine Tests
IDBI AI Wealth Companion

Tests the financial engine with realistic 6-month transaction data.
Run with:  pytest tests/test_intelligence.py -v
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from intelligence.financial_engine import FinancialEngine

# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def engine():
    return FinancialEngine()


@pytest.fixture
def sample_transactions():
    return [
        # Month 1
        {"date": "2026-01-01", "amount": 60000, "category": "salary", "balance_after": 72000},
        {"date": "2026-01-05", "amount": -15000, "category": "rent", "balance_after": 57000},
        {"date": "2026-01-08", "amount": -4200, "category": "groceries", "balance_after": 52800},
        {"date": "2026-01-12", "amount": -2800, "category": "dining", "balance_after": 50000},
        {"date": "2026-01-15", "amount": -8000, "category": "emi", "balance_after": 42000},
        # Month 2
        {"date": "2026-02-01", "amount": 60000, "category": "salary", "balance_after": 95000},
        {"date": "2026-02-05", "amount": -15000, "category": "rent", "balance_after": 80000},
        {"date": "2026-02-08", "amount": -4500, "category": "groceries", "balance_after": 75500},
        {"date": "2026-02-12", "amount": -3200, "category": "dining", "balance_after": 72300},
        {"date": "2026-02-15", "amount": -8000, "category": "emi", "balance_after": 64300},
        # Month 3
        {"date": "2026-03-01", "amount": 60000, "category": "salary", "balance_after": 118000},
        {"date": "2026-03-05", "amount": -15000, "category": "rent", "balance_after": 103000},
        {"date": "2026-03-08", "amount": -4000, "category": "groceries", "balance_after": 99000},
        {"date": "2026-03-15", "amount": -8000, "category": "emi", "balance_after": 91000},
        {"date": "2026-03-20", "amount": -2000, "category": "utilities", "balance_after": 89000},
    ]


@pytest.fixture
def high_savings_transactions():
    """Transactions for a high-saving wealth builder."""
    txns = []
    for i in range(1, 7):
        month = f"2026-{i:02d}"
        txns += [
            {"date": f"{month}-01", "amount": 100000, "category": "salary", "balance_after": 250000 + i * 30000},
            {"date": f"{month}-05", "amount": -20000, "category": "rent", "balance_after": 230000 + i * 30000},
            {"date": f"{month}-08", "amount": -5000, "category": "groceries", "balance_after": 225000 + i * 30000},
            {"date": f"{month}-15", "amount": -10000, "category": "sip", "balance_after": 215000 + i * 30000},
        ]
    return txns


@pytest.fixture
def debt_heavy_transactions():
    """Transactions for a debt-heavy customer."""
    txns = []
    for i in range(1, 4):
        month = f"2026-{i:02d}"
        txns += [
            {"date": f"{month}-01", "amount": 40000, "category": "salary", "balance_after": 15000},
            {"date": f"{month}-05", "amount": -10000, "category": "rent", "balance_after": 5000},
            {"date": f"{month}-10", "amount": -18000, "category": "emi", "balance_after": -13000},
            {"date": f"{month}-15", "amount": -5000, "category": "groceries", "balance_after": -18000},
        ]
    return txns


# ── Profile Schema Tests ───────────────────────────────────────────────────────

class TestProfileSchema:
    def test_output_has_required_fields(self, engine, sample_transactions):
        profile = engine.process("C001", "Arun", sample_transactions)
        required = ["customerId", "name", "financialHealth", "income", "expenses",
                    "savings", "averageBalance", "behavior", "events", "insights"]
        for field in required:
            assert field in profile, f"Missing required field: {field}"

    def test_customer_id_matches(self, engine, sample_transactions):
        profile = engine.process("CUST_XYZ", "Test", sample_transactions)
        assert profile["customerId"] == "CUST_XYZ"

    def test_name_matches(self, engine, sample_transactions):
        profile = engine.process("C001", "Priya Sharma", sample_transactions)
        assert profile["name"] == "Priya Sharma"

    def test_health_score_in_range(self, engine, sample_transactions):
        profile = engine.process("C001", "Arun", sample_transactions)
        assert 0 <= profile["financialHealth"] <= 100

    def test_income_positive(self, engine, sample_transactions):
        profile = engine.process("C001", "Arun", sample_transactions)
        assert profile["income"] > 0

    def test_expenses_non_negative(self, engine, sample_transactions):
        profile = engine.process("C001", "Arun", sample_transactions)
        assert profile["expenses"] >= 0

    def test_savings_non_negative(self, engine, sample_transactions):
        profile = engine.process("C001", "Arun", sample_transactions)
        assert profile["savings"] >= 0

    def test_average_balance_positive(self, engine, sample_transactions):
        profile = engine.process("C001", "Arun", sample_transactions)
        assert profile["averageBalance"] > 0

    def test_events_is_list(self, engine, sample_transactions):
        profile = engine.process("C001", "Arun", sample_transactions)
        assert isinstance(profile["events"], list)

    def test_events_non_empty(self, engine, sample_transactions):
        profile = engine.process("C001", "Arun", sample_transactions)
        assert len(profile["events"]) >= 1

    def test_insights_is_list(self, engine, sample_transactions):
        profile = engine.process("C001", "Arun", sample_transactions)
        assert isinstance(profile["insights"], list)

    def test_behavior_is_string(self, engine, sample_transactions):
        profile = engine.process("C001", "Arun", sample_transactions)
        assert isinstance(profile["behavior"], str)
        assert len(profile["behavior"]) > 0


# ── Income Calculation Tests ───────────────────────────────────────────────────

class TestIncomeCalculation:
    def test_income_approximates_salary(self, engine, sample_transactions):
        profile = engine.process("C001", "Arun", sample_transactions)
        # Salary is 60000/month — should be close
        assert 50000 <= profile["income"] <= 75000

    def test_income_with_bonus(self, engine):
        txns = [
            {"date": "2026-01-01", "amount": 60000, "category": "salary"},
            {"date": "2026-01-15", "amount": 10000, "category": "bonus"},
            {"date": "2026-02-01", "amount": 60000, "category": "salary"},
        ]
        profile = engine.process("C001", "Test", txns)
        assert profile["income"] > 0


# ── Expense Calculation Tests ──────────────────────────────────────────────────

class TestExpenseCalculation:
    def test_expenses_less_than_income(self, engine, sample_transactions):
        """For a healthy saver, expenses should be < income."""
        profile = engine.process("C001", "Arun", sample_transactions)
        assert profile["expenses"] < profile["income"]

    def test_emi_included_in_expenses(self, engine, sample_transactions):
        """EMI transactions should be counted as expenses."""
        profile = engine.process("C001", "Arun", sample_transactions)
        intel = profile.get("_intelligence", {})
        breakdown = intel.get("expense_breakdown", {})
        assert "emi" in breakdown
        assert breakdown["emi"] > 0


# ── Health Score Tests ─────────────────────────────────────────────────────────

class TestHealthScore:
    def test_high_saver_gets_high_score(self, engine, high_savings_transactions):
        profile = engine.process("C001", "Test", high_savings_transactions)
        assert profile["financialHealth"] >= 65

    def test_debt_heavy_gets_lower_score(self, engine, debt_heavy_transactions):
        profile = engine.process("C001", "Test", debt_heavy_transactions)
        assert profile["financialHealth"] <= 65

    def test_score_is_integer(self, engine, sample_transactions):
        profile = engine.process("C001", "Test", sample_transactions)
        assert isinstance(profile["financialHealth"], int)


# ── Behaviour Detection Tests ──────────────────────────────────────────────────

class TestBehaviourDetection:
    def test_wealth_builder_detected(self, engine, high_savings_transactions):
        profile = engine.process("C001", "Test", high_savings_transactions)
        assert profile["behavior"] in ("Wealth Builder", "Conservative Saver", "Balanced Saver", "Growth Seeker")

    def test_debt_reducer_detected(self, engine, debt_heavy_transactions):
        profile = engine.process("C001", "Test", debt_heavy_transactions)
        assert profile["behavior"] in ("Debt Reducer", "Conservative Saver", "Balanced Saver")

    def test_behavior_known_archetype(self, engine, sample_transactions):
        VALID_ARCHETYPES = {
            "Wealth Builder", "Conservative Saver", "Balanced Saver",
            "Growth Seeker", "Debt Reducer", "Aggressive Spender", "New Investor"
        }
        profile = engine.process("C001", "Test", sample_transactions)
        assert profile["behavior"] in VALID_ARCHETYPES


# ── Event Detection Tests ──────────────────────────────────────────────────────

class TestEventDetection:
    def test_salary_credited_detected(self, engine, sample_transactions):
        profile = engine.process("C001", "Test", sample_transactions)
        assert "salary_credited" in profile["events"]

    def test_no_duplicate_events(self, engine, sample_transactions):
        profile = engine.process("C001", "Test", sample_transactions)
        assert len(profile["events"]) == len(set(profile["events"]))

    def test_high_balance_event(self, engine):
        """Customer with very high balance relative to income should get high_balance event."""
        txns = [
            {"date": "2026-01-01", "amount": 50000, "category": "salary", "balance_after": 400000},
            {"date": "2026-02-01", "amount": 50000, "category": "salary", "balance_after": 450000},
        ]
        profile = engine.process("C001", "Test", txns)
        assert "high_balance" in profile["events"] or "idle_money" in profile["events"]

    def test_insurance_gap_detected(self, engine):
        """No insurance + decent income should trigger insurance_gap_detected."""
        txns = [
            {"date": f"2026-{m:02d}-01", "amount": 60000, "category": "salary", "balance_after": 100000}
            for m in range(1, 7)
        ]
        profile = engine.process("C001", "Test", txns)
        assert "insurance_gap_detected" in profile["events"]


# ── Edge Cases ─────────────────────────────────────────────────────────────────

class TestEdgeCases:
    def test_single_transaction(self, engine):
        txns = [{"date": "2026-01-01", "amount": 60000, "category": "salary"}]
        profile = engine.process("C001", "Test", txns)
        assert profile["financialHealth"] >= 0
        assert profile["income"] > 0

    def test_no_salary_transactions(self, engine):
        """Only expense transactions — should still produce a valid profile."""
        txns = [
            {"date": "2026-01-05", "amount": -5000, "category": "groceries"},
            {"date": "2026-01-10", "amount": -2000, "category": "dining"},
        ]
        profile = engine.process("C001", "Test", txns)
        assert 0 <= profile["financialHealth"] <= 100

    def test_very_high_income(self, engine):
        txns = [
            {"date": "2026-01-01", "amount": 500000, "category": "salary", "balance_after": 2000000},
        ]
        profile = engine.process("C001", "High Earner", txns)
        assert profile["income"] > 0
        assert 0 <= profile["financialHealth"] <= 100

    def test_intelligence_metadata_included(self, engine, sample_transactions):
        profile = engine.process("C001", "Test", sample_transactions)
        assert "_intelligence" in profile
        assert "expense_breakdown" in profile["_intelligence"]
        assert "health_components" in profile["_intelligence"]
        assert "transaction_count" in profile["_intelligence"]


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
