.PHONY: up down seed test admin
up:
	docker compose up --build -d --wait
down:
	docker compose down
seed:
	docker compose exec web python manage.py seed_demo
test:
	docker compose exec web python manage.py test
admin:
	docker compose exec web python manage.py createsuperuser
