FROM python:3.7-alpine
USER root

RUN addgroup --gid 10001 sonder \
 && adduser --disabled-password --home "/var/src/sonder-deng" --ingroup sonder --uid 10001 sonder

RUN apk update && apk upgrade
RUN apk add --update --no-cache --virtual build-deps gcc python3-dev musl-dev libc-dev linux-headers libxslt-dev libxml2-dev \
	&& apk add libffi-dev openssl-dev bash \
&& pip install --upgrade pip setuptools \
&& pip install boto3 \
&& pip install snowflake-connector-python \
&& pip install configparser \
&& pip install unidecode \
&& apk del build-deps

RUN mkdir -p /var/src/sonder-deng/build
WORKDIR /var/src/sonder-deng/build
RUN mkdir -p /var/src/sonder-deng/conf && mkdir -p /var/src/sonder-deng/lib && mkdir -p /var/src/sonder-deng/src && mkdir -p /var/src/sonder-deng/.ssh
ADD resources/var/src/sonder-deng/conf/dev /var/src/sonder-deng/conf/dev/
ADD resources/var/src/sonder-deng/conf/prod /var/src/sonder-deng/conf/prod/
ADD resources/var/src/sonder-deng/lib /var/src/sonder-deng/lib/
ADD resources/var/src/sonder-deng/src /var/src/sonder-deng/src/
ADD resources/var/src/sonder-deng/.ssh /var/src/sonder-deng/.ssh/
RUN chown -R sonder.sonder /var/src/sonder-deng

USER sonder
WORKDIR /var/src/sonder-deng
COPY resources/exec.sh /
ENTRYPOINT ["/exec.sh"]
