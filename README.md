# MALE UAV Aero-Piston Digital Twin

A research and development prototype for monitoring a Medium-Altitude Long-Endurance (MALE) UAV aero-piston engine. The project combines a simulated engine and mission environment with telemetry processing, health assessment, anomaly detection, fault classification, degradation tracking, remaining useful life (RUL) estimation, explainability, maintenance advice, and cyber-attack simulation.

## Project Status

This is a working prototype, not a flight-qualified or production maintenance system. The engine relationships, fault effects, thresholds, and synthetic telemetry are software assumptions. Results should be treated as demonstrations and development outputs until validated against representative engine and aircraft data.

## Capabilities

- Engine digital-twin and physics-oriented operating model
- Simulated missions, environment conditions, telemetry, and injected faults
- Telemetry storage and retrieval through a FastAPI service
- Health and degradation assessment
- Isolation Forest anomaly detection
- Random Forest fault classification
- Transparent baseline RUL estimation from health history
- Fault explanation and maintenance advisory generation
- Cyber-attack and false-data-injection simulation
- Static browser dashboard for telemetry and engine intelligence views
- NASA C-MAPSS degradation-data processing and replay examples

## Architecture

```text
Frontend dashboard (static HTML/CSS/JavaScript)
					|
					| HTTP / JSON
					v
FastAPI backend  -> Digital Twin Pipeline
					|-- Engine model and environment
					|-- Health and degradation services
					|-- Anomaly and fault models
					|-- RUL, explanation, and maintenance services
					`-- In-memory telemetry store
```

The frontend and backend are separate processes. The backend does not currently serve the frontend files. Telemetry storage is in memory and is cleared whenever the backend restarts.

## Requirements

- Python 3.10 or newer is recommended.
- A virtual environment is recommended.
- Dependencies are pinned in [requirements.txt](requirements.txt).

## Installation

From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

On Windows Command Prompt, activate the environment with:

```bat
.venv\Scripts\activate
```

## Prepare the Dataset

The repository contains NASA C-MAPSS raw files under [data/raw](data/raw), including FD001 and FD002 train/test data and RUL files. The current preprocessing workflow uses the real NASA C-MAPSS **FD001 training dataset**:

```powershell
python data/processed/prepare_cmapps.py
```

This reads `data/raw/train_FD001.txt`, assigns C-MAPSS column names, calculates per-unit RUL as `maximum_cycle - current_cycle`, and writes `data/processed/train_FD001_processed.csv`.

The processed FD001 file is used by [scripts/train_models.py](scripts/train_models.py) and the real-dataset replay scripts. FD002 is present in the repository but is not currently wired into the preprocessing or training scripts.

## Training Data

The project uses both real and synthetic data for different purposes:

### Real data: NASA C-MAPSS FD001

- Used for the standalone anomaly-training example in `scripts/train_models.py`.
- Used for health, degradation, and RUL replay in `scripts/run_real_dataset.py` and `scripts/stream_real_dataset.py`.
- Used by `scripts/stream_to_api.py` to replay FD001 unit telemetry into the API.
- This is a public benchmark dataset for simulated turbofan degradation, not measured telemetry from the project UAV engine.

### Synthetic data: runtime fault training

[scripts/train_runtime_models.py](scripts/train_runtime_models.py) creates simulated engine telemetry and applies controlled faults through `simulation/faults/fault_injector.py`. It generates 50 variations for each of these classes:

`normal`, `misfire`, `injector_abnormality`, `lubrication_issue`, `sensor_failure`, `combustion_instability`, `overheating`, and `abnormal_vibration`.

The runtime Random Forest fault predictor and Isolation Forest anomaly detector are trained from these generated records. The FastAPI engine router performs this synthetic training during application import/startup; no trained model artifacts are loaded from disk.

The RUL estimator is currently a transparent degradation-rate baseline, not a machine-learning model trained on a dataset.

## Run the Backend

From the repository root, with the virtual environment active:

```powershell
python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

The first startup generates the synthetic runtime training records and fits the runtime models. Open the automatically generated API documentation at:

- Swagger UI: <http://127.0.0.1:8000/docs>
- ReDoc: <http://127.0.0.1:8000/redoc>
- Health check: <http://127.0.0.1:8000/health>

## Run the Frontend Dashboard

In a second terminal, from the repository root:

```powershell
python -m http.server 5500 --directory frontend
```

Open <http://127.0.0.1:5500/>. The dashboard JavaScript is configured to call the backend at `http://127.0.0.1:8000/api/engine`.

## Useful Commands

Train the FD001 anomaly-detection example:

```powershell
python scripts/train_models.py
```

Generate synthetic runtime records and train both runtime models:

```powershell
python scripts/train_runtime_models.py
```

Replay one real C-MAPSS unit through the degradation and RUL services:

```powershell
python scripts/run_real_dataset.py
```

Stream real FD001 unit data to the running API:

```powershell
python scripts/stream_to_api.py
```

The stream script uses the `requests` package. If it is not available in the environment, install it separately with `python -m pip install requests`.

## API Overview

The FastAPI application is defined in [backend/main.py](backend/main.py). Engine routes use the `/api/engine` prefix:

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/` | Service status |
| `GET` | `/health` | Backend health check |
| `GET` | `/info` | Component list and version |
| `GET` | `/api/engine/` | Engine API status |
| `POST` | `/api/engine/telemetry` | Store one telemetry record |
| `GET` | `/api/engine/telemetry` | List stored telemetry |
| `GET` | `/api/engine/telemetry/latest` | Get the latest record |
| `GET` | `/api/engine/telemetry/engine/{engine_id}` | Filter by engine |
| `GET` | `/api/engine/telemetry/mission/{mission_id}` | Filter by mission |
| `POST` | `/api/engine/health` | Assess engine health |
| `POST` | `/api/engine/degradation` | Assess degradation from health history |
| `POST` | `/api/engine/rul` | Estimate RUL from health history |
| `POST` | `/api/engine/explain` | Explain a predicted fault |
| `POST` | `/api/engine/maintenance` | Generate maintenance advice |
| `POST` | `/api/engine/analyze` | Run the complete analysis pipeline |

Example complete analysis request:

```powershell
$body = @{
	telemetry = @{
		engine_id = "ENG-001"
		mission_id = "MISSION-001"
		rpm = 4300.0
		cht = 145.0
		egt = 650.0
		oil_pressure = 50.0
		oil_temperature = 90.0
		fuel_flow = 18.0
		vibration = 0.45
		injection_timing = 20.0
		altitude = 2000.0
		throttle_position = 60.0
		operating_condition = "normal"
	}
	health_history = @(95.0, 94.0, 93.0, 92.0, 91.0)
} | ConvertTo-Json -Depth 5

Invoke-RestMethod `
	-Uri "http://127.0.0.1:8000/api/engine/analyze" `
	-Method Post `
	-ContentType "application/json" `
	-Body $body
```

The full request and response schemas are available through Swagger UI.

## Testing

Tests are configured in [pytest.ini](pytest.ini) and live under [tests](tests):

```powershell
pytest
```

The test suite covers the engine model, digital-twin pipeline, telemetry schema and store, simulation, fault injection, anomaly detection, fault prediction, RUL estimation, explainability, maintenance advice, and related services.

## Repository Guide

| Directory | Contents |
| --- | --- |
| `ai_models/` | Anomaly, fault, degradation, RUL, and explainability components |
| `backend/` | FastAPI application and engine API routes |
| `core/` | Shared service layer |
| `data/raw/` | NASA C-MAPSS raw train/test and RUL files |
| `data/processed/` | Dataset preprocessing and processed FD001 output |
| `database/` | Telemetry schemas, models, and in-memory store |
| `decision/` | Decision and classification logic |
| `digital_twin/` | Engine model, physics, cybersecurity, and twin core |
| `frontend/` | Static dashboard, styles, and browser JavaScript |
| `maintenance/` | Health monitoring and maintenance advisory logic |
| `scripts/` | Training, replay, streaming, and utility entry points |
| `simulation/` | Environment, mission, telemetry, and fault simulation |
| `tests/` | Automated tests |
| `trust/` | Telemetry, cyber-risk, and digital-twin confidence logic |

## Important Limitations

- Runtime models are retrained at backend startup and are not persisted.
- Telemetry is stored only in memory; restarting the API removes it.
- SQLAlchemy and PostgreSQL packages are listed, but the current runtime store does not establish a persistent database connection.
- There is no authentication or authorization layer.
- The frontend has no separate build step; it is served as static files.
- The C-MAPSS FD001 replay uses fixed/default engine telemetry fields while using the dataset mainly for cycle and RUL progression.
- The synthetic fault effects and engine model require validation against real aero-piston engine telemetry before operational use.
- Frontend tests and API integration tests are not currently included in the test suite.

## License and Dataset Attribution

No project license is currently specified in this repository. Add the appropriate project license and retain the original NASA C-MAPSS dataset attribution and usage terms when distributing the dataset or derived artifacts.
uvicorn backend.main:app --reload --port 8000