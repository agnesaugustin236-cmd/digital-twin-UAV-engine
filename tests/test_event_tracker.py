from datetime import datetime, timedelta, timezone

import pytest

from database.event_tracker import EventTracker, present_event
from database.history_store import HistoryStore


T0 = datetime(2026, 12, 16, 10, 0, 0, tzinfo=timezone.utc)


def at(seconds):
    return T0 + timedelta(seconds=seconds)


@pytest.fixture
def tracker(tmp_path):
    store = HistoryStore(str(tmp_path / "history.db"))
    yield EventTracker(store)
    store.close()


def fault(name, severity="HIGH"):
    return [{"key": name, "type": name, "severity": severity, "details": {}}]


def events(tracker, category="fault"):
    return [present_event(e) for e in tracker.store.get_events(category=category)]


def test_repeated_observations_update_one_event(tracker):
    for second in (0, 2, 4, 6):
        tracker.sync("fault", "ENG", "M1", at(second), fault("misfire"), exclusive=True)

    result = events(tracker)
    assert len(result) == 1
    event = result[0]
    assert event["observation_count"] == 4
    assert event["status"] == "ONGOING"
    assert event["is_active"] is True
    assert event["end_time"] is None
    assert event["start_time"] == at(0).isoformat(timespec="microseconds")
    assert event["last_observed_time"] == at(6).isoformat(timespec="microseconds")
    assert event["duration_seconds"] == 6.0
    assert event["duration_basis"] == "last_observed_time"


def test_normal_observation_clears_with_real_time(tracker):
    tracker.sync("fault", "ENG", "M1", at(0), fault("misfire"), exclusive=True)
    tracker.sync("fault", "ENG", "M1", at(4), fault("misfire"), exclusive=True)
    tracker.sync("fault", "ENG", "M1", at(10), [], exclusive=True)

    event = events(tracker)[0]
    assert event["status"] == "CLEARED"
    assert event["is_active"] is False
    assert event["end_time"] == at(10).isoformat(timespec="microseconds")
    assert event["duration_seconds"] == 10.0


def test_no_recovery_means_ongoing_without_end_time(tracker):
    tracker.sync("anomaly", "ENG", "M1", at(0), fault("anomaly"))

    event = events(tracker, "anomaly")[0]
    assert event["status"] == "ONGOING"
    assert event["end_time"] is None


def test_different_fault_replaces_previous(tracker):
    tracker.sync("fault", "ENG", "M1", at(0), fault("misfire"), exclusive=True)
    tracker.sync("fault", "ENG", "M1", at(2), fault("overheating"), exclusive=True)

    result = {e["type"]: e for e in events(tracker)}
    assert result["misfire"]["status"] == "REPLACED"
    assert result["misfire"]["end_time"] == at(2).isoformat(timespec="microseconds")
    assert result["overheating"]["status"] == "ONGOING"


def test_out_of_order_observation_ignored(tracker):
    tracker.sync("fault", "ENG", "M1", at(10), fault("misfire"), exclusive=True)
    tracker.sync("fault", "ENG", "M1", at(5), [], exclusive=True)

    event = events(tracker)[0]
    assert event["status"] == "ONGOING"
    assert event["end_time"] is None


def test_severity_peak_and_transitions(tracker):
    tracker.sync("fault", "ENG", "M1", at(0), fault("misfire", "LOW"), exclusive=True)
    tracker.sync("fault", "ENG", "M1", at(2), fault("misfire", "CRITICAL"), exclusive=True)
    tracker.sync("fault", "ENG", "M1", at(4), fault("misfire", "MODERATE"), exclusive=True)

    event = events(tracker)[0]
    assert event["severity"] == "MODERATE"
    assert event["peak_severity"] == "CRITICAL"
    assert len(event["details"]["transitions"]) == 2


def test_acknowledge_then_clear(tracker):
    tracker.sync("alert", "ENG", "M1", at(0), fault("Low oil pressure detected."))
    event_id = events(tracker, "alert")[0]["event_id"]

    acked = tracker.apply_action(event_id, "acknowledge", at(3))
    assert acked["status"] == "ACKNOWLEDGED"
    assert acked["acknowledged_at"] == at(3).isoformat(timespec="microseconds")
    assert acked["end_time"] is None

    tracker.sync("alert", "ENG", "M1", at(6), [])
    event = events(tracker, "alert")[0]
    assert event["status"] == "CLEARED"
    assert event["acknowledged_at"] == at(3).isoformat(timespec="microseconds")


def test_complete_does_not_invent_end_time(tracker):
    tracker.sync("maintenance", "ENG", "M1", at(0), fault("URGENT:INSPECT"), exclusive=True)
    event_id = events(tracker, "maintenance")[0]["event_id"]

    done = tracker.apply_action(event_id, "complete", at(20), note="Inspected")
    assert done["status"] == "COMPLETED"
    assert done["completed_at"] == at(20).isoformat(timespec="microseconds")
    assert done["end_time"] is None
    assert done["note"] == "Inspected"


def test_active_events_survive_restart(tmp_path):
    path = str(tmp_path / "history.db")
    store = HistoryStore(path)
    EventTracker(store).sync("fault", "ENG", "M1", at(0), fault("misfire"), exclusive=True)
    store.close()

    store = HistoryStore(path)
    tracker = EventTracker(store)
    tracker.sync("fault", "ENG", "M1", at(8), fault("misfire"), exclusive=True)

    result = events(tracker)
    assert len(result) == 1
    assert result[0]["observation_count"] == 2
    store.close()


def test_unsupported_action_rejected(tracker):
    tracker.sync("fault", "ENG", "M1", at(0), fault("misfire"), exclusive=True)
    event_id = events(tracker)[0]["event_id"]

    with pytest.raises(ValueError):
        tracker.apply_action(event_id, "delete", at(1))
