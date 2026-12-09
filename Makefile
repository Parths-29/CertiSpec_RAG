.PHONY: install lint test api openapi download-rules
install:
	python -m pip install -e ".[dev]"
lint:
	ruff check .
test:
	pytest
api:
	uvicorn api.app:app --reload
openapi:
	python scripts/export_openapi.py
download-rules:
	python scripts/download_rules.py --year 2026 --version 1.0
