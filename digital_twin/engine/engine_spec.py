from dataclasses import dataclass, field
from typing import Dict


@dataclass(frozen=True)
class EngineSpecification:
    """
    Configurable software specification for the prototype
    aero-piston engine used by the Digital Twin.

    IMPORTANT:
    These values are prototype configuration values.
    They are NOT claimed to be official MALE-UAV engine limits.
    """

    engine_type: str = "Aero-Piston Prototype Engine"

    # ---------------------------------------------------------
    # Engine operating range
    # ---------------------------------------------------------

    idle_rpm: float = 1800.0
    normal_rpm_min: float = 2500.0
    normal_rpm_max: float = 5000.0
    maximum_rpm: float = 5500.0

    # ---------------------------------------------------------
    # Cylinder Head Temperature (CHT)
    # ---------------------------------------------------------

    cht_normal_min: float = 90.0
    cht_normal_max: float = 180.0
    cht_warning: float = 190.0
    cht_critical: float = 210.0

    # ---------------------------------------------------------
    # Exhaust Gas Temperature (EGT)
    # ---------------------------------------------------------

    egt_normal_min: float = 400.0
    egt_normal_max: float = 750.0
    egt_warning: float = 800.0
    egt_critical: float = 850.0

    # ---------------------------------------------------------
    # Oil pressure
    # ---------------------------------------------------------

    oil_pressure_normal_min: float = 30.0
    oil_pressure_normal_max: float = 70.0
    oil_pressure_warning_low: float = 25.0
    oil_pressure_critical_low: float = 15.0

    # ---------------------------------------------------------
    # Oil temperature
    # ---------------------------------------------------------

    oil_temperature_normal_min: float = 70.0
    oil_temperature_normal_max: float = 110.0
    oil_temperature_warning: float = 120.0
    oil_temperature_critical: float = 130.0

    # ---------------------------------------------------------
    # Fuel flow
    # ---------------------------------------------------------

    fuel_flow_normal_min: float = 5.0
    fuel_flow_normal_max: float = 30.0

    # ---------------------------------------------------------
    # Vibration
    # ---------------------------------------------------------

    vibration_normal_max: float = 0.8
    vibration_warning: float = 1.2
    vibration_critical: float = 1.8

    # ---------------------------------------------------------
    # Electrical system
    # ---------------------------------------------------------

    battery_voltage_normal_min: float = 22.0
    battery_voltage_normal_max: float = 26.0

    alternator_voltage_normal_min: float = 26.0
    alternator_voltage_normal_max: float = 30.0

    alternator_current_normal_min: float = 5.0
    alternator_current_normal_max: float = 20.0

    # ---------------------------------------------------------
    # Injection timing
    # ---------------------------------------------------------

    injection_timing_normal_min: float = 15.0
    injection_timing_normal_max: float = 25.0

    # ---------------------------------------------------------
    # Environmental configuration
    # ---------------------------------------------------------

    ambient_temperature_normal_min: float = 15.0
    ambient_temperature_normal_max: float = 35.0

    maximum_simulation_altitude: float = 10000.0

    # ---------------------------------------------------------
    # Throttle
    # ---------------------------------------------------------

    throttle_min: float = 0.0
    throttle_max: float = 100.0

    # ---------------------------------------------------------
    # Mission configuration
    # ---------------------------------------------------------

    default_mission_duration_seconds: int = 3600

    # ---------------------------------------------------------
    # Fault/degradation names
    # ---------------------------------------------------------

    supported_conditions: tuple = field(
        default_factory=lambda: (
            "normal",
            "misfire",
            "injector_abnormality",
            "coding_degradation",
            "lubrication_issue",
            "sensor_drift",
            "sensor_failure",
            "combustion_instability",
            "overheating",
            "abnormal_vibration",
        )
    )

    def get_parameter_ranges(self) -> Dict[str, Dict[str, float]]:
        """
        Return configured prototype ranges for the main
        engine telemetry parameters.
        """

        return {
            "rpm": {
                "min": self.normal_rpm_min,
                "max": self.normal_rpm_max,
            },
            "cht": {
                "min": self.cht_normal_min,
                "max": self.cht_normal_max,
            },
            "egt": {
                "min": self.egt_normal_min,
                "max": self.egt_normal_max,
            },
            "oil_pressure": {
                "min": self.oil_pressure_normal_min,
                "max": self.oil_pressure_normal_max,
            },
            "oil_temperature": {
                "min": self.oil_temperature_normal_min,
                "max": self.oil_temperature_normal_max,
            },
            "fuel_flow": {
                "min": self.fuel_flow_normal_min,
                "max": self.fuel_flow_normal_max,
            },
            "vibration": {
                "min": 0.0,
                "max": self.vibration_normal_max,
            },
            "battery_voltage": {
                "min": self.battery_voltage_normal_min,
                "max": self.battery_voltage_normal_max,
            },
            "alternator_voltage": {
                "min": self.alternator_voltage_normal_min,
                "max": self.alternator_voltage_normal_max,
            },
            "alternator_current": {
                "min": self.alternator_current_normal_min,
                "max": self.alternator_current_normal_max,
            },
            "injection_timing": {
                "min": self.injection_timing_normal_min,
                "max": self.injection_timing_normal_max,
            },
        }

    def is_supported_condition(self, condition: str) -> bool:
        """
        Check whether a requested simulation/fault condition
        is supported by the prototype configuration.
        """

        return condition.lower() in self.supported_conditions