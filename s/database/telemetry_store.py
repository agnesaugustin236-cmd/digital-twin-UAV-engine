from datetime import datetime
from typing import List, Optional

from database.models.telemetry_model import TelemetryRecord


class TelemetryStore:
    """
    In-memory telemetry storage for the MALE UAV Digital Twin.

    The store provides a simple non-persistent storage layer for
    simulated engine telemetry during development, testing, and
    prototype operation.
    """

    def __init__(self):
        self._records: List[TelemetryRecord] = []

    def save(
        self,
        telemetry: TelemetryRecord,
    ) -> TelemetryRecord:
        """
        Store one telemetry record.

        Parameters
        ----------
        telemetry:
            TelemetryRecord to store.

        Returns
        -------
        TelemetryRecord
            The stored telemetry record.

        Raises
        ------
        TypeError
            If the supplied object is not a TelemetryRecord.
        """

        if not isinstance(
            telemetry,
            TelemetryRecord,
        ):
            raise TypeError(
                "telemetry must be a TelemetryRecord."
            )

        self._records.append(
            telemetry
        )

        return telemetry

    def count(self) -> int:
        """
        Return the total number of stored telemetry records.
        """

        return len(
            self._records
        )

    def get_all(self) -> List[TelemetryRecord]:
        """
        Return all stored telemetry records.

        A copy of the internal list is returned so callers
        cannot directly modify the store's internal collection.
        """

        return list(
            self._records
        )

    def get_by_engine(
        self,
        engine_id: str,
    ) -> List[TelemetryRecord]:
        """
        Return telemetry records belonging to an engine.
        """

        return [
            record
            for record in self._records
            if record.engine_id == engine_id
        ]

    def get_by_mission(
        self,
        mission_id: str,
    ) -> List[TelemetryRecord]:
        """
        Return telemetry records belonging to a mission.
        """

        return [
            record
            for record in self._records
            if record.mission_id == mission_id
        ]

    def latest(
        self,
        engine_id: Optional[str] = None,
    ) -> Optional[TelemetryRecord]:
        """
        Return the latest telemetry record.

        If engine_id is supplied, only records belonging to
        that engine are considered.
        """

        records = self._records

        if engine_id is not None:
            records = [
                record
                for record in records
                if record.engine_id == engine_id
            ]

        if not records:
            return None

        return max(
            records,
            key=lambda record: record.timestamp,
        )

    def get_between(
        self,
        start_time: datetime,
        end_time: datetime,
        engine_id: Optional[str] = None,
    ) -> List[TelemetryRecord]:
        """
        Return telemetry records within a time range.

        Both start_time and end_time are inclusive.

        Parameters
        ----------
        start_time:
            Beginning of the requested time range.

        end_time:
            End of the requested time range.

        engine_id:
            Optional engine filter.

        Raises
        ------
        ValueError
            If start_time occurs after end_time.
        """

        if start_time > end_time:
            raise ValueError(
                "start_time must not be later than end_time."
            )

        records = [
            record
            for record in self._records
            if start_time
            <= record.timestamp
            <= end_time
        ]

        if engine_id is not None:
            records = [
                record
                for record in records
                if record.engine_id == engine_id
            ]

        return records

    def clear(self) -> None:
        """
        Clear all telemetry records from the in-memory store.
        """

        self._records.clear()