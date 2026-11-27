import socket
import ssl
from unittest.mock import MagicMock

from services.tls_validator import validate_tls_domain


def test_validate_tls_domain_success(monkeypatch):
    mock_ssock = MagicMock()
    mock_ssock.getpeercert.return_value = {"subject": ((("commonName", "ozon.ru"),),)}
    mock_ssock.__enter__.return_value = mock_ssock
    mock_ssock.__exit__.return_value = False

    mock_sock = MagicMock()
    mock_sock.__enter__.return_value = mock_sock
    mock_sock.__exit__.return_value = False

    mock_ctx = MagicMock()
    mock_ctx.wrap_socket.return_value = mock_ssock

    monkeypatch.setattr(
        socket, "getaddrinfo", lambda *args, **kwargs: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("1.2.3.4", 443))]
    )
    monkeypatch.setattr(socket, "create_connection", lambda *args, **kwargs: mock_sock)
    monkeypatch.setattr(ssl, "create_default_context", lambda: mock_ctx)

    result = validate_tls_domain("ozon.ru")
    assert result.valid is True
    assert bool(result) is True
    assert result.domain == "ozon.ru"
    assert result.error is None
    mock_ctx.wrap_socket.assert_called_once_with(mock_sock, server_hostname="ozon.ru")


def test_validate_tls_domain_dns_error(monkeypatch):
    def raise_gaierror(*args, **kwargs):
        raise socket.gaierror(-2, "Name or service not known")

    monkeypatch.setattr(socket, "getaddrinfo", raise_gaierror)

    result = validate_tls_domain("windowsupdate.com")
    assert result.valid is False
    assert bool(result) is False
    assert result.error is not None
    assert "DNS" in result.error


def test_validate_tls_domain_tls_error(monkeypatch):
    mock_sock = MagicMock()
    mock_sock.__enter__.return_value = mock_sock
    mock_sock.__exit__.return_value = False

    mock_ctx = MagicMock()
    mock_ctx.wrap_socket.side_effect = ssl.SSLCertVerificationError("certificate verify failed")

    monkeypatch.setattr(
        socket, "getaddrinfo", lambda *args, **kwargs: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("1.2.3.4", 443))]
    )
    monkeypatch.setattr(socket, "create_connection", lambda *args, **kwargs: mock_sock)
    monkeypatch.setattr(ssl, "create_default_context", lambda: mock_ctx)

    result = validate_tls_domain("bad-tls.example.com")
    assert result.valid is False
    assert result.error is not None
    assert "TLS" in result.error


def test_validate_tls_domain_empty():
    result = validate_tls_domain("   ")
    assert result.valid is False
    assert result.error is not None
    assert "empty" in result.error
