English | [Русский](API_SPEC_RU.md)

# TeleMT Manager API Specification

REST API for managing **TeleMT** proxy keys. All `/keys/*` endpoints require the `X-API-Key` header (`403 Forbidden` if missing or invalid). The `/health` endpoint is public.

- **Base URL:** `http://<server-ip>:8000`
- **Authorization:** `X-API-Key: <MANAGEMENT_API_KEY>` (configured in `.env`)
- **Interactive Docs:** `GET /docs` and `GET /redoc` (available only when `DEBUG=True`)

---

## Endpoints

### 1. Health Check

Checks reachability of the TeleMT control API (`TELEMT_API_URL`) and validates `TLS_DOMAIN` (DNS resolution + TLS handshake on port `443`). Does **not** require `X-API-Key`.

- **URL:** `/health`
- **Method:** `GET`
- **Response (`200 OK` — healthy / `503 Service Unavailable` — degraded):**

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

When either check fails, `status` is `"degraded"` and HTTP status is `503`.

---

### 2. Create Guest Key (24h)

Creates an anonymous temporary key that is automatically deleted after 24 hours via APScheduler + Redis.

- **URL:** `/keys/guest`
- **Method:** `POST`
- **Response (`200 OK`):**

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

### 3. Get or Create Permanent Key

Creates a permanent key (`expires_at: null`) linked to a Telegram user ID. By default (`force_recreate=false`), if a key already exists for `tg_user_id`, it is returned as-is with an up-to-date `proxy_url` without recreating the `secret` or touching `telemt_server`.

- **URL:** `/keys/permanent`
- **Method:** `POST`
- **Query Parameters:**
  - `tg_user_id` (`integer`, required) — Telegram user ID
  - `max_ips` (`integer`, optional, default `5`) — maximum unique client IPs
  - `force_recreate` (`boolean`, optional, default `false`) — if `true`, deletes the existing key (if any) and issues a new one
- **Response (`200 OK`):** `ProxyKeyResponse` object with `expires_at: null`.

---

### 4. Get Key by Telegram ID

Safely reads an existing key for `tg_user_id` and builds `proxy_url` using the current `TLS_DOMAIN` without modifying or recreating the `secret`.

- **URL:** `/keys/telegram/{tg_user_id}`
- **Method:** `GET`
- **Response (`200 OK`):** `ProxyKeyResponse` object.
- **Response (`404 Not Found`):**

```json
{
  "detail": "Key for this user not found"
}
```

---

### 5. Delete Key by Telegram ID

Revokes user access in TeleMT, removes the key from the database, and cancels any pending deletion job.

- **URL:** `/keys/telegram/{tg_user_id}`
- **Method:** `DELETE`
- **Response (`200 OK`):**

```json
{
  "status": "ok",
  "message": "Key for user 12345 deleted"
}
```

- **Response (`404 Not Found`):**

```json
{
  "detail": "Key for this user not found"
}
```

---

### 6. List All Keys

Returns all keys stored in the database with freshly generated `proxy_url` values.

- **URL:** `/keys/`
- **Method:** `GET`
- **Response (`200 OK`):** Array of `ProxyKeyResponse` objects.

---

## `proxy_url` Format

The service generates **MTProxy Fake TLS** links:

```text
tg://proxy?server={PROXY_HOST}&port={PROXY_PORT}&secret=ee{SECRET}{DOMAIN_HEX}
```

- `ee` — Fake TLS mode prefix.
- `{SECRET}` — 32-char hex user secret.
- `{DOMAIN_HEX}` — hex-encoded `TLS_DOMAIN` (for example, `ozon.ru` -> `6f7a6f6e2e7275`).
