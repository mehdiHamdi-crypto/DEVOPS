.PHONY: install test lint run docker-up docker-down migrate
install:
	pip install -r requirements-dev.txt
test:
	pytest --cov=app --cov-fail-under=75
lint:
	flake8 app tests run.py gunicorn.conf.py
migrate:
	flask --app run db upgrade
run:
	python run.py
docker-up:
	docker compose up -d --build
docker-down:
	docker compose down
