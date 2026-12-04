FROM python:3.12-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    PYTHONUTF8=1 \
    UPS_EMBEDDER=lsa \
    UPS_SONGS=/app/data/songs.csv \
    UPS_INDEX=/app/data/index.joblib

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY data ./data
COPY make_sample.py .
COPY README.md .
COPY tests ./tests

# El índice se reconstruye solo si no existe o si cambió el CSV.
# Para producción con SBERT, añade las dependencias opcionales y UPS_EMBEDDER=sbert.
EXPOSE 8000
CMD ["uvicorn", "app.api:app", "--host", "0.0.0.0", "--port", "8000"]
