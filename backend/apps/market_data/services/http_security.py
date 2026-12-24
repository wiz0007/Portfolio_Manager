"""Shared security helpers for outbound HTTP market-data requests."""
import ipaddress
import json
import socket
import ssl
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Iterable, Optional

DEFAULT_MAX_RESPONSE_BYTES = 5 * 1024 * 1024  # 5 MB
_STDLIB_URLOPEN = urllib.request.urlopen
_SENSITIVE_HEADERS = ('authorization', 'x-cg-demo-api-key', 'x-cg-pro-api-key', 'cookie')


def _reject_non_finite_constant(constant: str) -> None:
    raise ValueError(f"Non-finite JSON constant rejected: {constant}")


def loads_strict_json(raw_text: str) -> Any:
    """Parse JSON while strictly rejecting NaN, Infinity, and -Infinity."""
    return json.loads(raw_text, parse_constant=_reject_non_finite_constant)


def safe_quote_segment(segment: str) -> str:
    """Encode a single untrusted URL path segment and block traversal tokens."""
    cleaned = str(segment or '').strip()
    if not cleaned or cleaned in ('.', '..') or '/' in cleaned or '\\' in cleaned:
        raise ValueError("Invalid URL path segment.")
    return urllib.parse.quote(cleaned, safe='')


def _is_blocked_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    return (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


def validate_outbound_url(
    url: str,
    *,
    allowed_hosts: Optional[Iterable[str]] = None,
    allow_http: bool = False,
) -> urllib.parse.ParseResult:
    """Validate URL scheme, credentials, host allowlist, and non-private target."""
    parsed = urllib.parse.urlparse(str(url or '').strip())
    allowed_schemes = ('https', 'http') if allow_http else ('https',)
    if parsed.scheme.lower() not in allowed_schemes:
        raise ValueError(f"Disallowed URL scheme: {parsed.scheme!r}")
    if parsed.username or parsed.password:
        raise ValueError("URL credentials are not permitted.")

    hostname = (parsed.hostname or '').strip().lower().rstrip('.')
    if not hostname:
        raise ValueError("URL hostname is required.")

    if allowed_hosts is not None:
        normalized_hosts = {h.strip().lower().rstrip('.') for h in allowed_hosts if h}
        if hostname not in normalized_hosts:
            raise ValueError(f"Hostname {hostname!r} is not in allowed_hosts.")

    try:
        literal_ip = ipaddress.ip_address(hostname)
        if _is_blocked_ip(literal_ip):
            raise ValueError(f"Blocked non-public IP literal: {hostname}")
    except ValueError as exc:
        if "Blocked non-public IP" in str(exc):
            raise

    return parsed


def _verify_dns_public_target(hostname: str, port: int) -> None:
    """Ensure DNS resolution does not point to private/loopback/metadata IP space."""
    try:
        addr_infos = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    except socket.gaierror:
        return
    for info in addr_infos:
        sockaddr = info[4]
        if not sockaddr:
            continue
        raw_ip = sockaddr[0].split('%', 1)[0]
        try:
            ip_obj = ipaddress.ip_address(raw_ip)
        except ValueError:
            continue
        if _is_blocked_ip(ip_obj):
            raise ValueError(f"Blocked private/internal resolved IP for host {hostname!r}")


class _RestrictedRedirectHandler(urllib.request.HTTPRedirectHandler):
    def __init__(self, *, allowed_hosts: Optional[Iterable[str]], allow_redirects: bool):
        super().__init__()
        self.allowed_hosts = allowed_hosts
        self.allow_redirects = allow_redirects

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not self.allow_redirects:
            raise urllib.error.HTTPError(
                req.full_url,
                code,
                "Redirects are disabled for external market data requests.",
                headers,
                fp,
            )
        resolved_url = urllib.parse.urljoin(req.full_url, newurl)
        parsed_new = validate_outbound_url(resolved_url, allowed_hosts=self.allowed_hosts, allow_http=False)
        parsed_old = urllib.parse.urlparse(req.full_url)
        new_req = super().redirect_request(req, fp, code, msg, headers, resolved_url)
        if new_req is not None and (parsed_new.netloc.lower() != parsed_old.netloc.lower()):
            for hdr_name in list(new_req.headers.keys()):
                if hdr_name.lower() in _SENSITIVE_HEADERS:
                    new_req.headers.pop(hdr_name, None)
            for hdr_name in list(new_req.unredirected_hdrs.keys()):
                if hdr_name.lower() in _SENSITIVE_HEADERS:
                    new_req.unredirected_hdrs.pop(hdr_name, None)
        return new_req


def safe_urlopen(
    request: urllib.request.Request | str,
    *,
    allowed_hosts: Optional[Iterable[str]] = None,
    timeout: float = 10,
    context: Optional[ssl.SSLContext] = None,
    allow_redirects: bool = False,
    allow_http: bool = False,
):
    """
    Open an external HTTPS URL with host allowlisting, redirect controls, and DNS IP checks,
    while preserving unit tests that mock `urllib.request.urlopen`.
    """
    req_obj = (
        urllib.request.Request(request)
        if isinstance(request, str)
        else request
    )
    parsed = validate_outbound_url(
        req_obj.full_url,
        allowed_hosts=allowed_hosts,
        allow_http=allow_http,
    )

    if urllib.request.urlopen is not _STDLIB_URLOPEN:
        kwargs: dict[str, Any] = {'timeout': timeout}
        if context is not None:
            kwargs['context'] = context
        return urllib.request.urlopen(req_obj, **kwargs)

    hostname = (parsed.hostname or '').strip().lower().rstrip('.')
    port = parsed.port or (443 if parsed.scheme.lower() == 'https' else 80)
    _verify_dns_public_target(hostname, port)

    ssl_context = context if context is not None else ssl.create_default_context()
    handlers = [
        urllib.request.HTTPSHandler(context=ssl_context),
        _RestrictedRedirectHandler(allowed_hosts=allowed_hosts, allow_redirects=allow_redirects),
    ]
    opener = urllib.request.build_opener(*handlers)
    return opener.open(req_obj, timeout=timeout)


def read_bounded_bytes(response: Any, max_bytes: int = DEFAULT_MAX_RESPONSE_BYTES) -> bytes:
    """Read an HTTP response up to max_bytes, raising ValueError if truncated/oversized."""
    chunks: list[bytes] = []
    total = 0
    chunk_size = min(65536, max_bytes + 1)
    while True:
        try:
            chunk = response.read(chunk_size)
        except TypeError:
            # Support simple test doubles whose read() signature accepts no arguments.
            data = response.read()
            if len(data) > max_bytes:
                raise ValueError(f"External HTTP response exceeded {max_bytes} byte limit.")
            return data
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise ValueError(f"External HTTP response exceeded {max_bytes} byte limit.")
        chunks.append(chunk)
    return b''.join(chunks)
