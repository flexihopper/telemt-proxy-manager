import ipaddress
import os
import re
import sys

from services.tls_validator import validate_tls_domain


def _parse_bool(raw: str) -> bool:
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _parse_trusted_cidrs(raw: str) -> list[str]:
    cidrs: list[str] = []
    for item in raw.split(","):
        cleaned = item.strip().strip('"').strip("'")
        if not cleaned:
            continue
        net = ipaddress.ip_network(cleaned, strict=False)
        if str(net) in {"0.0.0.0/0", "::/0"}:
            raise ValueError(
                "Запрещено указывать 0.0.0.0/0 или ::/0 в PROXY_PROTOCOL_TRUSTED_CIDRS — укажите конкретный IP релея (/32)."
            )
        cidrs.append(str(net))
    return cidrs


def configure():
    # 1. Загружаем переменные из .env
    env_vars = {}
    if os.path.exists(".env"):
        with open(".env") as f:
            for line in f:
                if "=" in line and not line.startswith("#"):
                    key, value = line.strip().split("=", 1)
                    env_vars[key.strip()] = value.strip().strip('"')

    # Если в .env нет ключей, используем дефолты
    tls_domain = env_vars.get("TLS_DOMAIN", "ozon.ru")
    auth_header = env_vars.get("TELEMT_AUTH_HEADER", "")  # По умолчанию пустой
    proxy_protocol = _parse_bool(env_vars.get("PROXY_PROTOCOL", "false"))
    raw_trusted_cidrs = env_vars.get("PROXY_PROTOCOL_TRUSTED_CIDRS", "")

    trusted_cidrs: list[str] = []
    if proxy_protocol:
        try:
            trusted_cidrs = _parse_trusted_cidrs(raw_trusted_cidrs)
        except ValueError as e:
            print(f"❌ Ошибка PROXY_PROTOCOL_TRUSTED_CIDRS: {e}")
            print("⚠️  telemt_config/config.toml не изменён, контейнер не перезапущен.")
            sys.exit(1)

        if not trusted_cidrs:
            print("❌ Ошибка: при PROXY_PROTOCOL=true необходимо указать PROXY_PROTOCOL_TRUSTED_CIDRS (например, <MSK_IP>/32).")
            print("⚠️  telemt_config/config.toml не изменён, контейнер не перезапущен.")
            sys.exit(1)

    print(f"🔎 Проверяю TLS_DOMAIN '{tls_domain}' (DNS + TLS handshake)...")
    validation = validate_tls_domain(tls_domain)
    if not validation.valid:
        print(f"❌ Ошибка проверки TLS_DOMAIN '{tls_domain}': {validation.error}")
        print("⚠️  telemt_config/config.toml не изменён, контейнер не перезапущен.")
        sys.exit(1)

    config_path = "telemt_config/config.toml"
    if not os.path.exists(config_path):
        print(f"❌ Ошибка: {config_path} не найден. Сначала запустите: docker compose up -d")
        return

    print(f"🔍 Настраиваю {config_path}...")

    with open(config_path, "r") as f:
        content = f.read()

    # 2. Делаем надежные замены через regex
    # Разрешаем доступ со всех IP для API
    content = re.sub(r'whitelist = \["127\.0\.0\.0/8"\]', 'whitelist = ["0.0.0.0/0"]', content)

    # Ставим домен для маскировки
    content = re.sub(r'tls_domain = ".*"', f'tls_domain = "{tls_domain}"', content)

    # Настраиваем PROXY protocol из .env
    content = re.sub(
        r"proxy_protocol = (?:true|false)",
        f"proxy_protocol = {'true' if proxy_protocol else 'false'}",
        content,
    )
    if proxy_protocol:
        formatted_cidrs = ", ".join(f'"{cidr}"' for cidr in trusted_cidrs)
        content = re.sub(
            r"proxy_protocol_trusted_cidrs = \[.*?\]",
            f"proxy_protocol_trusted_cidrs = [{formatted_cidrs}]",
            content,
            flags=re.DOTALL,
        )

    # Если в конфиге вообще нет auth_header или он пустой, а в .env есть - можем прописать (но пока оставляем по желанию)
    if auth_header:
        content = re.sub(r'auth_header = ".*"', f'auth_header = "{auth_header}"', content)

    with open(config_path, "w") as f:
        f.write(content)

    print("✅ Готово! Параметры из .env применены.")
    print(f"   - Domain: {tls_domain}")
    print(f"   - Proxy protocol: {'enabled' if proxy_protocol else 'disabled'}")
    if proxy_protocol:
        print(f"   - Trusted CIDRs: {trusted_cidrs}")

    # Перезапуск
    print("\n♻️ Перезапускаю контейнеры...")
    os.system("docker compose restart telemt")


if __name__ == "__main__":
    configure()
