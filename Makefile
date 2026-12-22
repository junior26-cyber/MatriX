.PHONY: run migrate assets lint test

run:
	python manage.py runserver

migrate:
	python manage.py migrate

assets:
	python manage.py tailwind build

lint:
	ruff check .

test:
	python manage.py test
