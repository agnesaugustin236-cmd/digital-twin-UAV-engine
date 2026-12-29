from typing import Any, Dict, List, Sequence, Union

import numpy as np
from sklearn.ensemble import RandomForestClassifier

from database.schemas.telemetry_schema import EngineTelemetry


class FaultPredictor:
    """
    Random Forest based fault prediction model for the
    MALE UAV aero-piston engine Digital Twin.

    The model predicts the most probable engine fault class
    from engine telemetry.

    Supported fault classes:

    - normal
    - misfire
    - injector_abnormality
    - lubrication_issue
    - sensor_failure
    - combustion_instability
    - overheating
    - abnormal_vibration

    This is the initial supervised ML baseline.
    """

    FEATURE_NAMES = (
        "rpm",
        "cht",
        "egt",
        "oil_pressure",
        "oil_temperature",
        "fuel_flow",
        "vibration",
        "battery_voltage",
        "alternator_voltage",
        "alternator_current",
        "injection_timing",
    )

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

    def __init__(
        self,
        n_estimators: int = 200,
        random_state: int = 42,
        max_depth: int | None = 12,
    ):
        """
        Create the Random Forest fault predictor.
        """

        if n_estimators <= 0:
            raise ValueError(
                "n_estimators must be greater than zero."
            )

        if max_depth is not None and max_depth <= 0:
            raise ValueError(
                "max_depth must be greater than zero or None."
            )

        self.n_estimators = n_estimators
        self.random_state = random_state
        self.max_depth = max_depth

        self.model = RandomForestClassifier(
            n_estimators=n_estimators,
            random_state=random_state,
            max_depth=max_depth,
            class_weight="balanced",
        )

        self.is_fitted = False

    # ---------------------------------------------------------
    # Feature extraction
    # ---------------------------------------------------------

    def _get_value(
        self,
        record: Union[
            EngineTelemetry,
            Dict[str, Any],
        ],
        feature_name: str,
    ) -> float:
        """
        Extract one numerical feature from telemetry.
        """

        if isinstance(record, EngineTelemetry):
            value = getattr(
                record,
                feature_name,
            )

        elif isinstance(record, dict):
            value = record.get(
                feature_name
            )

        else:
            raise TypeError(
                "Each telemetry record must be an "
                "EngineTelemetry instance or dictionary."
            )

        if value is None:
            return 0.0

        try:
            return float(value)

        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"Feature '{feature_name}' must contain "
                "a numeric value."
            ) from exc

    def extract_features(
        self,
        record: Union[
            EngineTelemetry,
            Dict[str, Any],
        ],
    ) -> List[float]:
        """
        Convert one telemetry record into a numerical
        feature vector.
        """

        return [
            self._get_value(
                record,
                feature_name,
            )
            for feature_name in self.FEATURE_NAMES
        ]

    def transform(
        self,
        records: Sequence[
            Union[
                EngineTelemetry,
                Dict[str, Any],
            ]
        ],
    ) -> np.ndarray:
        """
        Convert telemetry records into an ML feature matrix.
        """

        if not records:
            raise ValueError(
                "At least one telemetry record is required."
            )

        features = [
            self.extract_features(record)
            for record in records
        ]

        return np.asarray(
            features,
            dtype=float,
        )

    # ---------------------------------------------------------
    # Training
    # ---------------------------------------------------------

    def fit(
        self,
        records: Sequence[
            Union[
                EngineTelemetry,
                Dict[str, Any],
            ]
        ],
        labels: Sequence[str],
    ) -> "FaultPredictor":
        """
        Train the Random Forest fault classifier.

        Parameters
        ----------
        records:
            Engine telemetry records.

        labels:
            Fault class corresponding to every record.
        """

        if not records:
            raise ValueError(
                "At least one telemetry record is required."
            )

        if len(records) != len(labels):
            raise ValueError(
                "The number of telemetry records must match "
                "the number of labels."
            )

        invalid_labels = [
            label
            for label in labels
            if label not in self.FAULT_CLASSES
        ]

        if invalid_labels:
            raise ValueError(
                "Unsupported fault class detected: "
                f"{invalid_labels[0]}"
            )

        if len(set(labels)) < 2:
            raise ValueError(
                "Training requires at least two different "
                "fault classes."
            )

        features = self.transform(
            records
        )

        self.model.fit(
            features,
            labels,
        )

        self.is_fitted = True

        return self

    # ---------------------------------------------------------
    # Fitted-state validation
    # ---------------------------------------------------------

    def _check_fitted(self) -> None:
        """
        Ensure the model has been trained.
        """

        if not self.is_fitted:
            raise RuntimeError(
                "The fault predictor has not been fitted. "
                "Call fit() before prediction."
            )

    # ---------------------------------------------------------
    # Prediction
    # ---------------------------------------------------------

    def predict(
        self,
        records: Sequence[
            Union[
                EngineTelemetry,
                Dict[str, Any],
            ]
        ],
    ) -> np.ndarray:
        """
        Predict the fault class for each telemetry record.
        """

        self._check_fitted()

        features = self.transform(
            records
        )

        return self.model.predict(
            features
        )

    def predict_single(
        self,
        record: Union[
            EngineTelemetry,
            Dict[str, Any],
        ],
    ) -> str:
        """
        Predict one engine fault class.
        """

        prediction = self.predict(
            [record]
        )

        return str(
            prediction[0]
        )

    # ---------------------------------------------------------
    # Probability prediction
    # ---------------------------------------------------------

    def predict_probabilities(
        self,
        records: Sequence[
            Union[
                EngineTelemetry,
                Dict[str, Any],
            ]
        ],
    ) -> np.ndarray:
        """
        Return probability distribution across fault classes.
        """

        self._check_fitted()

        features = self.transform(
            records
        )

        probabilities = self.model.predict_proba(
            features
        )

        return probabilities

    # ---------------------------------------------------------
    # Detailed analysis
    # ---------------------------------------------------------

    def analyze(
        self,
        records: Sequence[
            Union[
                EngineTelemetry,
                Dict[str, Any],
            ]
        ],
    ) -> List[Dict[str, Any]]:
        """
        Return detailed fault-prediction results.

        Each result contains:

        - predicted_fault
        - confidence
        - fault_probabilities
        """

        self._check_fitted()

        predictions = self.predict(
            records
        )

        probabilities = self.predict_probabilities(
            records
        )

        classes = list(
            self.model.classes_
        )

        results: List[Dict[str, Any]] = []

        for index in range(
            len(records)
        ):
            row_probabilities = probabilities[index]

            probability_map = {
                str(classes[class_index]):
                float(row_probabilities[class_index])
                for class_index in range(
                    len(classes)
                )
            }

            confidence = float(
                np.max(
                    row_probabilities
                )
            )

            results.append(
                {
                    "predicted_fault": str(
                        predictions[index]
                    ),
                    "confidence": confidence,
                    "fault_probabilities": probability_map,
                }
            )

        return results

    # ---------------------------------------------------------
    # Feature importance
    # ---------------------------------------------------------

    def feature_importance(self) -> Dict[str, float]:
        """
        Return Random Forest feature importance values.

        These values indicate the relative contribution of
        telemetry features to the trained classifier.
        """

        self._check_fitted()

        importances = self.model.feature_importances_

        return {
            self.FEATURE_NAMES[index]:
            float(importances[index])
            for index in range(
                len(self.FEATURE_NAMES)
            )
        }

    # ---------------------------------------------------------
    # Model information
    # ---------------------------------------------------------

    def get_model_info(self) -> Dict[str, Any]:
        """
        Return information about the configured model.
        """

        return {
            "model": "RandomForestClassifier",
            "n_estimators": self.n_estimators,
            "random_state": self.random_state,
            "max_depth": self.max_depth,
            "feature_names": list(
                self.FEATURE_NAMES
            ),
            "fault_classes": list(
                self.FAULT_CLASSES
            ),
            "is_fitted": self.is_fitted,
        }