# intelligence/__init__.py
# IDBI AI Wealth Companion — Financial Intelligence Module
#
# Member 2 Responsibilities:
# - Six months customer transaction history processing
# - Income calculation
# - Expense calculation
# - Savings calculation
# - Financial Health Score
# - Behaviour Detection
# - Event Detection
# Output: Financial Profile JSON

from intelligence.financial_engine import FinancialEngine

__all__ = ["FinancialEngine"]
