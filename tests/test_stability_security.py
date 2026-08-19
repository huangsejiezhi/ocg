"""Regression tests for single-flight sync, thread-local SQLite and proxy safety."""
from __future__ import annotations

import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from app import db, server
from app.logging_utils import get_logger, redact_text
from app.opencode_api import OpenCodeAPIError, UsageRecord, parse_usage_response


@pytest.fixture()
def isolated_db(tmp_path):
    db.close_db()
    db.set_data_dir(str(tmp_path))
    db.get_db()
    with server._sync_lock:
        server._sync_state.update(
            running=False,
            cancel_requested=False,
            auth_expired=False,
            phase="idle",
            message="",
        )
        server._sync_thread = None
    yield tmp_path
    db.close_db()
    db.set_data_dir(None)


def _record(index: int) -> dict:
    return {
        "usg_id": f"usg_thread_{index}",
        "created_at": "2025-08-16T10:00:00.000Z",
        "model": "gpt-5",
        "provider": "opencode",
        "input_tokens": 1,
        "output_tokens": 1,
        "reasoning_tokens": 0,
        "cache_read_tokens": 0,
        "cache_write_5m_tokens": 0,
        "cache_write_1h_tokens": 0,
        "cost_raw": 1,
        "cost_usd": 1e-8,
        "key_id": "k",
        "session_id": "s",
        "plan": "pro",
    }


def test_sqlite_uses_independent_connections_and_serializes_writes(isolated_db) -> None:
    connection_ids: list[int] = []
    errors: list[Exception] = []

    def worker(index: int) -> None:
        try:
            connection_ids.append(id(db.get_db()))
            db.insert_usage_records([_record(index)])
        except Exception as exc:  # noqa: BLE001 - assertion reports the error
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(12)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert not errors
    assert len(set(connection_ids)) == len(connection_ids)
    count = db.get_db().execute("SELECT COUNT(*) AS c FROM usage_records").fetchone()["c"]
    assert count == 12


def test_sqlite_concurrent_dashboard_quota_and_local_api_reads(isolated_db, monkeypatch) -> None:
    """A writer plus dashboard/quota/local API readers share no connection/cursor."""
    db.save_token("auth=test-token", "Default")
    monkeypatch.setattr(server, "_ensure_quota_async", lambda: None)
    monkeypatch.setattr(server, "_get_usd_cny", lambda: 7.2)
    errors: list[Exception] = []
    start = threading.Barrier(4)
    done = threading.Event()

    class Handler:
        command = "GET"

        def __init__(self) -> None:
            self.headers: dict[str, str] = {}
            self.writes: list[bytes] = []

        def send_response(self, status: int) -> None:
            pass

        def send_header(self, key: str, value: str) -> None:
            pass

        def end_headers(self) -> None:
            pass

        class _Wfile:
            def __init__(self, owner: Handler) -> None:
                self.owner = owner

            def write(self, data: bytes) -> None:
                self.owner.writes.append(data)

        @property
        def wfile(self) -> Handler._Wfile:
            return Handler._Wfile(self)

        def send_error(self, code: int) -> None:
            raise AssertionError(f"local API returned HTTP {code}")

    def writer() -> None:
        try:
            start.wait()
            for index in range(200):
                db.insert_usage_records([_record(index)])
        except Exception as exc:  # noqa: BLE001 - assertion reports the error
            errors.append(exc)
        finally:
            done.set()

    def dashboard_reader() -> None:
        try:
            start.wait()
            while not done.is_set():
                db.totals("today")
                db.model_stats("30d")
                db.session_stats_page()
        except Exception as exc:  # noqa: BLE001 - assertion reports the error
            errors.append(exc)

    def quota_reader() -> None:
        try:
            start.wait()
            while not done.is_set():
                db.get_token()
                db.get_workspace_hint()
        except Exception as exc:  # noqa: BLE001 - assertion reports the error
            errors.append(exc)

    def local_api_reader() -> None:
        try:
            start.wait()
            while not done.is_set():
                server._handle_api(Handler(), "/api/dashboard", {"range": ["today"], "refresh": ["0"]})
        except Exception as exc:  # noqa: BLE001 - assertion reports the error
            errors.append(exc)

    threads = [
        threading.Thread(target=writer),
        threading.Thread(target=dashboard_reader),
        threading.Thread(target=quota_reader),
        threading.Thread(target=local_api_reader),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=10)

    assert all(not thread.is_alive() for thread in threads)
    assert not errors
    assert db.get_db().execute("SELECT COUNT(*) AS c FROM usage_records").fetchone()["c"] == 200


def test_sync_state_is_released_after_unexpected_failure(isolated_db, monkeypatch) -> None:
    db.save_token("auth=test-token", "Default")
    monkeypatch.setattr(server, "resolve_workspace_id", lambda hint, token: "wrk_1")

    def explode(*args, **kwargs):
        raise RuntimeError("simulated sync crash")

    monkeypatch.setattr(server, "_fetch_usage_batch", explode)
    result = server.sync_usage("incremental")

    assert result["ok"] is False
    assert server._sync_state["running"] is False
    assert server._sync_state["phase"] == "error"


def test_legacy_token_is_migrated_without_changing_value(isolated_db, monkeypatch) -> None:
    db.get_db().execute("UPDATE account SET token = 'auth=legacy-token'")
    db.get_db().commit()
    monkeypatch.setattr(db, "protect_token", lambda value: "dpapi1:protected")
    monkeypatch.setattr(db, "unprotect_token", lambda value: "auth=legacy-token")

    assert db.get_token() == "auth=legacy-token"
    stored = db.get_db().execute("SELECT token FROM account WHERE id = 1").fetchone()["token"]
    assert stored == "dpapi1:protected"


def test_legacy_token_migration_failure_preserves_plaintext(isolated_db, monkeypatch) -> None:
    old = "auth=legacy-token-that-must-survive"
    db.get_db().execute("UPDATE account SET token = ?", (old,))
    db.get_db().commit()

    def fail_protect(value: str) -> str:
        raise db.CredentialError("simulated DPAPI failure")

    monkeypatch.setattr(db, "protect_token", fail_protect)
    assert db.get_token() == old
    assert db.get_db().execute("SELECT token FROM account WHERE id = 1").fetchone()["token"] == old


def test_proxy_configuration_modes() -> None:
    from app import http_client

    assert http_client.proxy_config({"proxy_enabled": None, "proxy_url": ""}).enabled is None
    assert http_client.proxy_config({"proxy_enabled": False, "proxy_url": ""}).enabled is False
    explicit = http_client.proxy_config(
        {"proxy_enabled": True, "proxy_url": "http://127.0.0.1:7890"}
    )
    assert explicit.usable_url == "http://127.0.0.1:7890"
    with pytest.raises(ValueError):
        invalid = http_client.proxy_config({"proxy_enabled": True, "proxy_url": "not-a-url"})
        _ = invalid.usable_url


def test_proxy_precedence_and_explicit_direct_mode(monkeypatch) -> None:
    from app import http_client

    monkeypatch.setenv("HTTPS_PROXY", "http://proxy-a.invalid:8080")
    assert http_client.build_opener({"proxy_enabled": None, "proxy_url": ""}) is None
    direct = http_client.build_opener({"proxy_enabled": False, "proxy_url": ""})
    direct_handlers = [h for h in direct.handlers if isinstance(h, urllib.request.ProxyHandler)]
    # urllib removes the default ProxyHandler when an empty handler is passed;
    # its absence is what prevents HTTP(S)_PROXY inheritance.
    assert not direct_handlers
    explicit = http_client.build_opener(
        {"proxy_enabled": True, "proxy_url": "http://proxy-b.invalid:8080"}
    )
    explicit_handlers = [h for h in explicit.handlers if isinstance(h, urllib.request.ProxyHandler)]
    assert explicit_handlers and explicit_handlers[0].proxies["https"] == "http://proxy-b.invalid:8080"


def test_changed_usage_schema_fails_loudly() -> None:
    with pytest.raises(OpenCodeAPIError, match="internal API may have changed"):
        parse_usage_response('{"unexpected": true}')

    with pytest.raises(OpenCodeAPIError, match="unexpected JSON schema"):
        parse_usage_response("null")
    with pytest.raises(OpenCodeAPIError, match="usage response has no records"):
        parse_usage_response('<html data-state="empty">not an API response</html>')


def test_internal_endpoint_404_is_identified(monkeypatch) -> None:
    import app.opencode_api as api

    def missing(request, timeout):
        raise urllib.error.HTTPError(request.full_url, 404, "Not Found", {}, None)

    monkeypatch.setattr(api.urllib.request, "urlopen", missing)
    with pytest.raises(OpenCodeAPIError, match="internal API may have changed"):
        api._fetch("https://example.invalid/_server", {}, retries=1, internal_api=True)


def test_repeated_usage_page_stops_without_an_infinite_loop(isolated_db, monkeypatch) -> None:
    db.save_token("auth=test-token", "Default")
    db.save_settings({"window_days": None})
    monkeypatch.setattr(server, "resolve_workspace_id", lambda hint, token: "wrk_1")
    monkeypatch.setattr(server, "PAGE_SIZE", 1)
    record = UsageRecord(
        usg_id="usg_repeated",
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
        key_id="k",
        session_id="s",
    )
    monkeypatch.setattr(
        server,
        "_fetch_usage_batch",
        lambda token, workspace_id, pages: {page: [record] for page in pages},
    )

    result = server.sync_usage("full")

    assert result["ok"] is True
    assert result["partial"] is True
    assert result["failed_pages"] > 0
    assert server._sync_state["running"] is False


def test_schema_failure_does_not_replace_existing_usage(isolated_db, monkeypatch) -> None:
    db.save_token("auth=test-token", "Default")
    db.insert_usage_records([_record(999)])
    monkeypatch.setattr(server, "resolve_workspace_id", lambda hint, token: "wrk_1")

    def invalid_batch(token: str, workspace_id: str, pages: list[int]) -> dict[int, object]:
        out: dict[int, object] = {}
        for page in pages:
            try:
                parse_usage_response("null")
            except Exception as exc:  # noqa: BLE001 - emulate API schema failure
                out[page] = exc
        return out

    monkeypatch.setattr(server, "_fetch_usage_batch", invalid_batch)
    result = server.sync_usage("incremental")

    assert result["ok"] is False
    assert db.get_db().execute("SELECT COUNT(*) AS c FROM usage_records").fetchone()["c"] == 1
    assert db.get_sync_state()["last_sync_status"] == "error"


def test_full_schema_failure_does_not_prune_existing_usage(isolated_db, monkeypatch) -> None:
    db.save_token("auth=test-token", "Default")
    db.save_settings({"window_days": 1})
    db.insert_usage_records([_record(999)])
    db.get_db().execute(
        "UPDATE usage_records SET created_at = '2000-01-01T00:00:00.000Z'"
    )
    db.get_db().commit()
    db.insert_usage_records([_record(1000)])
    monkeypatch.setattr(server, "resolve_workspace_id", lambda hint, token: "wrk_1")

    def invalid_batch(token: str, workspace_id: str, pages: list[int]) -> dict[int, object]:
        return {page: OpenCodeAPIError("schema failure", internal_api_changed=True) for page in pages}

    monkeypatch.setattr(server, "_fetch_usage_batch", invalid_batch)
    result = server.sync_usage("full")

    assert result["ok"] is False
    assert db.get_sync_state()["last_sync_status"] == "error"
    assert db.get_db().execute("SELECT COUNT(*) AS c FROM usage_records").fetchone()["c"] == 2


def test_log_redaction_covers_headers_cookie_json_repr_and_session() -> None:
    secret = "SECRET_TOKEN_ABC123456789"
    samples = [
        f"Authorization: Bearer {secret}",
        f"Cookie: auth={secret}",
        f"https://example.invalid/?token={secret}&x=1",
        f'{{"token":"{secret}"}}',
        f"{{'Authorization': 'Bearer {secret}'}}",
        f'{{"sessionId":"{secret}"}}',
    ]
    assert all(secret not in redact_text(sample) for sample in samples)

    logger = get_logger("acceptance.redaction")
    logger.warning("raw request repr: %s", samples)
    try:
        raise RuntimeError(f"response repr: {{'Cookie': 'auth={secret}'}}")
    except RuntimeError:
        logger.exception("request failed")
    for handler in logger.parent.handlers if logger.parent else []:
        handler.flush()
    from app import logging_utils

    log_path = Path(logging_utils._LOG_PATH)
    assert secret not in log_path.read_text(encoding="utf-8")
