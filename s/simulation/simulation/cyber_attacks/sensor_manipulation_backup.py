"""
Sensor Manipulation Attack Simulation.
"""

from copy import deepcopy


class SensorManipulation:
    """Simulate manipulation of individual engine sensors."""

    SUPPORTED_SENSORS = {
        "rpm",
        "oil_pressure",
        "egt",
        "vibration",
        "fuel_flow",
        "coolant_temperature",
        "oil_temperature",
    }

    def manipulate(
        self,
        telemetry: dict,
        sensor: str,
        value,
    ) -> dict:
        """Replace a sensor reading with an attacker-controlled value."""

        if not isinstance(telemetry, dict):
            raise TypeError("telemetry must be a dictionary")

        if sensor not in telemetry:
            raise ValueError(
                f"Sensor '{sensor}' does not exist in telemetry"
            )

        attacked = deepcopy(telemetry)

        original_value = attacked[sensor]

        attacked[sensor] = value

        attacked["_cyber_attack"] = True
        attacked["_attack_type"] = "sensor_manipulation"
        attacked["_target_sensor"] = sensor
        attacked["_original_value"] = original_value

        return attacked

    def scale(
        self,
        telemetry: dict,
        sensor: str,
        factor: float,
    ) -> dict:
        """Multiply a sensor reading by a specified factor."""

        if not isinstance(telemetry, dict):
            raise TypeError("telemetry must be a dictionary")

        if sensor not in telemetry:
            raise ValueError(
                f"Sensor '{sensor}' does not exist in telemetry"
            )

        if not isinstance(telemetry[sensor], (int, float)):
            raise TypeError(
                f"Sensor '{sensor}' must contain a numeric value"
            )

        attacked = deepcopy(telemetry)

        original_value = attacked[sensor]

        attacked[sensor] = original_value * factor

        attacked["_cyber_attack"] = True
        attacked["_attack_type"] = "sensor_manipulation"
        attacked["_target_sensor"] = sensor
        attacked["_original_value"] = original_value

        return attacked

    def bias(
        self,
        telemetry: dict,
        sensor: str,
        offset: float,
    ) -> dict:
        """Add a fixed bias to a sensor reading."""

        if not isinstance(telemetry, dict):
            raise TypeError("telemetry must be a dictionary")

        if sensor not in telemetry:
            raise ValueError(
                f"Sensor '{sensor}' does not exist in telemetry"
            )

        if not isinstance(telemetry[sensor], (int, float)):
            raise TypeError(
                f"Sensor '{sensor}' must contain a numeric value"
            )

        attacked = deepcopy(telemetry)

        original_value = attacked[sensor]

        attacked[sensor] = original_value + offset

        attacked["_cyber_attack"] = True
        attacked["_attack_type"] = "sensor_bias"
        attacked["_target_sensor"] = sensor
        attacked["_original_value"] = original_value

        return attacked