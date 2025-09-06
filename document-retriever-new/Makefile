.PHONY: dev up down migrate fmt lint test clean

dev:
	uvicorn document_retriever_api.main:app --reload --port 6666

up:
	docker compose up -d --build

down:
	docker compose down -v

logs:
	docker compose logs -f

migrate:
	alembic upgrade head

migrate-create:
	alembic revision --autogenerate -m "$(message)"

fmt:
	ruff check . --fix
	black .

lint:
	ruff check .
	mypy app

test:
	pytest -v

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	find . -type f -name "*.pyo" -delete
	find . -type f -name "*.pyd" -delete
	find . -type d -name "*.egg-info" -exec rm -rf {} +
	find . -type d -name ".pytest_cache" -exec rm -rf {} +
	find . -type d -name ".mypy_cache" -exec rm -rf {} +

install:
	pip install -e .[dev]

setup: install
	cp env.example .env
	@echo "Please edit .env with your configuration"
