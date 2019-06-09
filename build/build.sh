#!/bin/bash

AWS_ECR_REPO=382627676829.dkr.ecr.us-east-1.amazonaws.com/data-eng
IMAGE_TAG=data-eng

if [ $# -lt 1 ]
  then
    echo "Usage: build.sh (local|remote|aws)"
    exit 1
fi

WHERE="$1"

### Copy source files into resources directory

./prep_source.sh

### Take course of action if to build locally or remotely

if [ $WHERE == "local" ]; then
   docker build -t sonder-deng .
   # docker build -t sonder-deng --memory-swap -1 .
   # docker save -o ./sonder-deng.img sonder-deng
   # gzip -f sonder-deng.img

elif [ $WHERE == "aws" ]; then
   $(aws ecr get-login --no-include-email --region us-east-1)
   docker build -t $IMAGE_TAG .
   docker tag $IMAGE_TAG:latest $AWS_ECR_REPO:latest
   docker push $AWS_ECR_REPO:latest 

elif [ $WHERE == "remote" ]; then
   tar czvf build_remote.tgz resources Dockerfile docker.run.prod.env

   while true; do
    read -p "Which server do you wish to scp the source tar (airflow)? " answer
    case $answer in
        airflow ) scp -i ~/.ssh/airflow.pem build_remote.tgz ubuntu@3.86.208.240:~/build;
	       exit;;
        * ) echo "Please answer airflow.";;
    esac
   done
fi


