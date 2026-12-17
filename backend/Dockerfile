# syntax=docker/dockerfile:1
# TechParity API: FastAPI on uvicorn, one process, SQLite on the /data volume.
# Builds for linux/arm64 (Oracle Ampere A1) and linux/amd64 alike: every pinned dependency ships a wheel for both,
# so no compiler is installed. Build from backend/:  docker build -t techparity-api .  (deploy/docker-compose.yml does it)

ARG PYTHON_IMAGE=python:3.12.15-slim

# 1. Dependencies in a virtualenv, copied whole into the runtime image.
FROM ${PYTHON_IMAGE} AS deps
ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONDONTWRITEBYTECODE=1
RUN python -m venv /opt/venv
COPY requirements.txt /tmp/requirements.txt
RUN /opt/venv/bin/pip install --only-binary=:all: -r /tmp/requirements.txt

# 2. Data the app would otherwise download on the first scan: the bge-small embedding model (~64 MB, into .cache/models)
#    and the O*NET 31.0 CSVs plus the English word list (into data/onet). load() and warm_up() also prove the model
#    runs on this architecture. ENV=dev only for this step, so the settings module skips the production checks.
FROM deps AS assets
WORKDIR /app
COPY app ./app
RUN ENV=dev /opt/venv/bin/python -c "from app.engine.onet import load; from app.engine.semantic.embedder import warm_up; load(); warm_up()"

# 3. Runtime: no build tools, a non-root user, the code and the baked-in data.
FROM ${PYTHON_IMAGE} AS runtime
ENV PATH=/opt/venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    ENV=production \
    DATABASE_URL=sqlite:////data/techparity.db \
    BACKUP_DIR=/data/backups \
    HF_HUB_OFFLINE=1 \
    FORWARDED_ALLOW_IPS=127.0.0.1
RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --create-home --home-dir /home/app --shell /usr/sbin/nologin app \
    && mkdir -p /data/backups \
    && chown -R app:app /data
WORKDIR /app
COPY --from=deps /opt/venv /opt/venv
COPY alembic.ini ./
COPY migrations ./migrations
COPY scripts ./scripts
COPY app ./app
RUN python -m compileall -q app migrations scripts
# Owned by the app user: fastembed may add a link inside its cache, and O*NET would re-download if a file went missing.
COPY --from=assets --chown=app:app /app/.cache ./.cache
COPY --from=assets --chown=app:app /app/data ./data
COPY --chmod=0755 docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh

USER app
VOLUME ["/data"]
EXPOSE 8000
# The slim image has no curl, so the check uses Python. --start-interval (Docker 25+) checks every 5 s while starting.
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --start-interval=5s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4)"]
ENTRYPOINT ["docker-entrypoint.sh"]
# One worker on purpose: rate limits and daily quotas are counted in process memory (app/limits.py).
# Proxy headers are read only from the peers in FORWARDED_ALLOW_IPS (deploy/docker-compose.yml sets it for Caddy).
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--proxy-headers", "--no-server-header", "--timeout-graceful-shutdown", "20"]
