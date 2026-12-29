from dataclasses import dataclass

from simulation.pipeline.digital_twin_pipeline import (
    DigitalTwinPipeline,
    PipelineResult,
)


@dataclass
class HealthResult:
    health_index: float
    health_status: str


@dataclass
class FaultResult:
    predicted_fault: str
    confidence: float


@dataclass
class DegradationResult:
    degradation_level: str


@dataclass
class RULResult:
    rul_steps: float
    rul_category: str


@dataclass
class ExplanationResult:
    predicted_fault: str
    confidence: float
    summary: str
    contributing_factors: list
    recommendations: list


@dataclass
class MaintenanceResult:
    priority: str
    action: str


class FakeDigitalTwin:
    def process(self, telemetry):
        return {
            "engine_id": telemetry["engine_id"],
            "state": "UPDATED",
        }


class FakeHealthMonitor:
    def assess(self, telemetry):
        return HealthResult(
            health_index=90.0,
            health_status="HEALTHY",
        )


class FakeAnomalyDetector:
    def detect(self, telemetry):
        return {
            "is_anomaly": False,
        }


class FakeFaultPredictor:
    def predict(self, telemetry):
        return FaultResult(
            predicted_fault="normal",
            confidence=0.95,
        )


class FakeDegradationTracker:
    def assess(self, history):
        return DegradationResult(
            degradation_level="LOW"
        )


class FakeRULEstimator:
    def assess(self, history):
        return RULResult(
            rul_steps=100.0,
            rul_category="HIGH",
        )


class FakeFaultExplainer:
    def explain(
        self,
        telemetry,
        predicted_fault,
        confidence,
    ):
        return ExplanationResult(
            predicted_fault=predicted_fault,
            confidence=confidence,
            summary="Engine operating normally.",
            contributing_factors=[],
            recommendations=[
                "Continue monitoring."
            ],
        )


class FakeMaintenanceAdvisor:
    def assess(
        self,
        health_assessment,
        anomaly_result,
        fault_result,
        degradation_assessment,
        rul_estimate,
        explanation,
    ):
        return MaintenanceResult(
            priority="NORMAL",
            action="CONTINUE MISSION",
        )


def create_telemetry():
    return {
        "engine_id": "ENG-001",
        "mission_id": "MISSION-001",
        "rpm": 4300,
        "cht": 145,
        "egt": 650,
    }


def create_pipeline():
    return DigitalTwinPipeline(
        digital_twin=FakeDigitalTwin(),
        health_monitor=FakeHealthMonitor(),
        anomaly_detector=FakeAnomalyDetector(),
        fault_predictor=FakeFaultPredictor(),
        degradation_tracker=FakeDegradationTracker(),
        rul_estimator=FakeRULEstimator(),
        fault_explainer=FakeFaultExplainer(),
        maintenance_advisor=FakeMaintenanceAdvisor(),
    )


def test_pipeline_creation():
    pipeline = DigitalTwinPipeline()

    assert pipeline is not None

    assert pipeline.get_health_history() == []


def test_pipeline_result_dataclass():
    result = PipelineResult(
        telemetry=create_telemetry()
    )

    assert result.telemetry["engine_id"] == "ENG-001"

    assert result.errors == []


def test_health_processing():
    pipeline = create_pipeline()

    result = pipeline.process(
        create_telemetry()
    )

    assert result.health is not None

    assert result.health.health_index == 90.0

    assert (
        result.health.health_status
        == "HEALTHY"
    )


def test_health_history_updates():
    pipeline = create_pipeline()

    pipeline.process(
        create_telemetry()
    )

    pipeline.process(
        create_telemetry()
    )

    history = (
        pipeline.get_health_history()
    )

    assert len(history) == 2

    assert history == [
        90.0,
        90.0,
    ]


def test_digital_twin_processing():
    pipeline = create_pipeline()

    result = pipeline.process(
        create_telemetry()
    )

    assert (
        result.digital_twin_state[
            "state"
        ]
        == "UPDATED"
    )


def test_anomaly_processing():
    pipeline = create_pipeline()

    result = pipeline.process(
        create_telemetry()
    )

    assert result.anomaly is not None

    assert (
        result.anomaly["is_anomaly"]
        is False
    )


def test_fault_prediction_processing():
    pipeline = create_pipeline()

    result = pipeline.process(
        create_telemetry()
    )

    assert (
        result.fault_prediction
        is not None
    )

    assert (
        result.fault_prediction.predicted_fault
        == "normal"
    )

    assert (
        result.fault_prediction.confidence
        == 0.95
    )


def test_degradation_processing():
    pipeline = create_pipeline()

    result = pipeline.process(
        create_telemetry()
    )

    assert (
        result.degradation
        is not None
    )

    assert (
        result.degradation.degradation_level
        == "LOW"
    )


def test_rul_processing():
    pipeline = create_pipeline()

    result = pipeline.process(
        create_telemetry()
    )

    assert result.rul is not None

    assert result.rul.rul_steps == 100.0

    assert (
        result.rul.rul_category
        == "HIGH"
    )


def test_explainability_processing():
    pipeline = create_pipeline()

    result = pipeline.process(
        create_telemetry()
    )

    assert (
        result.explanation
        is not None
    )

    assert (
        result.explanation.predicted_fault
        == "normal"
    )

    assert (
        result.explanation.confidence
        == 0.95
    )


def test_maintenance_processing():
    pipeline = create_pipeline()

    result = pipeline.process(
        create_telemetry()
    )

    assert (
        result.maintenance
        is not None
    )

    assert (
        result.maintenance.priority
        == "NORMAL"
    )

    assert (
        result.maintenance.action
        == "CONTINUE MISSION"
    )


def test_complete_pipeline():
    pipeline = create_pipeline()

    result = pipeline.process(
        create_telemetry()
    )

    assert isinstance(
        result,
        PipelineResult,
    )

    assert result.telemetry is not None

    assert result.digital_twin_state is not None

    assert result.health is not None

    assert result.anomaly is not None

    assert result.fault_prediction is not None

    assert result.degradation is not None

    assert result.rul is not None

    assert result.explanation is not None

    assert result.maintenance is not None

    assert result.errors == []


def test_pipeline_reset_history():
    pipeline = create_pipeline()

    pipeline.process(
        create_telemetry()
    )

    assert len(
        pipeline.get_health_history()
    ) == 1

    pipeline.reset_history()

    assert (
        pipeline.get_health_history()
        == []
    )


def test_pipeline_without_optional_components():
    pipeline = DigitalTwinPipeline(
        health_monitor=FakeHealthMonitor()
    )

    result = pipeline.process(
        create_telemetry()
    )

    assert result.health is not None

    assert result.health.health_index == 90.0

    assert result.digital_twin_state is None

    assert result.anomaly is None

    assert result.fault_prediction is None


def test_pipeline_collects_component_errors():
    class BrokenHealthMonitor:
        def assess(self, telemetry):
            raise RuntimeError(
                "test health failure"
            )

    pipeline = DigitalTwinPipeline(
        health_monitor=BrokenHealthMonitor()
    )

    result = pipeline.process(
        create_telemetry()
    )

    assert len(
        result.errors
    ) == 1

    assert (
        "Health Monitoring"
        in result.errors[0]
    )


def test_multiple_pipeline_cycles():
    pipeline = create_pipeline()

    for _ in range(5):
        result = pipeline.process(
            create_telemetry()
        )

        assert result.errors == []

    assert len(
        pipeline.get_health_history()
    ) == 5


def test_pipeline_preserves_telemetry():
    pipeline = create_pipeline()

    telemetry = create_telemetry()

    result = pipeline.process(
        telemetry
    )

    assert (
        result.telemetry
        is telemetry
    )


def test_pipeline_fault_explanation_uses_prediction():
    class FaultyPredictor:
        def predict(self, telemetry):
            return FaultResult(
                predicted_fault="overheating",
                confidence=0.92,
            )

    pipeline = DigitalTwinPipeline(
        health_monitor=FakeHealthMonitor(),
        fault_predictor=FaultyPredictor(),
        fault_explainer=FakeFaultExplainer(),
    )

    result = pipeline.process(
        create_telemetry()
    )

    assert (
        result.fault_prediction.predicted_fault
        == "overheating"
    )

    assert (
        result.explanation.predicted_fault
        == "overheating"
    )


def test_pipeline_history_returns_copy():
    pipeline = create_pipeline()

    pipeline.process(
        create_telemetry()
    )

    history = (
        pipeline.get_health_history()
    )

    history.clear()

    assert len(
        pipeline.get_health_history()
    ) == 1