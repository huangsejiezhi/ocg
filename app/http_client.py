"""Small urllib-based HTTP layer shared by API, exchange-rate and updater code."""
from __future__ import annotations

import json
import socket
import ssl
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

from .logging_utils import get_logger, redact_text

logger = get_logger(__name__)


class HTTPClientError(RuntimeError):
    """A request could not be completed or decoded."""


@dataclass(frozen=True)
class ProxyConfig:
    enabled: bool | None
    url: str = ""

    @property
    def explicit(self) -> bool:
        return self.enabled is not None

    @property
    def usable_url(self) -> str:
        value = self.url.strip()
        if not value:
            return ""
        parsed = urlparse(value)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("代理地址必须是 http:// 或 https:// URL")
        return value


def proxy_config(settings: dict[str, Any] | None = None) -> ProxyConfig:
    """Read the existing settings store without creating a second config system."""
    if settings is None:
        try:
            from . import db

            settings = db.get_settings()
        except Exception as exc:  # noqa: BLE001 - proxy settings must not break requests
            logger.debug("reading proxy settings failed: %s", redact_text(exc))
            settings = {}
    enabled = settings.get("proxy_enabled")
    if enabled is not None:
        enabled = bool(enabled)
    return ProxyConfig(enabled=enabled, url=str(settings.get("proxy_url") or ""))


def build_opener(settings: dict[str, Any] | None = None):
    """Build an opener for explicit proxy settings.

    With no explicit setting, returning ``None`` preserves urllib's normal
    environment proxy handling (HTTP_PROXY/HTTPS_PROXY/NO_PROXY).
    """
    config = proxy_config(settings)
    if config.enabled is None:
        return None
    if not config.enabled:
        return urllib.request.build_opener(urllib.request.ProxyHandler({}))
    proxy_url = config.usable_url
    if not proxy_url:
        raise ValueError("已启用代理，但未配置代理地址")
    handler = urllib.request.ProxyHandler({"http": proxy_url, "https": proxy_url})
    return urllib.request.build_opener(handler)


def open_request(request: urllib.request.Request, *, timeout: float, settings: dict[str, Any] | None = None):
    opener = build_opener(settings)
    if opener is None:
        return urllib.request.urlopen(request, timeout=timeout)
    return opener.open(request, timeout=timeout)


def request_bytes(
    url: str,
    *,
    headers: dict[str, str] | None = None,
    timeout: float = 15.0,
    max_bytes: int = 4 << 20,
    settings: dict[str, Any] | None = None,
) -> bytes:
    request = urllib.request.Request(url, headers=headers or {})
    try:
        with open_request(request, timeout=timeout, settings=settings) as response:
            status_value = getattr(response, "status", None)
            status = int(status_value if status_value is not None else response.getcode())
            if status < 200 or status >= 300:
                raise HTTPClientError(f"HTTP {status}")
            return response.read(max_bytes)
    except HTTPClientError:
        raise
    except Exception as exc:
        message = classify_error(exc, settings=settings)
        raise HTTPClientError(message) from exc


def request_text(
    url: str,
    *,
    headers: dict[str, str] | None = None,
    timeout: float = 15.0,
    max_bytes: int = 4 << 20,
    settings: dict[str, Any] | None = None,
) -> str:
    return request_bytes(
        url,
        headers=headers,
        timeout=timeout,
        max_bytes=max_bytes,
        settings=settings,
    ).decode("utf-8", errors="replace")


def request_json(
    url: str,
    *,
    headers: dict[str, str] | None = None,
    timeout: float = 15.0,
    max_bytes: int = 4 << 20,
    settings: dict[str, Any] | None = None,
) -> Any:
    text = request_text(
        url,
        headers=headers,
        timeout=timeout,
        max_bytes=max_bytes,
        settings=settings,
    )
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise HTTPClientError("HTTP 响应不是有效 JSON") from exc


def classify_error(exc: BaseException, *, settings: dict[str, Any] | None = None) -> str:
    """Return a user-facing category without exposing cookies or credentials."""
    config = proxy_config(settings)
    text = redact_text(exc)
    lower = text.lower()
    if isinstance(exc, urllib.error.HTTPError):
        return f"OpenCode API 返回错误 (HTTP {exc.code})"
    if "proxy" in lower or "tunnel" in lower or (config.enabled is True and isinstance(exc, (urllib.error.URLError, OSError))):
        return f"代理不可达: {text}"
    if isinstance(exc, (TimeoutError, socket.timeout, ConnectionResetError, ssl.SSLError, urllib.error.URLError, OSError)):
        return f"OpenCode 服务不可达: {text}"
    return f"网络请求失败: {text}"
