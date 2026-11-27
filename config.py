from pydantic_settings import BaseSettings, SettingsConfigDict

from services.tls_validator import validate_tls_domain

__all__ = ["Settings", "settings", "generate_proxy_url", "validate_tls_domain"]


class Settings(BaseSettings):
    DEBUG: bool = True

    TELEMT_API_URL: str = "http://127.0.0.1:9095/v1"
    TELEMT_AUTH_HEADER: str = "mysecret"

    PROXY_HOST: str = "YOUR_PROXY_HOST"
    PROXY_PORT: int = 443
    TLS_DOMAIN: str = "ozon.ru"

    MANAGEMENT_API_KEY: str = "change_me_in_env"

    DATABASE_URL: str = "sqlite+aiosqlite:///./telemt_keys.db"
    REDIS_URL: str = "redis://localhost:6370/0"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()


def generate_proxy_url(username: str, secret: str) -> str:
    domain_hex = settings.TLS_DOMAIN.encode().hex()
    full_secret = f"ee{secret}{domain_hex}"
    return f"tg://proxy?server={settings.PROXY_HOST}&port={settings.PROXY_PORT}&secret={full_secret}"
