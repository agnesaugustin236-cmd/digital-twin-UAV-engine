"""
Cyber Attack Scenarios

Predefined cyberattack scenarios for the MALE UAV
engine Digital Twin.
"""

from copy import deepcopy

from .false_data_injection import FalseDataInjection
from .sensor_manipulation import SensorManipulation


class AttackScenarios:
    """Collection of predefined cyberattack scenarios."""

    def __init__(self):
        self.false_injection = FalseDataInjection()
        self.sensor_manipulation = SensorManipulation()

    def healthy(self, telemetry: dict) -> dict:
        """Return unchanged telemetry marked as healthy."""

        result = deepcopy(telemetry)

        result["_cyber_attack"] = False
        result["_attack_type"] = "none"

        return result

    def false_data_injection(
        self,
        telemetry: dict,
        intensity: float = 1.0,
    ) -> dict:
        """Simulate a multi-parameter false-data injection."""

        return self.false_injection.inject(
            telemetry=telemetry,
            intensity=intensity,
        )

    def oil_pressure_manipulation(
        self,
        telemetry: dict,
        factor: float = 0.50,
    ) -> dict:
        """Manipulate oil-pressure telemetry."""

        return self.sensor_manipulation.scale(
            telemetry=telemetry,
            sensor="oil_pressure",
            factor=factor,
        )

    def rpm_manipulation(
        self,
        telemetry: dict,
        factor: float = 0.80,
    ) -> dict:
        """Manipulate RPM telemetry."""

        return self.sensor_manipulation.scale(
            telemetry=telemetry,
            sensor="rpm",
            factor=factor,
        )

    def egt_manipulation(
        self,
        telemetry: dict,
        factor: float = 1.20,
    ) -> dict:
        """Manipulate EGT telemetry."""

        return self.sensor_manipulation.scale(
            telemetry=telemetry,
            sensor="egt",
            factor=factor,
        )

    def vibration_manipulation(
        self,
        telemetry: dict,
        factor: float = 1.80,
    ) -> dict:
        """Manipulate vibration telemetry."""

        return self.sensor_manipulation.scale(
            telemetry=telemetry,
            sensor="vibration",
            factor=factor,
        )

    def combined_attack(self, telemetry: dict) -> dict:
        """
        Simulate a coordinated false-data injection attack.

        This represents the demonstration scenario where several
        telemetry parameters are manipulated simultaneously.
        """

        modifications = {}

        if "rpm" in telemetry:
            modifications["rpm"] = telemetry["rpm"] * 0.80

        if "oil_pressure" in telemetry:
            modifications["oil_pressure"] = telemetry["oil_pressure"] * 0.50

        if "egt" in telemetry:
            modifications["egt"] = telemetry["egt"] * 1.20

        if "vibration" in telemetry:
            modifications["vibration"] = telemetry["vibration"] * 1.80

        return self.false_injection.inject(
            telemetry=telemetry,
            modifications=modifications,
            intensity=1.0,
        )


def create_attack_scenarios() -> AttackScenarios:
    """Create an attack-scenario manager."""

    return AttackScenarios()        