"""SSRF protection and safe URL validation for monitored application targets."""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

from app.core.config import Settings, get_settings

ALLOWED_SCHEMES = {"http", "https"}
BLOCKED_HOSTNAMES = {
    "localhost",
    "metadata.google.internal",
    "metadata",
    "kubernetes.default.svc",
}
CLOUD_METADATA_IPS = {
    ipaddress.ip_address("169.254.169.254"),
    ipaddress.ip_address("169.254.170.2"),
    ipaddress.ip_address("100.100.100.200"),
}


class SSRFValidationError(ValueError):
    """Raised when a target URL violates SSRF or URL safety rules."""


def _is_forbidden_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """Return True if IP address is non-public or targets sensitive infrastructure."""
    if ip_obj in CLOUD_METADATA_IPS:
        return True
    return (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


def validate_target_url(
    url: str,
    *,
    settings: Settings | None = None,
    resolve_dns: bool = True,
) -> str:
    """Validate that a user-submitted monitoring target URL is safe to probe.

    Protections:
    - Restricts scheme strictly to http/https
    - Rejects embedded credentials (user:pass@host)
    - Blocks cloud metadata endpoints unconditionally
    - Blocks loopback, private (RFC1918), link-local, multicast, reserved, and unspecified IPs
      unless explicitly permitted via `MONITORING_ALLOW_PRIVATE_TARGETS=true` or listed in
      `MONITORING_ALLOWED_HOSTS` (for controlled local development / demo target apps).
    """
    cfg = settings or get_settings()
    cleaned = (url or "").strip()
    if not cleaned:
        raise SSRFValidationError("Target URL is required.")
    if len(cleaned) > 2048:
        raise SSRFValidationError("Target URL is too long (max 2048 characters).")

    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in ALLOWED_SCHEMES:
        raise SSRFValidationError("Only http:// and https:// URLs are allowed.")
    if not parsed.hostname:
        raise SSRFValidationError("Target URL must include a valid hostname.")
    if parsed.username or parsed.password:
        raise SSRFValidationError("Embedded credentials in target URLs are not allowed.")

    hostname = parsed.hostname.lower().rstrip(".")
    allow_private = cfg.monitoring_allow_private_targets
    allowlisted = hostname in cfg.allowed_host_set

    # Always block cloud metadata hostnames even in dev mode
    if hostname in {"metadata.google.internal", "metadata"}:
        raise SSRFValidationError(f"Host '{hostname}' is blocked for security reasons.")

    if not allow_private and not allowlisted and hostname in BLOCKED_HOSTNAMES:
        raise SSRFValidationError(
            f"Internal host '{hostname}' is blocked by SSRF protection. "
            "Configure MONITORING_ALLOW_PRIVATE_TARGETS=true or MONITORING_ALLOWED_HOSTS only for controlled testing."
        )

    # Check if hostname is a literal IP address
    literal_ip: ipaddress.IPv4Address | ipaddress.IPv6Address | None = None
    try:
        literal_ip = ipaddress.ip_address(hostname)
    except ValueError:
        literal_ip = None

    if literal_ip is not None:
        if literal_ip in CLOUD_METADATA_IPS:
            raise SSRFValidationError("Cloud metadata IP addresses are unconditionally blocked.")
        if not allow_private and not allowlisted and _is_forbidden_ip(literal_ip):
            raise SSRFValidationError(
                f"Target IP '{literal_ip}' is in a private/internal range and is blocked by SSRF protection."
            )
        return cleaned

    if resolve_dns and not allowlisted:
        try:
            addr_info = socket.getaddrinfo(hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
        except socket.gaierror:
            # Allow registration of domains that may currently be unreachable so the monitor
            # can record DNS failures as real DOWN events, unless hostname is obviously invalid.
            return cleaned

        resolved_ips = {info[4][0] for info in addr_info if info[4]}
        for ip_str in resolved_ips:
            # Strip IPv6 scope ID if present
            base_ip = ip_str.split("%", 1)[0]
            try:
                ip_obj = ipaddress.ip_address(base_ip)
            except ValueError:
                continue
            if ip_obj in CLOUD_METADATA_IPS:
                raise SSRFValidationError("Target resolves to a blocked cloud metadata IP address.")
            if not allow_private and _is_forbidden_ip(ip_obj):
                raise SSRFValidationError(
                    f"Target host '{hostname}' resolves to private/internal IP '{ip_obj}', "
                    "which is blocked by SSRF protection."
                )

    return cleaned
