import sys
import time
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

    unit_id = 1

    unit_df = df[df["unit_id"] == unit_id].copy()
    unit_df = unit_df.sort_values("cycle")

    max_rul = unit_df["RUL"].max()

    health_history = []

    degradation_tracker = DegradationTracker()
    rul_estimator = RULEstimator()

    print("\nStarting continuous telemetry stream...")
    print("Press CTRL+C to stop.\n")

    for _, row in unit_df.iterrows():

        cycle = int(row["cycle"])
        rul_value = float(row["RUL"])

        health = (
            rul_value / max_rul
        ) * 100.0

        health_history.append(health)

        degradation = degradation_tracker.assess(
            health_history=health_history
        )

        rul = rul_estimator.assess(
            health_history=health_history
        )

        print(
            f"Cycle: {cycle:3d} | "
            f"RUL: {rul_value:6.1f} | "
            f"Health: {health:6.2f}% | "
            f"Degradation: {degradation.degradation_level:8s} | "
            f"RUL Estimate: {rul.rul_steps:7.2f}"
        )

        time.sleep(1)


if __name__ == "__main__":
    main()