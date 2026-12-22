"""Tests for SSRF protection and safe monitoring URL validation."""

import pytest

from app.core.config import Settings
from app.core.ssrf import SSRFValidationError, validate_target_url


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://localhost:8000/health",
        "http://127.0.0.1:8080/internal",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.1/admin",
        "http://192.168.1.10/status",
        "http://metadata.google.internal/computeMetadata/v1/",
        "file:///etc/passwd",
        "ftp://example.com/file",
        "https://user:pass@example.com/health",
    ],
)
def test_ssrf_blocks_unsafe_urls_by_default(bad_url):
    cfg = Settings(monitoring_allow_private_targets=False, monitoring_allowed_hosts="")
    with pytest.raises(SSRFValidationError):
        validate_target_url(bad_url, settings=cfg, resolve_dns=False)


def test_ssrf_allows_public_https_and_explicit_allowlist():
    cfg = Settings(monitoring_allow_private_targets=False, monitoring_allowed_hosts="127.0.0.1")
    assert validate_target_url("https://example.com/health", settings=cfg, resolve_dns=False)
    assert validate_target_url("http://127.0.0.1:9001/health", settings=cfg, resolve_dns=False)
    # Metadata IP remains unconditionally blocked even when private targets are allowed
    cfg_dev = Settings(monitoring_allow_private_targets=True)
    with pytest.raises(SSRFValidationError):
        validate_target_url("http://169.254.169.254/latest/meta-data/", settings=cfg_dev, resolve_dns=False)
