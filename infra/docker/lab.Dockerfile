# What programs in the research lab may import (ADR-039). It holds nothing of SENTINEL.
FROM python:3.15-slim-trixie AS build
RUN pip install --no-cache-dir uv==0.11.32
WORKDIR /lab
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --only-group research

FROM python:3.15-slim-trixie
COPY --from=build /lab/.venv /lab/.venv
# One thread, so that a repetition gives the same numbers and the limit of processes holds.
ENV PATH=/lab/.venv/bin:$PATH OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
USER nobody
