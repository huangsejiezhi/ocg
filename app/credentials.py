"""Credential protection helpers.

Windows builds use the current user's DPAPI, so no application-wide key is
stored in source or configuration.  Non-Windows development environments keep
the legacy plaintext fallback so the application remains runnable; the
database migration path is still exercised there and the limitation is
reported in the documentation/logs.
"""
from __future__ import annotations

import base64
import ctypes
import sys
from ctypes import wintypes

from .logging_utils import get_logger, redact_secret

logger = get_logger(__name__)
PREFIX = "dpapi1:"


class CredentialError(RuntimeError):
    """Raised when a protected credential cannot be decoded."""


def secure_storage_available() -> bool:
    return sys.platform == "win32"


if sys.platform == "win32":

    class _DataBlob(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_ubyte))]


def _dpapi_transform(value: bytes, *, decrypt: bool) -> bytes:
    if sys.platform != "win32":
        raise CredentialError("Windows DPAPI is unavailable on this platform")
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    fn = crypt32.CryptUnprotectData if decrypt else crypt32.CryptProtectData
    fn.argtypes = [
        ctypes.POINTER(_DataBlob),
        ctypes.c_void_p,
        ctypes.POINTER(_DataBlob),
        ctypes.c_void_p,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(_DataBlob),
    ]
    fn.restype = wintypes.BOOL
    source_buf = ctypes.create_string_buffer(value)
    source = _DataBlob(len(value), ctypes.cast(source_buf, ctypes.POINTER(ctypes.c_ubyte)))
    output = _DataBlob()
    if not fn(ctypes.byref(source), None, None, None, None, 0, ctypes.byref(output)):
        code = ctypes.get_last_error()
        raise CredentialError(f"DPAPI operation failed (Win32 {code})")
    try:
        return ctypes.string_at(output.pbData, output.cbData)
    finally:
        kernel32.LocalFree(output.pbData)


def protect_token(token: str) -> str | None:
    """Protect *token* and return a tagged value, or ``None`` if unavailable."""
    value = token.strip()
    if not value:
        return ""
    if not secure_storage_available():
        return None
    encrypted = _dpapi_transform(value.encode("utf-8"), decrypt=False)
    return PREFIX + base64.b64encode(encrypted).decode("ascii")


def unprotect_token(stored: str) -> str:
    """Decode a tagged DPAPI value."""
    if not stored.startswith(PREFIX):
        return stored
    if not secure_storage_available():
        raise CredentialError("DPAPI credential cannot be read outside Windows")
    try:
        encrypted = base64.b64decode(stored[len(PREFIX):], validate=True)
        plain = _dpapi_transform(encrypted, decrypt=True)
        return plain.decode("utf-8")
    except (ValueError, UnicodeDecodeError, ctypes.ArgumentError) as exc:
        raise CredentialError("invalid protected credential") from exc


def safe_token_label(token: str) -> str:
    """A redacted token label suitable for diagnostic messages."""
    value = token.strip()
    if value.lower().startswith("auth="):
        value = value[5:]
    return redact_secret(value)
