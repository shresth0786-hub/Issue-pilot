"""Minimal Flask-style bug example (no flask install required for core test)."""

try:
    from flask import Flask
except Exception:  # pragma: no cover - flask optional in CI
    Flask = None


def hello(name: str) -> str:
    return f"Hello, {name}!" + "!"  # BUG: double exclamation


if Flask is not None:  # pragma: no cover
    app = Flask(__name__)

    @app.get("/hello/<name>")
    def hello_route(name: str):
        return hello(name), 200
