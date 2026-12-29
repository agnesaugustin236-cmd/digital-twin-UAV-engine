"""
End-to-end tests of the history / event endpoints using real records
from the runtime training dataset (no fabricated telemetry).
"""

import pytest
from fastapi.testclient import TestClient

import backend.history_recorder as history_recorder
from backend.history_recorder import HistoryRecorder
from database.history_store import HistoryStore


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    path = tmp_path_factory.mktemp("history") / "history.db"
    previous = history_recorder._recorder
    history_recorder._recorder = HistoryRecorder(HistoryStore(str(path)))

    from backend.main import app

    with TestClient(app) as test_client:
        yield test_client

    history_recorder._recorder.store.close()
    history_recorder._recorder = previous


@pytest.fixture(scope="module")
def records(client):
    response = client.get("/api/engine/training-data")
    assert response.status_code == 200
    data = response.json()
    assert data["count"] == 400
    return data["records"]


def analyze(client, record):
    response = client.post(
        "/api/engine/analyze",
        json={"telemetry": record, "health_history": []},
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_analyze_returns_processed_at(client, records):
    body = analyze(client, records[0])
    assert body["processed_at"].endswith("+00:00")
    assert body["telemetry"]["rpm"] == records[0]["rpm"]


def test_fault_block_creates_one_event_then_clears(client, records):
    # 10 consecutive labelled misfire records -> one actual_fault event
    for record in records[50:60]:
        analyze(client, record)

    events = client.get(
        "/api/engine/events", params={"category": "actual_fault"}
    ).json()["events"]
    misfire = [e for e in events if e["type"] == "misfire"]
    assert len(misfire) == 1
    assert misfire[0]["observation_count"] == 10
    assert misfire[0]["status"] == "ONGOING"
    assert misfire[0]["end_time"] is None

    # A normal record closes it with that record's processing time.
    normal = analyze(client, records[1])
    event = client.get(f"/api/engine/events/{misfire[0]['event_id']}").json()["event"]
    assert event["status"] == "CLEARED"
    assert event["end_time"] == normal["processed_at"]
    assert event["duration_seconds"] >= 0


def test_history_and_stats(client, records):
    history = client.get("/api/engine/telemetry/history", params={"limit": 5}).json()
    assert history["count"] == 5
    assert history["total"] >= 12
    newest = history["records"][0]
    assert newest["rpm"] == records[1]["rpm"]

    stats = client.get("/api/engine/telemetry/stats").json()
    assert stats["samples"] >= 12
    rpm = stats["sensors"]["rpm"]
    assert rpm["min"] <= rpm["avg"] <= rpm["max"]


def test_fault_evaluation_uses_labels(client):
    body = client.get("/api/engine/fault/evaluation").json()
    assert body["labelled_records"] >= 12
    assert "misfire" in body["confusion_matrix"]
    assert body["training_data_replay_records"] >= 12


def test_event_actions(client):
    events = client.get("/api/engine/events").json()["events"]
    event_id = events[0]["event_id"]

    ack = client.post(
        f"/api/engine/events/{event_id}/action", json={"action": "acknowledge"}
    )
    assert ack.status_code == 200
    assert ack.json()["event"]["acknowledged_at"] is not None

    bad = client.post(
        f"/api/engine/events/{event_id}/action", json={"action": "delete"}
    )
    assert bad.status_code == 400

    missing = client.post(
        "/api/engine/events/does-not-exist/action", json={"action": "acknowledge"}
    )
    assert missing.status_code == 404


def test_cyber_simulation_records_event(client, records):
    response = client.post(
        "/api/engine/simulate/cyber",
        json={"telemetry": records[2], "attack_type": "combined_attack"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert "rpm" in body["manipulated_fields"]
    checks = {f["check"] for f in body["cyber_findings"]}
    assert "simulated_attack" in checks

    cyber = client.get(
        "/api/engine/events", params={"category": "cyber", "status": "active"}
    ).json()["events"]
    assert any(e["type"] == "simulated_attack" for e in cyber)


def test_reports_and_exports(client):
    summary = client.get(
        "/api/engine/reports/summary", params={"period": "daily"}
    ).json()
    assert summary["has_data"] is True
    assert summary["coverage"]["total"] >= 12

    csv_response = client.get(
        "/api/engine/reports/export.csv", params={"dataset": "telemetry"}
    )
    assert csv_response.status_code == 200
    assert csv_response.text.splitlines()[0].startswith("processed_at,")

    assert client.get(
        "/api/engine/reports/summary", params={"period": "yearly"}
    ).status_code == 422


def test_config_and_summary(client):
    config = client.get("/api/engine/config").json()
    assert config["models"]["runtime_training_records"] == 400
    assert config["parameter_ranges"]["rpm"]["max"] > 0

    summary = client.get("/api/engine/events/summary").json()
    assert "alert" in summary["categories"]
    assert summary["cycles"]["total"] >= 12


def test_existing_routes_still_work(client):
    assert client.get("/api/engine/").json()["runtime_training_records"] == 400
    assert client.get("/api/engine/telemetry/latest").status_code == 200
    assert client.get("/health").json()["status"] == "healthy"
