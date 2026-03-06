# APEX Multi-Agent EUR/USD Trading Platform
# Multi-stage build: builder (install deps) + runtime (copy app)

# =============================================================================
# Stage 1: Builder -- install Python dependencies
# =============================================================================
FROM python:3.12-slim AS builder

WORKDIR /build

# Install build tools needed for compiled dependencies (numpy, pandas, etc.)
RUN apt-get update && \
    apt-get install -y --no-install-recommends gcc g++ && \
    rm -rf /var/lib/apt/lists/*

# Copy only dependency files first to leverage Docker layer caching.
COPY pyproject.toml ./

# Install dependencies into a virtual environment so they can be
# copied cleanly to the runtime stage.
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

RUN pip install --no-cache-dir --upgrade pip setuptools wheel && \
    pip install --no-cache-dir .

# =============================================================================
# Stage 2: Runtime -- lean image with only what is needed
# =============================================================================
FROM python:3.12-slim AS runtime

WORKDIR /app

# Copy the virtual environment from the builder stage.
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Copy application source code.
COPY src/ ./src/
COPY config/ ./config/
COPY alembic/ ./alembic/
COPY alembic.ini ./
COPY pyproject.toml ./

# Create a non-root user for security.
RUN groupadd --gid 1000 apex && \
    useradd --uid 1000 --gid apex --create-home apex && \
    chown -R apex:apex /app

USER apex

# Default environment variables (override at runtime).
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    NUMBA_CACHE_DIR=/tmp/numba_cache

EXPOSE 8000

ENTRYPOINT ["uvicorn"]
CMD ["src.api.app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
