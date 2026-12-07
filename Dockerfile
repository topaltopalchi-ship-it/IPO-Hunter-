FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    IPO_HUNTER_DATABASE_PATH=/app/data/ipo_hunter.sqlite3

WORKDIR /app

COPY pyproject.toml README.md ./
COPY engine ./engine
COPY server ./server
COPY simulator ./simulator

RUN pip install --no-cache-dir ".[server]" \
    && useradd --system --uid 10001 --create-home app \
    && mkdir -p /app/data \
    && chown -R app:app /app

USER app

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3).read()" || exit 1

CMD ["sh", "-c", "test ${#IPO_HUNTER_API_KEY} -ge 32 || { echo 'IPO_HUNTER_API_KEY must contain at least 32 characters' >&2; exit 1; }; exec uvicorn server.api:app --host 0.0.0.0 --port 8000"]
