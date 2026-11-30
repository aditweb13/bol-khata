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

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
