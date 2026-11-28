English | [Русский](README_RU.md)

# TeleMT Proxy Manager

Stand-alone microservice for managing **TeleMT** (Rust-based MTProxy) users via a REST API with automated lifecycle management, TLS masking domain validation, and full Docker Compose orchestration.

## Features

- **Safe Key Management (FastAPI)**: Idempotent get-or-create permanent keys (`POST /keys/permanent` with `force_recreate`), safe key lookup (`GET /keys/telegram/{tg_user_id}`), 24-hour guest keys, and key revocation.
- **Persistent Scheduling**: Uses **APScheduler** with a **Redis** job store (`redis:alpine`) so scheduled guest key deletions survive restarts.
- **TLS Domain Validation**: Validates `TLS_DOMAIN` (DNS resolution + real TLS handshake on port `443` with SNI) both on API startup / `/health` and before writing `telemt_config/config.toml` in `configure_telemt.py`.
- **HAProxy PROXY Protocol Support**: `configure_telemt.py` supports configuring `proxy_protocol` and `proxy_protocol_trusted_cidrs` from `.env` while rejecting unsafe wildcards (`0.0.0.0/0`, `::/0`).
- **Docker Compose Stack**: Runs `telemt`, `telemt-redis`, and `telemt-manager` together with persistent TeleMT state (`--data-path /etc/telemt`), automatic Alembic migrations on startup, log rotation (`20m` x 3), and container healthchecks.
- **Security**: `X-API-Key` header authentication on all `/keys/*` endpoints and `DEBUG=False` support to disable Swagger/Redoc in production.

## Tech Stack

- **Framework**: [FastAPI](https://fastapi.tiangolo.com/)
- **Database**: SQLite with [SQLAlchemy 2.0 (Async)](https://www.sqlalchemy.org/) + [Alembic](https://alembic.sqlalchemy.org/)
- **Scheduler**: [APScheduler](https://apscheduler.readthedocs.io/) + [Redis](https://redis.io/)
- **Logging**: [Loguru](https://github.com/Delgan/loguru)
- **Tooling**: Python 3.12+, [uv](https://github.com/astral-sh/uv), [Ruff](https://docs.astral.sh/ruff/), [pytest](https://docs.pytest.org/)

## Quick Start (Docker Compose)

### 1. Clone the repository

```bash
git clone https://github.com/flexihopper/telemt-proxy-manager.git
cd telemt-proxy-manager
```

### 2. Configure environment

```bash
cp .env.example .env
```

Main `.env` variables:

| Variable | Default / Example | Description |
| --- | --- | --- |
| `DEBUG` | `False` | Enables `/docs`, `/redoc`, `/openapi.json`, and debug logging |
| `MANAGEMENT_API_KEY` | `YOUR_MANAGEMENT_API_KEY_HERE` | Secret key expected in the `X-API-Key` header |
| `TELEMT_API_URL` | `http://localhost:9095/v1` | TeleMT API URL (overridden to `http://telemt:9091/v1` in Docker Compose) |
| `TELEMT_AUTH_HEADER` | `mysecret` | Optional `Authorization` header for TeleMT control API |
| `PROXY_HOST` | `your-domain.com` | Public server IP or domain used in `tg://proxy` links |
| `PROXY_PORT` | `443` | Public proxy port used in `tg://proxy` links |
| `TLS_DOMAIN` | `ozon.ru` | Fake TLS masking domain (must pass DNS + TLS handshake) |
| `PROXY_PROTOCOL` | `false` | Enable HAProxy PROXY protocol in `telemt_config/config.toml` |
| `PROXY_PROTOCOL_TRUSTED_CIDRS` | *(empty)* | Comma-separated relay CIDRs (e.g. `1.2.3.4/32`) when `PROXY_PROTOCOL=true` |
| `DATABASE_URL` | `sqlite+aiosqlite:///./telemt_keys.db` | Async SQLite connection string |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis URL (overridden to `redis://telemt-redis:6379/0` in Docker Compose) |

### 3. Prepare DB file & start containers

Create `telemt_keys.db` before the first run so Docker bind-mounts it as a file rather than a directory, then start the stack:

```bash
touch telemt_keys.db
docker compose up -d --build
```

`telemt-manager` automatically runs `alembic upgrade head` on startup and exposes the API on port `8000`.

### 4. Apply TeleMT config from `.env`

Validate `TLS_DOMAIN` (and `PROXY_PROTOCOL_TRUSTED_CIDRS` if enabled), update `telemt_config/config.toml`, and restart `telemt`:

```bash
python3 configure_telemt.py
```

If validation fails, `config.toml` is left untouched and the container is not restarted.

## Local Development & Testing

```bash
uv sync
uv run alembic upgrade head
make run     # Run FastAPI dev server with --reload
make lint    # Run ruff check --fix
make format  # Run ruff format
make test    # Run pytest test suite
```

## API Overview

Full request/response reference: **[API_SPEC.md](API_SPEC.md)** (Russian: **[API_SPEC_RU.md](API_SPEC_RU.md)**).

- `GET /health` — Public health check (`200` when TeleMT API and `TLS_DOMAIN` are healthy, `503` when degraded)
- `POST /keys/guest` — Create a temporary 24-hour key
- `POST /keys/permanent` — Get or create a permanent key (`max_ips=5`, `force_recreate=false`)
- `GET /keys/telegram/{tg_user_id}` — Read an existing key with current `proxy_url` without recreating `secret`
- `DELETE /keys/telegram/{tg_user_id}` — Revoke and delete a user's key
- `GET /keys/` — List all keys

Swagger UI is available at `http://localhost:8000/docs` only when `DEBUG=True`.
