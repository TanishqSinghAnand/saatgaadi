# Disaster OS API (FastAPI). Build from the repository root, because the API reads the
# shared map, rule and scenario files in data/:
#   docker build -f services/api/Dockerfile -t disaster-os-api .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Same layout as the repository so app/core/config.py finds data/ at <root>/data.
WORKDIR /srv/services/api
COPY services/api/requirements.txt ./
RUN pip install -r requirements.txt

COPY data /srv/data
COPY services/api/alembic.ini ./
COPY services/api/alembic ./alembic
COPY services/api/app ./app

RUN useradd --system --uid 10001 --home-dir /srv --shell /usr/sbin/nologin api \
    && mkdir -p storage && chown api:api storage
USER api

ENV DATA_DIR=/srv/data \
    STORAGE_LOCAL_DIR=/srv/services/api/storage
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --start-period=60s --retries=4 \
  CMD python -c "import sys, urllib.request; sys.exit(urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).status != 200)"

# Migrations and (in demo mode) seeding run on start-up; see RUN_MIGRATIONS_ON_START / SEED_ON_START.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
