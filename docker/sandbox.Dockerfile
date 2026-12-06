# IssuePilot test sandbox: minimal pytest runner.
# Build: docker build -f docker/sandbox.Dockerfile -t issuepilot-sandbox .
# Run:   docker run --rm --network none -v <repo>:/work -w /work issuepilot-sandbox pytest -q
FROM python:3.13-slim
WORKDIR /work
# pytest only; target repos bring their own test files.
RUN pip install --no-cache-dir pytest
CMD ["pytest", "-q"]
