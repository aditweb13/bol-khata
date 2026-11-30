FROM python:3.12-slim

WORKDIR /code

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY main.py .
COPY normalize.py .
COPY lexicon.py .
COPY metrics.py .
COPY static/ ./static/

# DB lives on the volume; app code is in /code
ENV DB_PATH=/data/khata.db
ENV PYTHONUNBUFFERED=1

# Health check for Render
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Use PORT env var for Render compatibility, default to 8000
CMD uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}