from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class EngineTelemetry(BaseModel):
    """
    Standard telemetry structure for the MALE UAV aero-piston engine.

    This schema represents one engine telemetry observation.
    """

    # Identification
    engine_id: str = Field(
        ...,
        description="Unique identifier of the engine"
    )

    mission_id: str = Field(
        ...,
        description="Identifier of the mission associated with this telemetry"
    )

    timestamp: datetime = Field(
        ...,
        description="Timestamp of the telemetry observation"
    )

    # Engine operating parameters
    rpm: float = Field(
        ...,
        ge=0,
        description="Engine revolutions per minute"
    )

    cht: float = Field(
        ...,
        description="Cylinder Head Temperature in degrees Celsius"
    )

    egt: float = Field(
        ...,
        description="Exhaust Gas Temperature in degrees Celsius"
    )

    # Lubrication parameters
    oil_pressure: float = Field(
        ...,
        ge=0,
        description="Engine oil pressure"
    )

    oil_temperature: float = Field(
        ...,
        description="Engine oil temperature in degrees Celsius"
    )

    # Fuel system
    fuel_flow: float = Field(
        ...,
        ge=0,
        description="Fuel flow rate"
    )

    # Mechanical condition
    vibration: float = Field(
        ...,
        ge=0,
        description="Engine vibration measurement"
    )

    # Electrical system
    battery_voltage: Optional[float] = Field(
        default=None,
        ge=0,
        description="Battery voltage"
    )

    alternator_voltage: Optional[float] = Field(
        default=None,
        ge=0,
        description="Alternator voltage"
    )

    alternator_current: Optional[float] = Field(
        default=None,
        ge=0,
        description="Alternator current"
    )

    # Injection system
    injection_timing: float = Field(
        ...,
        description="Fuel injection timing parameter"
    )

    # Environmental / operating context
    ambient_temperature: Optional[float] = Field(
        default=None,
        description="Ambient temperature in degrees Celsius"
    )

    ambient_pressure: Optional[float] = Field(
        default=None,
        ge=0,
        description="Ambient atmospheric pressure in hPa"
    )

    humidity: Optional[float] = Field(
        default=None,
        ge=0,
        le=100,
        description="Relative humidity percentage"
    )

    altitude: Optional[float] = Field(
        default=None,
        ge=0,
        description="Operating altitude in meters"
    )

    throttle_position: Optional[float] = Field(
        default=None,
        ge=0,
        le=100,
        description="Throttle position as a percentage"
    )

    engine_load: Optional[float] = Field(
        default=None,
        ge=0,
        le=100,
        description="Engine load percentage"
    )

    # Mission context
    mission_phase: Optional[str] = Field(
        default=None,
        description="Current mission phase"
    )

    # Optional condition labels
    operating_condition: Optional[str] = Field(
        default=None,
        description="Current operating condition or mission scenario"
    )

    fault_label: Optional[str] = Field(
        default=None,
        description="Known fault or degradation label when available"
    )


class TelemetryResponse(BaseModel):
    """
    Response structure returned by the backend when telemetry
    is processed.
    """

    success: bool

    message: str

    telemetry: EngineTelemetry