from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class TelemetryRecord(BaseModel):
    """
    Persistent representation of one engine telemetry record.

    This model mirrors the project's EngineTelemetry schema
    so the database layer and API layer use the same telemetry
    structure.
    """

    engine_id: str = Field(
        ...,
        description="Unique identifier of the engine",
    )

    mission_id: str = Field(
        ...,
        description="Identifier of the associated mission",
    )

    timestamp: datetime = Field(
        ...,
        description="Telemetry observation timestamp",
    )

    # Engine operating parameters
    rpm: float = Field(
        ...,
        ge=0,
    )

    cht: float

    egt: float

    # Lubrication parameters
    oil_pressure: float = Field(
        ...,
        ge=0,
    )

    oil_temperature: float

    # Fuel system
    fuel_flow: float = Field(
        ...,
        ge=0,
    )

    # Mechanical condition
    vibration: float = Field(
        ...,
        ge=0,
    )

    # Electrical system
    battery_voltage: Optional[float] = Field(
        default=None,
        ge=0,
    )

    alternator_voltage: Optional[float] = Field(
        default=None,
        ge=0,
    )

    alternator_current: Optional[float] = Field(
        default=None,
        ge=0,
    )

    # Injection system
    injection_timing: float

    # Environmental / operating context
    ambient_temperature: Optional[float] = None

    ambient_pressure: Optional[float] = Field(
        default=None,
        ge=0,
    )

    humidity: Optional[float] = Field(
        default=None,
        ge=0,
        le=100,
    )

    altitude: Optional[float] = Field(
        default=None,
        ge=0,
    )

    throttle_position: Optional[float] = Field(
        default=None,
        ge=0,
        le=100,
    )

    engine_load: Optional[float] = Field(
        default=None,
        ge=0,
        le=100,
    )

    # Mission context
    mission_phase: Optional[str] = None

    # Optional condition labels
    operating_condition: Optional[str] = None

    fault_label: Optional[str] = None