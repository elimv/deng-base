.PHONY: build start stop deploy

all: build start

docker-hub-login:
	$$(aws-vault exec sonder_prod -- aws ecr get-login --no-include-email --region us-east-1)

build: docker-hub-login
	docker build -t deng-base:local .

build-latest: docker-hub-login
	docker build -t 382627676829.dkr.ecr.us-east-1.amazonaws.com/deng-base:latest .

delete_stopped_containers:
	docker rm $$(docker ps -a -q)

delete_images:
	docker rmi $$(docker images -q)

clean: delete_images delete_stopped_containers

bash:
	docker run -it deng-base:local /bin/bash

init:
	poetry install
	poetry run pre-commit install
	poetry run pre-commit install -c .pre-push-config.yaml -t pre-push
