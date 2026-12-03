FROM python:3.12-slim

# libcairo2 + fuente monoespaciada: renderizar capturas de consola a PNG (app.cli capture)
RUN apt-get update \
 && apt-get install -y --no-install-recommends libcairo2 fonts-dejavu-core \
 && apt-get clean

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /workspace/search-service
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
