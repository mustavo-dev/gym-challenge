"""UI configuration helpers."""

from flask import current_app, has_app_context
from zoneinfo import ZoneInfo

from src.gymchallenge.runtime_config import (
    validate_runtime_timezone,
)


def get_ui_timezone() -> ZoneInfo:
    """Return the validated configured UI timezone."""
    return validate_runtime_timezone(
        current_app.config.get("GYM_TIMEZONE")
    )


def get_admin_actor_name() -> str:
    """Return the configured admin actor name."""
    if has_app_context():
        return current_app.config.get("ADMIN_NAME", "Admin")

    return "Admin"
