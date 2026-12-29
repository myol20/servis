"""Outbound request guard against server-side request forgery."""

import http.client
import ipaddress
import socket
import ssl
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urlsplit

Resolver = Callable[[str, int], list[str]]


class UnsafeUrlError(ValueError):
    """The URL is not an acceptable outbound destination."""


def system_resolver(host: str, port: int) -> list[str]:
    infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    return [str(info[4][0]) for info in infos]


def is_public_address(address: str) -> bool:
    ip = ipaddress.ip_address(address.split("%", 1)[0])
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.ipv4_mapped is not None:
            ip = ip.ipv4_mapped
        elif ip.sixtofour is not None or ip.teredo is not None:
            return False
    return ip.is_global and not ip.is_multicast and not ip.is_reserved


@dataclass(frozen=True)
class Destination:
    scheme: str
    host: str
    port: int
    path: str


def parse_destination(url: str, *, allow_http: bool, allow_private: bool) -> Destination:
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        raise UnsafeUrlError("malformed URL") from None
    allowed = {"https", "http"} if allow_http else {"https"}
    host = (parts.hostname or "").rstrip(".").lower()
    if parts.scheme not in allowed or not host:
        raise UnsafeUrlError("unsupported scheme or missing host")
    if parts.username is not None or parts.password is not None:
        raise UnsafeUrlError("credentials in URL are not allowed")
    if not allow_private:
        if host == "localhost" or host.endswith((".localhost", ".local", ".internal")):
            raise UnsafeUrlError("internal host")
        try:
            literal = ipaddress.ip_address(host)
        except ValueError:
            literal = None
        if literal is not None and not is_public_address(str(literal)):
            raise UnsafeUrlError("non-public address")
    path = parts.path or "/"
    if parts.query:
        path = f"{path}?{parts.query}"
    default_port = 443 if parts.scheme == "https" else 80
    return Destination(parts.scheme, host, port or default_port, path)


def resolve_destination(
    destination: Destination, *, allow_private: bool, resolver: Resolver = system_resolver
) -> str:
    addresses = resolver(destination.host, destination.port)
    if not addresses:
        raise UnsafeUrlError("host did not resolve")
    if not allow_private and not all(is_public_address(a) for a in addresses):
        raise UnsafeUrlError("host resolves to a non-public address")
    return addresses[0]


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, host: str, port: int, address: str, timeout: float) -> None:
        self._tls = ssl.create_default_context()
        super().__init__(host, port, timeout=timeout, context=self._tls)
        self._address = address

    def connect(self) -> None:
        raw = socket.create_connection((self._address, self.port), self.timeout)
        self.sock = self._tls.wrap_socket(raw, server_hostname=self.host)


class _PinnedHTTPConnection(http.client.HTTPConnection):
    def __init__(self, host: str, port: int, address: str, timeout: float) -> None:
        super().__init__(host, port, timeout=timeout)
        self._address = address

    def connect(self) -> None:
        self.sock = socket.create_connection((self._address, self.port), self.timeout)


def post_json(
    destination: Destination,
    body: bytes,
    headers: dict[str, str],
    *,
    timeout: float,
    max_bytes: int,
    allow_private: bool,
    resolver: Resolver = system_resolver,
) -> bytes:
    """POST to a validated address; redirects are never followed."""
    address = resolve_destination(destination, allow_private=allow_private, resolver=resolver)
    connection_type = (
        _PinnedHTTPSConnection if destination.scheme == "https" else _PinnedHTTPConnection
    )
    connection = connection_type(destination.host, destination.port, address, timeout)
    try:
        connection.request("POST", destination.path, body=body, headers=headers)
        response = connection.getresponse()
        if not 200 <= response.status < 300:
            raise OSError(f"unexpected status {response.status}")
        return response.read(max_bytes)
    except http.client.HTTPException as exc:
        raise OSError(type(exc).__name__) from None
    finally:
        connection.close()
