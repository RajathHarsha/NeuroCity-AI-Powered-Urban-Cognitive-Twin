# syntax=docker/dockerfile:1

# ─────────────────────────────────────────────────────────────
# NeuroCity backend
#
# The project previously had no Dockerfile at all: docker-compose.dev.yml
# started only the datastores, and the application itself was expected to run
# from a host virtualenv via a POSIX-only Makefile. That made the stack
# unreproducible on the Windows machine it was actually developed on.
# ─────────────────────────────────────────────────────────────
FROM python:3.11-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# libpq for psycopg2, curl for the container healthcheck.
RUN apt-get update \
 && apt-get install --no-install-recommends -y libpq5 curl \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app


# ── builder: compile wheels so the runtime image needs no toolchain ──
FROM base AS builder

RUN apt-get update \
 && apt-get install --no-install-recommends -y build-essential libpq-dev \
 && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt ./requirements.txt
RUN pip wheel --wheel-dir /wheels -r requirements.txt


# ── runtime ──
FROM base AS runtime

COPY --from=builder /wheels /wheels
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-index --find-links=/wheels -r requirements.txt \
 && rm -rf /wheels

# Run as a non-root user.
RUN useradd --create-home --uid 10001 neurocity

COPY --chown=neurocity:neurocity backend/ /app/
# The ML artifacts are read by app/services/prediction_service.py, which
# resolves them relative to the project root.
COPY --chown=neurocity:neurocity ml/models /ml/models
COPY --chown=neurocity:neurocity ml/evaluation /ml/evaluation

USER neurocity

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl -fsS http://localhost:8000/health/live || exit 1

# Single worker by default: the City Brain engine loop and the WebSocket
# registry are per-process. Scaling out requires the Redis-backed shared state
# described in docs/ARCHITECTURE.md.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
