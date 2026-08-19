"""同步流程单元测试: 认证过期标记与同步取消 (不访问真实网络)."""
from __future__ import annotations

import pytest

from app import db, server
from app.opencode_api import AuthError, UsageRecord


@pytest.fixture()
def fresh_db(tmp_path):
    db.close_db()
    db.set_data_dir(str(tmp_path))
    db.get_db()
    yield
    db.close_db()
    db.set_data_dir(None)


@pytest.fixture(autouse=True)
def reset_sync_state():
    with server._sync_lock:
        server._sync_state.update(running=False, cancel_requested=False, auth_expired=False)
    yield
    with server._sync_lock:
        server._sync_state.update(running=False, cancel_requested=False, auth_expired=False)


def test_auth_error_marks_sync_expired(fresh_db, monkeypatch: pytest.MonkeyPatch) -> None:
    db.save_token("auth=test-token", "Default")

    def fake_resolve(hint: str, token: str) -> str:
        raise AuthError("认证失败 (HTTP 401)，请重新登录")

    monkeypatch.setattr(server, "resolve_workspace_id", fake_resolve)

    result = server.sync_usage("incremental")
    assert result["ok"] is False
    assert result["auth_expired"] is True
    assert server._is_auth_expired() is True


def test_sync_can_be_cancelled_between_batches(fresh_db, monkeypatch: pytest.MonkeyPatch) -> None:
    db.save_token("auth=test-token", "Default")
    db.save_settings({"window_days": None})  # 避免窗口边界提前结束循环, 专门测试取消路径
    monkeypatch.setattr(server, "resolve_workspace_id", lambda hint, token: "wrk_1")
    monkeypatch.setattr(server, "PAGE_SIZE", 1)

    calls = 0

    def fake_fetch(token: str, workspace_id: str, pages: list[int]) -> dict[int, object]:
        nonlocal calls
        calls += 1
        if calls == 1:
            assert server.request_cancel_sync() is True
        record = UsageRecord(
            usg_id=f"usg_{calls}",
            created_at="2025-08-16T10:00:00.000Z",
            model="gpt-5",
            provider="opencode",
            input_tokens=1,
            output_tokens=1,
            reasoning_tokens=0,
            cache_read_tokens=0,
            cache_write_5m_tokens=0,
            cache_write_1h_tokens=0,
            cost_raw=1,
            key_id="k1",
            session_id="s1",
        )
        return {pages[0]: [record]}

    monkeypatch.setattr(server, "_fetch_usage_batch", fake_fetch)

    result = server.sync_usage("full")
    assert result["ok"] is True
    assert result["cancelled"] is True
    assert result["inserted"] == 1
    assert calls == 1  # 下一批拉取前应已检测到取消标志
    assert server._sync_state["running"] is False


def test_cancelled_sync_can_be_started_again(fresh_db, monkeypatch: pytest.MonkeyPatch) -> None:
    db.save_token("auth=test-token", "Default")
    db.save_settings({"window_days": None})
    monkeypatch.setattr(server, "resolve_workspace_id", lambda hint, token: "wrk_1")

    calls = 0

    def fake_fetch(token: str, workspace_id: str, pages: list[int]) -> dict[int, object]:
        nonlocal calls
        calls += 1
        if calls == 1:
            assert server.request_cancel_sync() is True
        record = UsageRecord(
            usg_id="usg_restart",
            created_at="2025-08-16T10:00:00.000Z",
            model="gpt-5",
            provider="opencode",
            input_tokens=1,
            output_tokens=1,
            reasoning_tokens=0,
            cache_read_tokens=0,
            cache_write_5m_tokens=0,
            cache_write_1h_tokens=0,
            cost_raw=1,
            key_id="k1",
            session_id="s1",
        )
        return {pages[0]: [record]}

    monkeypatch.setattr(server, "_fetch_usage_batch", fake_fetch)
    first = server.sync_usage("full")
    second = server.sync_usage("full")

    assert first["cancelled"] is True
    assert second["ok"] is True
    assert second.get("cancelled") is not True
    assert calls == 2
    assert server._sync_state["running"] is False
