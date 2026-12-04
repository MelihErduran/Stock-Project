# syntax=docker/dockerfile:1
FROM python:3.14-slim AS base

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential \
        libpq-dev \
        chromium \
        fonts-liberation \
        fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

ENV CHROME_PATH=/usr/bin/chromium \
    CHROMIUM_PATH=/usr/bin/chromium

# Install agents + backtest + api in editable layout matching monorepo
# (the API's daily_bar service imports the backtest package)
COPY apps/agents /app/apps/agents
COPY apps/backtest /app/apps/backtest
COPY apps/api /app/apps/api

RUN python -m pip install --upgrade pip \
    && python -m pip install -e /app/apps/agents \
    && python -m pip install -e /app/apps/backtest \
    && python -m pip install -e "/app/apps/api[dev]"

WORKDIR /app/apps/api

COPY apps/api/docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN chmod +x /usr/local/bin/docker-entrypoint.sh

EXPOSE 8000

ENTRYPOINT ["docker-entrypoint.sh"]
