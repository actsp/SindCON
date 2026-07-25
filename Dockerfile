FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
ARG APP_VERSION=1.0.0
ENV APP_VERSION=${APP_VERSION}
LABEL org.opencontainers.image.title="SindCON" \
      org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.description="SindCON web platform"
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN mkdir -p instance/uploads
EXPOSE 5000
CMD ["sh","-c","flask --app wsgi.py db upgrade && flask --app wsgi.py create-admin && gunicorn --bind 0.0.0.0:5000 --workers ${GUNICORN_WORKERS:-2} --timeout ${GUNICORN_TIMEOUT:-120} wsgi:app"]
