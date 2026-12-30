"""UI application entrypoint for the gym-challenge web interface."""

import os

from datetime import datetime

from flask import Flask, render_template

from src.gymchallenge.runtime_config import (
    load_runtime_config,
    resolve_instance_path,
    validate_runtime_timezone,
)
from src.ui.config import get_ui_timezone
from src.ui.routes.participant_routes import participant_bp
from src.ui.routes.admin_routes import admin_bp


def create_app(
    instance_path: str | None = None,
    *,
    test_config: dict | None = None,
) -> Flask:
    """Create and configure the Flask application."""
    resolved_instance_path = resolve_instance_path(
        instance_path
    )

    app = Flask(
        __name__,
        instance_path=resolved_instance_path,
        instance_relative_config=True,
    )

    app.secret_key = "dev-secret-key"

    app.config.setdefault("CHALLENGE_NAME", "gym-challenge")
    app.config.setdefault("GYM_NAME", "Default Gym")
    app.config.setdefault("ADMIN_NAME", "Admin")

    if test_config is None:
        config_values = load_runtime_config(
            resolved_instance_path
        )

        app.config.update({
            key: value
            for key, value in config_values.items()
            if key.isupper()
        })
    else:
        app.config.update(test_config)

    validate_runtime_timezone(
        app.config.get("GYM_TIMEZONE")
    )

    app.secret_key = os.environ.get(
        "SECRET_KEY",
        app.config.get("SECRET_KEY", app.secret_key),
    )

    app.register_blueprint(participant_bp)
    app.register_blueprint(admin_bp)

    @app.context_processor
    def inject_gym_clock() -> dict:
        gym_timezone = get_ui_timezone()
        local_now = datetime.now(gym_timezone)

        return {
            "gym_timezone": str(gym_timezone),
            "gym_local_time": local_now.strftime(
                "%Y-%m-%d %H:%M:%S %Z"
            ),
        }

    @app.get("/")
    def home() -> str:
        """Render the shared base template."""
        return render_template(
            "base.html",
            page_title=f'{app.config["CHALLENGE_NAME"]} UI',
        )

    return app
