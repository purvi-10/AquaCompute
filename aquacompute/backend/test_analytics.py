import concurrent.futures
from datetime import datetime, timedelta, timezone
import pytest
from fastapi.testclient import TestClient

import db
import engine
import llm
from main import app
import rate_limiter


@pytest.fixture(autouse=True)
def setup_test_db(tmp_path, monkeypatch):
    """Set up an isolated temporary SQLite database for each test."""
    rate_limiter.limiter.reset()
    db_file = tmp_path / "test_analytics.db"
    monkeypatch.setenv("DB_PATH", str(db_file))
    db.init_db()
    yield
    rate_limiter.limiter.reset()


@pytest.fixture
def mock_llm_ask(monkeypatch):
    """Mock the llm.ask function to return deterministic token counts."""
    def _fake_ask(prompt: str, model_id: str, **kwargs) -> dict:
        return {
            "text": f"Response to: {prompt}",
            "input_tokens": 150,
            "output_tokens": 350,
        }
    monkeypatch.setattr(llm, "ask", _fake_ask)
    return _fake_ask


client = TestClient(app)


def _create_user_and_token(name: str, email: str) -> tuple[dict, str]:
    user = db.create_user(name=name, email=email, password="Password123!")
    token = db.create_session(user["id"])
    return user, token


def test_empty_user_history_returns_valid_zero_analytics():
    """Verify that a newly registered user with zero computations receives valid zero metrics."""
    user, token = _create_user_and_token("Alice", "alice@analytics.test")
    headers = {"Authorization": f"Bearer {token}"}

    res = client.get("/api/analytics/summary", headers=headers)
    assert res.status_code == 200
    data = res.json()

    assert data["meta"]["has_data"] is False
    assert data["footprint"]["water"]["current_month_l"] == 0.0
    assert data["footprint"]["carbon"]["current_month_kg"] == 0.0
    assert data["footprint"]["tokens"]["current_month_tokens"] == 0
    assert data["footprint"]["tokens"]["monthly_quota"] == 500000
    assert data["footprint"]["water"]["budget_l"] == 500.0
    assert data["footprint"]["carbon"]["budget_kg"] == 100.0

    # Weekly trends should have 7 items, all 0.0
    assert len(data["weekly_usage"]) == 7
    for day in data["weekly_usage"]:
        assert day["water"] == 0.0
        assert day["carbon"] == 0.0
        assert day["tokens"] == 0

    # Monthly tokens should have 6 items, all 0
    assert len(data["monthly_tokens"]) == 6
    for m in data["monthly_tokens"]:
        assert m["total"] == 0


def test_unauthenticated_analytics_endpoints_rejected():
    """Verify that all analytics endpoints require authentication and reject unauthenticated requests with 401."""
    endpoints = [
        "/api/analytics/footprint",
        "/api/analytics/usage/trends",
        "/api/analytics/tokens",
        "/api/analytics/summary",
        "/api/analytics/budgets",
    ]
    for ep in endpoints:
        res = client.get(ep)
        assert res.status_code == 401
        assert "Authentication required" in res.json()["detail"]


def test_chat_creates_compute_usage_record_with_actual_tokens(mock_llm_ask):
    """Verify that an authenticated chat invocation records actual provider token counts and computed footprints."""
    user, token = _create_user_and_token("Bob", "bob@analytics.test")
    headers = {"Authorization": f"Bearer {token}"}

    chat_res = client.post(
        "/chat",
        headers=headers,
        json={"prompt": "Explain water efficiency in data centers", "region": "IN"},
    )
    assert chat_res.status_code == 200
    chat_data = chat_res.json()

    assert chat_data["usage"]["input_tokens"] == 150
    assert chat_data["usage"]["output_tokens"] == 350
    expected_water = chat_data["footprint"]["water_l"]
    expected_carbon_kg = round(chat_data["footprint"]["carbon_g"] / 1000.0, 6)

    # Verify footprint endpoint reflects the chat usage
    footprint_res = client.get("/api/analytics/footprint", headers=headers)
    assert footprint_res.status_code == 200
    fp = footprint_res.json()

    assert fp["tokens"]["current_month_tokens"] == 500
    assert fp["tokens"]["input_tokens"] == 150
    assert fp["tokens"]["output_tokens"] == 350
    assert fp["water"]["current_month_l"] == round(expected_water, 2)
    assert fp["carbon"]["current_month_kg"] == round(expected_carbon_kg, 3)
    assert fp["totals"]["total_chats"] == 1
    assert fp["totals"]["total_computations"] == 1


def test_predict_creates_compute_usage_without_inventing_tokens():
    """Verify that prediction operations record physical water/carbon without fabricating LLM tokens."""
    user, token = _create_user_and_token("Carol", "carol@analytics.test")
    headers = {"Authorization": f"Bearer {token}"}

    pred_res = client.post(
        "/api/predict",
        headers=headers,
        json={
            "workloadType": "LLM Inference",
            "modelCategory": "GPT-4 class",
            "gpuModel": "NVIDIA H100",
            "gpuCount": 4,
            "batchSize": 32,
            "tokens": 2000,
            "location": "US-West (Oregon)",
            "pue": 1.15,
            "wue": 0.8,
        },
    )
    assert pred_res.status_code == 200
    pred_data = pred_res.json()

    # Verify tokens endpoint shows zero tokens consumed from prediction
    tokens_res = client.get("/api/analytics/tokens", headers=headers)
    assert tokens_res.status_code == 200
    tok_data = tokens_res.json()
    assert tok_data["current_month"]["total_tokens"] == 0
    assert tok_data["current_month"]["input_tokens"] == 0
    assert tok_data["current_month"]["output_tokens"] == 0

    # Verify footprint endpoint reflects the authentic prediction water and carbon
    footprint_res = client.get("/api/analytics/footprint", headers=headers)
    assert footprint_res.status_code == 200
    fp = footprint_res.json()

    assert fp["water"]["current_month_l"] == round(pred_data["totalWater"], 2)
    assert fp["carbon"]["current_month_kg"] == round(pred_data["carbonEmissions"], 3)
    assert fp["totals"]["total_predictions"] == 1
    assert fp["totals"]["total_computations"] == 1


def test_user_isolation_and_no_idor(mock_llm_ask):
    """Verify that User A cannot see User B's analytics and each user's footprint is completely isolated."""
    user_a, token_a = _create_user_and_token("UserA", "usera@analytics.test")
    user_b, token_b = _create_user_and_token("UserB", "userb@analytics.test")

    # User A performs computations
    client.post("/chat", headers={"Authorization": f"Bearer {token_a}"}, json={"prompt": "Task for A"})
    client.post(
        "/api/predict",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "workloadType": "Fine-Tuning",
            "modelCategory": "LLaMA 70B",
            "gpuModel": "NVIDIA A100 80GB",
            "gpuCount": 2,
            "batchSize": 16,
            "tokens": 1000,
            "location": "EU-North (Sweden)",
            "pue": 1.1,
            "wue": 0.4,
        },
    )

    # Check User A's summary
    res_a = client.get("/api/analytics/summary", headers={"Authorization": f"Bearer {token_a}"})
    assert res_a.status_code == 200
    data_a = res_a.json()
    assert data_a["meta"]["has_data"] is True
    assert data_a["footprint"]["totals"]["total_computations"] == 2
    assert data_a["footprint"]["tokens"]["current_month_tokens"] == 500

    # Check User B's summary: MUST remain completely empty with 0 computations
    res_b = client.get("/api/analytics/summary", headers={"Authorization": f"Bearer {token_b}"})
    assert res_b.status_code == 200
    data_b = res_b.json()
    assert data_b["meta"]["has_data"] is False
    assert data_b["footprint"]["totals"]["total_computations"] == 0
    assert data_b["footprint"]["water"]["current_month_l"] == 0.0
    assert data_b["footprint"]["carbon"]["current_month_kg"] == 0.0
    assert data_b["footprint"]["tokens"]["current_month_tokens"] == 0


def test_monthly_aggregation_and_previous_month_comparison():
    """Verify that current-month vs previous-month comparisons compute authentic reduction and percentage trends."""
    user, token = _create_user_and_token("TrendUser", "trend@analytics.test")
    headers = {"Authorization": f"Bearer {token}"}

    now = datetime.now(timezone.utc)
    # Calculate previous month timestamp
    if now.month == 1:
        prev_month_dt = datetime(now.year - 1, 12, 15, 12, 0, 0, tzinfo=timezone.utc)
    else:
        prev_month_dt = datetime(now.year, now.month - 1, 15, 12, 0, 0, tzinfo=timezone.utc)

    # Insert previous month usage (100 L water, 20 kg carbon, 1000 tokens)
    db.record_compute_usage({
        "user_id": user["id"],
        "computation_type": "chat",
        "provider": "groq",
        "model": "GPT OSS 20B",
        "input_tokens": 400,
        "output_tokens": 600,
        "total_tokens": 1000,
        "compute_duration": 0.0,
        "water_litres": 100.0,
        "carbon_kg_co2e": 20.0,
        "calculation_method": "engine.estimate.v1",
        "status": "completed",
        "created_at": prev_month_dt.isoformat(),
    })

    # Insert current month usage (80 L water, 16 kg carbon, 800 tokens) -> 20% reduction
    curr_month_dt = datetime(now.year, now.month, 1, 10, 0, 0, tzinfo=timezone.utc)
    db.record_compute_usage({
        "user_id": user["id"],
        "computation_type": "chat",
        "provider": "groq",
        "model": "GPT OSS 20B",
        "input_tokens": 300,
        "output_tokens": 500,
        "total_tokens": 800,
        "compute_duration": 0.0,
        "water_litres": 80.0,
        "carbon_kg_co2e": 16.0,
        "calculation_method": "engine.estimate.v1",
        "status": "completed",
        "created_at": curr_month_dt.isoformat(),
    })

    res = client.get("/api/analytics/footprint", headers=headers)
    assert res.status_code == 200
    fp = res.json()

    assert fp["water"]["current_month_l"] == 80.0
    assert fp["water"]["previous_month_l"] == 100.0
    assert fp["water"]["is_reduced"] is True
    assert "20.0% less than last month" in fp["water"]["trend_text"]

    assert fp["carbon"]["current_month_kg"] == 16.0
    assert fp["carbon"]["previous_month_kg"] == 20.0
    assert fp["carbon"]["is_reduced"] is True
    assert "20.0% reduction" in fp["carbon"]["trend_text"]


def test_duplicate_events_idempotency():
    """Verify that duplicate usage records with identical idempotency_key are ignored and not double counted."""
    user, token = _create_user_and_token("IdempotencyUser", "idem@analytics.test")

    rec1 = db.record_compute_usage({
        "user_id": user["id"],
        "computation_type": "chat",
        "provider": "groq",
        "model": "test-model",
        "input_tokens": 100,
        "output_tokens": 200,
        "total_tokens": 300,
        "water_litres": 5.0,
        "carbon_kg_co2e": 1.0,
        "calculation_method": "engine.estimate.v1",
        "idempotency_key": "event_unique_xyz_123",
    })

    rec2 = db.record_compute_usage({
        "user_id": user["id"],
        "computation_type": "chat",
        "provider": "groq",
        "model": "test-model",
        "input_tokens": 100,
        "output_tokens": 200,
        "total_tokens": 300,
        "water_litres": 5.0,
        "carbon_kg_co2e": 1.0,
        "calculation_method": "engine.estimate.v1",
        "idempotency_key": "event_unique_xyz_123",
    })

    assert rec1["id"] == rec2["id"]

    fp = db.get_user_footprint_analytics(user["id"])
    assert fp["tokens"]["total_tokens"] == 300
    assert fp["water"]["total_l"] == 5.0
    assert fp["totals"]["total_computations"] == 1


def test_custom_budgets_endpoints():
    """Verify getting and setting custom monthly budgets."""
    user, token = _create_user_and_token("BudgetTester", "budget@analytics.test")
    headers = {"Authorization": f"Bearer {token}"}

    # Initial defaults
    res_get = client.get("/api/analytics/budgets", headers=headers)
    assert res_get.status_code == 200
    b_init = res_get.json()
    assert b_init["water_budget_l"] == 500.0
    assert b_init["carbon_budget_kg"] == 100.0
    assert b_init["token_quota"] == 500000

    # Update budgets
    res_put = client.put(
        "/api/analytics/budgets",
        headers=headers,
        json={"water_budget_l": 750.0, "carbon_budget_kg": 150.0, "token_quota": 1000000},
    )
    assert res_put.status_code == 200
    b_updated = res_put.json()
    assert b_updated["water_budget_l"] == 750.0
    assert b_updated["carbon_budget_kg"] == 150.0
    assert b_updated["token_quota"] == 1000000
    assert b_updated["is_custom"] is True

    # Verify footprint reflects the new custom budget
    fp_res = client.get("/api/analytics/footprint", headers=headers)
    assert fp_res.status_code == 200
    fp = fp_res.json()
    assert fp["water"]["budget_l"] == 750.0
    assert fp["carbon"]["budget_kg"] == 150.0
    assert fp["tokens"]["monthly_quota"] == 1000000


def test_concurrent_writes_preserves_records():
    """Verify that multiple simultaneous computations do not lose usage records."""
    user, token = _create_user_and_token("ConcurrentUser", "concurrent@analytics.test")

    def _insert_record(idx: int):
        return db.record_compute_usage({
            "user_id": user["id"],
            "computation_type": "chat",
            "provider": "groq",
            "model": "model-concurrent",
            "input_tokens": 10,
            "output_tokens": 20,
            "total_tokens": 30,
            "water_litres": 0.5,
            "carbon_kg_co2e": 0.1,
            "calculation_method": "engine.estimate.v1",
            "idempotency_key": f"concurrent_key_{idx}",
        })

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
        futures = [executor.submit(_insert_record, i) for i in range(20)]
        results = [f.result() for f in futures]

    assert len(results) == 20
    fp = db.get_user_footprint_analytics(user["id"])
    assert fp["totals"]["total_computations"] == 20
    assert fp["tokens"]["total_tokens"] == 600
    assert fp["water"]["total_l"] == 10.0
