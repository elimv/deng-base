FROM python:3.7-slim

USER root
RUN addgroup --gid 10001 sonder \
 && adduser --disabled-password --home "/var/src/sonder-deng" --ingroup sonder --uid 10001 sonder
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

RUN mkdir -p /var/src/sonder-deng
WORKDIR /var/src/sonder-deng
RUN mkdir -p /var/src/sonder-deng/conf && mkdir -p /var/src/sonder-deng/lib && mkdir -p /var/src/sonder-deng/dev
ADD resources/var/src/sonder-deng/conf/dev /var/src/sonder-deng/conf/dev/
ADD resources/var/src/sonder-deng/conf/prod /var/src/sonder-deng/conf/prod/
ADD resources/var/src/sonder-deng/lib /var/src/sonder-deng/lib/
ADD resources/var/src/sonder-deng/dev /var/src/sonder-deng/dev/

RUN chown -R sonder.sonder /var/src/sonder-deng
ENV PYTHONPATH "${PYTHONPATH}:/var/src/sonder-deng/lib"

USER sonder
WORKDIR /var/src/sonder-deng
COPY resources/exec.sh /
ENTRYPOINT ["/exec.sh"]
