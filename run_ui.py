"""Local runner for the gym-challenge UI."""

from src.ui.app import create_app


app = create_app()


if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        debug=False,
        threaded=False,
        use_reloader=False,
    )
