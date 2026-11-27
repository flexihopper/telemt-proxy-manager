import socket
import ssl
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class TLSValidationResult:
    valid: bool
    domain: str
    error: Optional[str] = None

    def __bool__(self) -> bool:
        return self.valid


def validate_tls_domain(domain: str, timeout: float = 5.0) -> TLSValidationResult:
    """Проверяет DNS-резолвинг и реальный TLS-handshake (SNI) для домена маскировки."""
    cleaned = domain.strip()
    if not cleaned:
        return TLSValidationResult(valid=False, domain=domain, error="TLS_DOMAIN is empty")

    try:
        addr_info = socket.getaddrinfo(cleaned, 443, type=socket.SOCK_STREAM)
    except (socket.gaierror, OSError) as exc:
        return TLSValidationResult(
            valid=False,
            domain=cleaned,
            error=f"DNS resolution failed for '{cleaned}': {exc}",
        )

    if not addr_info:
        return TLSValidationResult(
            valid=False,
            domain=cleaned,
            error=f"No DNS records (A/AAAA) found for '{cleaned}'",
        )

    context = ssl.create_default_context()
    try:
        with socket.create_connection((cleaned, 443), timeout=timeout) as sock:
            with context.wrap_socket(sock, server_hostname=cleaned) as ssock:
                cert = ssock.getpeercert()
                if not cert:
                    return TLSValidationResult(
                        valid=False,
                        domain=cleaned,
                        error=f"TLS handshake for '{cleaned}' returned an empty certificate",
                    )
    except ssl.SSLError as exc:
        return TLSValidationResult(
            valid=False,
            domain=cleaned,
            error=f"TLS handshake failed for '{cleaned}': {exc}",
        )
    except (TimeoutError, socket.timeout) as exc:
        return TLSValidationResult(
            valid=False,
            domain=cleaned,
            error=f"TLS connection timed out for '{cleaned}': {exc}",
        )
    except OSError as exc:
        return TLSValidationResult(
            valid=False,
            domain=cleaned,
            error=f"TLS connection failed for '{cleaned}': {exc}",
        )

    return TLSValidationResult(valid=True, domain=cleaned, error=None)
