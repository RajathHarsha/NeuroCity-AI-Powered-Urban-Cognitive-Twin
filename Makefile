.PHONY: help setup dev-up dev-down backend frontend ml-train test clean

help:
	@echo "NeuroCity — available commands:"
	@echo "  make setup       Install all dependencies"
	@echo "  make dev-up      Start all Docker services"
	@echo "  make dev-down    Stop all Docker services"
	@echo "  make backend     Run FastAPI backend"
	@echo "  make frontend    Run Next.js frontend"
	@echo "  make test        Run all tests"
	@echo "  make clean       Remove generated artifacts"

setup:
	python3.11 -m venv venv
	./venv/bin/pip install --upgrade pip
	./venv/bin/pip install -r backend/requirements.txt
	./venv/bin/pip install -r ml/requirements.txt
	cd frontend && npm install

dev-up:
	docker compose -f docker-compose.dev.yml up -d
	@echo "Waiting for services to be healthy..."
	@sleep 10
	@docker compose -f docker-compose.dev.yml ps

dev-down:
	docker compose -f docker-compose.dev.yml down

dev-logs:
	docker compose -f docker-compose.dev.yml logs -f

backend:
	source venv/bin/activate && \
	cd backend && \
	uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

frontend:
	cd frontend && npm run dev

test:
	source venv/bin/activate && \
	pytest backend/tests/ -v --tb=short

clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	find . -type f -name "*.pyo" -delete
	rm -rf .pytest_cache
	rm -rf backend/app/__pycache__