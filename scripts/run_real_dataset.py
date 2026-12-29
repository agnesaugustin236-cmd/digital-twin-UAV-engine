import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd

from ai_models.degradation.degradation_tracker import DegradationTracker
from ai_models.rul_prediction.rul_estimator import RULEstimator


DATA_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "train_FD001_processed.csv"
)


def main():

    print("Loading real NASA C-MAPSS FD001 data...")

    df = pd.read_csv(DATA_PATH)

    print(f"Rows: {len(df)}")
    print(f"Columns: {len(df.columns)}")

    # Select one engine/unit
    unit_id = 1

    unit_df = df[df["unit_id"] == unit_id].copy()
    unit_df = unit_df.sort_values("cycle")

    print(f"\nEngine Unit: {unit_id}")
    print(f"Cycles: {len(unit_df)}")

    # Convert actual RUL values into a health index.
    # RUL = 0 represents end of useful life.
    max_rul = unit_df["RUL"].max()

    unit_df["health"] = (
        unit_df["RUL"] / max_rul
    ) * 100.0

    # Use the first 20 real cycles
    health_history = (
        unit_df["health"]
        .head(20)
        .tolist()
    )

    print("\nReal health history:")
    for cycle, health in zip(
        unit_df["cycle"].head(20),
        health_history
    ):
        print(
            f"Cycle {cycle}: "
            f"Health = {health:.2f}"
        )

    # Degradation analysis
    degradation_tracker = DegradationTracker()

    degradation = degradation_tracker.assess(
        health_history=health_history,
        future_steps=10,
    )

    print("\nDegradation Assessment:")
    print(degradation)

    # RUL estimation
    rul_estimator = RULEstimator()

    rul = rul_estimator.assess(
        health_history=health_history
    )

    print("\nRUL Assessment:")
    print(rul)


if __name__ == "__main__":
    main()