FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
ENV TESSERACT_CMD=/usr/bin/tesseract
ARG APP_VERSION=1.0.0
ENV APP_VERSION=${APP_VERSION}
LABEL org.opencontainers.image.title="SindCON" \
      org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.description="SindCON web platform"
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        tesseract-ocr \
        tesseract-ocr-por \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN mkdir -p instance/uploads
EXPOSE 5000
CMD ["sh","-c","set -e; echo '[SindCON] Aplicando migrations no PostgreSQL configurado...'; python -m flask --app app.py db upgrade; echo '[SindCON] Garantindo usuario administrador...'; python -m flask --app app.py create-admin; echo '[SindCON] Iniciando ERP e CheckIn em wsgi:app...'; exec gunicorn --bind 0.0.0.0:${PORT:-5000} --workers ${GUNICORN_WORKERS:-2} --timeout ${GUNICORN_TIMEOUT:-120} wsgi:app"]
