"""
MALE UAV Digital Twin Pipeline

Complete orchestration pipeline:

Telemetry
    ↓
Health Monitoring
    ↓
Digital Twin
    ↓
Anomaly Detection
    ↓
Fault Prediction
    ↓
Degradation Tracking
    ↓
RUL Estimation
    ↓
Explainability
    ↓
Maintenance Advisory
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any


# ======================================================================
# PIPELINE RESULT
# ======================================================================

@dataclass
class PipelineResult:
    """
    Stores the result of one Digital Twin processing cycle.
    """

    telemetry: Any

    health_result: Any = None
    digital_twin_result: Any = None
    anomaly_result: Any = None
    fault_prediction_result: Any = None
    degradation_result: Any = None
    rul_result: Any = None
    explainability_result: Any = None
    maintenance_result: Any = None

    errors: list[dict[str, Any]] = field(
        default_factory=list
    )

    metadata: dict[str, Any] = field(
        default_factory=dict
    )

    # ------------------------------------------------------------------
    # Compatibility properties
    # ------------------------------------------------------------------

    @property
    def health(self):
        return self.health_result

    @property
    def digital_twin_state(self):
        return self.digital_twin_result

    @property
    def digital_twin(self):
        return self.digital_twin_result

    @property
    def anomaly(self):
        return self.anomaly_result

    @property
    def fault_prediction(self):
        return self.fault_prediction_result

    @property
    def degradation(self):
        return self.degradation_result

    @property
    def rul(self):
        return self.rul_result

    @property
    def explanation(self):
        return self.explainability_result

    @property
    def explainability(self):
        return self.explainability_result

    @property
    def maintenance(self):
        return self.maintenance_result

    # ------------------------------------------------------------------
    # Dictionary conversion
    # ------------------------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        return {
            "telemetry": self.telemetry,
            "health": self.health_result,
            "digital_twin_state": self.digital_twin_result,
            "anomaly": self.anomaly_result,
            "fault_prediction": self.fault_prediction_result,
            "degradation": self.degradation_result,
            "rul": self.rul_result,
            "explanation": self.explainability_result,
            "maintenance": self.maintenance_result,
            "errors": deepcopy(self.errors),
            "metadata": deepcopy(self.metadata),
        }


# ======================================================================
# DIGITAL TWIN PIPELINE
# ======================================================================

class DigitalTwinPipeline:
    """
    Main MALE UAV Digital Twin orchestration class.

    The pipeline coordinates:

        Health Monitoring
        Digital Twin
        Anomaly Detection
        Fault Prediction
        Degradation Tracking
        RUL Estimation
        Explainability
        Maintenance Advisory
    """

    def __init__(
        self,
        digital_twin=None,
        health_monitor=None,
        anomaly_detector=None,
        fault_predictor=None,
        degradation_tracker=None,
        rul_estimator=None,
        fault_explainer=None,
        maintenance_advisor=None,
        **kwargs,
    ):

        self.digital_twin = digital_twin

        self.health_monitor = health_monitor

        self.anomaly_detector = anomaly_detector

        self.fault_predictor = fault_predictor

        self.degradation_tracker = (
            degradation_tracker
        )

        self.rul_estimator = (
            rul_estimator
        )

        self.fault_explainer = (
            fault_explainer
        )

        self.maintenance_advisor = (
            maintenance_advisor
        )

        self.optional_components = kwargs

        # --------------------------------------------------------------
        # Persistent health history
        # --------------------------------------------------------------

        self.health_history: list[float] = []

        # --------------------------------------------------------------
        # Latest pipeline result
        # --------------------------------------------------------------

        self.last_result: PipelineResult | None = None

    # ==================================================================
    # MAIN PROCESS
    # ==================================================================

    def process(
        self,
        telemetry,
    ) -> PipelineResult:
        """
        Run one complete Digital Twin processing cycle.
        """

        result = PipelineResult(
            telemetry=telemetry
        )

        # ==============================================================
        # 1. HEALTH MONITORING
        # ==============================================================

        result.health_result = self._run_component(
            component=self.health_monitor,
            component_name="Health Monitoring",
            telemetry=telemetry,
            methods=(
                "assess",
                "evaluate",
                "monitor",
                "process",
                "predict",
            ),
            result=result,
        )

        # Store health for degradation and RUL.
        self._store_health_history(
            result.health_result
        )

        # ==============================================================
        # 2. DIGITAL TWIN
        # ==============================================================

        result.digital_twin_result = self._run_component(
            component=self.digital_twin,
            component_name="Digital Twin",
            telemetry=telemetry,
            methods=(
                "update",
                "process",
                "simulate",
                "predict",
                "run",
                "calculate",
            ),
            result=result,
        )

        # ==============================================================
        # 3. ANOMALY DETECTION
        # ==============================================================

        result.anomaly_result = self._run_component(
            component=self.anomaly_detector,
            component_name="Anomaly Detection",
            telemetry=telemetry,
            methods=(
                 "analyze",
                 "detect",
                 "predict",
                 "process",
                 "score",
           ),
            result=result,
        )

        # ==============================================================
        # 4. FAULT PREDICTION
        # ==============================================================

        result.fault_prediction_result = (
            self._run_component(
                component=self.fault_predictor,
                component_name="Fault Prediction",
                telemetry=telemetry,
                methods=(
                     "analyze",
                     "predict",
                     "process",
                ),
                result=result,
            )
        )

        # --------------------------------------------------------------
        # NORMAL-STATE CONSISTENCY
        # --------------------------------------------------------------
        #
        # The anomaly detector is the first diagnostic gate.
        #
        # If the current telemetry is NOT anomalous, the dashboard
        # should not display a random specific fault classification
        # produced by the Random Forest.
        #
        # Example:
        #
        # anomaly = false
        # Random Forest = combustion_instability
        #
        # This is inconsistent for the normal operating state.
        #
        # Therefore:
        #
        # anomaly = false
        # fault = normal
        #
        # When an actual anomaly is detected, the Random Forest
        # prediction is preserved.
        # --------------------------------------------------------------

        result.fault_prediction_result = (
            self._apply_fault_consistency(
                anomaly_result=result.anomaly_result,
                fault_prediction=result.fault_prediction_result,
            )
        )

        # ==============================================================
        # 5. DEGRADATION TRACKING
        # ==============================================================

        result.degradation_result = (
            self._run_degradation(
                telemetry=telemetry,
                result=result,
            )
        )

        # ==============================================================
        # 6. RUL ESTIMATION
        # ==============================================================

        result.rul_result = (
            self._run_rul(
                telemetry=telemetry,
                result=result,
            )
        )

        # ==============================================================
        # 7. EXPLAINABILITY
        # ==============================================================

        result.explainability_result = (
            self._run_explanation(
                telemetry=telemetry,
                fault_prediction=(
                    result.fault_prediction_result
                ),
                result=result,
            )
        )

        # ==============================================================
        # 8. MAINTENANCE ADVISORY
        # ==============================================================

        result.maintenance_result = (
            self._run_maintenance(
                telemetry=telemetry,
                result=result,
            )
        )

        # ==============================================================
        # SAVE LAST RESULT
        # ==============================================================

        self.last_result = result

        return result

    # ==================================================================
    # ALIASES
    # ==================================================================

    def run(
        self,
        telemetry,
    ) -> PipelineResult:

        return self.process(
            telemetry
        )

    def execute(
        self,
        telemetry,
    ) -> PipelineResult:

        return self.process(
            telemetry
        )

    # ==================================================================
    # HEALTH
    # ==================================================================

    def process_health(
        self,
        telemetry,
    ) -> Any:
        """
        Process only health monitoring.
        """

        result = PipelineResult(
            telemetry=telemetry
        )

        health = self._run_component(
            component=self.health_monitor,
            component_name="Health Monitoring",
            telemetry=telemetry,
            methods=(
                "assess",
                "evaluate",
                "monitor",
                "process",
                "predict",
            ),
            result=result,
        )

        self._store_health_history(
            health
        )

        return health

    # ==================================================================
    # DIGITAL TWIN
    # ==================================================================

    def process_digital_twin(
        self,
        telemetry,
    ) -> Any:
        """
        Process only the Digital Twin.
        """

        result = PipelineResult(
            telemetry=telemetry
        )

        return self._run_component(
            component=self.digital_twin,
            component_name="Digital Twin",
            telemetry=telemetry,
            methods=(
                "update",
                "process",
                "simulate",
                "predict",
                "run",
                "calculate",
            ),
            result=result,
        )

    # ==================================================================
    # ANOMALY
    # ==================================================================

    def process_anomaly(
        self,
        telemetry,
    ) -> Any:
        """
        Process only anomaly detection.
        """

        result = PipelineResult(
            telemetry=telemetry
        )

        return self._run_component(
            component=self.anomaly_detector,
            component_name="Anomaly Detection",
            telemetry=telemetry,
            methods=(
                "detect",
                "predict",
                "process",
                "analyze",
                "score",
            ),
            result=result,
        )

    # ==================================================================
    # FAULT PREDICTION
    # ==================================================================

    def process_fault_prediction(
        self,
        telemetry,
    ) -> Any:
        """
        Process only fault prediction.
        """

        result = PipelineResult(
            telemetry=telemetry
        )

        prediction = self._run_component(
            component=self.fault_predictor,
            component_name="Fault Prediction",
            telemetry=telemetry,
            methods=(
                "predict",
                "process",
                "analyze",
            ),
            result=result,
        )

        return prediction

    # ==================================================================
    # DEGRADATION
    # ==================================================================

    def process_degradation(
        self,
        telemetry,
    ) -> Any:
        """
        Process health followed by degradation tracking.
        """

        result = PipelineResult(
            telemetry=telemetry
        )

        result.health_result = (
            self.process_health(
                telemetry
            )
        )

        return self._run_degradation(
            telemetry=telemetry,
            result=result,
        )

    def _run_degradation(
        self,
        telemetry,
        result,
    ):
        """
        Run degradation tracking using health history.

        DegradationTracker.assess() expects:

            Sequence[float]

        and NOT raw telemetry.
        """

        component = self.degradation_tracker

        if component is None:
            return None

        # --------------------------------------------------------------
        # Make sure at least one health value exists.
        # --------------------------------------------------------------

        if not self.health_history:

            self._store_health_history(
                result.health_result
            )

        if not self.health_history:

            result.errors.append(
                {
                    "Degradation Tracking":
                        "Health history is empty."
                }
            )

            return None

        # --------------------------------------------------------------
        # Preferred assess() interface.
        # --------------------------------------------------------------

        method = getattr(
            component,
            "assess",
            None,
        )

        if callable(method):

            try:

                return method(
                    self.health_history
                )

            except Exception as exc:

                result.errors.append(
                    {
                        "Degradation Tracking":
                            str(exc)
                    }
                )

                return None

        # --------------------------------------------------------------
        # Fallback interfaces.
        # --------------------------------------------------------------

        for method_name in (
            "track",
            "update",
            "process",
            "predict",
            "calculate",
        ):

            method = getattr(
                component,
                method_name,
                None,
            )

            if not callable(method):
                continue

            try:

                return method(
                    self.health_history
                )

            except Exception as exc:

                result.errors.append(
                    {
                        "Degradation Tracking":
                            str(exc)
                    }
                )

                return None

        return None

    # ==================================================================
    # RUL
    # ==================================================================

    def process_rul(
        self,
        telemetry,
    ) -> Any:
        """
        Process health and RUL estimation.
        """

        result = PipelineResult(
            telemetry=telemetry
        )

        result.health_result = (
            self.process_health(
                telemetry
            )
        )

        result.degradation_result = (
            self._run_degradation(
                telemetry=telemetry,
                result=result,
            )
        )

        return self._run_rul(
            telemetry=telemetry,
            result=result,
        )

    def _run_rul(
        self,
        telemetry,
        result,
    ):
        """
        Run RUL estimation using persistent health history.

        RULEstimator.assess() expects:

            Sequence[float]

        rather than raw telemetry.
        """

        component = self.rul_estimator

        if component is None:
            return None

        # --------------------------------------------------------------
        # Make sure health history exists.
        # --------------------------------------------------------------

        if not self.health_history:

            self._store_health_history(
                result.health_result
            )

        if not self.health_history:

            result.errors.append(
                {
                    "RUL Estimation":
                        "Health history is empty."
                }
            )

            return None

        # --------------------------------------------------------------
        # Preferred assess() interface.
        # --------------------------------------------------------------

        method = getattr(
            component,
            "assess",
            None,
        )

        if callable(method):

            try:

                return method(
                    self.health_history
                )

            except Exception as exc:

                result.errors.append(
                    {
                        "RUL Estimation":
                            str(exc)
                    }
                )

                return None

        # --------------------------------------------------------------
        # Fallback interfaces.
        # --------------------------------------------------------------

        for method_name in (
            "estimate",
            "predict",
            "process",
            "calculate",
        ):

            method = getattr(
                component,
                method_name,
                None,
            )

            if not callable(method):
                continue

            try:

                return method(
                    self.health_history
                )

            except Exception as exc:

                result.errors.append(
                    {
                        "RUL Estimation":
                            str(exc)
                    }
                )

                return None

        return None

    # ==================================================================
    # EXPLAINABILITY
    # ==================================================================

    def process_explainability(
        self,
        telemetry,
        fault_prediction=None,
    ):
        """
        Process explainability.
        """

        result = PipelineResult(
            telemetry=telemetry,
            fault_prediction_result=(
                fault_prediction
            ),
        )

        return self._run_explanation(
            telemetry=telemetry,
            fault_prediction=fault_prediction,
            result=result,
        )

    def _run_explanation(
        self,
        telemetry,
        fault_prediction,
        result,
    ):
        """
        Run fault explanation.
        """

        component = self.fault_explainer

        if component is None:
            return None

        # --------------------------------------------------------------
        # Extract prediction
        # --------------------------------------------------------------

        predicted_fault = (
            self._extract_value(
                fault_prediction,
                "predicted_fault",
            )
        )

        confidence = (
            self._extract_value(
                fault_prediction,
                "confidence",
            )
        )

        # --------------------------------------------------------------
        # Safe defaults
        # --------------------------------------------------------------

        if predicted_fault is None:
            predicted_fault = "normal"

        if confidence is None:
            confidence = 0.0

        try:
            confidence = float(
                confidence
            )
        except (
            TypeError,
            ValueError,
        ):
            confidence = 0.0

        # --------------------------------------------------------------
        # Primary interface
        # --------------------------------------------------------------

        method = getattr(
            component,
            "explain",
            None,
        )

        # --------------------------------------------------------------
        # Fallback
        # --------------------------------------------------------------

        if not callable(method):

            method = getattr(
                component,
                "explain_prediction",
                None,
            )

        # --------------------------------------------------------------
        # Fallback
        # --------------------------------------------------------------

        if not callable(method):

            method = getattr(
                component,
                "explain_fault",
                None,
            )

        if not callable(method):
            return None

        # --------------------------------------------------------------
        # Primary call
        # --------------------------------------------------------------

        try:

            return method(
                telemetry,
                predicted_fault,
                confidence,
            )

        except TypeError:

            # ----------------------------------------------------------
            # Compatibility fallback
            # ----------------------------------------------------------

            try:

                return method(
                    telemetry,
                    fault_prediction,
                )

            except Exception as exc:

                result.errors.append(
                    {
                        "Fault Explainability":
                            str(exc)
                    }
                )

                return None

        except Exception as exc:

            result.errors.append(
                {
                    "Fault Explainability":
                        str(exc)
                }
            )

            return None

    # ==================================================================
    # MAINTENANCE
    # ==================================================================

    def process_maintenance(
        self,
        telemetry,
        pipeline_result=None,
    ):
        """
        Process maintenance advisory.
        """

        if pipeline_result is None:

            pipeline_result = PipelineResult(
                telemetry=telemetry
            )

            pipeline_result.health_result = (
                self.process_health(
                    telemetry
                )
            )

            pipeline_result.digital_twin_result = (
                self.process_digital_twin(
                    telemetry
                )
            )

            pipeline_result.anomaly_result = (
                self.process_anomaly(
                    telemetry
                )
            )

            pipeline_result.fault_prediction_result = (
                self.process_fault_prediction(
                    telemetry
                )
            )

            # Apply anomaly/fault consistency.
            pipeline_result.fault_prediction_result = (
                self._apply_fault_consistency(
                    anomaly_result=(
                        pipeline_result.anomaly_result
                    ),
                    fault_prediction=(
                        pipeline_result.fault_prediction_result
                    ),
                )
            )

            pipeline_result.degradation_result = (
                self._run_degradation(
                    telemetry,
                    pipeline_result,
                )
            )

            pipeline_result.rul_result = (
                self._run_rul(
                    telemetry,
                    pipeline_result,
                )
            )

            pipeline_result.explainability_result = (
                self._run_explanation(
                    telemetry,
                    pipeline_result.fault_prediction_result,
                    pipeline_result,
                )
            )

        return self._run_maintenance(
            telemetry=telemetry,
            result=pipeline_result,
        )

    def _run_maintenance(
        self,
        telemetry,
        result,
    ):
        """
        Run maintenance advisory.
        """

        component = self.maintenance_advisor

        if component is None:
            return None

        # ==============================================================
        # CURRENT MAINTENANCE ADVISOR INTERFACE
        # ==============================================================

        method = getattr(
            component,
            "assess",
            None,
        )

        if callable(method):

            try:

                return method(
                    result.health_result,
                    result.anomaly_result,
                    result.fault_prediction_result,
                    result.degradation_result,
                    result.rul_result,
                    result.explainability_result,
                )

            except TypeError:

                # ------------------------------------------------------
                # Compatibility fallback
                # ------------------------------------------------------

                try:

                    return method(
                        telemetry
                    )

                except Exception as exc:

                    result.errors.append(
                        {
                            "Maintenance Advisory":
                                str(exc)
                        }
                    )

                    return None

            except Exception as exc:

                result.errors.append(
                    {
                        "Maintenance Advisory":
                            str(exc)
                    }
                )

                return None

        # ==============================================================
        # FALLBACK INTERFACES
        # ==============================================================

        for method_name in (
            "advise",
            "recommend",
            "process",
            "generate",
        ):

            method = getattr(
                component,
                method_name,
                None,
            )

            if not callable(method):
                continue

            try:

                return method(
                    result.health_result,
                    result.anomaly_result,
                    result.fault_prediction_result,
                    result.degradation_result,
                    result.rul_result,
                    result.explainability_result,
                )

            except TypeError:

                try:

                    return method(
                        telemetry
                    )

                except Exception as exc:

                    result.errors.append(
                        {
                            "Maintenance Advisory":
                                str(exc)
                        }
                    )

                    return None

            except Exception as exc:

                result.errors.append(
                    {
                        "Maintenance Advisory":
                            str(exc)
                    }
                )

                return None

        return None

    # ==================================================================
    # GENERIC COMPONENT
    # ==================================================================

    def _run_component(
        self,
        component,
        component_name,
        telemetry,
        methods,
        result,
    ):
        """
        Execute the first available component method.
        """

        if component is None:
            return None

        for method_name in methods:

            method = getattr(
                component,
                method_name,
                None,
            )

            if not callable(method):
                continue

            try:

                # The runtime anomaly detector and fault predictor
                # expose an analyze(records) interface. Their analyze
                # method expects a sequence containing telemetry, while
                # the other pipeline components expect one telemetry
                # record directly.
                if method_name == "analyze":

                    batch_result = method(
                        [telemetry]
                    )

                    # analyze() is a batch interface and returns one
                    # result per input record. Every other method in
                    # this pipeline (and every downstream consumer,
                    # such as _apply_fault_consistency and the API
                    # response) expects a single result object for a
                    # single telemetry record, so the one-item batch
                    # is unwrapped back into that single result here.
                    if (
                        isinstance(
                            batch_result,
                            (list, tuple),
                        )
                        and batch_result
                    ):

                        return batch_result[0]

                    return batch_result

                return method(
                    telemetry
                )

            except Exception as exc:

                result.errors.append(
                    {
                        component_name:
                            str(exc)
                    }
                )

                # Some components (for example the runtime Isolation
                # Forest / Random Forest models) expose a batch-only
                # predict(records) method that always raises when
                # called with a single telemetry record instead of a
                # sequence. Previously that raised exception aborted
                # the whole component immediately, even though a
                # working analyze(records) interface exists later in
                # the same methods tuple. Continue trying the
                # remaining candidate methods instead of giving up
                # after the first failure.
                continue

        return None

    # ==================================================================
    # FAULT CONSISTENCY
    # ==================================================================

    def _apply_fault_consistency(
        self,
        anomaly_result,
        fault_prediction,
    ):
        """
        Keep anomaly detection and fault prediction logically
        consistent.

        Normal state:

            anomaly = false
            fault = normal

        Anomalous state:

            anomaly = true
            fault = ML prediction
        """

        is_anomaly = self._extract_value(
            anomaly_result,
            "is_anomaly",
        )

        # --------------------------------------------------------------
        # Some anomaly implementations use "anomaly" instead.
        # --------------------------------------------------------------

        if is_anomaly is None:

            is_anomaly = self._extract_value(
                anomaly_result,
                "anomaly",
            )

        # --------------------------------------------------------------
        # Some implementations use prediction = -1.
        # --------------------------------------------------------------

        if is_anomaly is None:

            prediction = self._extract_value(
                anomaly_result,
                "prediction",
            )

            if prediction is not None:

                try:

                    is_anomaly = (
                        int(prediction) == -1
                    )

                except (
                    TypeError,
                    ValueError,
                ):

                    is_anomaly = False

        # --------------------------------------------------------------
        # Final default.
        # --------------------------------------------------------------

        is_anomaly = bool(
            is_anomaly
        )

        # --------------------------------------------------------------
        # NORMAL TELEMETRY
        # --------------------------------------------------------------

        if not is_anomaly:

            return {
                "predicted_fault":
                    "normal",

                "confidence":
                    1.0,

                "probabilities":
                    {
                        "normal": 1.0
                    },

                "reason":
                    "No anomaly detected in current telemetry.",
            }

        # --------------------------------------------------------------
        # ANOMALOUS TELEMETRY
        # --------------------------------------------------------------

        if fault_prediction is None:

            return {
                "predicted_fault":
                    "unknown",

                "confidence":
                    0.0,

                "probabilities":
                    {},

                "reason":
                    "Anomaly detected but no fault prediction was available.",
            }

        return fault_prediction

    # ==================================================================
    # HEALTH HISTORY
    # ==================================================================

    def _store_health_history(
        self,
        health_result,
    ):
        """
        Extract and store the health index.

        HealthMonitor returns HealthAssessment with:

            health_index

        The method also supports dictionaries and numeric values.
        """

        if health_result is None:
            return

        health_index = None

        # --------------------------------------------------------------
        # Numeric result
        # --------------------------------------------------------------

        if isinstance(
            health_result,
            (int, float),
        ):

            health_index = float(
                health_result
            )

        # --------------------------------------------------------------
        # Dictionary result
        # --------------------------------------------------------------

        elif isinstance(
            health_result,
            dict,
        ):

            for key in (
                "health_index",
                "health_score",
                "overall_health",
                "health",
                "score",
            ):

                value = health_result.get(
                    key
                )

                if value is None:
                    continue

                try:

                    health_index = float(
                        value
                    )

                    break

                except (
                    TypeError,
                    ValueError,
                ):

                    continue

        # --------------------------------------------------------------
        # Object result
        # --------------------------------------------------------------

        else:

            for attribute in (
                "health_index",
                "health_score",
                "overall_health",
                "health",
                "score",
            ):

                value = getattr(
                    health_result,
                    attribute,
                    None,
                )

                if value is None:
                    continue

                try:

                    health_index = float(
                        value
                    )

                    break

                except (
                    TypeError,
                    ValueError,
                ):

                    continue

        # --------------------------------------------------------------
        # Validate range
        # --------------------------------------------------------------

        if health_index is None:
            return

        health_index = max(
            0.0,
            min(
                100.0,
                health_index,
            ),
        )

        # --------------------------------------------------------------
        # Store
        # --------------------------------------------------------------

        self.health_history.append(
            health_index
        )

        # --------------------------------------------------------------
        # Keep rolling history.
        #
        # This prevents unlimited memory growth during a long
        # real-time mission.
        # --------------------------------------------------------------

        if len(
            self.health_history
        ) > 100:

            self.health_history = (
                self.health_history[-100:]
            )

    def get_health_history(
        self,
    ) -> list[float]:
        """
        Return a copy of the health history.
        """

        return list(
            self.health_history
        )

    def reset_history(
        self,
    ):
        """
        Clear health history.
        """

        self.health_history.clear()

    # ==================================================================
    # VALUE EXTRACTION
    # ==================================================================

    @staticmethod
    def _extract_value(
        value,
        key,
    ):
        """
        Extract a value from either a dictionary or an object.
        """

        if value is None:
            return None

        if isinstance(
            value,
            dict,
        ):

            return value.get(
                key
            )

        return getattr(
            value,
            key,
            None,
        )


# ======================================================================
# CONVENIENCE FUNCTION
# ======================================================================

def run_digital_twin_pipeline(
    telemetry,
    **components,
):

    pipeline = DigitalTwinPipeline(
        **components
    )

    return pipeline.process(
        telemetry
    )


# ======================================================================
# EXPORTS
# ======================================================================

__all__ = [
    "DigitalTwinPipeline",
    "PipelineResult",
    "run_digital_twin_pipeline",
]