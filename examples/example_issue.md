# Example issue: off-by-one in total()

`total([1, 2])` returns 4 but should return 3.

Repo: `./examples/demo_bug`
Expected: fix `calc.py` so `pytest -q` passes.
