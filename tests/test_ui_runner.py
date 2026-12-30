import runpy
import unittest

from pathlib import Path
from unittest.mock import Mock, patch


RUNNER = (
    Path(__file__).resolve().parents[1]
    / "run_ui.py"
)


class TestUIRunner(unittest.TestCase):
    def test_local_runner_uses_safe_execution_configuration(self):
        app = Mock()

        with patch(
            "src.ui.app.create_app",
            return_value=app,
        ) as mock_create_app:
            runpy.run_path(
                str(RUNNER),
                run_name="__main__",
            )

        mock_create_app.assert_called_once_with()

        app.run.assert_called_once_with(
            host="127.0.0.1",
            debug=False,
            threaded=False,
            use_reloader=False,
        )

    def test_importing_runner_does_not_start_server(self):
        app = Mock()

        with patch(
            "src.ui.app.create_app",
            return_value=app,
        ) as mock_create_app:
            result = runpy.run_path(
                str(RUNNER),
                run_name="imported_ui_runner",
            )

        mock_create_app.assert_called_once_with()

        self.assertIs(result["app"], app)
        app.run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
