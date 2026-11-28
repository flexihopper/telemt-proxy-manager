[English](API_SPEC.md) | Русский

# Спецификация TeleMT Manager API

REST API для управления прокси-ключами **TeleMT**. Все запросы к `/keys/*` требуют заголовок `X-API-Key` (`403 Forbidden` при неверном или отсутствующем ключе). Эндпоинт `/health` публичный.

- **Базовый URL:** `http://<ip-вашего-сервера>:8000`
- **Авторизация:** Заголовок `X-API-Key: <MANAGEMENT_API_KEY>` (настраивается в `.env`)
- **Интерактивная документация:** `GET /docs` и `GET /redoc` (доступны только при `DEBUG=True`)

---

## Эндпоинты

### 1. Проверка состояния (Health Check)

Проверяет доступность API-сервера TeleMT (`TELEMT_API_URL`) и валидирует `TLS_DOMAIN` (DNS-резолвинг + TLS-handshake на порт `443`). Заголовок `X-API-Key` **не требуется**.

- **URL:** `/health`
- **Метод:** `GET`
- **Ответ (`200 OK` — норма / `503 Service Unavailable` — деградация):**

```json
{
  "status": "ok",
  "debug": false,
  "checks": {
    "telemt_api": {
      "ok": true,
      "url": "http://telemt:9091/v1",
      "error": null
    },
    "tls_domain": {
      "ok": true,
      "domain": "ozon.ru",
      "error": null
    }
  }
}
```

Если хотя бы одна из проверок не пройдена, возвращается HTTP `503` со статусом `"degraded"`.

---

### 2. Создание гостевого ключа (24 часа)

Создаёт анонимный временный ключ, который автоматически удаляется через 24 часа с помощью APScheduler + Redis.

- **URL:** `/keys/guest`
- **Метод:** `POST`
- **Ответ (`200 OK`):**

```json
{
  "tg_user_id": null,
  "expires_at": "2026-11-29T11:20:00Z",
  "id": 2,
  "username": "guest_9066a0ec",
  "secret": "fdb32d1deeb120638225172f12ec6314",
  "created_at": "2026-11-28T11:20:00Z",
  "is_active": true,
  "proxy_url": "tg://proxy?server=your-domain.com&port=443&secret=eefdb32d1deeb120638225172f12ec63146f7a6f6e2e7275"
}
```

---

### 3. Получение или создание постоянного ключа

Создаёт бессрочный ключ (`expires_at: null`), привязанный к Telegram ID. По умолчанию (`force_recreate=false`) работает в режиме **get-or-create**: если ключ для `tg_user_id` уже существует, он возвращается без пересоздания `secret` и без обращения к `telemt_server`, но с актуальным `proxy_url`.

- **URL:** `/keys/permanent`
- **Метод:** `POST`
- **Параметры (Query):**
  - `tg_user_id` (`integer`, обязательный) — Telegram ID пользователя
  - `max_ips` (`integer`, по умолчанию `5`) — лимит уникальных IP-адресов
  - `force_recreate` (`boolean`, по умолчанию `false`) — при `true` удаляет старый ключ (если он был) и создаёт новый
- **Ответ (`200 OK`):** Объект `ProxyKeyResponse` с `expires_at: null`.

---

### 4. Безопасное чтение ключа по Telegram ID

Возвращает существующий ключ пользователя с актуальным `proxy_url` (под текущий `TLS_DOMAIN`), **не пересоздавая** `secret`.

- **URL:** `/keys/telegram/{tg_user_id}`
- **Метод:** `GET`
- **Ответ (`200 OK`):** Объект `ProxyKeyResponse`.
- **Ответ (`404 Not Found`):**

```json
{
  "detail": "Key for this user not found"
}
```

---

### 5. Удаление ключа по Telegram ID

Отзывает доступ пользователя в TeleMT, удаляет ключ из базы данных и отменяет запланированное удаление (если было).

- **URL:** `/keys/telegram/{tg_user_id}`
- **Метод:** `DELETE`
- **Ответ (`200 OK`):**

```json
{
  "status": "ok",
  "message": "Key for user 12345 deleted"
}
```

- **Ответ (`404 Not Found`):**

```json
{
  "detail": "Key for this user not found"
}
```

---

### 6. Список всех ключей

Возвращает все ключи из базы данных с актуальными ссылками `proxy_url`.

- **URL:** `/keys/`
- **Метод:** `GET`
- **Ответ (`200 OK`):** Массив объектов `ProxyKeyResponse`.

---

## Формат ссылки (`proxy_url`)

Сервис генерирует ссылки **MTProxy Fake TLS**:

```text
tg://proxy?server={PROXY_HOST}&port={PROXY_PORT}&secret=ee{SECRET}{DOMAIN_HEX}
```

- `ee` — префикс режима Fake TLS.
- `{SECRET}` — 32-символьный hex-секрет пользователя.
- `{DOMAIN_HEX}` — hex-представление `TLS_DOMAIN` (например, `ozon.ru` -> `6f7a6f6e2e7275`).
