FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy requirements and install dependencies
COPY pyproject.toml README.md ./
COPY document_retriever_api ./document_retriever_api
COPY alembic.ini ./
COPY alembic ./alembic

# Install the application
RUN pip install --upgrade pip && pip install -e .[dev]

# Create storage directory
RUN mkdir -p /tmp/documents

# Create Celery directories
RUN mkdir -p .celery

# Copy gunicorn configuration
COPY docker/gunicorn_conf.py ./gunicorn_conf.py

# Default command
CMD ["gunicorn", "-k", "uvicorn.workers.UvicornWorker", "-c", "gunicorn_conf.py", "document_retriever_api.main:app"]
