"""检查 GitHub Releases 是否有新版本 (轻量更新提示, 不自动下载替换).

仓库地址已确定，但正式版本发布前自动更新仍处于安全禁用状态。
发布正式版本后，再将 ENABLED 设为 True。
"""
from __future__ import annotations

import re
from typing import Any

from . import __version__, http_client
from .logging_utils import get_logger, redact_text

logger = get_logger(__name__)

# 正式版本发布前不要启用自动更新。
ENABLED = False
REPO = "huangsejiezhi/ocg"
RELEASES_URL = f"https://api.github.com/repos/{REPO}/releases/latest"
RELEASE_PAGE_URL = f"https://github.com/{REPO}/releases/latest"
_TIMEOUT = 8  # 秒; GitHub 直连可能超时, 快速失败避免卡住 UI

_TAG_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)(?:[-+].*)?$")


def _parse_version(text: str) -> tuple[int, int, int] | None:
    m = _TAG_RE.match((text or "").strip())
    if not m:
        return None
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


def check_update() -> dict[str, Any]:
    """检查更新；未配置仓库时安全返回禁用状态，不发起网络请求。"""
    if not ENABLED:
        return {
            "enabled": False,
            "has_update": False,
            "current": __version__,
            "latest": "",
            "release_url": RELEASE_PAGE_URL,
            "notes": "Auto-update remains disabled until formal releases are published.",
        }

    try:
        data = http_client.request_json(
            RELEASES_URL,
            headers={"User-Agent": f"ocgmonitor/{__version__}", "Accept": "application/vnd.github+json"},
            timeout=_TIMEOUT,
        )
    except Exception as exc:
        logger.warning("update request failed: %s", redact_text(exc))
        raise
    if not isinstance(data, dict):
        raise TypeError("GitHub update response is not an object")

    tag = data.get("tag_name") or ""
    latest = _parse_version(tag)
    current = _parse_version(__version__)
    release_url = data.get("html_url") or RELEASE_PAGE_URL
    notes = (data.get("body") or "").strip()

    has_update = bool(latest and current and latest > current)
    return {
        "enabled": True,
        "has_update": has_update,
        "current": __version__,
        "latest": tag,
        "release_url": release_url,
        "notes": notes[:600],
    }
