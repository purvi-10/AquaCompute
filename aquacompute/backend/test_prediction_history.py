import pytest
from fastapi.testclient import TestClient

import db
from main import app
import rate_limiter

client = TestClient(app)


@pytest.fixture(autouse=True)
def setup_test_db(tmp_path, monkeypatch):
    """Set up an isolated temporary SQLite database for each test."""
    rate_limiter.limiter.reset()
    db_file = tmp_path / "test_prediction_history.db"
    monkeypatch.setenv("DB_PATH", str(db_file))
    db.init_db()
    yield
    rate_limiter.limiter.reset()


def _create_user_and_token(name: str, email: str) -> tuple[dict, str]:
    user = db.create_user(name, email, "Password123!")
    token = db.create_session(user["id"])
    return user, token


def test_prediction_history_requires_authentication():
    """Verify that unauthenticated requests to /api/predictions/history are rejected with 401."""
    res = client.get("/api/predictions/history")
    assert res.status_code == 401
    assert "Authentication required" in res.json()["detail"]


def test_predictions_are_permanently_saved_and_retrieved():
    """Verify that predictions are saved to the database and retrieved via GET /api/predictions/history."""
    user, token = _create_user_and_token("Alice", "alice@example.com")
    auth_header = {"Authorization": f"Bearer {token}"}

    # Verify history is initially empty
    empty_res = client.get("/api/predictions/history", headers=auth_header)
    assert empty_res.status_code == 200
    assert empty_res.json()["items"] == []
    assert empty_res.json()["total"] == 0

    # 1. Run first prediction (LLM Inference on H100)
    p1_payload = {
        "workloadType": "LLM Inference",
        "modelCategory": "GPT-4 class",
        "gpuModel": "NVIDIA H100",
        "gpuCount": 2,
        "batchSize": 16,
        "tokens": 2048,
        "location": "US-West (Oregon)",
        "pue": 1.15,
        "wue": 0.75,
    }
    res1 = client.post("/api/predict", json=p1_payload, headers=auth_header)
    assert res1.status_code == 200
    data1 = res1.json()
    assert "prediction_id" in data1
    pred1_id = data1["prediction_id"]

    # 2. Run second prediction (Image Generation on B200)
    p2_payload = {
        "workloadType": "Image Generation",
        "modelCategory": "Stable Diffusion XL",
        "gpuModel": "NVIDIA B200",
        "gpuCount": 4,
        "batchSize": 64,
        "tokens": 512,
        "location": "EU-North (Sweden)",
        "pue": 1.10,
        "wue": 0.30,
    }
    res2 = client.post("/api/predict", json=p2_payload, headers=auth_header)
    assert res2.status_code == 200
    pred2_id = res2.json()["prediction_id"]

    # 3. Run third prediction (Model Training on A100)
    p3_payload = {
        "workloadType": "Model Training",
        "modelCategory": "LLaMA 70B",
        "gpuModel": "NVIDIA A100 80GB",
        "gpuCount": 8,
        "batchSize": 128,
        "tokens": 8192,
        "location": "India (Mumbai)",
        "pue": 1.45,
        "wue": 1.80,
    }
    res3 = client.post("/api/predict", json=p3_payload, headers=auth_header)
    assert res3.status_code == 200
    pred3_id = res3.json()["prediction_id"]

    # Fetch history - should have 3 items, newest first (p3, p2, p1)
    hist_res = client.get("/api/predictions/history", headers=auth_header)
    assert hist_res.status_code == 200
    hist = hist_res.json()
    assert hist["total"] == 3
    assert len(hist["items"]) == 3
    assert hist["items"][0]["id"] == pred3_id
    assert hist["items"][1]["id"] == pred2_id
    assert hist["items"][2]["id"] == pred1_id

    # Verify complete details of pred3
    item3 = hist["items"][0]
    assert item3["workload_type"] == "Model Training"
    assert item3["model_category"] == "LLaMA 70B"
    assert item3["gpu_model"] == "NVIDIA A100 80GB"
    assert item3["gpu_count"] == 8
    assert item3["location"] == "India (Mumbai)"
    assert item3["config"]["batchSize"] == 128
    assert "itEnergy" in item3["result"]
    assert "totalWater" in item3["result"]
    assert "carbonEmissions" in item3["result"]


def test_prediction_history_details_endpoint():
    """Verify GET /api/predictions/history/{prediction_id} returns full original results."""
    user, token = _create_user_and_token("Bob", "bob@example.com")
    auth_header = {"Authorization": f"Bearer {token}"}

    payload = {
        "workloadType": "Fine-Tuning",
        "modelCategory": "BERT Base",
        "gpuModel": "NVIDIA T4",
        "gpuCount": 1,
        "batchSize": 32,
        "tokens": 1000,
        "location": "Singapore",
        "pue": 1.25,
        "wue": 0.90,
    }
    predict_res = client.post("/api/predict", json=payload, headers=auth_header)
    assert predict_res.status_code == 200
    pred_id = predict_res.json()["prediction_id"]

    # Fetch detail
    detail_res = client.get(f"/api/predictions/history/{pred_id}", headers=auth_header)
    assert detail_res.status_code == 200
    p = detail_res.json()["prediction"]
    assert p["id"] == pred_id
    assert p["user_id"] == user["id"]
    assert p["config"]["workloadType"] == "Fine-Tuning"
    assert p["result"]["totalWater"] == predict_res.json()["totalWater"]
    assert p["result"]["facilityEnergy"] == predict_res.json()["facilityEnergy"]


def test_user_data_isolation():
    """Verify that User B cannot see, access, or delete User A's prediction history (prevent IDOR)."""
    user_a, token_a = _create_user_and_token("UserA", "user_a@example.com")
    user_b, token_b = _create_user_and_token("UserB", "user_b@example.com")

    # User A runs a prediction
    res_a = client.post(
        "/api/predict",
        json={"workloadType": "LLM Inference", "tokens": 500},
        headers={"Authorization": f"Bearer {token_a}"},
    )
    pred_a_id = res_a.json()["prediction_id"]

    # User B checks history: User A's prediction should NOT be returned
    res_b_list = client.get("/api/predictions/history", headers={"Authorization": f"Bearer {token_b}"})
    assert res_b_list.status_code == 200
    assert res_b_list.json()["total"] == 0
    assert res_b_list.json()["items"] == []

    # User B attempts to access User A's prediction by ID: rejected with 404
    res_b_get = client.get(f"/api/predictions/history/{pred_a_id}", headers={"Authorization": f"Bearer {token_b}"})
    assert res_b_get.status_code == 404

    # User B attempts to delete User A's prediction: rejected with 404
    res_b_del = client.delete(f"/api/predictions/history/{pred_a_id}", headers={"Authorization": f"Bearer {token_b}"})
    assert res_b_del.status_code == 404

    # Verify User A's prediction is still intact
    res_a_check = client.get(f"/api/predictions/history/{pred_a_id}", headers={"Authorization": f"Bearer {token_a}"})
    assert res_a_check.status_code == 200
    assert res_a_check.json()["prediction"]["id"] == pred_a_id


def test_delete_individual_prediction_record():
    """Verify that deleting a prediction record removes only that record and leaves others intact."""
    user, token = _create_user_and_token("Charlie", "charlie@example.com")
    auth_header = {"Authorization": f"Bearer {token}"}

    # Run two predictions
    res1 = client.post("/api/predict", json={"workloadType": "LLM Inference", "tokens": 100}, headers=auth_header)
    res2 = client.post("/api/predict", json={"workloadType": "Image Generation", "tokens": 200}, headers=auth_header)
    p1_id = res1.json()["prediction_id"]
    p2_id = res2.json()["prediction_id"]

    # Delete prediction 1
    del_res = client.delete(f"/api/predictions/history/{p1_id}", headers=auth_header)
    assert del_res.status_code == 200
    assert del_res.json() == {"status": "ok", "deleted": True, "id": p1_id}

    # List history: only prediction 2 remains
    hist = client.get("/api/predictions/history", headers=auth_header).json()
    assert hist["total"] == 1
    assert hist["items"][0]["id"] == p2_id

    # Trying to delete p1 again returns 404
    del_again = client.delete(f"/api/predictions/history/{p1_id}", headers=auth_header)
    assert del_again.status_code == 404


def test_idempotency_prevents_duplicate_records():
    """Verify that multiple requests with the same idempotency_key do not insert duplicates."""
    user, token = _create_user_and_token("Diana", "diana@example.com")
    auth_header = {"Authorization": f"Bearer {token}"}

    payload = {
        "workloadType": "Data Processing",
        "tokens": 5000,
        "idempotency_key": "unique-client-req-key-9999",
    }

    # Request 1
    res1 = client.post("/api/predict", json=payload, headers=auth_header)
    assert res1.status_code == 200
    id1 = res1.json()["prediction_id"]

    # Request 2 (retry with same idempotency key)
    res2 = client.post("/api/predict", json=payload, headers=auth_header)
    assert res2.status_code == 200
    id2 = res2.json()["prediction_id"]

    # Should be the same record ID
    assert id1 == id2

    # Total history count should be 1
    hist = client.get("/api/predictions/history", headers=auth_header).json()
    assert hist["total"] == 1


def test_history_persists_across_new_database_connections(tmp_path, monkeypatch):
    """Verify that prediction records persist when closing and reopening the database."""
    db_file = tmp_path / "persistent_history.db"
    monkeypatch.setenv("DB_PATH", str(db_file))
    db.init_db()

    user = db.create_user("Evan", "evan@example.com", "Password123!")
    token = db.create_session(user["id"])

    # Save directly via db helper
    record = db.save_prediction_history(
        user_id=user["id"],
        config={"workloadType": "LLM Inference", "tokens": 1500},
        result={"itEnergy": 0.42, "totalWater": 1.25, "carbonEmissions": 0.08},
    )
    rec_id = record["id"]

    # Reconnect and list
    reloaded = db.list_prediction_history(user_id=user["id"])
    assert reloaded["total"] == 1
    assert reloaded["items"][0]["id"] == rec_id
    assert reloaded["items"][0]["result"]["itEnergy"] == 0.42
