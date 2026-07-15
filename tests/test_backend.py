"""
tests/test_backend.py — Backend API Integration Tests
IDBI AI Wealth Companion

Tests all 6 API endpoints with valid and invalid inputs.
Run with:  pytest tests/ -v
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from backend.app import app

client = TestClient(app)

# ── Fixtures ──────────────────────────────────────────────────────────────────

MINIMAL_PROFILE = {
    "customerId": "TEST_001",
    "name": "Test User",
    "financialHealth": 72,
    "income": 50000,
    "expenses": 35000,
    "savings": 10000,
    "averageBalance": 80000,
    "behavior": "Balanced Saver",
    "events": ["salary_credited"],
    "insights": [],
}

RICH_PROFILE = {
    "customerId": "TEST_002",
    "name": "Priya Sharma",
    "financialHealth": 85,
    "income": 90000,
    "expenses": 55000,
    "savings": 25000,
    "investments": 200000,
    "loans": 0,
    "creditScore": 790,
    "age": 29,
    "riskAppetite": "medium",
}

CONVERSATION_CONTEXT = {
    "customerId": "TEST_001",
    "event": "salary_credited",
    "current_phase": 1,
    "last_reply": None,
    "recommendation_shown": False,
    "recommendation_declined": False,
    "session_data": {},
}


# ── Health Endpoint ────────────────────────────────────────────────────────────

class TestHealth:
    def test_health_returns_ok(self):
        resp = client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["companion_ready"] is True
        assert "service" in data
        assert "version" in data

    def test_health_has_intelligence_status(self):
        resp = client.get("/health")
        assert "intelligence_ready" in resp.json()


# ── Process Endpoint ───────────────────────────────────────────────────────────

class TestProcess:
    def test_process_minimal_profile(self):
        resp = client.post("/process", json={"profile": MINIMAL_PROFILE})
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "success"
        assert body["data"] is not None
        assert "message" in body["data"]
        assert isinstance(body["data"]["message"], str)
        assert len(body["data"]["message"]) > 0

    def test_process_returns_quick_replies(self):
        resp = client.post("/process", json={"profile": MINIMAL_PROFILE})
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert "quickReplies" in data
        assert isinstance(data["quickReplies"], list)
        assert len(data["quickReplies"]) >= 2

    def test_process_rich_profile_no_companion_fields(self):
        """Rich profile without averageBalance/behavior — bridge should compute them."""
        resp = client.post("/process", json={"profile": RICH_PROFILE})
        assert resp.status_code == 200
        assert resp.json()["status"] == "success"

    def test_process_returns_event_type(self):
        resp = client.post("/process", json={"profile": MINIMAL_PROFILE})
        data = resp.json()["data"]
        assert "event_type" in data

    def test_process_returns_phase(self):
        resp = client.post("/process", json={"profile": MINIMAL_PROFILE})
        data = resp.json()["data"]
        assert "phase" in data
        assert isinstance(data["phase"], int)

    def test_process_invalid_profile_missing_income(self):
        bad = {"customerId": "X", "name": "Y", "financialHealth": 50, "expenses": 100, "savings": 10}
        resp = client.post("/process", json={"profile": bad})
        assert resp.status_code == 422  # Pydantic validation error

    def test_process_health_score_out_of_range(self):
        bad = {**MINIMAL_PROFILE, "financialHealth": 150}
        resp = client.post("/process", json={"profile": bad})
        assert resp.status_code == 422

    def test_process_envelope_structure(self):
        resp = client.post("/process", json={"profile": MINIMAL_PROFILE})
        body = resp.json()
        assert "status" in body
        assert "data" in body
        assert "endpoint" in body
        assert body["endpoint"] == "/process"


# ── Reply Endpoint ─────────────────────────────────────────────────────────────

class TestReply:
    def _get_context(self):
        """Get a fresh conversation context from /process."""
        resp = client.post("/process", json={"profile": MINIMAL_PROFILE})
        assert resp.status_code == 200
        data = resp.json()["data"]
        return {
            "customerId": MINIMAL_PROFILE["customerId"],
            "event": data.get("event_type", "salary_credited"),
            "current_phase": data.get("phase", 1),
            "last_reply": None,
            "recommendation_shown": False,
            "recommendation_declined": False,
            "session_data": {},
        }

    def test_reply_advances_conversation(self):
        ctx = self._get_context()
        resp = client.post("/reply", json={
            "profile": MINIMAL_PROFILE,
            "context": ctx,
            "customer_reply": "Plan This Month",
        })
        assert resp.status_code == 200
        assert resp.json()["status"] == "success"
        data = resp.json()["data"]
        assert "message" in data
        assert "nextAction" in data

    def test_reply_with_different_responses(self):
        for reply in ["Maybe Later", "Tell Me More", "Not Now"]:
            ctx = self._get_context()
            resp = client.post("/reply", json={
                "profile": MINIMAL_PROFILE,
                "context": ctx,
                "customer_reply": reply,
            })
            assert resp.status_code == 200

    def test_reply_missing_customer_reply(self):
        resp = client.post("/reply", json={
            "profile": MINIMAL_PROFILE,
            "context": CONVERSATION_CONTEXT,
        })
        assert resp.status_code == 422


# ── Analyze Endpoint ───────────────────────────────────────────────────────────

class TestAnalyze:
    def test_analyze_returns_customer_info(self):
        resp = client.post("/analyze", json={"profile": MINIMAL_PROFILE})
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert "customer" in data
        assert data["customer"]["id"] == MINIMAL_PROFILE["customerId"]

    def test_analyze_returns_events(self):
        resp = client.post("/analyze", json={"profile": MINIMAL_PROFILE})
        data = resp.json()["data"]
        assert "detected_events" in data
        assert isinstance(data["detected_events"], list)

    def test_analyze_returns_recommendations(self):
        resp = client.post("/analyze", json={"profile": MINIMAL_PROFILE})
        data = resp.json()["data"]
        assert "top_recommendations" in data
        assert isinstance(data["top_recommendations"], list)

    def test_analyze_health_tier(self):
        resp = client.post("/analyze", json={"profile": MINIMAL_PROFILE})
        data = resp.json()["data"]
        assert "customer" in data
        assert "health_tier" in data["customer"]


# ── Recommendation Endpoint ────────────────────────────────────────────────────

class TestRecommendation:
    def test_recommendation_salary_event(self):
        resp = client.post("/recommendation", json={
            "profile": MINIMAL_PROFILE,
            "event": "salary_credited",
            "include_explanation": True,
        })
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert "recommendations" in data
        assert len(data["recommendations"]) > 0

    def test_recommendation_idle_money_event(self):
        high_balance_profile = {**MINIMAL_PROFILE, "averageBalance": 500000, "financialHealth": 80}
        resp = client.post("/recommendation", json={
            "profile": high_balance_profile,
            "event": "idle_money",
            "include_explanation": False,
        })
        assert resp.status_code == 200
        assert resp.json()["status"] == "success"

    def test_recommendation_confidence_scores(self):
        resp = client.post("/recommendation", json={
            "profile": MINIMAL_PROFILE,
            "event": "salary_credited",
            "include_explanation": False,
        })
        recs = resp.json()["data"]["recommendations"]
        for rec in recs:
            assert "confidence_score" in rec
            assert 0.0 <= rec["confidence_score"] <= 1.0


# ── Explanation Endpoint ───────────────────────────────────────────────────────

class TestExplanation:
    def test_explanation_rd_product(self):
        resp = client.post("/explanation", json={
            "profile": MINIMAL_PROFILE,
            "product_id": "RD_001",
            "event": "salary_credited",
        })
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert "explanation" in data

    def test_explanation_has_required_fields(self):
        resp = client.post("/explanation", json={
            "profile": MINIMAL_PROFILE,
            "product_id": "FD_001",
            "event": "idle_money",
        })
        exp = resp.json()["data"]["explanation"]
        assert "headline" in exp
        assert "body" in exp
        assert "benefits" in exp

    def test_explanation_all_products(self):
        products = ["RD_001", "FD_001", "SIP_001", "INS_001", "EMF_001", "AS_001"]
        for pid in products:
            resp = client.post("/explanation", json={
                "profile": MINIMAL_PROFILE,
                "product_id": pid,
                "event": "salary_credited",
            })
            assert resp.status_code == 200, f"Failed for product {pid}"


# ── Schema Bridge Tests ────────────────────────────────────────────────────────

class TestSchemaBridge:
    def test_bridge_auto_computes_behavior(self):
        """Profile without 'behavior' field should succeed — bridge infers it."""
        profile_no_behavior = {
            k: v for k, v in MINIMAL_PROFILE.items()
            if k not in ("behavior", "events", "insights", "averageBalance")
        }
        profile_no_behavior["income"] = 60000
        profile_no_behavior["expenses"] = 40000
        profile_no_behavior["savings"] = 15000
        resp = client.post("/analyze", json={"profile": profile_no_behavior})
        assert resp.status_code == 200

    def test_bridge_auto_infers_events(self):
        """Profile without 'events' field should have events auto-detected."""
        profile = {k: v for k, v in RICH_PROFILE.items()}
        resp = client.post("/analyze", json={"profile": profile})
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert len(data["detected_events"]) >= 1


# ── Run ────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
