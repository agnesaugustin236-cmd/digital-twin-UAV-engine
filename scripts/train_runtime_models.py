"""
MALE UAV DIGITAL TWIN
RUNTIME MODEL TRAINING

Generates representative synthetic engine telemetry,
trains the Random Forest fault predictor, and trains
the Isolation Forest anomaly detector.

The normal training envelope intentionally covers the
same operating range used by the live Digital Twin
telemetry simulator.
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


from datetime import datetime, timezone

import numpy as np

from database.schemas.telemetry_schema import EngineTelemetry

from simulation.faults.fault_injector import FaultInjector

from ai_models.anomaly_detection.isolation_forest_detector import (
    IsolationForestDetector,
)

from ai_models.fault_prediction.fault_predictor import (
    FaultPredictor,
)


# ============================================================
# BASE TELEMETRY GENERATOR
# ============================================================

def create_base_telemetry(
    index: int = 0,
) -> EngineTelemetry:
    """
    Generate representative normal engine telemetry.

    The values intentionally cover the operating envelope
    used by the live telemetry simulator.

    This prevents the Random Forest from treating normal
    low/mid-RPM operating conditions as faults.
    """

    rng = np.random.default_rng(
        1000 + index
    )

    # --------------------------------------------------------
    # Normal operating envelope
    # --------------------------------------------------------

    rpm = rng.uniform(
        2200.0,
        4400.0,
    )

    cht = rng.uniform(
        80.0,
        155.0,
    )

    egt = rng.uniform(
        380.0,
        680.0,
    )

    oil_pressure = rng.uniform(
        38.0,
        58.0,
    )

    oil_temperature = rng.uniform(
        65.0,
        100.0,
    )

    fuel_flow = rng.uniform(
        10.0,
        22.0,
    )

    vibration = rng.uniform(
        0.15,
        0.80,
    )

    battery_voltage = rng.uniform(
        23.8,
        25.5,
    )

    alternator_voltage = rng.uniform(
        27.0,
        29.0,
    )

    alternator_current = rng.uniform(
        7.0,
        15.0,
    )

    injection_timing = rng.uniform(
        17.0,
        22.0,
    )

    ambient_temperature = rng.uniform(
        18.0,
        35.0,
    )

    altitude = rng.uniform(
        0.0,
        6000.0,
    )

    throttle_position = rng.uniform(
        20.0,
        85.0,
    )

    return EngineTelemetry(
        engine_id="ENG-001",

        mission_id="TRAINING",

        timestamp=datetime.now(
            timezone.utc
        ),

        rpm=round(
            rpm,
            3,
        ),

        cht=round(
            cht,
            3,
        ),

        egt=round(
            egt,
            3,
        ),

        oil_pressure=round(
            oil_pressure,
            3,
        ),

        oil_temperature=round(
            oil_temperature,
            3,
        ),

        fuel_flow=round(
            fuel_flow,
            3,
        ),

        vibration=round(
            vibration,
            3,
        ),

        battery_voltage=round(
            battery_voltage,
            3,
        ),

        alternator_voltage=round(
            alternator_voltage,
            3,
        ),

        alternator_current=round(
            alternator_current,
            3,
        ),

        injection_timing=round(
            injection_timing,
            3,
        ),

        ambient_temperature=round(
            ambient_temperature,
            3,
        ),

        altitude=round(
            altitude,
            3,
        ),

        throttle_position=round(
            throttle_position,
            3,
        ),

        operating_condition="normal",

        fault_label=None,
    )


# ============================================================
# FAULT CLASSES
# ============================================================

FAULT_CLASSES = (
    "normal",
    "misfire",
    "injector_abnormality",
    "lubrication_issue",
    "sensor_failure",
    "combustion_instability",
    "overheating",
    "abnormal_vibration",
)


# ============================================================
# SYNTHETIC FAULT TRAINING DATA
# ============================================================

def create_fault_training_data():
    """
    Create balanced synthetic telemetry for all supported
    supervised fault classes.

    Each class receives 50 operating-condition variations.

    Total training records:
        8 classes × 50 variations = 400 records
    """

    injector = FaultInjector(
        seed=42
    )

    records = []

    labels = []

    index = 0

    print(
        "\nGenerating synthetic fault-training data..."
    )

    for fault_class in FAULT_CLASSES:

        # ----------------------------------------------------
        # 50 variations per class
        # ----------------------------------------------------

        for variation in range(50):

            telemetry = create_base_telemetry(
                index=index
            )

            # ------------------------------------------------
            # NORMAL
            # ------------------------------------------------

            if fault_class == "normal":

                record = telemetry

            # ------------------------------------------------
            # FAULT
            # ------------------------------------------------

            else:

                severity = (
                    0.60
                    + (
                        variation % 5
                    ) * 0.10
                )

                fault_progress = (
                    0.60
                    + (
                        variation % 5
                    ) * 0.10
                )

                severity = min(
                    severity,
                    1.0,
                )

                fault_progress = min(
                    fault_progress,
                    1.0,
                )

                record = injector.inject(

                    telemetry=telemetry,

                    fault_type=fault_class,

                    severity=severity,

                    fault_progress=fault_progress,

                )

            records.append(
                record
            )

            labels.append(
                fault_class
            )

            index += 1

    print(
        f"Generated {len(records)} training records."
    )

    print(
        "Fault classes:"
    )

    for fault_class in FAULT_CLASSES:

        count = labels.count(
            fault_class
        )

        print(
            f"  {fault_class}: {count}"
        )

    return records, labels


# ============================================================
# TRAIN FAULT PREDICTOR
# ============================================================

def train_fault_predictor(
    records,
    labels,
):

    print(
        "\nTraining Random Forest fault predictor..."
    )

    predictor = FaultPredictor(

        n_estimators=200,

        random_state=42,

        max_depth=12,

    )

    predictor.fit(

        records,

        labels,

    )

    print(
        "Fault Predictor trained successfully."
    )

    print(
        predictor.get_model_info()
    )

    return predictor


# ============================================================
# TRAIN ANOMALY DETECTOR
# ============================================================

def train_anomaly_detector(
    normal_records,
):

    print(
        "\nTraining Isolation Forest anomaly detector..."
    )

    detector = IsolationForestDetector(

        contamination=0.05,

        random_state=42,

        n_estimators=200,

    )

    detector.fit(
        normal_records
    )

    print(
        "Isolation Forest anomaly detector trained successfully."
    )

    print(
        detector.get_model_info()
    )

    return detector


# ============================================================
# TEST RUNTIME MODELS
# ============================================================

def test_runtime_models(
    fault_predictor,
    anomaly_detector,
):

    print(
        "\n"
        + "=" * 60
    )

    print(
        "RUNTIME MODEL TEST"
    )

    print(
        "=" * 60
    )

    # --------------------------------------------------------
    # Test normal telemetry
    # --------------------------------------------------------

    normal_test = create_base_telemetry(
        index=9999
    )

    normal_fault_result = fault_predictor.analyze(
        [normal_test]
    )

    print(
        "\nNormal telemetry fault prediction:"
    )

    print(
        normal_fault_result[0]
    )

    normal_anomaly_result = anomaly_detector.analyze(
        [normal_test]
    )

    print(
        "\nNormal telemetry anomaly prediction:"
    )

    print(
        normal_anomaly_result[0]
    )

    # --------------------------------------------------------
    # Test overheating
    # --------------------------------------------------------

    overheating_test = FaultInjector(
        seed=42
    ).inject(

        telemetry=normal_test,

        fault_type="overheating",

        severity=1.0,

        fault_progress=1.0,

    )

    overheating_fault_result = fault_predictor.analyze(
        [overheating_test]
    )

    print(
        "\nOverheating telemetry fault prediction:"
    )

    print(
        overheating_fault_result[0]
    )

    # --------------------------------------------------------
    # Test abnormal vibration
    # --------------------------------------------------------

    vibration_test = FaultInjector(
        seed=42
    ).inject(

        telemetry=normal_test,

        fault_type="abnormal_vibration",

        severity=1.0,

        fault_progress=1.0,

    )

    vibration_fault_result = fault_predictor.analyze(
        [vibration_test]
    )

    print(
        "\nAbnormal vibration telemetry fault prediction:"
    )

    print(
        vibration_fault_result[0]
    )


# ============================================================
# MAIN
# ============================================================

def main():

    print(
        "=" * 60
    )

    print(
        "MALE UAV DIGITAL TWIN"
    )

    print(
        "RUNTIME MODEL TRAINING"
    )

    print(
        "=" * 60
    )

    # --------------------------------------------------------
    # Generate data
    # --------------------------------------------------------

    records, labels = (
        create_fault_training_data()
    )

    # --------------------------------------------------------
    # Train Random Forest
    # --------------------------------------------------------

    fault_predictor = train_fault_predictor(

        records,

        labels,

    )

    # --------------------------------------------------------
    # Extract normal records
    # --------------------------------------------------------

    normal_records = [

        record

        for record, label in zip(
            records,
            labels,
        )

        if label == "normal"

    ]

    # --------------------------------------------------------
    # Train Isolation Forest
    # --------------------------------------------------------

    anomaly_detector = train_anomaly_detector(
        normal_records
    )

    # --------------------------------------------------------
    # Test models
    # --------------------------------------------------------

    test_runtime_models(

        fault_predictor,

        anomaly_detector,

    )

    print(
        "\n"
        + "=" * 60
    )

    print(
        "RUNTIME MODEL TRAINING COMPLETE"
    )

    print(
        "=" * 60
    )


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":

    main()