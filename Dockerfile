FROM python:3.12-slim

# Copy uv from its pinned official image; it is only needed during the build.
COPY --from=ghcr.io/astral-sh/uv:0.9.13 /uv /uvx /bin/

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH="/opt/venv/bin:$PATH"

WORKDIR /app

# Install only locked production dependencies before copying frequently changing code.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project \
    && uv cache clean \
    && rm -f /bin/uv /bin/uvx

RUN groupadd --system tripnexus \
    && useradd --system --gid tripnexus --create-home tripnexus

# Copy the runtime modules and frontend assets; local configuration is not included.
COPY --chown=tripnexus:tripnexus app.py backend.py ./
COPY --chown=tripnexus:tripnexus tools ./tools
COPY --chown=tripnexus:tripnexus templates ./templates
COPY --chown=tripnexus:tripnexus static ./static

USER tripnexus

# Uvicorn listens on all container interfaces; Compose publishes it on host loopback.
EXPOSE 8000

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
