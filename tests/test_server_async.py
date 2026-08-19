"""后台异步刷新测试: 汇率/配额网络请求不得阻塞 HTTP 响应路径."""
from __future__ import annotations

import threading
import time

import pytest

from app import db, server
from app.opencode_api import QuotaResult


@pytest.fixture(autouse=True)
def reset_caches(tmp_path):
    db.close_db()
    db.set_data_dir(str(tmp_path))
    db.get_db()

    old_exchange = dict(server._exchange_cache)
    old_quota = dict(server._quota_cache)
    old_quota_fail_at = server._quota_fail_at
    server._exchange_cache.update(at=0.0, usd_cny=7.2)
    server._quota_cache.update(at=0.0, data=None)
    server._quota_fail_at = 0.0
    yield
    server._exchange_cache.update(old_exchange)
    server._quota_cache.update(old_quota)
    server._quota_fail_at = old_quota_fail_at
    db.close_db()
    db.set_data_dir(None)


def _wait_until_false(flag_holder: str, timeout: float = 2.0) -> None:
    deadline = time.monotonic() + timeout
    while getattr(server, flag_holder) and time.monotonic() < deadline:
        time.sleep(0.01)


def test_exchange_refresh_runs_in_background(monkeypatch: pytest.MonkeyPatch) -> None:
    entered = threading.Event()
    release = threading.Event()

    def fake_refresh() -> float:
        entered.set()
        release.wait(timeout=5)
        return 7.2

    monkeypatch.setattr(server, "_refresh_exchange_now", fake_refresh)
    try:
        start = time.monotonic()
        assert server._get_usd_cny() == 7.2
        assert time.monotonic() - start < 0.5  # 调用线程未等待网络
        assert entered.wait(1)
        assert server._exchange_refreshing is True
    finally:
        release.set()
    _wait_until_false("_exchange_refreshing")
    assert server._exchange_refreshing is False


def test_manual_quota_refresh_runs_in_background(monkeypatch: pytest.MonkeyPatch) -> None:
    entered = threading.Event()
    release = threading.Event()

    def fake_fetch_quota(token: str, workspace_hint: str) -> QuotaResult:
        entered.set()
        release.wait(timeout=5)
        return QuotaResult(
            name="Default",
            workspace_id=workspace_hint,
            success=True,
            updated_at="2025-08-16T10:00:00Z",
        )

    monkeypatch.setattr(server, "fetch_quota", fake_fetch_quota)
    db.save_token("auth=test-token", "Default")
    try:
        start = time.monotonic()
        server._refresh_quota_now()
        assert time.monotonic() - start < 0.5  # 手动刷新不再同步等待
        assert entered.wait(1)
        assert server._quota_refreshing is True
    finally:
        release.set()
    _wait_until_false("_quota_refreshing")
    assert server._quota_refreshing is False
    assert server._quota_cache["data"]["success"] is True
