.PHONY: install lint test api
install:
	python -m pip install -e ".[dev]"
lint:
	ruff check .
test:
	pytest
api:
	uvicorn api.app:app --reload
