FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY contest_calendar ./contest_calendar
COPY config.example.json ./config.example.json
COPY config.json ./config.json

RUN mkdir -p /app/config /app/data /app/secrets

EXPOSE 8080

CMD ["python", "-m", "contest_calendar", "web", "--config", "/app/config/config.json", "--host", "0.0.0.0", "--port", "8080"]
