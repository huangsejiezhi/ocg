"""Small logging helpers shared by the desktop app.

The packaged application normally has no console, so logs are written to a
rotating file in the user's temporary directory.  Secret-looking values are
redacted before they reach the log formatter.
"""
from __future__ import annotations

import logging
import os
import re
import tempfile
from logging.handlers import RotatingFileHandler
from typing import Any

_LOGGER_NAME = "ocgmonitor"
_LOG_PATH = os.path.join(tempfile.gettempdir(), "ocgmonitor.log")
_CONFIGURED = False

_SECRET_KEY_RE = re.compile(
    r"""(?ix)
    (?P<prefix>
        \b(?:authorization|cookie|access[_-]?token|token|auth|session(?:[_-]?id)?)\b
        \s*[\"']?\s*[:=]\s*[\"']?(?:bearer\s+)?
    )
    (?P<value>[^\"'\s,;&}]+)
    """
)
_AUTH_VALUE_RE = re.compile(
    r"""(?ix)
    (?P<prefix>\bauth\s*[:=]\s*[\"']?)
    (?P<value>[^\"'\s,;&}]+)
    """
)


def redact_secret(value: Any, *, keep: int = 3) -> str:
    """Return a short, non-sensitive representation of a token-like value."""
    text = "" if value is None else str(value)
    if len(text) <= keep * 2:
        return "***"
    return f"{text[:keep]}***{text[-keep:]}"


def redact_text(value: Any) -> str:
    """Redact token/cookie/authorization values embedded in an error message."""
    text = "" if value is None else str(value)

    def replace(match: re.Match[str]) -> str:
        return match.group("prefix") + redact_secret(match.group("value"))

    text = _AUTH_VALUE_RE.sub(replace, text)
    return _SECRET_KEY_RE.sub(replace, text)


class _RedactingFormatter(logging.Formatter):
    """Redact the final rendered message, including exception tracebacks."""

    def format(self, record: logging.LogRecord) -> str:
        return redact_text(super().format(record))


def get_logger(name: str | None = None) -> logging.Logger:
    """Get an application logger and configure the file sink once."""
    global _CONFIGURED
    logger = logging.getLogger(name or _LOGGER_NAME)
    if not _CONFIGURED:
        root = logging.getLogger(_LOGGER_NAME)
        root.setLevel(logging.INFO)
        root.propagate = False
        if not root.handlers:
            try:
                handler = RotatingFileHandler(
                    _LOG_PATH,
                    maxBytes=1 << 20,
                    backupCount=2,
                    encoding="utf-8",
                )
                handler.setFormatter(
                    _RedactingFormatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
                )
                root.addHandler(handler)
            except OSError:
                # Last-resort stderr logging keeps diagnostics available even
                # when the temp directory is read-only.
                fallback = logging.StreamHandler()
                fallback.setFormatter(
                    _RedactingFormatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
                )
                root.addHandler(fallback)
        _CONFIGURED = True
    if logger is not logging.getLogger(_LOGGER_NAME):
        logger.setLevel(logging.INFO)
        logger.propagate = True
    return logger


logger = get_logger()
