"""
Server-side settings. Only keys defined here exist; values are
validated before they are stored. 'system' keys need
settings.system.write (Super Admin); 'operational' keys need
settings.operational.write (Admin or Super Admin).
"""

from __future__ import annotations

import json
from typing import Any, Dict

SEVERITIES = ("INFO", "LOW", "MODERATE", "HIGH", "CRITICAL")

SETTINGS: Dict[str, Dict[str, Any]] = {
    "security.session_idle_minutes": {
        "category": "system", "type": "int", "default": 30, "min": 5, "max": 240,
        "label": "Session idle timeout (minutes)",
    },
    "security.session_absolute_hours": {
        "category": "system", "type": "int", "default": 12, "min": 1, "max": 72,
        "label": "Session absolute lifetime (hours)",
    },
    "security.password_min_length": {
        "category": "system", "type": "int", "default": 12, "min": 12, "max": 64,
        "label": "Minimum password length",
    },
    "security.lockout_threshold": {
        "category": "system", "type": "int", "default": 5, "min": 3, "max": 20,
        "label": "Failed logins before lockout",
    },
    "security.lockout_minutes": {
        "category": "system", "type": "int", "default": 15, "min": 1, "max": 1440,
        "label": "Lockout duration (minutes)",
    },
    "operations.task_default_due_days": {
        "category": "operational", "type": "int", "default": 7, "min": 1, "max": 90,
        "label": "Default maintenance task due period (days)",
    },
    "operations.notify_min_severity": {
        "category": "operational", "type": "enum", "default": "HIGH", "choices": SEVERITIES,
        "label": "Minimum event severity that notifies users",
    },
}


def validate(key: str, value: Any) -> Any:
    spec = SETTINGS.get(key)
    if spec is None:
        raise ValueError(f"Unknown setting: {key}")
    if spec["type"] == "int":
        if isinstance(value, bool):
            raise ValueError("Expected an integer.")
        try:
            number = int(value)
        except (TypeError, ValueError):
            raise ValueError("Expected an integer.")
        if number != value and not (isinstance(value, str) and value.strip() == str(number)):
            raise ValueError("Expected an integer.")
        if not spec["min"] <= number <= spec["max"]:
            raise ValueError(f"Must be between {spec['min']} and {spec['max']}.")
        return number
    if spec["type"] == "enum":
        text = str(value).upper()
        if text not in spec["choices"]:
            raise ValueError(f"Must be one of {', '.join(spec['choices'])}.")
        return text
    raise ValueError("Unsupported setting type.")


def get_setting(store, key: str) -> Any:
    row = store.one("SELECT value_json FROM system_settings WHERE key = ?", (key,))
    if row is None:
        return SETTINGS[key]["default"]
    return json.loads(row["value_json"])
