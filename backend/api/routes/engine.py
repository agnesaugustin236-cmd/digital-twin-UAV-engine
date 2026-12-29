from datetime import datetime, timezone
import math
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from database.models.telemetry_model import TelemetryRecord
from database.schemas.telemetry_schema import EngineTelemetry
from database.telemetry_store import TelemetryStore

from maintenance.health_monitor import HealthMonitor
from maintenance.advisory.maintenance_advisor import (
    MaintenanceAdvisor,
)

from ai_models.anomaly_detection.isolation_forest_detector import (
    IsolationForestDetector,
)

from ai_models.fault_prediction.fault_predictor import (
    FaultPredictor,
)

from ai_models.degradation.degradation_tracker import (
    DegradationTracker,
)

from ai_models.rul_prediction.rul_estimator import (
    RULEstimator,
)

from ai_models.explainability.fault_explainer import (
    FaultExplainer,
)

from simulation.pipeline.digital_twin_pipeline import (
    DigitalTwinPipeline,
)

from simulation.faults.fault_injector import (
    FaultInjector,
)

from digital_twin.twin_core.digital_twin_core import (
    DigitalTwinCore,
)

from simulation.cyber_attacks.attack_scenarios import (
    AttackScenarios,
)

from backend.history_recorder import record_cycle


# ============================================================
# ROUTER
# ============================================================

router = APIRouter(
    prefix="/api/engine",
    tags=["Engine Digital Twin"],
)


# ============================================================
# SERVICES
# ============================================================

telemetry_store = TelemetryStore()

health_monitor = HealthMonitor()

degradation_tracker = DegradationTracker()

rul_estimator = RULEstimator()

fault_explainer = FaultExplainer()

maintenance_advisor = MaintenanceAdvisor()

digital_twin = DigitalTwinCore()

fault_injector = FaultInjector(
    seed=42
)


# ============================================================
# RUNTIME ML MODEL TRAINING
# ============================================================

def build_runtime_models():

    from scripts.train_runtime_models import (
        create_fault_training_data,
    )

    records, labels = (
        create_fault_training_data()
    )

    # --------------------------------------------------------
    # Random Forest Fault Predictor
    # --------------------------------------------------------

    predictor = FaultPredictor(
        n_estimators=200,
        random_state=42,
        max_depth=12,
    )

    predictor.fit(
        records,
        labels,
    )

    # --------------------------------------------------------
    # Isolation Forest Anomaly Detector
    # --------------------------------------------------------

    normal_records = [
        record
        for record, label in zip(
            records,
            labels,
        )
        if label == "normal"
    ]

    detector = IsolationForestDetector(
        contamination=0.05,
        random_state=42,
        n_estimators=200,
    )

    detector.fit(
        normal_records
    )

    return detector, predictor, records, labels


# ============================================================
# TRAIN MODELS WHEN BACKEND STARTS
# ============================================================

(
    anomaly_detector,
    fault_predictor,
    training_records,
    training_labels,
) = build_runtime_models()


# ============================================================
# DIGITAL TWIN PIPELINE
# ============================================================

digital_twin_pipeline = DigitalTwinPipeline(
    digital_twin=digital_twin,
    health_monitor=health_monitor,
    anomaly_detector=anomaly_detector,
    fault_predictor=fault_predictor,
    degradation_tracker=degradation_tracker,
    rul_estimator=rul_estimator,
    fault_explainer=fault_explainer,
    maintenance_advisor=maintenance_advisor,
)


# ============================================================
# REQUEST MODELS
# ============================================================

class TelemetryRequest(BaseModel):

    engine_id: str = "ENG-001"

    mission_id: str = "MISSION-001"

    timestamp: datetime = Field(
        default_factory=lambda:
            datetime.now(timezone.utc)
    )

    # --------------------------------------------------------
    # Engine parameters
    # --------------------------------------------------------

    rpm: float = 4300.0

    cht: float = 145.0

    egt: float = 650.0

    # --------------------------------------------------------
    # Lubrication
    # --------------------------------------------------------

    oil_pressure: float = 50.0

    oil_temperature: float = 90.0

    # --------------------------------------------------------
    # Fuel
    # --------------------------------------------------------

    fuel_flow: float = 18.0

    # --------------------------------------------------------
    # Mechanical
    # --------------------------------------------------------

    vibration: float = 0.45

    # --------------------------------------------------------
    # Electrical
    # --------------------------------------------------------

    battery_voltage: Optional[float] = 24.0

    alternator_voltage: Optional[float] = 28.0

    alternator_current: Optional[float] = 12.0

    # --------------------------------------------------------
    # Injection
    # --------------------------------------------------------

    injection_timing: float = 20.0

    # --------------------------------------------------------
    # Environmental
    # --------------------------------------------------------

    ambient_temperature: Optional[float] = 25.0

    ambient_pressure: Optional[float] = None

    humidity: Optional[float] = None

    altitude: Optional[float] = 2000.0

    throttle_position: Optional[float] = 60.0

    engine_load: Optional[float] = None

    # --------------------------------------------------------
    # Mission context
    # --------------------------------------------------------

    mission_phase: Optional[str] = None

    operating_condition: Optional[str] = "normal"

    fault_label: Optional[str] = None


class AnalysisRequest(BaseModel):

    telemetry: TelemetryRequest

    health_history: List[float] = Field(
        default_factory=lambda: [
            95.0,
            94.0,
            93.0,
            92.0,
            91.0,
        ]
    )

    predicted_fault: str = "normal"

    fault_confidence: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
    )

    anomaly_detected: bool = False


class FaultSimulationRequest(BaseModel):

    telemetry: TelemetryRequest

    fault_type: str = "normal"

    severity: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
    )

    fault_progress: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
    )

    process_through_pipeline: bool = True


# ============================================================
# HELPERS
# ============================================================

def to_engine_telemetry(
    request: TelemetryRequest,
) -> EngineTelemetry:

    return EngineTelemetry(

        engine_id=request.engine_id,

        mission_id=request.mission_id,

        timestamp=request.timestamp,

        rpm=request.rpm,

        cht=request.cht,

        egt=request.egt,

        oil_pressure=request.oil_pressure,

        oil_temperature=request.oil_temperature,

        fuel_flow=request.fuel_flow,

        vibration=request.vibration,

        battery_voltage=request.battery_voltage,

        alternator_voltage=request.alternator_voltage,

        alternator_current=request.alternator_current,

        injection_timing=request.injection_timing,

        ambient_temperature=(
            request.ambient_temperature
        ),

        ambient_pressure=(
            request.ambient_pressure
        ),

        humidity=request.humidity,

        altitude=request.altitude,

        throttle_position=(
            request.throttle_position
        ),

        engine_load=request.engine_load,

        mission_phase=request.mission_phase,

        operating_condition=(
            request.operating_condition
        ),

        fault_label=request.fault_label,
    )


def telemetry_to_record(
    telemetry: EngineTelemetry,
) -> TelemetryRecord:

    return TelemetryRecord(
        **telemetry.model_dump()
    )


def serialize(value):

    if value is None:
        return None

    if isinstance(value, bool):
        return value

    if isinstance(value, int):
        return value

    if isinstance(value, float):

        if not math.isfinite(value):
            return None

        return value

    if isinstance(value, dict):

        return {
            key: serialize(item)
            for key, item in value.items()
        }

    if isinstance(value, (list, tuple)):

        return [
            serialize(item)
            for item in value
        ]

    if hasattr(
        value,
        "model_dump",
    ):

        return serialize(
            value.model_dump(
                mode="python"
            )
        )

    if hasattr(
        value,
        "__dict__",
    ):

        return {
            key: serialize(item)
            for key, item in value.__dict__.items()
            if not key.startswith("_")
        }

    return value


# ============================================================
# API INFORMATION
# ============================================================

@router.get("/")
def engine_api_info():

    return {

        "system": (
            "MALE UAV Aero-Piston "
            "Digital Twin"
        ),

        "module": (
            "Engine Intelligence API"
        ),

        "status": "online",

        "version": "1.0.0",

        "runtime_training_records": len(training_records),

        "runtime_training_classes": len(set(training_labels)),

    }


# ============================================================
# TRAINING DATA
# ============================================================

@router.get("/training-data")
def get_training_data():

    return {
        "success": True,
        "count": len(training_records),
        "records": [
            {
                **serialize(record),
                "training_label": training_labels[index],
            }
            for index, record in enumerate(training_records)
        ],
    }


# ============================================================
# TELEMETRY - SAVE
# ============================================================

@router.post("/telemetry")
def receive_telemetry(
    request: TelemetryRequest,
):

    try:

        telemetry = to_engine_telemetry(
            request
        )

        record = telemetry_to_record(
            telemetry
        )

        stored = telemetry_store.save(
            record
        )

        return {

            "success": True,

            "message": (
                "Engine telemetry "
                "stored successfully."
            ),

            "telemetry": serialize(
                stored
            ),

            "total_records": (
                telemetry_store.count()
            ),

        }

    except Exception as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc


# ============================================================
# TELEMETRY - ALL
# ============================================================

@router.get("/telemetry")
def get_all_telemetry():

    records = telemetry_store.get_all()

    return {

        "success": True,

        "count": len(records),

        "telemetry": [

            serialize(record)

            for record in records

        ],
    }


# ============================================================
# TELEMETRY - LATEST
# ============================================================

@router.get("/telemetry/latest")
def get_latest_telemetry(
    engine_id: Optional[str] = Query(
        default=None
    ),
):

    record = telemetry_store.latest(
        engine_id=engine_id
    )

    if record is None:

        raise HTTPException(
            status_code=404,
            detail=(
                "No telemetry "
                "record found."
            ),
        )

    return {

        "success": True,

        "telemetry": serialize(
            record
        ),
    }


# ============================================================
# TELEMETRY - ENGINE
# ============================================================

@router.get(
    "/telemetry/engine/{engine_id}"
)
def get_engine_telemetry(
    engine_id: str,
):

    records = (
        telemetry_store.get_by_engine(
            engine_id
        )
    )

    return {

        "success": True,

        "engine_id": engine_id,

        "count": len(records),

        "telemetry": [

            serialize(record)

            for record in records

        ],
    }


# ============================================================
# TELEMETRY - MISSION
# ============================================================

@router.get(
    "/telemetry/mission/{mission_id}"
)
def get_mission_telemetry(
    mission_id: str,
):

    records = (
        telemetry_store.get_by_mission(
            mission_id
        )
    )

    return {

        "success": True,

        "mission_id": mission_id,

        "count": len(records),

        "telemetry": [

            serialize(record)

            for record in records

        ],
    }


# ============================================================
# HEALTH
# ============================================================

@router.post("/health")
def analyze_health(
    request: TelemetryRequest,
):

    try:

        telemetry = to_engine_telemetry(
            request
        )

        result = (
            health_monitor.assess(
                telemetry
            )
        )

        return {

            "success": True,

            "health": serialize(
                result
            ),
        }

    except Exception as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc


# ============================================================
# SUPPORTED FAULT TYPES
# ============================================================

@router.get("/simulate/faults")
def get_supported_faults():

    return {

        "success": True,

        "faults": (
            fault_injector
            .get_supported_faults()
        ),

    }


# ============================================================
# FAULT SIMULATION
# ============================================================

@router.post("/simulate/fault")
def simulate_fault(
    request: FaultSimulationRequest,
):

    try:

        base_telemetry = (
            to_engine_telemetry(
                request.telemetry
            )
        )

        simulated_telemetry = (
            fault_injector.inject(
                telemetry=base_telemetry,

                fault_type=(
                    request.fault_type
                ),

                severity=(
                    request.severity
                ),

                fault_progress=(
                    request.fault_progress
                ),
            )
        )

        health_result = (
            health_monitor.assess(
                simulated_telemetry
            )
        )

        digital_twin_result = (
            digital_twin.update(
                simulated_telemetry
            )
        )

        record = telemetry_to_record(
            simulated_telemetry
        )

        telemetry_store.save(
            record
        )

        pipeline_result = None

        history_entry = None

        if request.process_through_pipeline:

            pipeline_result = (
                digital_twin_pipeline.process(
                    simulated_telemetry
                )
            )

            history_entry = record_cycle(
                simulated_telemetry,
                pipeline_result,
                source="simulate_fault",
            )

        response = {

            "success": True,

            "simulation": {

                "fault_type": (
                    simulated_telemetry
                    .fault_label
                ),

                "severity": (
                    request.severity
                ),

                "fault_progress": (
                    request.fault_progress
                ),

            },

            "base_telemetry": serialize(
                base_telemetry
            ),

            "simulated_telemetry": serialize(
                simulated_telemetry
            ),

            "health": serialize(
                health_result
            ),

            "digital_twin_state": serialize(
                digital_twin_result
            ),
        }

        if pipeline_result is not None:

            response.update({

                "anomaly": serialize(
                    pipeline_result.anomaly
                ),

                "fault_prediction": serialize(
                    pipeline_result.fault_prediction
                ),

                "degradation": serialize(
                    pipeline_result.degradation
                ),

                "rul": serialize(
                    pipeline_result.rul
                ),

                "explanation": serialize(
                    pipeline_result.explanation
                ),

                "maintenance": serialize(
                    pipeline_result.maintenance
                ),

                "pipeline_errors": serialize(
                    pipeline_result.errors
                ),

                "processed_at": (
                    history_entry["processed_at"]
                    if history_entry else None
                ),

            })

        return response

    except Exception as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc


# ============================================================
# CYBER-ATTACK SIMULATION
# ============================================================

attack_scenarios = AttackScenarios()

CYBER_ATTACKS = {
    "false_data_injection": attack_scenarios.false_data_injection,
    "oil_pressure_manipulation": attack_scenarios.oil_pressure_manipulation,
    "rpm_manipulation": attack_scenarios.rpm_manipulation,
    "egt_manipulation": attack_scenarios.egt_manipulation,
    "vibration_manipulation": attack_scenarios.vibration_manipulation,
    "combined_attack": attack_scenarios.combined_attack,
}


class CyberSimulationRequest(BaseModel):

    telemetry: TelemetryRequest

    attack_type: str = "false_data_injection"


@router.get("/simulate/cyber/attacks")
def get_supported_cyber_attacks():

    return {
        "success": True,
        "attacks": sorted(CYBER_ATTACKS),
    }


@router.post("/simulate/cyber")
def simulate_cyber_attack(
    request: CyberSimulationRequest,
):

    attack = CYBER_ATTACKS.get(request.attack_type)

    if attack is None:

        raise HTTPException(
            status_code=400,
            detail=(
                "Unsupported attack_type. Supported: "
                + ", ".join(sorted(CYBER_ATTACKS))
            ),
        )

    try:

        base = to_engine_telemetry(
            request.telemetry
        )

        base_dict = base.model_dump()

        attacked = attack(base_dict)

        metadata = {
            key: value
            for key, value in attacked.items()
            if key.startswith("_")
        }

        attacked_clean = {
            key: value
            for key, value in attacked.items()
            if not key.startswith("_")
        }

        changed = [
            key
            for key in attacked_clean
            if attacked_clean[key] != base_dict.get(key)
        ]

        telemetry = EngineTelemetry(
            **attacked_clean
        )

        telemetry_store.save(
            telemetry_to_record(telemetry)
        )

        result = digital_twin_pipeline.process(
            telemetry
        )

        history_entry = record_cycle(
            telemetry,
            result,
            source="simulate_cyber",
            simulated_attack={
                "attack_type": metadata.get(
                    "_attack_type", request.attack_type
                ),
                "target_sensor": metadata.get("_target_sensor"),
                "target_sensors": changed,
            },
        )

        return {
            "success": True,
            "processed_at": (
                history_entry["processed_at"]
                if history_entry else None
            ),
            "attack_type": request.attack_type,
            "manipulated_fields": changed,
            "base_telemetry": serialize(base),
            "attacked_telemetry": serialize(telemetry),
            "cyber_findings": serialize(
                history_entry["cyber_findings"]
                if history_entry else []
            ),
            "health": serialize(result.health),
            "anomaly": serialize(result.anomaly),
            "fault_prediction": serialize(result.fault_prediction),
        }

    except HTTPException:
        raise

    except Exception as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc


# ============================================================
# LIVE TELEMETRY → DIGITAL TWIN
# ============================================================

@router.post("/telemetry/process")
def process_live_telemetry(
    request: TelemetryRequest,
):

    try:

        telemetry = to_engine_telemetry(
            request
        )

        record = telemetry_to_record(
            telemetry
        )

        telemetry_store.save(
            record
        )

        result = (
            digital_twin_pipeline.process(
                telemetry
            )
        )

        history_entry = record_cycle(
            telemetry,
            result,
            source="telemetry_process",
        )

        return {

            "success": True,

            "processed_at": (
                history_entry["processed_at"]
                if history_entry else None
            ),

            "message": (
                "Telemetry processed "
                "through the Digital Twin "
                "pipeline."
            ),

            "engine": {

                "engine_id": (
                    telemetry.engine_id
                ),

                "mission_id": (
                    telemetry.mission_id
                ),

            },

            "telemetry": serialize(
                telemetry
            ),

            "digital_twin_state": serialize(
                result.digital_twin_state
            ),

            "health": serialize(
                result.health
            ),

            "anomaly": serialize(
                result.anomaly
            ),

            "fault_prediction": serialize(
                result.fault_prediction
            ),

            "degradation": serialize(
                result.degradation
            ),

            "rul": serialize(
                result.rul
            ),

            "explanation": serialize(
                result.explanation
            ),

            "maintenance": serialize(
                result.maintenance
            ),

            "pipeline_errors": serialize(
                result.errors
            ),

        }

    except Exception as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc


# ============================================================
# DEGRADATION
# ============================================================

@router.post("/degradation")
def analyze_degradation(
    request: AnalysisRequest,
):

    try:

        result = (
            degradation_tracker.assess(
                request.health_history
            )
        )

        return {

            "success": True,

            "degradation": serialize(
                result
            ),

        }

    except Exception as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc


# ============================================================
# RUL
# ============================================================

@router.post("/rul")
def analyze_rul(
    request: AnalysisRequest,
):

    try:

        result = (
            rul_estimator.assess(
                request.health_history
            )
        )

        return {

            "success": True,

            "rul": serialize(
                result
            ),

        }

    except Exception as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc


# ============================================================
# EXPLAINABILITY
# ============================================================

@router.post("/explain")
def explain_fault(
    request: AnalysisRequest,
):

    try:

        telemetry = (
            to_engine_telemetry(
                request.telemetry
            )
        )

        result = (
            fault_explainer.explain(
                telemetry=telemetry,

                predicted_fault=(
                    request.predicted_fault
                ),

                confidence=(
                    request.fault_confidence
                ),
            )
        )

        return {

            "success": True,

            "explanation": serialize(
                result
            ),

        }

    except Exception as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc


# ============================================================
# MAINTENANCE
# ============================================================

@router.post("/maintenance")
def maintenance_analysis(
    request: AnalysisRequest,
):

    try:

        telemetry = (
            to_engine_telemetry(
                request.telemetry
            )
        )

        health_result = (
            health_monitor.assess(
                telemetry
            )
        )

        degradation_result = (
            degradation_tracker.assess(
                request.health_history
            )
        )

        rul_result = (
            rul_estimator.assess(
                request.health_history
            )
        )

        explanation_result = (
            fault_explainer.explain(
                telemetry=telemetry,

                predicted_fault=(
                    request.predicted_fault
                ),

                confidence=(
                    request.fault_confidence
                ),
            )
        )

        maintenance_result = (
            maintenance_advisor.assess(

                health_result,

                {
                    "is_anomaly":
                        request.anomaly_detected
                },

                {
                    "predicted_fault":
                        request.predicted_fault,

                    "confidence":
                        request.fault_confidence,
                },

                degradation_result,

                rul_result,

                explanation_result,
            )
        )

        return {

            "success": True,

            "maintenance": serialize(
                maintenance_result
            ),

        }

    except Exception as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc


# ============================================================
# COMPLETE DIGITAL TWIN ANALYSIS
# ============================================================

@router.post("/analyze")
def analyze_engine(
    request: AnalysisRequest,
):

    try:

        telemetry = (
            to_engine_telemetry(
                request.telemetry
            )
        )

        record = telemetry_to_record(
            telemetry
        )

        telemetry_store.save(
            record
        )

        result = (
            digital_twin_pipeline.process(
                telemetry
            )
        )

        history_entry = record_cycle(
            telemetry,
            result,
            source="analyze",
        )

        response = {

            "success": True,

            "processed_at": (
                history_entry["processed_at"]
                if history_entry else None
            ),

            "engine": {

                "engine_id": (
                    request.telemetry.engine_id
                ),

                "mission_id": (
                    request.telemetry.mission_id
                ),

            },

            "telemetry": telemetry,

            "digital_twin_state": (
                result.digital_twin_state
            ),

            "health": (
                result.health
            ),

            "anomaly": (
                result.anomaly
            ),

            "fault_prediction": (
                result.fault_prediction
            ),

            "degradation": (
                result.degradation
            ),

            "rul": (
                result.rul
            ),

            "explanation": (
                result.explanation
            ),

            "maintenance": (
                result.maintenance
            ),

            "pipeline_errors": (
                result.errors
            ),
        }

        return serialize(
            response
        )

    except Exception as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc