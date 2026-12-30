"""Shared runtime configuration loading and validation."""

from __future__ import annotations

import os
from runpy import run_path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from . import data_paths


class RuntimeConfigurationError(ValueError):
    """Runtime configuration is missing or invalid."""


def resolve_instance_path(instance_path: str | None = None) -> str:
    """Resolve the default instance directory relative to the repository."""
    if instance_path is not None:
        return os.path.abspath(instance_path)

    return os.path.join(data_paths.repo_root(), "instance")


def load_runtime_config(
    instance_path: str | None = None,
) -> dict:
    """Load runtime configuration from the resolved instance directory."""
    config_path = os.path.join(
        resolve_instance_path(instance_path),
        "config.py",
    )

    if not os.path.isfile(config_path):
        raise RuntimeConfigurationError(
            f"Runtime configuration not found: {config_path}. "
            "Create instance/config.py using config.example.py "
            "and configure GYM_TIMEZONE explicitly."
        )

    try:
        return run_path(config_path)
    except Exception as exc:
        raise RuntimeConfigurationError(
            f"Unable to load runtime configuration from {config_path} "
            f"({type(exc).__name__}). Review the configuration file."
        ) from None


def validate_runtime_timezone(
    tz_name: object,
) -> ZoneInfo:
    """Require an explicitly configured, valid IANA timezone."""
    if not isinstance(tz_name, str) or not tz_name.strip():
        raise RuntimeConfigurationError(
            "GYM_TIMEZONE must be explicitly configured in "
            "instance/config.py using a valid IANA timezone, "
            "such as Europe/Berlin, America/New_York, or UTC."
        )

    try:
        return ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, ValueError):
        raise RuntimeConfigurationError(
            "GYM_TIMEZONE is invalid. Configure a valid IANA "
            "timezone in instance/config.py."
        ) from None


def get_runtime_timezone(
    instance_path: str | None = None,
) -> ZoneInfo:
    """Return the validated configured runtime timezone."""
    config_values = load_runtime_config(instance_path)

    return validate_runtime_timezone(
        config_values.get("GYM_TIMEZONE")
    )


def get_runtime_admin_name(
    instance_path: str | None = None,
) -> str:
    """Return the configured administrative identity."""
    config_values = load_runtime_config(instance_path)

    return config_values.get("ADMIN_NAME", "Admin")
