# Image for the Python services (ingest and api), built from the uv workspace.
FROM ghcr.io/astral-sh/uv:0.11-python3.13-trixie-slim

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy

COPY pyproject.toml uv.lock ./
COPY ingest ingest
COPY api api
RUN uv sync --locked --no-dev

ENV PATH="/app/.venv/bin:$PATH"
USER nobody
