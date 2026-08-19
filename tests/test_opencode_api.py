"""解析器与网络重试的单元测试 (不访问真实网络)."""
from __future__ import annotations

import http.client

import pytest

from app.opencode_api import (
    OpenCodeAPIError,
    parse_quota_html,
    parse_usage_response,
)


def test_parse_usage_response_both_serialization_formats() -> None:
    text = (
        'prefix:x=1\n'
        'id:"usg_a",y:1}\n'
        'timeCreated: $R[2] = new Date("2025-08-16T10:00:00.000Z")\n'
        'model:"gpt-5"\n'
        'provider:"opencode"\n'
        'inputTokens: 100\n'
        'outputTokens: 50\n'
        'reasoningTokens: 20\n'
        'cacheReadTokens: 30\n'
        'cacheWrite5mTokens: 5\n'
        'cacheWrite1hTokens: 7\n'
        'cost: 123456\n'
        'keyID:"k1"\n'
        'sessionID:"s1"\n'
        'id: "usg_b",y:2}\n'
        'timeCreated: $R[3] = new Date("2025-08-16T11:00:00.000Z")\n'
        'model:"claude-x"\n'
        'provider:"anthropic"\n'
        'inputTokens: 10\n'
        'outputTokens: 5\n'
        'reasoningTokens: 0\n'
        'cacheReadTokens: 0\n'
        'cacheWrite5mTokens: 0\n'
        'cacheWrite1hTokens: 0\n'
        'cost: 42\n'
        'keyID:"k2"\n'
        'sessionID:"s2"\n'
    )
    records = parse_usage_response(text)
    assert [r.usg_id for r in records] == ["usg_a", "usg_b"]

    a, b = records
    assert a.created_at == "2025-08-16T10:00:00.000Z"
    assert a.model == "gpt-5"
    assert a.input_tokens == 100
    assert a.output_tokens == 50
    assert a.reasoning_tokens == 20
    assert a.cache_read_tokens == 30
    assert a.cache_write_5m_tokens == 5
    assert a.cache_write_1h_tokens == 7
    assert a.cost_raw == 123456
    assert a.cost_usd == pytest.approx(0.00123456)
    assert a.session_id == "s1"

    assert b.model == "claude-x"
    assert b.cost_raw == 42


def test_parse_usage_response_skips_record_without_time() -> None:
    text = (
        'id:"usg_no_time",x:1}\n'
        'model:"gpt"\n'
        'id:"usg_ok",y:2}\n'
        'timeCreated: $R[1] = new Date("2025-08-16T12:00:00.000Z")\n'
        'model:"gpt-ok"\n'
    )
    records = parse_usage_response(text)
    assert [r.usg_id for r in records] == ["usg_ok"]


def test_parse_quota_html_handles_both_field_orders() -> None:
    html = (
        "rollingUsage: $R[1] = {usagePercent: 12.5, resetInSec: 3600}\n"
        "weeklyUsage: $R[2] = {resetInSec: 7200, usagePercent: 34.2}\n"
        "monthlyUsage: $R[3] = {usagePercent: 55.5, resetInSec: 10800}\n"
    )
    windows = parse_quota_html(html)
    assert [w.label for w in windows] == ["5h Rolling", "Weekly", "Monthly"]
    assert windows[0].used == 12.5
    assert windows[0].reset_in_sec == 3600
    assert windows[1].used == 34.2
    assert windows[1].reset_in_sec == 7200
    assert windows[2].used == 55.5
    assert windows[2].reset_in_sec == 10800
    assert windows[0].remaining == pytest.approx(87.5)


def test_parse_quota_html_clamps_negative_and_over_100() -> None:
    html = (
        "rollingUsage: $R[1] = {usagePercent: -5, resetInSec: 60}\n"
        "weeklyUsage: $R[2] = {resetInSec: 60, usagePercent: 120}\n"
    )
    windows = parse_quota_html(html)
    assert windows[0].used == 0.0
    assert windows[1].used == 100.0


def test_fetch_retries_incomplete_read(monkeypatch: pytest.MonkeyPatch) -> None:
    """IncompleteRead 应纳入重试, 重试耗尽后包装为 OpenCodeAPIError."""
    import app.opencode_api as api

    calls = 0

    def fake_urlopen(req, timeout):
        nonlocal calls
        calls += 1
        raise http.client.IncompleteRead(b"partial", 3)

    monkeypatch.setattr(api.time, "sleep", lambda _sec: None)
    monkeypatch.setattr(api.urllib.request, "urlopen", fake_urlopen)

    with pytest.raises(OpenCodeAPIError):
        api._fetch("https://example.invalid/usage", {"Cookie": "auth=x"}, retries=3)
    assert calls == 3


def test_fetch_does_not_retry_auth_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    import urllib.error

    import app.opencode_api as api

    calls = 0

    def fake_urlopen(req, timeout):
        nonlocal calls
        calls += 1
        raise urllib.error.HTTPError(req.full_url, 401, "Unauthorized", {}, None)

    monkeypatch.setattr(api.time, "sleep", lambda _sec: None)
    monkeypatch.setattr(api.urllib.request, "urlopen", fake_urlopen)

    with pytest.raises(api.AuthError):
        api._fetch("https://example.invalid/usage", {"Cookie": "auth=x"}, retries=3)
    assert calls == 1


def test_fetch_429_prefers_retry_after_and_stays_bounded(monkeypatch: pytest.MonkeyPatch) -> None:
    import urllib.error

    import app.opencode_api as api

    calls = 0
    sleeps: list[float] = []

    def fake_urlopen(req, timeout):
        nonlocal calls
        calls += 1
        raise urllib.error.HTTPError(
            req.full_url,
            429,
            "Too Many Requests",
            {"Retry-After": "120"},
            None,
        )

    monkeypatch.setattr(api.time, "sleep", sleeps.append)
    monkeypatch.setattr(api.urllib.request, "urlopen", fake_urlopen)

    with pytest.raises(OpenCodeAPIError, match="HTTP 429"):
        api._fetch("https://example.invalid/usage", {"Cookie": "auth=x"}, retries=3)
    assert calls == 3
    assert sleeps == [api.MAX_RETRY_DELAY, api.MAX_RETRY_DELAY]


def test_fetch_does_not_retry_bad_request(monkeypatch: pytest.MonkeyPatch) -> None:
    import urllib.error

    import app.opencode_api as api

    calls = 0

    def fake_urlopen(req, timeout):
        nonlocal calls
        calls += 1
        raise urllib.error.HTTPError(req.full_url, 400, "Bad Request", {}, None)

    monkeypatch.setattr(api.urllib.request, "urlopen", fake_urlopen)
    with pytest.raises(OpenCodeAPIError, match="HTTP 400"):
        api._fetch("https://example.invalid/usage", {"Cookie": "auth=x"}, retries=3)
    assert calls == 1


@pytest.mark.parametrize("status", [403, 404])
def test_fetch_does_not_retry_forbidden_or_missing(monkeypatch: pytest.MonkeyPatch, status: int) -> None:
    import urllib.error

    import app.opencode_api as api

    calls = 0

    def fake_urlopen(req, timeout):
        nonlocal calls
        calls += 1
        raise urllib.error.HTTPError(req.full_url, status, "Client error", {}, None)

    monkeypatch.setattr(api.urllib.request, "urlopen", fake_urlopen)
    with pytest.raises((api.AuthError, OpenCodeAPIError)):
        api._fetch("https://example.invalid/usage", {"Cookie": "auth=x"}, retries=3)
    assert calls == 1
