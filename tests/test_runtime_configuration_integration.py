"""Integration coverage for AUD-005 runtime configuration."""

import os
import shutil
import subprocess
import sys
import unittest

from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zoneinfo import ZoneInfo

from src.gymchallenge.runtime_config import (
    RuntimeConfigurationError,
    get_runtime_timezone,
    get_runtime_admin_name,
    validate_runtime_timezone,
)
from src.gymchallenge.storage_json import save_list
from src.ui.app import create_app
from tests.helpers import freeze_time


REPO_ROOT = Path(__file__).resolve().parents[1]
BERLIN = ZoneInfo("Europe/Berlin")


class TestRuntimeConfigurationIntegration(unittest.TestCase):

    def setUp(self):
        temporary_directory = TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)

        self.root = Path(temporary_directory.name)
        self.instance_dir = self.root / "instance"
        self.instance_dir.mkdir()

        self.data_dir = self.root / "data"
        self.data_dir.mkdir()

        self.other_directory = self.root / "other"
        self.other_directory.mkdir()

    def write_config(self, content):
        (self.instance_dir / "config.py").write_text(
            content,
            encoding="utf-8",
        )

    def test_default_configuration_is_repository_relative(self):
        self.write_config(
            'GYM_TIMEZONE = "Asia/Tokyo"\n'
            'ADMIN_NAME = "Configured Admin"\n'
        )

        other_instance = self.other_directory / "instance"
        other_instance.mkdir()

        (other_instance / "config.py").write_text(
            'GYM_TIMEZONE = "America/New_York"\n'
            'ADMIN_NAME = "Wrong Admin"\n',
            encoding="utf-8",
        )

        original_directory = os.getcwd()

        try:
            os.chdir(self.other_directory)

            with patch(
                "src.gymchallenge.data_paths.repo_root",
                return_value=str(self.root),
            ):
                self.assertEqual(
                    str(get_runtime_timezone()),
                    "Asia/Tokyo",
                )

                self.assertEqual(
                    get_runtime_admin_name(),
                    "Configured Admin",
                )

                app = create_app()

                self.assertEqual(
                    app.config["GYM_TIMEZONE"],
                    "Asia/Tokyo",
                )

                self.assertEqual(
                    app.config["ADMIN_NAME"],
                    "Configured Admin",
                )

        finally:
            os.chdir(original_directory)

    def test_missing_runtime_configuration_is_rejected(self):
        with self.assertRaises(RuntimeConfigurationError):
            get_runtime_timezone(str(self.instance_dir))

    def test_missing_blank_and_invalid_timezones_are_rejected(self):
        for timezone_value in (
            None,
            "",
            "   ",
            "Europe/DoesNotExist",
            123,
        ):
            with self.subTest(timezone_value=timezone_value):
                with self.assertRaises(RuntimeConfigurationError):
                    validate_runtime_timezone(timezone_value)

    def test_explicit_utc_configuration_is_valid(self):
        self.write_config('GYM_TIMEZONE = "UTC"\n')

        self.assertEqual(
            str(get_runtime_timezone(str(self.instance_dir))),
            "UTC",
        )

    def test_flask_startup_rejects_missing_or_invalid_timezone(self):
        with self.assertRaises(RuntimeConfigurationError):
            create_app(instance_path=str(self.instance_dir))

        for content in (
            'ADMIN_NAME = "Test Admin"\n',
            'GYM_TIMEZONE = ""\n',
            'GYM_TIMEZONE = "Europe/Invalid"\n',
        ):
            with self.subTest(content=content):
                self.write_config(content)

                with self.assertRaises(RuntimeConfigurationError):
                    create_app(
                        instance_path=str(self.instance_dir)
                    )

    def test_dashboard_and_submit_display_configured_gym_time(self):
        self.write_config(
            'GYM_TIMEZONE = "Europe/Berlin"\n'
            'ADMIN_NAME = "Test Admin"\n'
        )

        app = create_app(
            instance_path=str(self.instance_dir)
        )

        app.config["TESTING"] = True

        client = app.test_client()

        now = datetime(
            2027, 1, 4, 21, 15, 30, tzinfo=BERLIN
        )

        with patch(
            "src.gymchallenge.data_paths.repo_root",
            return_value=str(self.root),
        ), freeze_time(
            now,
            "src.ui.app.datetime",
        ):
            for url in ("/admin", "/submit"):
                with self.subTest(url=url):
                    response = client.get(url)

                    self.assertEqual(response.status_code, 200)

                    html = response.get_data(as_text=True)

                    self.assertIn(
                        "Gym Timezone: Europe/Berlin",
                        html,
                    )

                    self.assertIn(
                        "2027-01-04 21:15:30 CET",
                        html,
                    )

    def prepare_cli_repository(self):
        shutil.copytree(
            REPO_ROOT / "src",
            self.root / "src",
            ignore=shutil.ignore_patterns(
                "__pycache__",
                "*.pyc",
            ),
        )

    def run_cli(self, *arguments, cwd=None):
        environment = os.environ.copy()
        environment["PYTHONPATH"] = str(self.root)
        environment["PYTHONDONTWRITEBYTECODE"] = "1"

        return subprocess.run(
            [
                sys.executable,
                "-m",
                "src.main",
                *arguments,
            ],
            cwd=cwd or self.root,
            env=environment,
            capture_output=True,
            text=True,
            timeout=30,
        )

    def test_cli_help_works_without_configuration(self):
        self.prepare_cli_repository()

        for arguments in (
            ("--help",),
            ("cycle", "--help"),
        ):
            with self.subTest(arguments=arguments):
                result = self.run_cli(*arguments)

                self.assertEqual(
                    result.returncode,
                    0,
                    result.stderr,
                )

                self.assertIn("usage:", result.stdout)

    def test_cli_rejects_missing_or_invalid_configuration(self):
        self.prepare_cli_repository()

        result = self.run_cli("cycle", "list")

        self.assertEqual(result.returncode, 2)
        self.assertIn(
            "Runtime configuration not found",
            result.stdout,
        )

        self.write_config('GYM_TIMEZONE = "Invalid/Timezone"\n')

        result = self.run_cli("cycle", "list")

        self.assertEqual(result.returncode, 2)
        self.assertIn(
            "GYM_TIMEZONE is invalid",
            result.stdout,
        )

    def test_cli_cycle_window_is_independent_of_working_directory(self):
        self.prepare_cli_repository()

        self.write_config(
            'GYM_TIMEZONE = "Asia/Tokyo"\n'
        )

        other_instance = self.other_directory / "instance"
        other_instance.mkdir()

        (other_instance / "config.py").write_text(
            'GYM_TIMEZONE = "America/New_York"\n',
            encoding="utf-8",
        )

        save_list(
            str(self.data_dir / "cycles.json"),
            [{
                "cycle_id": "spring26",
                "name": "Spring 2026",
                "start_day": "2026-03-01",
                "end_day": "2026-03-07",
                "created_at": "2026-02-28T12:00:00+09:00",
            }],
        )

        for filename in (
            "participants.json",
            "memberships.json",
            "membership_events.json",
            "submissions.json",
            "corrections.json",
            "system_events.json",
        ):
            save_list(
                str(self.data_dir / filename),
                [],
            )

        arguments = (
            "cycle",
            "show",
            "--cycle-id",
            "spring26",
        )

        from_root = self.run_cli(
            *arguments,
            cwd=self.root,
        )

        from_other_directory = self.run_cli(
            *arguments,
            cwd=self.other_directory,
        )

        self.assertEqual(
            from_root.returncode,
            0,
            from_root.stderr,
        )

        self.assertEqual(
            from_other_directory.returncode,
            0,
            from_other_directory.stderr,
        )

        self.assertIn("+09:00", from_root.stdout)

        self.assertEqual(
            from_root.stdout,
            from_other_directory.stdout,
        )


if __name__ == "__main__":
    unittest.main()
