from typing import Any, Dict, List, Sequence, Union

import numpy as np
from sklearn.ensemble import IsolationForest

from database.schemas.telemetry_schema import EngineTelemetry


class IsolationForestDetector:
    """
    Isolation Forest based anomaly detector for aero-piston
    engine telemetry.

    This module provides the first AI/ML anomaly-detection
    baseline for the Digital Twin.

    The model learns normal engine behaviour and identifies
    telemetry observations that differ significantly from
    that learned behaviour.

    Output convention:

        1  -> Normal
       -1  -> Anomaly

    The detector works with EngineTelemetry objects and also
    supports dictionary-based records for future dataset
    processing.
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

    def __init__(
        self,
        contamination: float = 0.05,
        random_state: int = 42,
        n_estimators: int = 200,
    ):
        """
        Create an Isolation Forest detector.

        Parameters
        ----------
        contamination:
            Expected proportion of anomalies in the training data.

        random_state:
            Random seed for reproducible results.

        n_estimators:
            Number of trees used by the Isolation Forest.
        """

        if not 0 < contamination < 0.5:
            raise ValueError(
                "contamination must be greater than 0 "
                "and less than 0.5."
            )

        if n_estimators <= 0:
            raise ValueError(
                "n_estimators must be greater than zero."
            )

        self.contamination = contamination
        self.random_state = random_state
        self.n_estimators = n_estimators

        self.model = IsolationForest(
            n_estimators=n_estimators,
            contamination=contamination,
            random_state=random_state,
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
        Extract one feature from an EngineTelemetry object
        or dictionary.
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
                f"a numeric value."
            ) from exc

    def extract_features(
        self,
        record: Union[
            EngineTelemetry,
            Dict[str, Any],
        ],
    ) -> List[float]:
        """
        Convert one telemetry record into the numerical
        feature vector used by the ML model.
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
    ) -> "IsolationForestDetector":
        """
        Train the Isolation Forest using telemetry records
        representing normal engine behaviour.
        """

        features = self.transform(
            records
        )

        if len(features) < 2:
            raise ValueError(
                "At least two telemetry records are required "
                "to train the anomaly detector."
            )

        self.model.fit(
            features
        )

        self.is_fitted = True

        return self

    # ---------------------------------------------------------
    # Prediction
    # ---------------------------------------------------------

    def _check_fitted(self) -> None:
        """
        Ensure the model has been trained before prediction.
        """

        if not self.is_fitted:
            raise RuntimeError(
                "The anomaly detector has not been fitted. "
                "Call fit() before prediction."
            )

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
        Predict whether telemetry records are normal or anomalous.

        Returns:
            1  -> normal
           -1  -> anomaly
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
    ) -> int:
        """
        Predict one telemetry record.
        """

        prediction = self.predict(
            [record]
        )

        return int(
            prediction[0]
        )

    # ---------------------------------------------------------
    # Anomaly score
    # ---------------------------------------------------------

    def anomaly_scores(
        self,
        records: Sequence[
            Union[
                EngineTelemetry,
                Dict[str, Any],
            ]
        ],
    ) -> np.ndarray:
        """
        Calculate anomaly scores.

        Isolation Forest's decision_function produces larger
        values for observations considered more normal.

        We invert the value so that:

            higher score = more anomalous
        """

        self._check_fitted()

        features = self.transform(
            records
        )

        return -self.model.decision_function(
            features
        )

    # ---------------------------------------------------------
    # Detailed results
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
        Return detailed anomaly-analysis results.

        Each result contains:

        - prediction
        - anomaly flag
        - anomaly score
        """

        predictions = self.predict(
            records
        )

        scores = self.anomaly_scores(
            records
        )

        results: List[Dict[str, Any]] = []

        for index in range(
            len(records)
        ):
            prediction = int(
                predictions[index]
            )

            results.append(
                {
                    "prediction": prediction,
                    "is_anomaly": prediction == -1,
                    "anomaly_score": float(
                        scores[index]
                    ),
                }
            )

        return results

    # ---------------------------------------------------------
    # Model information
    # ---------------------------------------------------------

    def get_model_info(self) -> Dict[str, Any]:
        """
        Return information about the configured model.
        """

        return {
            "model": "IsolationForest",
            "contamination": self.contamination,
            "n_estimators": self.n_estimators,
            "random_state": self.random_state,
            "feature_names": list(
                self.FEATURE_NAMES
            ),
            "is_fitted": self.is_fitted,
        }