"""
False Data Injection Attack Simulation.
"""

from copy import deepcopy


class FalseDataInjection:
    """Simulate false-data injection attacks."""

    def __init__(self, seed=None):
        self.seed = seed

    def inject(
        self,
        telemetry: dict,
        modifications: dict | None = None,
        intensity: float = 1.0,
    ) -> dict:
        """Inject manipulated values into telemetry."""

        if not isinstance(telemetry, dict):
            raise TypeError("telemetry must be a dictionary")

        if not 0 <= intensity <= 1:
            raise ValueError("intensity must be between 0 and 1")

        attacked = deepcopy(telemetry)

        if modifications is None:
            modifications = self.default_attack_values(attacked)

        for field, target_value in modifications.items():

            if field not in attacked:
                continue

            original_value = attacked[field]

            if (
                isinstance(original_value, (int, float))
                and isinstance(target_value, (int, float))
            ):
                attacked[field] = (
                    original_value
                    + (target_value - original_value) * intensity
                )
            else:
                attacked[field] = target_value

        attacked["_cyber_attack"] = True
        attacked["_attack_type"] = "false_data_injection"

        return attacked

    @staticmethod
    def default_attack_values(telemetry: dict) -> dict:
        """Generate default manipulated values."""

        modifications = {}

        if "rpm" in telemetry:
            modifications["rpm"] = telemetry["rpm"] * 0.80

        if "oil_pressure" in telemetry:
            modifications["oil_pressure"] = telemetry["oil_pressure"] * 0.50

        if "egt" in telemetry:
            modifications["egt"] = telemetry["egt"] * 1.20

        if "vibration" in telemetry:
            modifications["vibration"] = telemetry["vibration"] * 1.80

        return modifications


def inject_false_data(
    telemetry: dict,
    modifications: dict | None = None,
    intensity: float = 1.0,
) -> dict:
    """Convenience function for false-data injection."""

    injector = FalseDataInjection()

    return injector.inject(
        telemetry=telemetry,
        modifications=modifications,
        intensity=intensity,
    )