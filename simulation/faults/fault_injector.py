from typing import Optional

import numpy as np

from database.schemas.telemetry_schema import EngineTelemetry


class FaultInjector:
    """
    Applies controlled synthetic fault and degradation patterns
    to EngineTelemetry records.

    The purpose of this component is to create prototype training,
    validation, simulation, and demonstration data for the
    MALE UAV Digital Twin.

    IMPORTANT:
    These fault effects are software simulation assumptions.
    They are not claimed to represent measured behaviour of a
    specific real aero-piston engine.
    """

    # =========================================================
    # SUPPORTED FAULTS
    # =========================================================

    SUPPORTED_FAULTS = (
        # Normal operation
        "normal",

        # Existing engine faults
        "misfire",
        "injector_abnormality",
        "coding_degradation",
        "lubrication_issue",
        "combustion_instability",
        "overheating",
        "abnormal_vibration",

        # Explicit project fault names
        "low_oil_pressure",
        "high_vibration",
        "injection_timing_fault",

        # Sensor integrity conditions
        "sensor_drift",
        "sensor_spike",
        "stuck_sensor",
        "sensor_failure",
    )

    # =========================================================
    # CONSTRUCTOR
    # =========================================================

    def __init__(
        self,
        seed: Optional[int] = 42,
    ):
        self.random_generator = np.random.default_rng(
            seed
        )

    # =========================================================
    # VALIDATION
    # =========================================================

    def _validate_fault(
        self,
        fault_type: str,
    ) -> str:
        """
        Validate and normalize the requested fault name.
        """

        if not isinstance(
            fault_type,
            str,
        ):
            raise TypeError(
                "fault_type must be a string."
            )

        normalized_fault = (
            fault_type
            .strip()
            .lower()
            .replace(
                " ",
                "_",
            )
            .replace(
                "-",
                "_",
            )
        )

        # -----------------------------------------------------
        # User-friendly aliases
        # -----------------------------------------------------

        aliases = {

            "injector_issue":
                "injector_abnormality",

            "injector_fault":
                "injector_abnormality",

            "low_oil":
                "low_oil_pressure",

            "oil_pressure_low":
                "low_oil_pressure",

            "vibration_high":
                "high_vibration",

            "timing_fault":
                "injection_timing_fault",

            "injection_fault":
                "injection_timing_fault",

            "spike":
                "sensor_spike",

            "stuck":
                "stuck_sensor",

            "sensor_stuck":
                "stuck_sensor",
        }

        normalized_fault = aliases.get(
            normalized_fault,
            normalized_fault,
        )

        if (
            normalized_fault
            not in self.SUPPORTED_FAULTS
        ):
            raise ValueError(
                f"Unsupported fault type: "
                f"{fault_type}. "
                f"Supported faults: "
                f"{', '.join(self.SUPPORTED_FAULTS)}"
            )

        return normalized_fault

    # =========================================================
    # SEVERITY VALIDATION
    # =========================================================

    def _validate_severity(
        self,
        severity: float,
    ) -> float:
        """
        Validate fault severity.

        0.0 = no fault effect
        1.0 = maximum configured synthetic effect
        """

        if not 0.0 <= severity <= 1.0:
            raise ValueError(
                "Severity must be between "
                "0.0 and 1.0."
            )

        return float(severity)

    # =========================================================
    # BOUNDING
    # =========================================================

    def _bounded(
        self,
        value: float,
        minimum: float,
        maximum: float,
    ) -> float:
        """
        Keep a value within a specified range.
        """

        return float(
            np.clip(
                value,
                minimum,
                maximum,
            )
        )

    # =========================================================
    # MAIN FAULT INJECTION
    # =========================================================

    def inject(
        self,
        telemetry: EngineTelemetry,
        fault_type: str,
        severity: float = 1.0,
        fault_progress: float = 1.0,
    ) -> EngineTelemetry:
        """
        Apply a synthetic fault to one telemetry record.

        Parameters
        ----------
        telemetry:
            Existing normal engine telemetry.

        fault_type:
            Name of the synthetic fault.

        severity:
            Fault intensity from 0.0 to 1.0.

        fault_progress:
            Fault progression from 0.0 to 1.0.

        Returns
        -------
        EngineTelemetry
            Modified telemetry record.
        """

        # -----------------------------------------------------
        # Validate input
        # -----------------------------------------------------

        if not isinstance(
            telemetry,
            EngineTelemetry,
        ):
            raise TypeError(
                "telemetry must be an "
                "EngineTelemetry instance."
            )

        normalized_fault = (
            self._validate_fault(
                fault_type
            )
        )

        severity = (
            self._validate_severity(
                severity
            )
        )

        fault_progress = (
            self._validate_severity(
                fault_progress
            )
        )

        # Combined effect.
        #
        # Example:
        # severity = 0.8
        # progress = 0.5
        # effect = 0.4

        effect = (
            severity
            * fault_progress
        )

        # =====================================================
        # NORMAL
        # =====================================================

        if normalized_fault == "normal":

            return telemetry.model_copy(
                update={
                    "operating_condition":
                        "normal",

                    "fault_label":
                        None,
                }
            )

        # =====================================================
        # ORIGINAL TELEMETRY VALUES
        # =====================================================

        rpm = float(
            telemetry.rpm
        )

        cht = float(
            telemetry.cht
        )

        egt = float(
            telemetry.egt
        )

        oil_pressure = float(
            telemetry.oil_pressure
        )

        oil_temperature = float(
            telemetry.oil_temperature
        )

        fuel_flow = float(
            telemetry.fuel_flow
        )

        vibration = float(
            telemetry.vibration
        )

        battery_voltage = (
            float(
                telemetry.battery_voltage
            )
            if telemetry.battery_voltage
            is not None
            else None
        )

        alternator_voltage = (
            float(
                telemetry.alternator_voltage
            )
            if telemetry.alternator_voltage
            is not None
            else None
        )

        alternator_current = (
            float(
                telemetry.alternator_current
            )
            if telemetry.alternator_current
            is not None
            else None
        )

        injection_timing = float(
            telemetry.injection_timing
        )

        # =====================================================
        # MISFIRE
        # =====================================================

        if normalized_fault == "misfire":

            rpm *= (
                1.0
                - (
                    0.12
                    * effect
                )
            )

            egt *= (
                1.0
                - (
                    0.08
                    * effect
                )
            )

            vibration += (
                0.40
                * effect
            )

            injection_timing += (
                self.random_generator.normal(
                    0.0,
                    0.30 * effect,
                )
            )

        # =====================================================
        # INJECTOR ABNORMALITY
        # =====================================================

        elif (
            normalized_fault
            == "injector_abnormality"
        ):

            fuel_flow *= (
                1.0
                + (
                    0.18
                    * effect
                )
            )

            egt += (
                70.0
                * effect
            )

            vibration += (
                0.25
                * effect
            )

            injection_timing += (
                3.0
                * effect
            )

            rpm *= (
                1.0
                - (
                    0.04
                    * effect
                )
            )

        # =====================================================
        # CODING DEGRADATION
        # =====================================================

        elif (
            normalized_fault
            == "coding_degradation"
        ):

            injection_timing += (
                4.0
                * effect
            )

            rpm *= (
                1.0
                - (
                    0.05
                    * effect
                )
            )

            vibration += (
                0.15
                * effect
            )

        # =====================================================
        # LUBRICATION ISSUE
        # =====================================================

        elif (
            normalized_fault
            == "lubrication_issue"
        ):

            oil_pressure *= (
                1.0
                - (
                    0.45
                    * effect
                )
            )

            oil_temperature += (
                25.0
                * effect
            )

            vibration += (
                0.30
                * effect
            )

            cht += (
                10.0
                * effect
            )

        # =====================================================
        # LOW OIL PRESSURE
        # =====================================================

        elif (
            normalized_fault
            == "low_oil_pressure"
        ):

            oil_pressure *= (
                1.0
                - (
                    0.70
                    * effect
                )
            )

            oil_temperature += (
                12.0
                * effect
            )

            vibration += (
                0.15
                * effect
            )

        # =====================================================
        # COMBUSTION INSTABILITY
        # =====================================================

        elif (
            normalized_fault
            == "combustion_instability"
        ):

            egt += (
                self.random_generator.normal(
                    0.0,
                    30.0 * effect,
                )
            )

            rpm += (
                self.random_generator.normal(
                    0.0,
                    60.0 * effect,
                )
            )

            vibration += (
                0.35
                * effect
            )

            injection_timing += (
                self.random_generator.normal(
                    0.0,
                    1.5 * effect,
                )
            )

        # =====================================================
        # OVERHEATING
        # =====================================================

        elif (
            normalized_fault
            == "overheating"
        ):

            cht += (
                35.0
                * effect
            )

            egt += (
                60.0
                * effect
            )

            oil_temperature += (
                30.0
                * effect
            )

            oil_pressure *= (
                1.0
                - (
                    0.20
                    * effect
                )
            )

        # =====================================================
        # ABNORMAL / HIGH VIBRATION
        # =====================================================

        elif normalized_fault in (
            "abnormal_vibration",
            "high_vibration",
        ):

            vibration += (
                1.50
                * effect
            )

            rpm += (
                self.random_generator.normal(
                    0.0,
                    40.0 * effect,
                )
            )

            oil_pressure *= (
                1.0
                - (
                    0.05
                    * effect
                )
            )

        # =====================================================
        # INJECTION TIMING FAULT
        # =====================================================

        elif (
            normalized_fault
            == "injection_timing_fault"
        ):

            injection_timing += (
                10.0
                * effect
            )

            rpm *= (
                1.0
                - (
                    0.06
                    * effect
                )
            )

            egt += (
                35.0
                * effect
            )

            vibration += (
                0.20
                * effect
            )

        # =====================================================
        # SENSOR DRIFT
        # =====================================================

        elif (
            normalized_fault
            == "sensor_drift"
        ):

            # Gradual reported sensor deviation.

            cht += (
                20.0
                * effect
            )

            egt += (
                35.0
                * effect
            )

            oil_pressure *= (
                1.0
                - (
                    0.10
                    * effect
                )
            )

            vibration += (
                0.08
                * effect
            )

        # =====================================================
        # SENSOR SPIKE
        # =====================================================

        elif (
            normalized_fault
            == "sensor_spike"
        ):

            # Select one sensor to receive
            # a sudden abnormal measurement.

            selected_sensor = (
                int(
                    self.random_generator.integers(
                        0,
                        4,
                    )
                )
            )

            if selected_sensor == 0:

                cht += (
                    70.0
                    * effect
                )

            elif selected_sensor == 1:

                egt += (
                    120.0
                    * effect
                )

            elif selected_sensor == 2:

                oil_pressure *= max(
                    0.05,
                    1.0
                    - (
                        0.80
                        * effect
                    ),
                )

            else:

                vibration += (
                    2.0
                    * effect
                )

        # =====================================================
        # STUCK SENSOR
        # =====================================================

        elif (
            normalized_fault
            == "stuck_sensor"
        ):

            selected_sensor = (
                int(
                    self.random_generator.integers(
                        0,
                        4,
                    )
                )
            )

            if selected_sensor == 0:

                cht = (
                    telemetry.cht
                    * (
                        1.0
                        - effect
                    )
                    + (
                        120.0
                        * effect
                    )
                )

            elif selected_sensor == 1:

                egt = (
                    telemetry.egt
                    * (
                        1.0
                        - effect
                    )
                    + (
                        550.0
                        * effect
                    )
                )

            elif selected_sensor == 2:

                oil_pressure = (
                    telemetry.oil_pressure
                    * (
                        1.0
                        - effect
                    )
                    + (
                        45.0
                        * effect
                    )
                )

            else:

                vibration = (
                    telemetry.vibration
                    * (
                        1.0
                        - effect
                    )
                    + (
                        0.50
                        * effect
                    )
                )

        # =====================================================
        # SENSOR FAILURE
        # =====================================================

        elif (
            normalized_fault
            == "sensor_failure"
        ):

            # Preserve schema fields while
            # strongly degrading the reported
            # sensor values.

            egt = (
                telemetry.egt
                * (
                    1.0
                    - (
                        0.90
                        * effect
                    )
                )
            )

            cht = (
                telemetry.cht
                * (
                    1.0
                    - (
                        0.90
                        * effect
                    )
                )
            )

        # =====================================================
        # SAFETY BOUNDS
        # =====================================================

        rpm = max(
            0.0,
            rpm,
        )

        cht = max(
            0.0,
            cht,
        )

        egt = max(
            0.0,
            egt,
        )

        oil_pressure = max(
            0.0,
            oil_pressure,
        )

        oil_temperature = max(
            0.0,
            oil_temperature,
        )

        fuel_flow = max(
            0.0,
            fuel_flow,
        )

        vibration = max(
            0.0,
            vibration,
        )

        injection_timing = max(
            0.0,
            injection_timing,
        )

        if battery_voltage is not None:

            battery_voltage = max(
                0.0,
                battery_voltage,
            )

        if alternator_voltage is not None:

            alternator_voltage = max(
                0.0,
                alternator_voltage,
            )

        if alternator_current is not None:

            alternator_current = max(
                0.0,
                alternator_current,
            )

        # =====================================================
        # CREATE MODIFIED TELEMETRY
        # =====================================================

        return telemetry.model_copy(
            update={

                "rpm": round(
                    rpm,
                    3,
                ),

                "cht": round(
                    cht,
                    3,
                ),

                "egt": round(
                    egt,
                    3,
                ),

                "oil_pressure": round(
                    oil_pressure,
                    3,
                ),

                "oil_temperature": round(
                    oil_temperature,
                    3,
                ),

                "fuel_flow": round(
                    fuel_flow,
                    3,
                ),

                "vibration": round(
                    vibration,
                    3,
                ),

                "battery_voltage": (
                    round(
                        battery_voltage,
                        3,
                    )
                    if battery_voltage
                    is not None
                    else None
                ),

                "alternator_voltage": (
                    round(
                        alternator_voltage,
                        3,
                    )
                    if alternator_voltage
                    is not None
                    else None
                ),

                "alternator_current": (
                    round(
                        alternator_current,
                        3,
                    )
                    if alternator_current
                    is not None
                    else None
                ),

                "injection_timing": round(
                    injection_timing,
                    3,
                ),

                "operating_condition":
                    normalized_fault,

                "fault_label":
                    normalized_fault,
            }
        )

    # =========================================================
    # PROGRESSIVE FAULT
    # =========================================================

    def inject_progressive_fault(
        self,
        telemetry: EngineTelemetry,
        fault_type: str,
        severity: float = 1.0,
        fault_progress: float = 1.0,
    ) -> EngineTelemetry:
        """
        Apply a progressively developing fault.

        Useful for degradation and RUL
        dataset generation.
        """

        return self.inject(
            telemetry=telemetry,
            fault_type=fault_type,
            severity=severity,
            fault_progress=fault_progress,
        )

    # =========================================================
    # SUPPORTED FAULT LIST
    # =========================================================

    def get_supported_faults(
        self,
    ) -> list[str]:
        """
        Return all supported fault types.
        """

        return list(
            self.SUPPORTED_FAULTS
        )