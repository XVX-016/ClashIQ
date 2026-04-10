FROM python:3.10-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc libpq-dev && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml ./
RUN pip install --no-cache-dir ".[prod]"

COPY . /app/backend

WORKDIR /app/backend

EXPOSE 8000

CMD alembic upgrade head && uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}
