FROM python:3.13-slim-trixie AS build
RUN pip install --no-cache-dir uv==0.11.32
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-default-groups --no-install-project
COPY src ./src
RUN uv sync --locked --no-default-groups --no-editable

FROM python:3.13-slim-trixie
# Backups need pg_dump of the server's version or a later one.
RUN apt-get update \
  && apt-get install --yes --no-install-recommends postgresql-client-17 \
  && rm -rf /var/lib/apt/lists/*
RUN useradd --system --uid 10001 sentinel \
  && install --directory --owner sentinel /var/lib/sentinel
WORKDIR /app
COPY --from=build /app/.venv ./.venv
COPY alembic.ini ./
COPY migrations ./migrations
ENV PATH=/app/.venv/bin:$PATH \
  PYTHONUNBUFFERED=1 \
  SENTINEL_SNAPSHOT_DIR=/var/lib/sentinel/snapshots \
  SENTINEL_HEARTBEAT_FILE=/var/lib/sentinel/heartbeat
USER sentinel
CMD ["uvicorn", "--factory", "sentinel.api.app:create_app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
