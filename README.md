# SignalOS

SignalOS is an AI market-intelligence and paper-trading signal system that combines chart/volume signals, market news, Fed/macro events, company fundamentals, and risk controls into explainable, auditable research alerts.

## Prerequisites

- Docker
- Node.js 20+
- Python 3.14+ (latest stable; Homebrew recommended on macOS)
- [GitHub CLI](https://cli.github.com/) (`gh`) for repo management

## Quick start

### 1. Environment

```bash
cp .env.example .env
cp .env.example apps/api/.env
cp .env.example apps/web/.env.local
```

### 2. Start Postgres

```bash
docker compose up -d
```

### 3. API setup

```bash
cd apps/api
python3 -m venv .venv
source .venv/bin/activate
python --version   # expect Python 3.14.x
pip install -e .
alembic upgrade head
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

> **macOS Homebrew note:** If `pip` fails with a `pyexpat` / `libexpat` error, ensure your shell loads Homebrew expat:
> `export DYLD_LIBRARY_PATH="/opt/homebrew/opt/expat/lib:$DYLD_LIBRARY_PATH"`
> This is already set in `~/.zshrc` for this machine.

> **Postgres port:** Docker Postgres runs on **5433** because port 5432 may already be used by a local Postgres install.

### 4. Frontend setup (new terminal)

```bash
cd apps/web
npm install
npm run dev
```

### 5. Verify

- API health: `curl http://localhost:8000/health` → `{"status":"ok"}`
- Frontend: open [http://localhost:3000](http://localhost:3000)

## Project structure

```text
stock-project/
  apps/
    api/          # FastAPI backend
    web/          # Next.js frontend
  docker-compose.yml
  .env.example
```

## Day 1 status

- [x] FastAPI app with `/health` endpoint
- [x] Next.js app with API health check
- [x] Docker Postgres
- [x] Alembic migrations
