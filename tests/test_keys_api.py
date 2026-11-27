from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from config import settings
from database import Base, get_db
from main import app


@pytest.fixture
async def client(monkeypatch):
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_maker = async_sessionmaker(engine, expire_on_commit=False)

    async def override_get_db():
        async with session_maker() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db

    mock_telemt = MagicMock()
    mock_telemt.create_user = AsyncMock(return_value={"status": "ok"})
    mock_telemt.delete_user = AsyncMock(return_value=True)
    monkeypatch.setattr("api.keys.telemt_client", mock_telemt)

    mock_scheduler = MagicMock()
    monkeypatch.setattr("api.keys.scheduler", mock_scheduler)

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
        headers={"X-API-Key": settings.MANAGEMENT_API_KEY},
    ) as ac:
        yield ac, mock_telemt

    app.dependency_overrides.clear()
    await engine.dispose()


async def test_get_key_by_telegram_id_not_found(client):
    ac, _ = client
    response = await ac.get("/keys/telegram/999999")
    assert response.status_code == 404
    assert response.json()["detail"] == "Key for this user not found"


async def test_get_key_by_telegram_id_returns_existing_with_current_domain(client, monkeypatch):
    ac, mock_telemt = client
    monkeypatch.setattr(settings, "TLS_DOMAIN", "ozon.ru")

    create_resp = await ac.post("/keys/permanent", params={"tg_user_id": 12345})
    assert create_resp.status_code == 200
    created = create_resp.json()

    monkeypatch.setattr(settings, "TLS_DOMAIN", "vk.com")
    get_resp = await ac.get("/keys/telegram/12345")
    assert get_resp.status_code == 200
    fetched = get_resp.json()

    assert fetched["id"] == created["id"]
    assert fetched["username"] == created["username"]
    assert fetched["secret"] == created["secret"]
    assert fetched["proxy_url"].endswith("vk.com".encode().hex())
    assert mock_telemt.create_user.await_count == 1
    assert mock_telemt.delete_user.await_count == 0


async def test_create_permanent_key_get_or_create_default(client):
    ac, mock_telemt = client

    first_resp = await ac.post("/keys/permanent", params={"tg_user_id": 54321, "max_ips": 2})
    assert first_resp.status_code == 200
    first_data = first_resp.json()

    second_resp = await ac.post("/keys/permanent", params={"tg_user_id": 54321, "max_ips": 2})
    assert second_resp.status_code == 200
    second_data = second_resp.json()

    assert second_data["id"] == first_data["id"]
    assert second_data["username"] == first_data["username"]
    assert second_data["secret"] == first_data["secret"]
    assert second_data["proxy_url"] == first_data["proxy_url"]
    assert mock_telemt.create_user.await_count == 1
    assert mock_telemt.delete_user.await_count == 0


async def test_create_permanent_key_force_recreate(client):
    ac, mock_telemt = client

    first_resp = await ac.post("/keys/permanent", params={"tg_user_id": 77777})
    assert first_resp.status_code == 200
    first_data = first_resp.json()

    recreate_resp = await ac.post(
        "/keys/permanent",
        params={"tg_user_id": 77777, "force_recreate": True},
    )
    assert recreate_resp.status_code == 200
    recreate_data = recreate_resp.json()

    assert recreate_data["username"] != first_data["username"]
    assert recreate_data["secret"] != first_data["secret"]
    assert mock_telemt.delete_user.await_count == 1
    mock_telemt.delete_user.assert_awaited_with(first_data["username"])
    assert mock_telemt.create_user.await_count == 2
