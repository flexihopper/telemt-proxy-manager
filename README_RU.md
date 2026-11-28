[English](README.md) | Русский

# Менеджер ключей TeleMT

Автономный микросервис для управления пользователями прокси-сервера **TeleMT** (MTProxy на Rust) через REST API с автоматическим контролем времени жизни ключей, проверкой домена TLS-маскировки и полным развёртыванием через Docker Compose.

## Возможности

- **Безопасное управление ключами (FastAPI)**: Идемпотентный get-or-create для постоянных ключей (`POST /keys/permanent` с параметром `force_recreate`), безопасное чтение по Telegram ID (`GET /keys/telegram/{tg_user_id}`), гостевые ключи на 24 часа и отзыв доступа.
- **Надёжный планировщик**: Использует **APScheduler** с хранилищем задач **Redis** (`redis:alpine`), поэтому удаление временных ключей срабатывает даже после перезагрузки сервиса.
- **Валидация домена TLS-маскировки**: Проверка `TLS_DOMAIN` (DNS-резолвинг + реальный TLS-handshake на порт `443` с SNI) выполняется при старте сервиса / в `/health`, а также в `configure_telemt.py` до изменения `telemt_config/config.toml`.
- **Поддержка HAProxy PROXY protocol**: `configure_telemt.py` настраивает `proxy_protocol` и `proxy_protocol_trusted_cidrs` из `.env` и блокирует небезопасные маски (`0.0.0.0/0`, `::/0`).
- **Docker Compose стек**: Поднимает `telemt`, `telemt-redis` и `telemt-manager` с хранением состояния TeleMT (`--data-path /etc/telemt`), автоматическими миграциями Alembic при старте, ротацией логов (`20m` x 3) и healthcheck-проверками.
- **Безопасность**: Авторизация по заголовку `X-API-Key` на всех эндпоинтах `/keys/*` и режим `DEBUG=False` для скрытия Swagger/Redoc в продакшене.

## Стек технологий

- **Фреймворк**: [FastAPI](https://fastapi.tiangolo.com/)
- **База данных**: SQLite + [SQLAlchemy 2.0 (Async)](https://www.sqlalchemy.org/) + [Alembic](https://alembic.sqlalchemy.org/)
- **Планировщик**: [APScheduler](https://apscheduler.readthedocs.io/) + [Redis](https://redis.io/)
- **Логирование**: [Loguru](https://github.com/Delgan/loguru)
- **Инструменты**: Python 3.12+, [uv](https://github.com/astral-sh/uv), [Ruff](https://docs.astral.sh/ruff/), [pytest](https://docs.pytest.org/)

## Быстрый старт (Docker Compose)

### 1. Клонируйте репозиторий

```bash
git clone https://github.com/flexihopper/telemt-proxy-manager.git
cd telemt-proxy-manager
```

### 2. Настройте окружение

```bash
cp .env.example .env
```

Основные переменные `.env`:

| Переменная | По умолчанию / пример | Описание |
| --- | --- | --- |
| `DEBUG` | `False` | Включает `/docs`, `/redoc`, `/openapi.json` и `DEBUG`-логи |
| `MANAGEMENT_API_KEY` | `YOUR_MANAGEMENT_API_KEY_HERE` | Секретный ключ для заголовка `X-API-Key` |
| `TELEMT_API_URL` | `http://localhost:9095/v1` | URL API TeleMT (в Docker Compose переопределяется на `http://telemt:9091/v1`) |
| `TELEMT_AUTH_HEADER` | `mysecret` | Заголовок `Authorization` для API TeleMT |
| `PROXY_HOST` | `your-domain.com` | Публичный IP или домен сервера для ссылок `tg://proxy` |
| `PROXY_PORT` | `443` | Публичный порт прокси для ссылок `tg://proxy` |
| `TLS_DOMAIN` | `ozon.ru` | Домен Fake TLS маскировки (проверяется через DNS + TLS handshake) |
| `PROXY_PROTOCOL` | `false` | Включить PROXY protocol в `telemt_config/config.toml` |
| `PROXY_PROTOCOL_TRUSTED_CIDRS` | *(пусто)* | Список доверенных CIDR через запятую (например, `1.2.3.4/32`) при `PROXY_PROTOCOL=true` |
| `DATABASE_URL` | `sqlite+aiosqlite:///./telemt_keys.db` | Строка подключения к SQLite |
| `REDIS_URL` | `redis://localhost:6379/0` | URL Redis (в Docker Compose переопределяется на `redis://telemt-redis:6379/0`) |

### 3. Подготовьте файл БД и запустите контейнеры

Создайте `telemt_keys.db` перед первым запуском, чтобы Docker смонтировал файл, а не директорию:

```bash
touch telemt_keys.db
docker compose up -d --build
```

Контейнер `telemt-manager` автоматически выполнит `alembic upgrade head` при старте и запустит API на порту `8000`.

### 4. Примените настройки TeleMT из `.env`

Скрипт проверит `TLS_DOMAIN` (и `PROXY_PROTOCOL_TRUSTED_CIDRS`, если включён `PROXY_PROTOCOL`), обновит `telemt_config/config.toml` и перезапустит контейнер `telemt`:

```bash
python3 configure_telemt.py
```

При ошибке валидации `config.toml` не изменяется, а контейнер не перезапускается.

## Локальная разработка и тесты

```bash
uv sync
uv run alembic upgrade head
make run     # Запуск FastAPI с --reload
make lint    # Проверка и автоисправление через ruff
make format  # Форматирование кода через ruff
make test    # Запуск тестов pytest
```

## Обзор API

Подробная спецификация: **[API_SPEC_RU.md](API_SPEC_RU.md)** (English: **[API_SPEC.md](API_SPEC.md)**).

- `GET /health` — Публичная проверка состояния (`200`, если доступны TeleMT API и `TLS_DOMAIN`, иначе `503`)
- `POST /keys/guest` — Создать временный ключ на 24 часа
- `POST /keys/permanent` — Получить или создать постоянный ключ (`max_ips=5`, `force_recreate=false`)
- `GET /keys/telegram/{tg_user_id}` — Получить существующий ключ с актуальным `proxy_url` без пересоздания `secret`
- `DELETE /keys/telegram/{tg_user_id}` — Отозвать и удалить ключ пользователя
- `GET /keys/` — Получить список всех ключей

Swagger UI (`http://localhost:8000/docs`) доступен только при `DEBUG=True`.
