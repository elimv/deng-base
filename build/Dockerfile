FROM python:3.7-slim

USER root
RUN addgroup --gid 10001 sonder \
 && adduser --disabled-password --home "/var/src/deng-base" --ingroup sonder --uid 10001 sonder
COPY requirements.txt .

RUN set -ex \
    && buildDeps=' \
        freetds-dev \
        libkrb5-dev \
        libsasl2-dev \
        libssl-dev \
        libffi-dev \
        libpq-dev \
        git \
    ' \
    && apt-get update -yqq \
    && apt-get upgrade -yqq \
    && apt-get install -yqq --no-install-recommends \
        $buildDeps \
        freetds-bin \
        build-essential \
        default-libmysqlclient-dev \
        apt-utils \
        vim \
        curl \
        rsync \
        netcat \
        locales \
    && pip install -U pip setuptools wheel \
    && pip install -r requirements.txt \
    && if [ -n "${PYTHON_DEPS}" ]; then pip install ${PYTHON_DEPS}; fi \
    && apt-get purge --auto-remove -yqq $buildDeps \
    && apt-get autoremove -yqq --purge \
    && apt-get clean \
    && rm -rf \
        /var/lib/apt/lists/* \
        /tmp/* \
        /var/tmp/* \
        /usr/share/man \
        /usr/share/doc \
        /usr/share/doc-base

RUN mkdir -p /var/src/deng-base
WORKDIR /var/src/deng-base
RUN mkdir -p /var/src/deng-base/conf && mkdir -p /var/src/deng-base/lib && mkdir -p /var/src/deng-base/dev
ADD resources/var/src/deng-base/conf/dev /var/src/deng-base/conf/dev/
ADD resources/var/src/deng-base/conf/prod /var/src/deng-base/conf/prod/
ADD resources/var/src/deng-base/lib /var/src/deng-base/lib/
ADD resources/var/src/deng-base/dev /var/src/deng-base/dev/

RUN chown -R sonder.sonder /var/src/deng-base
ENV PYTHONPATH "${PYTHONPATH}:/var/src/deng-base/lib:/var/src/deng-base/lib/aws"

USER sonder
WORKDIR /var/src/deng-base
COPY resources/exec.sh /
ENTRYPOINT ["/exec.sh"]
