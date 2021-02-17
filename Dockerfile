FROM python:3.7-slim AS base

ARG USERNAME="sonder"
ARG GROUP="sonder"
ARG USERID="10001"
ARG GROUPID="10001"

ARG POETRY_HTTP_BASIC_SONDER_USERNAME
ARG POETRY_HTTP_BASIC_SONDER_PASSWORD

ENV DENGBASE_PATH /app/deng-base
ENV HOME /home/${USERNAME}

RUN groupadd --gid $GROUPID $GROUP \
    && useradd --create-home --home-dir=/home/${USERNAME} --no-user-group --gid $GROUPID --uid $USERID $USERNAME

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
    locales

# Install poetry
RUN curl -sSL https://raw.githubusercontent.com/python-poetry/poetry/master/get-poetry.py | python -
ENV PATH $PATH:$HOME/.poetry/bin:$HOME/.local/bin
ENV PYTHONPATH $PYTHONPATH:$HOME/.local/lib/python3.7/site-packages

# Configure poetry to not use virtual environments
RUN poetry config virtualenvs.create false && poetry config virtualenvs.create false

# Install python dependencies
WORKDIR ${DENGBASE_PATH}
COPY pyproject.toml poetry.lock ${DENGBASE_PATH}/
RUN poetry install --no-dev --no-root

RUN apt-get purge --auto-remove -yqq $buildDeps \
    && apt-get autoremove -yqq --purge \
    && apt-get clean \
    && rm -rf \
    /var/lib/apt/lists/* \
    /tmp/* \
    /var/tmp/* \
    /usr/share/man \
    /usr/share/doc \
    /usr/share/doc-base

RUN mkdir -p ${DENGBASE_PATH}
COPY . ${DENGBASE_PATH}/
RUN chown -R ${USERNAME}.${GROUP} ${DENGBASE_PATH} ${HOME}
WORKDIR ${DENGBASE_PATH}
RUN poetry install --no-dev

ENV PYTHONPATH "${PYTHONPATH}:${DENGBASE_PATH}:${DENGBASE_PATH}/dengbase:${DENGBASE_PATH}/dengbase/aws"

USER ${USERNAME}

FROM base as test

USER ${USERNAME}

# Install development dependencies
RUN poetry install

# Verify code
RUN black .
RUN isort .
RUN pytest