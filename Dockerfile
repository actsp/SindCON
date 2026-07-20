FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN mkdir -p instance/uploads
EXPOSE 5000
CMD ["sh","-c","flask --app app.py db upgrade && flask --app app.py create-admin && gunicorn -b 0.0.0.0:5000 'app:create_app()'"]
