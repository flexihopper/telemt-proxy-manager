from unittest.mock import AsyncMock

import httpx

from main import app
from services.tls_validator import TLSValidationResult


async def test_health_ok(monkeypatch):
    monkeypatch.setattr("main.telemt_client.check_health", AsyncMock(return_value=(True, None)))
    monkeypatch.setattr(
        "main.validate_tls_domain",
        lambda domain: TLSValidationResult(valid=True, domain=domain, error=None),
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["checks"]["telemt_api"]["ok"] is True
    assert body["checks"]["tls_domain"]["ok"] is True


async def test_health_degraded_when_telemt_unreachable(monkeypatch):
    monkeypatch.setattr("main.telemt_client.check_health", AsyncMock(return_value=(False, "TeleMT API unreachable")))
    monkeypatch.setattr(
        "main.validate_tls_domain",
        lambda domain: TLSValidationResult(valid=True, domain=domain, error=None),
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.get("/health")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "degraded"
    assert body["checks"]["telemt_api"]["ok"] is False
    assert body["checks"]["tls_domain"]["ok"] is True


async def test_health_degraded_when_tls_domain_invalid(monkeypatch):
    monkeypatch.setattr("main.telemt_client.check_health", AsyncMock(return_value=(True, None)))
    monkeypatch.setattr(
        "main.validate_tls_domain",
        lambda domain: TLSValidationResult(valid=False, domain=domain, error="DNS resolution failed"),
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.get("/health")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "degraded"
    assert body["checks"]["telemt_api"]["ok"] is True
    assert body["checks"]["tls_domain"]["ok"] is False
