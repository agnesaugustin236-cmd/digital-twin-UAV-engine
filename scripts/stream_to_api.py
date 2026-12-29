import os
import sys
import time
from pathlib import Path

import pandas as pd
import requests

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

DATA_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "train_FD001_processed.csv"
)

API_URL = "http://127.0.0.1:8000/api/engine/analyze"

# Ingestion API key created by a Super Admin (Server Settings page).
# Read from the environment; never written into the source.
API_KEY = os.environ.get("MALE_UAV_API_KEY", "").strip()


def main():

    if not API_KEY:
        print("Set MALE_UAV_API_KEY to an ingestion API key (Server Settings > API keys).")
        sys.exit(1)

    print("Loading C-MAPSS FD001 dataset...")

    df = pd.read_csv(DATA_PATH)

    unit_id = 1

    unit_df = df[df["unit_id"] == unit_id].copy()
    unit_df = unit_df.sort_values("cycle")

    print(f"Engine Unit: {unit_id}")
    print(f"Total cycles: {len(unit_df)}")
    print("\nStarting telemetry stream to FastAPI...")
    print("Press CTRL+C to stop.\n")

    for _, row in unit_df.iterrows():

        telemetry = {
            "engine_id": f"ENG-{unit_id:03d}",
            "mission_id": "CMAPSS-FD001",
            "rpm": 4300.0,
            "cht": 145.0,
            "egt": 650.0,
            "oil_pressure": 50.0,
            "oil_temperature": 90.0,
            "fuel_flow": 18.0,
            "vibration": 0.45,
            "battery_voltage": 24.0,
            "alternator_voltage": 28.0,
            "alternator_current": 12.0,
            "injection_timing": 20.0,
            "ambient_temperature": 25.0,
            "altitude": 2000.0,
            "throttle_position": 60.0,
            "operating_condition": "normal",
        }

        try:
            response = requests.post(
                API_URL,
                json={"telemetry": telemetry},
                headers={"X-API-Key": API_KEY},
                timeout=10,
            )

            if response.status_code == 200:

                result = response.json()

                health = result.get("health", {})

                print(
                    f"Cycle: {int(row['cycle']):3d} | "
                    f"Dataset RUL: {float(row['RUL']):6.1f} | "
                    f"Health: {health.get('health_index')}% | "
                    f"Status: {health.get('health_status')}"
                )

            else:
                print(
                    f"Cycle {int(row['cycle'])}: "
                    f"API Error {response.status_code}"
                )

        except requests.exceptions.RequestException as error:

            print(
                f"Cycle {int(row['cycle'])}: "
                f"Connection Error - {error}"
            )

        time.sleep(1)


if __name__ == "__main__":
    main()