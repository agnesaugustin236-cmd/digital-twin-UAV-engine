import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd

from ai_models.anomaly_detection.isolation_forest_detector import (
    IsolationForestDetector,
)


DATA_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "train_FD001_processed.csv"
)


FEATURES = [
    "sensor_2",
    "sensor_3",
    "sensor_4",
    "sensor_7",
    "sensor_8",
    "sensor_9",
    "sensor_11",
    "sensor_12",
    "sensor_13",
    "sensor_14",
    "sensor_17",
]


def main() -> None:

    print("Loading NASA C-MAPSS FD001 dataset...")

    df = pd.read_csv(DATA_PATH)

    print(f"Rows: {len(df)}")
    print(f"Columns: {len(df.columns)}")

    print("\nPreparing anomaly-detection data...")

    missing = [
        feature
        for feature in FEATURES
        if feature not in df.columns
    ]

    if missing:
        raise ValueError(
            f"Missing required dataset columns: {missing}"
        )

    records = df[FEATURES].dropna().to_dict(
        orient="records"
    )

    print(f"Training records: {len(records)}")

    detector = IsolationForestDetector(
        contamination=0.05,
        random_state=42,
        n_estimators=200,
    )

    detector.fit(records)

    print("\nIsolation Forest trained successfully.")

    results = detector.analyze(
        records[:10]
    )

    print("\nFirst 10 predictions:")

    for index, result in enumerate(results, start=1):
        print(
            f"Record {index}: "
            f"prediction={result['prediction']}, "
            f"anomaly={result['is_anomaly']}, "
            f"score={result['anomaly_score']:.4f}"
        )

    print("\nModel information:")
    print(detector.get_model_info())


if __name__ == "__main__":
    main()