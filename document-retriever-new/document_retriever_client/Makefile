.PHONY: help install install-dev clean build test lint format type-check examples

help: ## Show this help message
	@echo "Document Retriever API Client - Development Commands"
	@echo "=================================================="
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

install: ## Install the package in development mode
	pip install -e .

install-dev: ## Install the package with development dependencies
	pip install -e ".[dev]"

clean: ## Clean build artifacts
	rm -rf build/
	rm -rf dist/
	rm -rf *.egg-info/
	find . -type d -name __pycache__ -delete
	find . -type f -name "*.pyc" -delete

build: clean ## Build the package
	python -m build

test: ## Run tests
	pytest tests/ -v

lint: ## Run linting checks
	ruff check .
	black --check .

format: ## Format code
	black .
	ruff check --fix .

type-check: ## Run type checking
	mypy document_retriever_client/

examples: ## Run example scripts
	@echo "Running basic usage example..."
	@cd examples && python basic_usage.py
	@echo ""
	@echo "Running async context manager example..."
	@cd examples && python async_context_manager.py

all: clean install-dev format lint type-check test ## Run all checks and tests

dist: build ## Create distribution packages
	@echo "Distribution packages created in dist/"

install-from-dist: dist ## Install from built distribution
	pip install dist/*.whl

uninstall: ## Uninstall the package
	pip uninstall document-retriever-api-client -y
