from datetime import datetime, timedelta

import numpy as np
import pytest

from ai_models.anomaly_detection.isolation_forest_detector import (
    IsolationForestDetector,
)
from database.schemas.telemetry_schema import EngineTelemetry


def create_normal_telemetry(
    index: int = 0,
) -> EngineTelemetry:
    """
    Create one synthetic normal engine telemetry record.
    """

    base_time = datetime(
        2026,
        8,
        30,
        0,
        0,
        0,
    )

    timestamp = (
        base_time
        + timedelta(seconds=index)
    ).isoformat() + "Z"

    return EngineTelemetry(
        engine_id="ENG-001",
        mission_id="MISSION-ML-001",
        timestamp=timestamp,

        rpm=4300 + (index % 5) * 20,

        cht=145 + (index % 4) * 2,

        egt=650 + (index % 5) * 5,

        oil_pressure=50 + (index % 3),

        oil_temperature=90 + (index % 4),

        fuel_flow=18 + (index % 3) * 0.2,

        vibration=0.45 + (index % 4) * 0.02,

        battery_voltage=24.0,

        alternator_voltage=28.0,

        alternator_current=12.0,

        injection_timing=20.0,

        ambient_temperature=25.0,

        altitude=2000.0,

        throttle_position=60.0,

        operating_condition="normal",

        fault_label=None,
    )


def create_normal_dataset(
    count: int = 100,
):
    return [
        create_normal_telemetry(
            index
        )
        for index in range(count)
    ]


def create_anomalous_telemetry():
    """
    Create an intentionally abnormal telemetry record.
    """

    normal = create_normal_telemetry()

    return normal.model_copy(
        update={
            "rpm": 5900,
            "cht": 220,
            "egt": 900,
            "oil_pressure": 10,
            "oil_temperature": 140,
            "fuel_flow": 35,
            "vibration": 2.2,
            "battery_voltage": 20,
            "alternator_voltage": 22,
            "alternator_current": 28,
            "injection_timing": 34,
            "fault_label": "overheating",
            "operating_condition": "overheating",
        }
    )


def test_detector_creation():
    detector = IsolationForestDetector()

    assert detector is not None
    assert detector.is_fitted is False


def test_feature_names():
    detector = IsolationForestDetector()

    assert len(
        detector.FEATURE_NAMES
    ) == 11

    assert "rpm" in detector.FEATURE_NAMES
    assert "cht" in detector.FEATURE_NAMES
    assert "egt" in detector.FEATURE_NAMES
    assert "oil_pressure" in detector.FEATURE_NAMES
    assert "oil_temperature" in detector.FEATURE_NAMES
    assert "fuel_flow" in detector.FEATURE_NAMES
    assert "vibration" in detector.FEATURE_NAMES
    assert "battery_voltage" in detector.FEATURE_NAMES
    assert "alternator_voltage" in detector.FEATURE_NAMES
    assert "alternator_current" in detector.FEATURE_NAMES
    assert "injection_timing" in detector.FEATURE_NAMES


def test_feature_extraction():
    detector = IsolationForestDetector()

    telemetry = create_normal_telemetry()

    features = detector.extract_features(
        telemetry
    )

    assert len(features) == 11

    assert features[0] == telemetry.rpm
    assert features[1] == telemetry.cht
    assert features[2] == telemetry.egt


def test_transform():
    detector = IsolationForestDetector()

    telemetry = create_normal_dataset(
        count=10
    )

    features = detector.transform(
        telemetry
    )

    assert isinstance(
        features,
        np.ndarray,
    )

    assert features.shape == (
        10,
        11,
    )


def test_fit():
    detector = IsolationForestDetector(
        contamination=0.05,
        random_state=42,
    )

    telemetry = create_normal_dataset(
        count=100
    )

    result = detector.fit(
        telemetry
    )

    assert result is detector
    assert detector.is_fitted is True


def test_normal_prediction():
    detector = IsolationForestDetector(
        contamination=0.05,
        random_state=42,
    )

    training_data = create_normal_dataset(
        count=100
    )

    detector.fit(
        training_data
    )

    test_data = create_normal_dataset(
        count=10
    )

    predictions = detector.predict(
        test_data
    )

    assert len(
        predictions
    ) == 10

    assert all(
        prediction in [1, -1]
        for prediction in predictions
    )


def test_anomalous_prediction():
    detector = IsolationForestDetector(
        contamination=0.05,
        random_state=42,
    )

    training_data = create_normal_dataset(
        count=100
    )

    detector.fit(
        training_data
    )

    anomaly = create_anomalous_telemetry()

    prediction = detector.predict_single(
        anomaly
    )

    assert prediction == -1


def test_anomaly_scores():
    detector = IsolationForestDetector(
        contamination=0.05,
        random_state=42,
    )

    training_data = create_normal_dataset(
        count=100
    )

    detector.fit(
        training_data
    )

    test_data = [
        create_normal_telemetry(
            index=1
        ),
        create_anomalous_telemetry(),
    ]

    scores = detector.anomaly_scores(
        test_data
    )

    assert len(
        scores
    ) == 2

    assert all(
        np.isfinite(score)
        for score in scores
    )


def test_analyze():
    detector = IsolationForestDetector(
        contamination=0.05,
        random_state=42,
    )

    training_data = create_normal_dataset(
        count=100
    )

    detector.fit(
        training_data
    )

    records = [
        create_normal_telemetry(
            index=1
        ),
        create_anomalous_telemetry(),
    ]

    results = detector.analyze(
        records
    )

    assert len(
        results
    ) == 2

    for result in results:
        assert "prediction" in result
        assert "is_anomaly" in result
        assert "anomaly_score" in result

        assert result["prediction"] in [
            1,
            -1,
        ]

        assert isinstance(
            result["is_anomaly"],
            bool,
        )

        assert np.isfinite(
            result["anomaly_score"]
        )


def test_model_info():
    detector = IsolationForestDetector()

    info = detector.get_model_info()

    assert info["model"] == "IsolationForest"

    assert info["contamination"] == 0.05

    assert info["n_estimators"] == 200

    assert info["random_state"] == 42

    assert len(
        info["feature_names"]
    ) == 11

    assert info["is_fitted"] is False


def test_invalid_contamination():
    with pytest.raises(ValueError):
        IsolationForestDetector(
            contamination=0
        )

    with pytest.raises(ValueError):
        IsolationForestDetector(
            contamination=0.5
        )


def test_invalid_estimators():
    with pytest.raises(ValueError):
        IsolationForestDetector(
            n_estimators=0
        )


def test_prediction_before_training():
    detector = IsolationForestDetector()

    telemetry = create_normal_telemetry()

    with pytest.raises(RuntimeError):
        detector.predict_single(
            telemetry
        )


def test_empty_dataset():
    detector = IsolationForestDetector()

    with pytest.raises(ValueError):
        detector.transform([])


def test_training_requires_multiple_records():
    detector = IsolationForestDetector()

    telemetry = [
        create_normal_telemetry()
    ]

    with pytest.raises(ValueError):
        detector.fit(
            telemetry
        )