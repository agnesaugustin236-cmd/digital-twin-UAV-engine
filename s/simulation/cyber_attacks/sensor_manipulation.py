"""
Sensor Manipulation Attack Simulation.

Provides controlled simulation of sensor-level cyber attacks,
including direct manipulation, scaling, bias, gradual drift,
sudden spikes, and stuck sensors.
"""

from copy import deepcopy


class SensorManipulation:
    """Simulate manipulation of individual engine sensors."""

    SUPPORTED_SENSORS = {
        "rpm",
        "cht",
        "oil_pressure",
        "egt",
        "vibration",
        "fuel_flow",
        "coolant_temperature",
        "oil_temperature",
        "battery_voltage",
        "alternator_voltage",
        "alternator_current",
        "injection_timing",
    }

    def __init__(self):
        """
        Initialize sensor manipulation state.

        Stuck sensors and gradual drift require state to be maintained
        across consecutive telemetry samples.
        """

        self._stuck_values = {}
        self._drift_offsets = {}

    def _validate_telemetry(self, telemetry: dict) -> None:
        if not isinstance(telemetry, dict):
            raise TypeError("telemetry must be a dictionary")

    def _validate_sensor(self, telemetry: dict, sensor: str) -> None:
        if sensor not in self.SUPPORTED_SENSORS:
            raise ValueError(
                f"Unsupported sensor '{sensor}'. "
                f"Supported sensors: {sorted(self.SUPPORTED_SENSORS)}"
            )

        if sensor not in telemetry:
            raise ValueError(
                f"Sensor '{sensor}' does not exist in telemetry"
            )

    def _validate_numeric_sensor(self, telemetry: dict, sensor: str) -> None:
        self._validate_sensor(telemetry, sensor)

        if not isinstance(telemetry[sensor], (int, float)):
            raise TypeError(
                f"Sensor '{sensor}' must contain a numeric value"
            )

    @staticmethod
    def _mark_attack(
        attacked: dict,
        sensor: str,
        original_value,
        attack_type: str,
    ) -> dict:
        """Add cyber-attack metadata to modified telemetry."""

        attacked["_cyber_attack"] = True
        attacked["_attack_type"] = attack_type
        attacked["_target_sensor"] = sensor
        attacked["_original_value"] = original_value

        return attacked

    def manipulate(
        self,
        telemetry: dict,
        sensor: str,
        value,
    ) -> dict:
        """Replace a sensor reading with an attacker-controlled value."""

        self._validate_telemetry(telemetry)
        self._validate_sensor(telemetry, sensor)

        attacked = deepcopy(telemetry)

        original_value = attacked[sensor]
        attacked[sensor] = value

        return self._mark_attack(
            attacked,
            sensor,
            original_value,
            "sensor_manipulation",
        )

    def scale(
        self,
        telemetry: dict,
        sensor: str,
        factor: float,
    ) -> dict:
        """Multiply a sensor reading by a specified factor."""

        self._validate_telemetry(telemetry)
        self._validate_numeric_sensor(telemetry, sensor)

        if not isinstance(factor, (int, float)):
            raise TypeError("factor must be numeric")

        attacked = deepcopy(telemetry)

        original_value = attacked[sensor]
        attacked[sensor] = original_value * factor

        return self._mark_attack(
            attacked,
            sensor,
            original_value,
            "sensor_manipulation",
        )

    def bias(
        self,
        telemetry: dict,
        sensor: str,
        offset: float,
    ) -> dict:
        """Add a fixed bias to a sensor reading."""

        self._validate_telemetry(telemetry)
        self._validate_numeric_sensor(telemetry, sensor)

        if not isinstance(offset, (int, float)):
            raise TypeError("offset must be numeric")

        attacked = deepcopy(telemetry)

        original_value = attacked[sensor]
        attacked[sensor] = original_value + offset

        return self._mark_attack(
            attacked,
            sensor,
            original_value,
            "sensor_bias",
        )

    def drift(
        self,
        telemetry: dict,
        sensor: str,
        drift_per_sample: float,
    ) -> dict:
        """
        Apply gradual cumulative sensor drift.

        Each call represents the next telemetry sample.

        Example:
            drift_per_sample = 2

        Sample 1:
            original + 2

        Sample 2:
            original + 4

        Sample 3:
            original + 6
        """

        self._validate_telemetry(telemetry)
        self._validate_numeric_sensor(telemetry, sensor)

        if not isinstance(drift_per_sample, (int, float)):
            raise TypeError("drift_per_sample must be numeric")

        key = sensor

        current_offset = self._drift_offsets.get(key, 0.0)
        current_offset += float(drift_per_sample)

        self._drift_offsets[key] = current_offset

        attacked = deepcopy(telemetry)

        original_value = attacked[sensor]
        attacked[sensor] = original_value + current_offset

        return self._mark_attack(
            attacked,
            sensor,
            original_value,
            "sensor_drift",
        )

    def spike(
        self,
        telemetry: dict,
        sensor: str,
        magnitude: float,
        direction: int = 1,
    ) -> dict:
        """
        Apply a sudden sensor spike.

        magnitude:
            Absolute amount added to the current reading.

        direction:
            1  -> positive spike
            -1 -> negative spike
        """

        self._validate_telemetry(telemetry)
        self._validate_numeric_sensor(telemetry, sensor)

        if not isinstance(magnitude, (int, float)):
            raise TypeError("magnitude must be numeric")

        if direction not in (-1, 1):
            raise ValueError("direction must be either 1 or -1")

        attacked = deepcopy(telemetry)

        original_value = attacked[sensor]

        attacked[sensor] = (
            original_value + (abs(float(magnitude)) * direction)
        )

        return self._mark_attack(
            attacked,
            sensor,
            original_value,
            "sensor_spike",
        )

    def stuck(
        self,
        telemetry: dict,
        sensor: str,
    ) -> dict:
        """
        Freeze a sensor at its first observed value.

        Subsequent calls for the same sensor return the original
        stored value even when the real telemetry value changes.
        """

        self._validate_telemetry(telemetry)
        self._validate_numeric_sensor(telemetry, sensor)

        if sensor not in self._stuck_values:
            self._stuck_values[sensor] = telemetry[sensor]

        attacked = deepcopy(telemetry)

        original_value = attacked[sensor]
        attacked[sensor] = self._stuck_values[sensor]

        return self._mark_attack(
            attacked,
            sensor,
            original_value,
            "sensor_stuck",
        )

    def reset(self) -> None:
        """
        Reset all stateful sensor attacks.

        This clears gradual drift accumulation and stored stuck
        sensor values.
        """

        self._stuck_values.clear()
        self._drift_offsets.clear()		