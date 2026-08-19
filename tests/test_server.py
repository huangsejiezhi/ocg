"""本地 HTTP 服务测试: 路由无二次响应 + 随机会话 token 鉴权."""
from __future__ import annotations

import http.cookiejar
import json
import urllib.error
import urllib.request

import pytest

from app import __version__, db, server


class _FakeWfile:
    def __init__(self) -> None:
        self.writes: list[bytes] = []

    def write(self, data: bytes) -> None:
        self.writes.append(data)


class _FakeHandler:
    """最小 BaseHTTPRequestHandler 替身, 记录响应次数, 不写真实 socket."""

    command = "GET"

    def __init__(self) -> None:
        self.headers: dict[str, str] = {}
        self.wfile = _FakeWfile()
        self.responses: list[int] = []

    def send_response(self, status: int) -> None:
        self.responses.append(status)

    def send_header(self, key: str, value: str) -> None:
        pass

    def end_headers(self) -> None:
        pass

    def send_error(self, code: int) -> None:
        self.responses.append(code)


def test_version_and_update_check_emit_exactly_one_response() -> None:
    """回归: 响应后必须 return, 不能再落到底部 send_error(404)."""
    h1 = _FakeHandler()
    server._handle_api(h1, "/api/version", {})
    assert h1.responses == [200]

    h2 = _FakeHandler()
    server._handle_api(h2, "/api/update/check", {})
    assert h2.responses == [200]


@pytest.fixture()
def running_server(tmp_path):
    db.close_db()
    db.set_data_dir(str(tmp_path))
    db.get_db()
    host, port, token = server.start_server()
    yield f"http://{host}:{port}", token
    server.stop_server()
    db.close_db()
    db.set_data_dir(None)


def _get_json(base: str, path: str, *, token: str | None = None, opener=None):
    url = f"{base}{path}"
    if token is not None:
        url += ("&" if "?" in url else "?") + "token=" + token
    open_fn = opener.open if opener is not None else urllib.request.urlopen
    with open_fn(url, timeout=5) as resp:
        return resp.status, json.loads(resp.read())


def _post_json(base: str, path: str, *, token: str | None = None):
    url = f"{base}{path}"
    if token is not None:
        url += ("&" if "?" in url else "?") + "token=" + token
    req = urllib.request.Request(url, data=b"", method="POST")
    with urllib.request.urlopen(req, timeout=5) as resp:
        return resp.status, json.loads(resp.read())


def test_api_rejects_request_without_token(running_server) -> None:
    base, _ = running_server
    with pytest.raises(urllib.error.HTTPError) as exc_info:
        _get_json(base, "/api/version")
    assert exc_info.value.code == 403


def test_api_rejects_wrong_token(running_server) -> None:
    base, _ = running_server
    with pytest.raises(urllib.error.HTTPError) as exc_info:
        _get_json(base, "/api/version", token="wrong-token")
    assert exc_info.value.code == 403


def test_api_accepts_query_token_and_x_auth_token(running_server) -> None:
    base, token = running_server

    status, data = _get_json(base, "/api/version", token=token)
    assert status == 200
    assert data == {"version": __version__}

    req = urllib.request.Request(
        f"{base}/api/version", headers={"X-Auth-Token": token}
    )
    with urllib.request.urlopen(req, timeout=5) as resp:
        assert json.loads(resp.read()) == {"version": __version__}


def test_cancel_endpoint_when_no_sync_is_running(running_server) -> None:
    base, token = running_server
    status, data = _post_json(base, "/api/sync/cancel", token=token)
    assert status == 200
    assert data == {"ok": True, "cancelled": False}


def test_state_reports_auth_expired_flag(running_server) -> None:
    base, token = running_server
    server._mark_auth_expired()
    try:
        status, data = _get_json(base, "/api/state", token=token)
        assert status == 200
        assert data["auth_expired"] is True
    finally:
        server.clear_auth_expired()


def test_query_token_sets_session_cookie_for_followup_requests(running_server) -> None:
    base, token = running_server
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))

    with opener.open(f"{base}/?token={token}", timeout=5) as resp:
        assert resp.status == 200
        assert resp.read()

    # 后续请求不带 token, 依靠 HttpOnly cookie 授权 (静态资源也是同样路径)
    status, data = _get_json(base, "/api/state", opener=opener)
    assert status == 200
    assert isinstance(data.get("logged_in"), bool)
