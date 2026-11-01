.PHONY: setup up down migrate seed train test lint e2e reset

setup:
	pip install -r backend/requirements.txt
	cd frontend && npm ci

up:
	docker compose up --build

down:
	docker compose down

migrate:
	python -m alembic -c backend/alembic.ini upgrade head

seed:
	python -m backend.scripts.seed_demo

train:
	python -m ml.train

test:
	pytest ml/tests backend/tests
	cd frontend && npm test -- --run

lint:
	python -m compileall backend ml
	cd frontend && npm run build

e2e:
	cd frontend && npx playwright test

reset:
	docker compose down -v
