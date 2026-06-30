.PHONY: install lint test build up down logs

install:
	python -m pip install --upgrade pip
	pip install -r services/api-gateway/requirements.txt
	pip install -r services/query-intelligence/requirements.txt

lint:
	ruff check .
	mypy services/ shared/

test:
	pytest tests/

build:
	docker compose build

up:
	docker compose up -d

down:
	docker compose down

logs:
	docker compose logs -f
