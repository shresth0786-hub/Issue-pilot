from app import hello

try:
    from app import app as flask_app

    HAS_FLASK = flask_app is not None
except Exception:
    HAS_FLASK = False

import pytest


def test_hello():
    assert hello("Bob") == "Hello, Bob!"


def test_hello_no_double_bang():
    assert hello("Al") == "Hello, Al!"
    assert "!!" not in hello("Al")


@pytest.mark.skipif(not HAS_FLASK, reason="flask not installed")
def test_hello_route():
    client = flask_app.test_client()
    resp = client.get("/hello/Bob")
    assert resp.status_code == 200
    assert b"Hello, Bob!" in resp.data
