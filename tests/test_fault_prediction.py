from datetime import datetime, timedelta

import numpy as np
import pytest

from ai_models.fault_prediction.fault_predictor import (
    FaultPredictor,
)
from database.schemas.telemetry_schema import EngineTelemetry


FAULT_FEATURES = {
    "normal": {
        "rpm": 4300,
        "cht": 145,
        "egt": 650,
        "oil_pressure": 50,
        "oil_temperature": 90,
        "fuel_flow": 18,
        "vibration": 0.45,
        "battery_voltage": 24,
        "alternator_voltage": 28,
        "alternator_current": 12,
        "injection_timing": 20,
    },
    "misfire": {
        "rpm": 2800,
        "cht": 135,
        "egt": 500,
        "oil_pressure": 48,
        "oil_temperature": 88,
        "fuel_flow": 14,
        "vibration": 1.0,
        "battery_voltage": 24,
        "alternator_voltage": 28,
        "alternator_current": 12,
        "injection_timing": 28,
    },
    "injector_abnormality": {
        "rpm": 3900,
        "cht": 155,
        "egt": 780,
        "oil_pressure": 48,
        "oil_temperature": 95,
        "fuel_flow": 30,
        "vibration": 0.8,
        "battery_voltage": 24,
        "alternator_voltage": 28,
        "alternator_current": 12,
        "injection_timing": 32,
    },
    "lubrication_issue": {
        "rpm": 4000,
        "cht": 165,
        "egt": 690,
        "oil_pressure": 15,
        "oil_temperature": 130,
        "fuel_flow": 18,
        "vibration": 0.9,
        "battery_voltage": 24,
        "alternator_voltage": 28,
        "alternator_current": 12,
        "injection_timing": 20,
    },
    "sensor_failure": {
        "rpm": 4300,
        "cht": 150,
        "egt": 650,
        "oil_pressure": 50,
        "oil_temperature": 90,
        "fuel_flow": 18,
        "vibration": 0.5,
        "battery_voltage": 20,
        "alternator_voltage": 22,
        "alternator_current": 4,
        "injection_timing": 20,
    },
    "combustion_instability": {
        "rpm": 3500,
        "cht": 175,
        "egt": 820,
        "oil_pressure": 45,
        "oil_temperature": 105,
        "fuel_flow": 26,
        "vibration": 1.1,
        "battery_voltage": 24,
        "alternator_voltage": 28,
        "alternator_current": 12,
        "injection_timing": 27,
    },
    "overheating": {
        "rpm": 4800,
        "cht": 215,
        "egt": 880,
        "oil_pressure": 40,
        "oil_temperature": 135,
        "fuel_flow": 24,
        "vibration": 0.9,
        "battery_voltage": 24,
        "alternator_voltage": 28,
        "alternator_current": 12,
        "injection_timing": 21,
    },
    "abnormal_vibration": {
        "rpm": 4400,
        "cht": 155,
        "egt": 680,
        "oil_pressure": 48,
        "oil_temperature": 95,
        "fuel_flow": 19,
        "vibration": 2.0,
        "battery_voltage": 24,
        "alternator_voltage": 28,
        "alternator_current": 12,
        "injection_timing": 20,
    },
}


def create_telemetry(
    fault_class: str,
    index: int = 0,
) -> EngineTelemetry:
    """
    Create synthetic telemetry for a fault class.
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

    values = FAULT_FEATURES[
        fault_class
    ]

    return EngineTelemetry(
        engine_id="ENG-001",
        mission_id="MISSION-FAULT-001",
        timestamp=timestamp,

        rpm=values["rpm"],
        cht=values["cht"],
        egt=values["egt"],

        oil_pressure=values["oil_pressure"],
        oil_temperature=values["oil_temperature"],

        fuel_flow=values["fuel_flow"],
        vibration=values["vibration"],

        battery_voltage=values["battery_voltage"],
        alternator_voltage=values["alternator_voltage"],
        alternator_current=values["alternator_current"],

        injection_timing=values["injection_timing"],

        ambient_temperature=25,
        altitude=2000,
        throttle_position=60,

        operating_condition=(
            "normal"
            if fault_class == "normal"
            else fault_class
        ),

        fault_label=(
            None
            if fault_class == "normal"
            else fault_class
        ),
    )


def create_training_dataset():
    """
    Create a balanced synthetic training dataset.
    """

    records = []
    labels = []

    index = 0

    for fault_class in FAULT_FEATURES:

        for variation in range(12):

            record = create_telemetry(
                fault_class=fault_class,
                index=index,
            )

            records.append(
                record
            )

            labels.append(
                fault_class
            )

            index += 1

            # Small controlled variation
            if variation % 3 == 0:
                records.append(
                    record.model_copy(
                        update={
                            "rpm": record.rpm + 10,
                            "cht": record.cht + 1,
                            "egt": record.egt + 3,
                        }
                    )
                )

                labels.append(
                    fault_class
                )

                index += 1

    return records, labels


def test_predictor_creation():
    predictor = FaultPredictor()

    assert predictor is not None
    assert predictor.is_fitted is False


def test_feature_names():
    predictor = FaultPredictor()

    assert len(
        predictor.FEATURE_NAMES
    ) == 11

    assert "rpm" in predictor.FEATURE_NAMES
    assert "cht" in predictor.FEATURE_NAMES
    assert "egt" in predictor.FEATURE_NAMES
    assert "oil_pressure" in predictor.FEATURE_NAMES
    assert "oil_temperature" in predictor.FEATURE_NAMES
    assert "fuel_flow" in predictor.FEATURE_NAMES
    assert "vibration" in predictor.FEATURE_NAMES
    assert "battery_voltage" in predictor.FEATURE_NAMES
    assert "alternator_voltage" in predictor.FEATURE_NAMES
    assert "alternator_current" in predictor.FEATURE_NAMES
    assert "injection_timing" in predictor.FEATURE_NAMES


def test_fault_classes():
    predictor = FaultPredictor()

    assert len(
        predictor.FAULT_CLASSES
    ) == 8

    assert "normal" in predictor.FAULT_CLASSES
    assert "misfire" in predictor.FAULT_CLASSES
    assert "injector_abnormality" in predictor.FAULT_CLASSES
    assert "lubrication_issue" in predictor.FAULT_CLASSES
    assert "sensor_failure" in predictor.FAULT_CLASSES
    assert "combustion_instability" in predictor.FAULT_CLASSES
    assert "overheating" in predictor.FAULT_CLASSES
    assert "abnormal_vibration" in predictor.FAULT_CLASSES


def test_feature_extraction():
    predictor = FaultPredictor()

    telemetry = create_telemetry(
        "normal"
    )

    features = predictor.extract_features(
        telemetry
    )

    assert len(features) == 11

    assert features[0] == telemetry.rpm
    assert features[1] == telemetry.cht
    assert features[2] == telemetry.egt


def test_transform():
    predictor = FaultPredictor()

    records = [
        create_telemetry(
            "normal",
            index=0,
        ),
        create_telemetry(
            "overheating",
            index=1,
        ),
    ]

    features = predictor.transform(
        records
    )

    assert isinstance(
        features,
        np.ndarray,
    )

    assert features.shape == (
        2,
        11,
    )


def test_training():
    predictor = FaultPredictor()

    records, labels = (
        create_training_dataset()
    )

    result = predictor.fit(
        records,
        labels,
    )

    assert result is predictor
    assert predictor.is_fitted is True


def test_prediction():
    predictor = FaultPredictor()

    records, labels = (
        create_training_dataset()
    )

    predictor.fit(
        records,
        labels,
    )

    test_records = [
        create_telemetry(
            "normal",
            index=500,
        ),
        create_telemetry(
            "overheating",
            index=501,
        ),
        create_telemetry(
            "abnormal_vibration",
            index=502,
        ),
    ]

    predictions = predictor.predict(
        test_records
    )

    assert len(
        predictions
    ) == 3

    assert all(
        prediction in predictor.FAULT_CLASSES
        for prediction in predictions
    )


def test_single_prediction():
    predictor = FaultPredictor()

    records, labels = (
        create_training_dataset()
    )

    predictor.fit(
        records,
        labels,
    )

    overheating = create_telemetry(
        "overheating"
    )

    prediction = predictor.predict_single(
        overheating
    )

    assert prediction in predictor.FAULT_CLASSES


def test_probability_prediction():
    predictor = FaultPredictor()

    records, labels = (
        create_training_dataset()
    )

    predictor.fit(
        records,
        labels,
    )

    test_records = [
        create_telemetry(
            "normal"
        ),
        create_telemetry(
            "overheating",
            index=1,
        ),
    ]

    probabilities = (
        predictor.predict_probabilities(
            test_records
        )
    )

    assert probabilities.shape[0] == 2

    assert probabilities.shape[1] >= 2

    for row in probabilities:
        assert np.isclose(
            np.sum(row),
            1.0,
        )


def test_detailed_analysis():
    predictor = FaultPredictor()

    records, labels = (
        create_training_dataset()
    )

    predictor.fit(
        records,
        labels,
    )

    test_records = [
        create_telemetry(
            "overheating"
        ),
        create_telemetry(
            "abnormal_vibration",
            index=1,
        ),
    ]

    results = predictor.analyze(
        test_records
    )

    assert len(
        results
    ) == 2

    for result in results:
        assert "predicted_fault" in result
        assert "confidence" in result
        assert "fault_probabilities" in result

        assert (
            result["predicted_fault"]
            in predictor.FAULT_CLASSES
        )

        assert 0 <= result["confidence"] <= 1

        assert isinstance(
            result["fault_probabilities"],
            dict,
        )


def test_feature_importance():
    predictor = FaultPredictor()

    records, labels = (
        create_training_dataset()
    )

    predictor.fit(
        records,
        labels,
    )

    importance = (
        predictor.feature_importance()
    )

    assert len(
        importance
    ) == 11

    assert set(
        importance.keys()
    ) == set(
        predictor.FEATURE_NAMES
    )

    assert all(
        value >= 0
        for value in importance.values()
    )


def test_model_info():
    predictor = FaultPredictor()

    info = predictor.get_model_info()

    assert (
        info["model"]
        == "RandomForestClassifier"
    )

    assert (
        info["n_estimators"]
        == 200
    )

    assert (
        info["random_state"]
        == 42
    )

    assert (
        info["max_depth"]
        == 12
    )

    assert len(
        info["feature_names"]
    ) == 11

    assert len(
        info["fault_classes"]
    ) == 8

    assert (
        info["is_fitted"]
        is False
    )


def test_invalid_estimators():
    with pytest.raises(ValueError):
        FaultPredictor(
            n_estimators=0
        )


def test_invalid_max_depth():
    with pytest.raises(ValueError):
        FaultPredictor(
            max_depth=0
        )


def test_prediction_before_training():
    predictor = FaultPredictor()

    telemetry = create_telemetry(
        "normal"
    )

    with pytest.raises(RuntimeError):
        predictor.predict_single(
            telemetry
        )


def test_empty_dataset():
    predictor = FaultPredictor()

    with pytest.raises(ValueError):
        predictor.transform([])


def test_mismatched_training_data():
    predictor = FaultPredictor()

    records = [
        create_telemetry(
            "normal"
        ),
        create_telemetry(
            "overheating",
            index=1,
        ),
    ]

    labels = [
        "normal",
    ]

    with pytest.raises(ValueError):
        predictor.fit(
            records,
            labels,
        )


def test_invalid_fault_class():
    predictor = FaultPredictor()

    records = [
        create_telemetry(
            "normal"
        ),
        create_telemetry(
            "overheating",
            index=1,
        ),
    ]

    labels = [
        "normal",
        "unknown_fault",
    ]

    with pytest.raises(ValueError):
        predictor.fit(
            records,
            labels,
        )


def test_single_class_training():
    predictor = FaultPredictor()

    records = [
        create_telemetry(
            "normal",
            index=0,
        ),
        create_telemetry(
            "normal",
            index=1,
        ),
    ]

    labels = [
        "normal",
        "normal",
    ]

    with pytest.raises(ValueError):
        predictor.fit(
            records,
            labels,
        )