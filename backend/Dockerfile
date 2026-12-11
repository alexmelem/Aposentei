# Backend Aposentei! (FastAPI) — diretório-base /backend
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PORT=8000 STORAGE_DIR=/data/uploads
WORKDIR /app

# fontes para os PDFs e bibliotecas de imagem usadas na leitura de documentos
RUN apt-get update && apt-get install -y --no-install-recommends build-essential libjpeg62-turbo zlib1g fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY . .
RUN mkdir -p /data/uploads
VOLUME ["/data/uploads"]

EXPOSE 8000
CMD ["sh", "-c", "uvicorn server:app --host 0.0.0.0 --port ${PORT:-8000}"]
