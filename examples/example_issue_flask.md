# Example issue: double exclamation in hello()

`hello("Bob")` returns `"Hello, Bob!!"` but should return `"Hello, Bob!"`.

Repo: `./examples/flask_bug`
Expected: fix `app.py` so `pytest -q` passes (core tests; Flask route test runs if `flask` is installed).
