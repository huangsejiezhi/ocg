"""本地 HTTP 服务: 静态资源 + JSON API + 后台同步."""
from __future__ import annotations

import json
import mimetypes
import os
import secrets
import sys
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse

from . import __version__, db, http_client
from .logging_utils import get_logger, redact_text
from .opencode_api import (
    AuthError,
    OpenCodeAPIError,
    fetch_quota,
    fetch_usage_page,
    resolve_workspace_id,
)
from .updater import RELEASE_PAGE_URL, check_update

logger = get_logger(__name__)

PAGE_SIZE = 50
QUOTA_CACHE_TTL = 30.0
INCREMENTAL_PAGES = 5  # 增量同步最多拉取的页数 (5*50=250 条)
MAX_FULL_PAGES = 2000  # 全量同步上限, 防失控
MAX_FULL_RECORDS = 100_000  # 记录数保险上限, 防服务端异常无限增长
FETCH_BATCH = 5  # 并发拉取页数 (服务端响应慢, 并发提速)


def _resource_path(rel: str) -> str:
    """定位资源文件 (开发/打包后通用)."""
    if getattr(sys, "frozen", False):
        base = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
        return os.path.join(base, "app", "web", rel)
    return os.path.join(os.path.dirname(__file__), "web", rel)


# ---------------------------------------------------------------------------
# 同步状态 (跨线程)
# ---------------------------------------------------------------------------

_sync_lock = threading.Lock()
_sync_state: dict[str, Any] = {
    "running": False,
    "mode": "",
    "page": 0,
    "inserted": 0,
    "phase": "idle",  # idle | quota | usage | done | error
    "message": "",
    "cancel_requested": False,
    "auth_expired": False,
}
_sync_thread: threading.Thread | None = None
_quota_cache: dict[str, Any] = {"at": 0.0, "data": None}
_quota_refreshing = False  # 防重入: 同一时刻只允许一个 quota 刷新线程
_quota_fail_at = 0.0
_exchange_cache: dict[str, Any] = {"at": 0.0, "usd_cny": 7.2}
_exchange_refreshing = False
_exchange_fail_at = 0.0
_cache_lock = threading.RLock()
_EXCHANGE_TTL = 6 * 3600  # 汇率缓存 6 小时
_DEFAULT_USD_CNY = 7.2


class AutoSyncScheduler:
    """进程级后端自动同步调度器。

    不依赖前端 JS 定时器；使用可唤醒等待，设置变更后立即重新计算。
    只触发现有增量同步，不触发全量同步。
    """

    def __init__(
        self,
        settings_provider: Callable[[], dict[str, Any]] | None = None,
        token_provider: Callable[[], str] | None = None,
        trigger: Callable[[], None] | None = None,
        is_running: Callable[[], bool] | None = None,
        min_interval: float = 30.0,
        now: Callable[[], float] | None = None,
    ) -> None:
        self._settings_provider = settings_provider or (lambda: db.get_settings())
        self._token_provider = token_provider or (lambda: db.get_token())
        self._trigger = trigger or (lambda: sync_all_async("incremental"))
        self._is_running = is_running or (lambda: _sync_state.get("running", False))
        self._min_interval = min_interval
        self._now = now or time.monotonic
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()

    def start(self) -> None:
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                self._wake.set()
                return
            self._stop.clear()
            self._wake.clear()
            t = threading.Thread(
                target=self._run,
                name="ocgmonitor-auto-sync",
                daemon=True,
            )
            self._thread = t
            t.start()

    def stop(self, timeout: float = 5.0) -> None:
        with self._lock:
            self._stop.set()
            self._wake.set()
            t = self._thread
            self._thread = None
        if t is not None and t.is_alive():
            t.join(timeout=timeout)

    def wake(self) -> None:
        self._wake.set()

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                settings = self._settings_provider()
                enabled = bool(settings.get("auto_sync", True))
                if not enabled:
                    while not self._stop.is_set():
                        if self._wake.wait(timeout=0.2):
                            self._wake.clear()
                            break
                    continue

                try:
                    interval = float(settings.get("sync_interval_sec") or 300)
                except (TypeError, ValueError):
                    interval = 300.0
                interval = max(float(self._min_interval), interval)
                next_time = self._now() + interval
                reconfigure = False

                while not self._stop.is_set():
                    remaining = next_time - self._now()
                    if remaining <= 0:
                        break
                    if self._wake.wait(timeout=remaining):
                        self._wake.clear()
                        reconfigure = True
                        break

                if self._stop.is_set():
                    return
                if reconfigure:
                    continue

                # 到点后再次读取设置，避免刚关闭自动同步后仍触发。
                settings = self._settings_provider()
                if not bool(settings.get("auto_sync", True)):
                    continue
                if not self._token_provider():
                    continue
                if self._is_running():
                    continue

                try:
                    self._trigger()
                except Exception:
                    logger.exception("automatic sync trigger failed")
                    _set_phase("error", "自动同步失败")
            except Exception:
                logger.exception("automatic sync scheduler iteration failed")
                while not self._stop.is_set():
                    if self._wake.wait(timeout=0.2):
                        self._wake.clear()
                        break


_auto_sync_scheduler: AutoSyncScheduler | None = None


def _start_auto_sync_scheduler() -> None:
    global _auto_sync_scheduler
    if _auto_sync_scheduler is None:
        _auto_sync_scheduler = AutoSyncScheduler()
    _auto_sync_scheduler.start()


def _wake_auto_sync_scheduler() -> None:
    if _auto_sync_scheduler is not None:
        _auto_sync_scheduler.wake()


def _stop_auto_sync_scheduler() -> None:
    global _auto_sync_scheduler
    if _auto_sync_scheduler is not None:
        _auto_sync_scheduler.stop()
        _auto_sync_scheduler = None


def _refresh_exchange_now() -> float:
    """Fetch the exchange rate synchronously; callers normally use the worker."""
    global _exchange_fail_at
    now = time.time()
    try:
        data = http_client.request_json(
            "https://open.er-api.com/v6/latest/USD",
            headers={"User-Agent": "ocgmonitor/1.0", "Accept": "application/json"},
            timeout=10,
        )
        if not isinstance(data, dict):
            raise TypeError("exchange-rate response is not an object")
        rates = data.get("rates")
        rate = float(rates.get("CNY") or 0) if isinstance(rates, dict) else 0.0
        if rate <= 0:
            raise ValueError("exchange-rate response has no CNY rate")
        with _cache_lock:
            _exchange_cache.update(at=now, usd_cny=rate)
            _exchange_fail_at = 0.0
        return rate
    except Exception as exc:  # noqa: BLE001 - cache refresh must keep dashboard available
        _exchange_fail_at = now
        logger.warning("exchange-rate refresh failed: %s", redact_text(exc))
        with _cache_lock:
            _exchange_cache["at"] = now
            return float(_exchange_cache["usd_cny"])


def _get_usd_cny() -> float:
    """Return the cached rate and refresh it in the background when stale."""
    global _exchange_refreshing
    now = time.time()
    with _cache_lock:
        cached = float(_exchange_cache["usd_cny"])
        fresh = now - float(_exchange_cache["at"]) < _EXCHANGE_TTL
        failed_recently = now - _exchange_fail_at < 60 if _exchange_fail_at else False
        if fresh or failed_recently or _exchange_refreshing:
            return cached
        _exchange_refreshing = True

    def worker() -> None:
        global _exchange_refreshing
        try:
            _refresh_exchange_now()
        except Exception:  # pragma: no cover - defensive around a patched worker
            logger.exception("exchange-rate worker failed")
        finally:
            with _cache_lock:
                _exchange_refreshing = False

    threading.Thread(target=worker, daemon=True, name="ocgmonitor-exchange").start()
    return cached


def _fetch_usd_cny() -> float:
    """Backward-compatible alias for the non-blocking exchange accessor."""
    return _get_usd_cny()


def _sync_progress_snapshot() -> dict[str, Any]:
    with _sync_lock:
        return dict(_sync_state)


def _set_phase(phase: str, message: str = "") -> None:
    with _sync_lock:
        _sync_state["phase"] = phase
        _sync_state["message"] = message
        _sync_state["running"] = phase in ("quota", "usage")


def _mark_auth_expired() -> None:
    with _sync_lock:
        _sync_state["auth_expired"] = True


def clear_auth_expired() -> None:
    with _sync_lock:
        _sync_state["auth_expired"] = False


def _is_auth_expired() -> bool:
    with _sync_lock:
        return bool(_sync_state.get("auth_expired"))


def request_cancel_sync() -> bool:
    with _sync_lock:
        if not _sync_state.get("running"):
            return False
        _sync_state["cancel_requested"] = True
        return True


# ---------------------------------------------------------------------------
# 同步执行
# ---------------------------------------------------------------------------


def _fetch_quota_with_cache(token: str, workspace_hint: str) -> dict[str, Any]:
    now = time.time()
    with _cache_lock:
        if _quota_cache["data"] and now - _quota_cache["at"] < QUOTA_CACHE_TTL:
            return dict(_quota_cache["data"])
    result = fetch_quota(token, workspace_hint)
    data = result.to_dict()
    with _cache_lock:
        _quota_cache["at"] = now
        _quota_cache["data"] = data
    return dict(data)


def _ensure_quota_async() -> None:
    """若配额缓存过期, 在后台线程刷新 (不阻塞 dashboard 响应, 防重入)."""
    global _quota_refreshing
    now = time.time()
    with _cache_lock:
        if _quota_cache["data"] and now - _quota_cache["at"] < QUOTA_CACHE_TTL:
            return
        if _quota_fail_at and now - _quota_fail_at < 60:
            return
        if _quota_refreshing:
            return  # 已有刷新线程在跑
        _quota_refreshing = True
    try:
        token = db.get_token()
        workspace_hint = db.get_workspace_hint() if token else ""
    except Exception:
        with _cache_lock:
            _quota_refreshing = False
        logger.exception("reading credentials for quota refresh failed")
        return
    if not token:
        with _cache_lock:
            _quota_refreshing = False
        return

    def worker() -> None:
        global _quota_refreshing, _quota_fail_at
        try:
            # 失败也写入缓存 (None), 60 秒内不再重试, 避免前端无限刷新
            _fetch_quota_with_cache(token, workspace_hint)
        except Exception as exc:  # noqa: BLE001
            _quota_fail_at = time.time()
            logger.warning("background quota refresh failed: %s", redact_text(exc))
            with _cache_lock:
                _quota_cache["at"] = time.time()
                _quota_cache["data"] = None
        finally:
            with _cache_lock:
                _quota_refreshing = False

    threading.Thread(target=worker, daemon=True, name="ocgmonitor-quota").start()


def _refresh_quota_now() -> None:
    """手动刷新配额, 但不阻塞 HTTP 请求线程."""
    global _quota_refreshing
    try:
        token = db.get_token()
        workspace_hint = db.get_workspace_hint() if token else ""
    except Exception:
        with _cache_lock:
            _quota_refreshing = False
        logger.exception("reading credentials for manual quota refresh failed")
        return
    if not token:
        return
    with _cache_lock:
        if _quota_refreshing:
            return
        _quota_refreshing = True

    def worker() -> None:
        global _quota_refreshing, _quota_fail_at
        try:
            result = fetch_quota(token, workspace_hint)
            with _cache_lock:
                _quota_cache.update(at=time.time(), data=result.to_dict())
                _quota_fail_at = 0.0
        except Exception as exc:  # noqa: BLE001
            _quota_fail_at = time.time()
            logger.warning("manual quota refresh failed: %s", redact_text(exc))
        finally:
            with _cache_lock:
                _quota_refreshing = False

    threading.Thread(target=worker, daemon=True, name="ocgmonitor-quota").start()


def _fetch_usage_batch(
    token: str, workspace_id: str, pages: list[int]
) -> dict[int, Any]:
    """并发拉取多页, 返回 {page: records | Exception}."""
    results: dict[int, Any] = {}
    with ThreadPoolExecutor(max_workers=FETCH_BATCH) as executor:
        futures = {
            executor.submit(fetch_usage_page, token, workspace_id, p): p
            for p in pages
        }
        for future in as_completed(futures):
            page = futures[future]
            try:
                results[page] = future.result()
            except Exception as exc:  # noqa: BLE001
                results[page] = exc
    return results


def _try_claim_sync(mode: str) -> bool:
    """Atomically reserve the single sync slot."""
    with _sync_lock:
        thread = _sync_thread
        if _sync_state.get("running") or (thread is not None and thread.is_alive()):
            return False
        _sync_state.update(
            running=True,
            mode=mode,
            page=0,
            inserted=0,
            phase="usage",
            message="",
            cancel_requested=False,
            auth_expired=False,
        )
        return True


def _sync_cancelled() -> bool:
    with _sync_lock:
        return bool(_sync_state.get("cancel_requested"))


def sync_usage(mode: str = "incremental", wait: bool = False, *, _claimed: bool = False) -> dict[str, Any]:
    """同步用量记录, with a finally-protected single-flight state machine."""
    if mode not in ("incremental", "full"):
        return {"ok": False, "error": "invalid sync mode"}
    token = db.get_token()
    if not token:
        if _claimed:
            _set_phase("error", "未登录")
        return {"ok": False, "error": "未登录"}
    if not _claimed:
        deadline = time.time() + 60
        while not _try_claim_sync(mode):
            if not wait:
                return {"ok": False, "error": "已有同步任务进行中", "running": True}
            if time.time() > deadline:
                return {"ok": False, "error": "等待当前同步任务超时"}
            time.sleep(0.2)

    workspace_id = ""
    window_days: int | None = None
    total_inserted = 0
    total_fetched = 0
    page = 0
    failed_pages = 0
    empty_batches = 0
    seen_signatures: set[tuple[str, ...]] = set()
    cancelled = False
    try:
        workspace_id = db.get_workspace_hint()
        window_days = db.get_settings().get("window_days")
        try:
            resolved = resolve_workspace_id(workspace_id, token)
            if not workspace_id.startswith("wrk_"):
                workspace_id = resolved
                db.save_resolved_workspace(resolved)
        except AuthError as exc:
            _mark_auth_expired()
            msg = str(exc)
            db.update_sync_state("error", msg)
            _set_phase("error", msg)
            return {"ok": False, "error": msg, "auth_expired": True}
        except OpenCodeAPIError as exc:
            msg = str(exc)
            db.update_sync_state("error", msg)
            _set_phase("error", msg)
            return {"ok": False, "error": msg}

        max_pages = MAX_FULL_PAGES if mode == "full" else INCREMENTAL_PAGES
        while page < max_pages:
            if _sync_cancelled():
                cancelled = True
                break
            batch_pages = list(range(page, min(page + FETCH_BATCH, max_pages)))
            with _sync_lock:
                _sync_state["page"] = page
            results = _fetch_usage_batch(token, workspace_id, batch_pages)
            batch_inserted = 0
            batch_full_pages = 0
            batch_failed = 0
            batch_internal_api_changed = False
            batch_auth_failed = False
            batch_short_page = False
            for p in sorted(results):
                result = results[p]
                if isinstance(result, Exception):
                    batch_failed += 1
                    batch_internal_api_changed = batch_internal_api_changed or bool(
                        getattr(result, "internal_api_changed", False)
                    )
                    batch_auth_failed = batch_auth_failed or isinstance(result, AuthError)
                    logger.warning("usage page %s failed: %s", p, redact_text(result))
                    continue
                if not result:
                    batch_short_page = True
                    continue
                # Order-independent page identity also catches APIs that
                # return the same records in a different order.
                signature = tuple(sorted(r.usg_id for r in result))
                if signature in seen_signatures:
                    msg = "OpenCode usage pagination repeated the same page; stopping safely"
                    logger.error(msg)
                    failed_pages += 1
                    batch_short_page = True
                    continue
                seen_signatures.add(signature)
                if len(seen_signatures) > MAX_FULL_PAGES:
                    msg = "usage pagination safety limit reached"
                    logger.error(msg)
                    batch_short_page = True
                    break
                total_fetched += len(result)
                if total_fetched > MAX_FULL_RECORDS:
                    msg = f"usage record safety limit reached ({MAX_FULL_RECORDS})"
                    logger.error(msg)
                    batch_short_page = True
                    break
                if mode == "full" and window_days is not None:
                    earliest = min((r.created_at for r in result), default="")
                    if earliest:
                        try:
                            from datetime import datetime, timedelta, timezone
                            et = datetime.fromisoformat(earliest.replace("Z", "+00:00"))
                            boundary = datetime.now(timezone.utc) - timedelta(days=window_days)
                            if et < boundary:
                                batch_short_page = True
                        except (ValueError, TypeError):
                            logger.warning("invalid usage timestamp on page %s", p)
                inserted = db.insert_usage_records([r.to_db_dict() for r in result])
                total_inserted += inserted
                batch_inserted += inserted
                if len(result) >= PAGE_SIZE:
                    batch_full_pages += 1
                else:
                    batch_short_page = True
                with _sync_lock:
                    _sync_state["inserted"] = total_inserted

            page += len(batch_pages)
            if _sync_cancelled():
                cancelled = True
                break
            if batch_failed:
                failed_pages += batch_failed
                if batch_auth_failed or batch_internal_api_changed or mode == "incremental":
                    if batch_auth_failed:
                        _mark_auth_expired()
                        msg = "认证失败，请重新登录"
                    elif batch_internal_api_changed:
                        msg = "OpenCode internal API may have changed"
                    else:
                        msg = "OpenCode 服务不可达或网络请求失败"
                    db.update_sync_state("error", msg, total_inserted)
                    _set_phase("error", msg)
                    result_payload = {"ok": False, "error": msg, "partial_inserted": total_inserted}
                    if batch_auth_failed:
                        result_payload["auth_expired"] = True
                    return result_payload
            if batch_short_page or batch_full_pages == 0:
                break
            if mode == "incremental" and batch_inserted == 0:
                empty_batches += 1
                if empty_batches >= 2:
                    break
            else:
                empty_batches = 0

        # Never prune historical data after a partial/schema-failed sync; the
        # next successful run must be able to recover without data loss.
        if window_days is not None and not failed_pages:
            db.prune_old_records(window_days)
        if cancelled:
            msg = "同步已取消"
            db.update_sync_state("partial", msg, total_inserted)
            _set_phase("done", msg)
            return {"ok": True, "cancelled": True, "inserted": total_inserted, "pages": page}
        if failed_pages:
            msg = f"完成, 但 {failed_pages} 页拉取失败 (可再次同步补全)"
            db.update_sync_state("partial", msg, total_inserted)
            _set_phase("done", msg)
            return {"ok": True, "partial": True, "failed_pages": failed_pages,
                    "inserted": total_inserted, "pages": page}
        db.update_sync_state("ok", None, total_inserted)
        _set_phase("done", f"同步完成, 新增 {total_inserted} 条")
        return {"ok": True, "inserted": total_inserted, "pages": page}
    except Exception as exc:
        logger.exception("usage sync failed")
        msg = redact_text(exc)
        try:
            db.update_sync_state("error", msg, total_inserted)
        except Exception:
            logger.exception("recording sync failure failed")
        _set_phase("error", msg)
        return {"ok": False, "error": msg}
    finally:
        with _sync_lock:
            _sync_state["running"] = False
            _sync_state["cancel_requested"] = False


def sync_all_async(mode: str) -> dict[str, Any]:
    """Start one background sync; duplicate requests do not create threads."""
    global _sync_thread
    if not _try_claim_sync(mode):
        return {"ok": False, "error": "已有同步任务进行中", "running": True}

    def worker() -> None:
        global _sync_thread
        try:
            _ensure_quota_async()
            sync_usage(mode, _claimed=True)
        except Exception:
            logger.exception("background sync worker crashed")
            _set_phase("error", "同步失败")
        finally:
            with _sync_lock:
                _sync_state["running"] = False
                if _sync_thread is threading.current_thread():
                    _sync_thread = None

    try:
        thread = threading.Thread(target=worker, daemon=True, name="ocgmonitor-sync")
        with _sync_lock:
            _sync_thread = thread
        thread.start()
        return {"ok": True, "started": True}
    except Exception as exc:
        logger.exception("starting background sync thread failed")
        with _sync_lock:
            _sync_state["running"] = False
            _sync_state["phase"] = "error"
            _sync_state["message"] = redact_text(exc)
            _sync_thread = None
        return {"ok": False, "error": redact_text(exc)}


# ---------------------------------------------------------------------------
# HTTP 服务
# ---------------------------------------------------------------------------

_on_open_login: Callable[[], None] | None = None
_server: ThreadingHTTPServer | None = None
_server_auth_token = ""
_AUTH_COOKIE_NAME = "ocgmonitor_auth"


def set_login_callback(callback: Callable[[], None]) -> None:
    """由 main.py 注册: 前端请求重新登录时触发窗口跳转."""
    global _on_open_login
    _on_open_login = callback


def _json_response(
    handler: BaseHTTPRequestHandler,
    data: Any,
    status: int = 200,
    *,
    set_cookie: bool = False,
) -> None:
    body = json.dumps(data, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Cache-Control", "no-store")
    if set_cookie:
        handler.send_header(
            "Set-Cookie",
            f"{_AUTH_COOKIE_NAME}={_server_auth_token}; Path=/; HttpOnly; SameSite=Strict",
        )
    handler.end_headers()
    handler.wfile.write(body)




def _privacy_enabled() -> bool:
    return db.is_privacy_mode()


def _safe_error(msg: Any) -> str:
    """隐私模式下不向前端透出可能包含路径/ID/URL/账号信息的原始错误。"""
    if _privacy_enabled():
        return "操作失败，请稍后重试"
    return redact_text(msg)


def _sanitize_sync_state(sync: dict[str, Any]) -> dict[str, Any]:
    if not _privacy_enabled():
        return sync
    out = dict(sync)
    out["last_sync_at"] = None
    out["last_sync_error"] = _safe_error(out.get("last_sync_error")) if out.get("last_sync_error") else None
    out["oldest_record_at"] = None
    out["newest_record_at"] = None
    return out


def _sanitize_account(account: dict[str, Any]) -> dict[str, Any]:
    if not _privacy_enabled():
        return account
    out = dict(account)
    out["workspace_id"] = "hidden"
    out["resolved_workspace_id"] = None
    return out


def _sanitize_quota(quota: Any) -> Any:
    if not _privacy_enabled() or not isinstance(quota, dict):
        return quota
    out = dict(quota)
    out["workspace_id"] = "hidden"
    out["updated_at"] = None
    if out.get("error"):
        out["error"] = _safe_error(out["error"])
    return out


def _sanitize_progress(progress: dict[str, Any]) -> dict[str, Any]:
    if not _privacy_enabled():
        return progress
    out = dict(progress)
    out["message"] = ""
    return out


def _static_response(handler: BaseHTTPRequestHandler, rel: str, *, set_cookie: bool = False) -> None:
    # 防目录穿越
    rel = rel.lstrip("/")
    if ".." in rel.replace("\\", "/").split("/"):
        handler.send_error(403)
        return
    path = _resource_path(rel)
    if not os.path.isfile(path):
        handler.send_error(404)
        return
    ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
    try:
        with open(path, "rb") as fh:
            body = fh.read()
    except OSError:
        handler.send_error(500)
        return
    handler.send_response(200)
    handler.send_header("Content-Type", ctype)
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Cache-Control", "no-cache")
    if set_cookie:
        handler.send_header(
            "Set-Cookie",
            f"{_AUTH_COOKIE_NAME}={_server_auth_token}; Path=/; HttpOnly; SameSite=Strict",
        )
    handler.end_headers()
    handler.wfile.write(body)


def _request_auth_token(handler: BaseHTTPRequestHandler, query: dict[str, list[str]]) -> str:
    header = handler.headers.get("X-Auth-Token", "") if handler.headers else ""
    if header:
        return header.strip()
    cookies = handler.headers.get("Cookie", "") if handler.headers else ""
    for chunk in cookies.split(";"):
        name, sep, value = chunk.strip().partition("=")
        if sep and name == _AUTH_COOKIE_NAME:
            return value
    return (query.get("token") or [""])[0].strip()


def _authorized(handler: BaseHTTPRequestHandler, query: dict[str, list[str]]) -> bool:
    # Direct unit calls to _handle_api bypass this handler-level gate.  A live
    # HTTP server always has a random token, even when bound to localhost.
    return bool(_server_auth_token and secrets.compare_digest(_request_auth_token(handler, query), _server_auth_token))


def _handle_api(handler: BaseHTTPRequestHandler, path: str, query: dict[str, list[str]]) -> None:
    method = handler.command
    route = path

    if route == "/api/version" and method == "GET":
        _json_response(handler, {"version": __version__})
        return

    if route == "/api/update/check" and method == "GET":
        try:
            _json_response(handler, check_update())
        except Exception as exc:
            logger.exception("update check failed")
            _json_response(handler, {"error": _safe_error(exc)}, status=502)
        return

    if route == "/api/update/open" and method == "POST":
        # 用系统默认浏览器打开 Releases 页；未配置仓库时由 updater 返回禁用状态。
        import webbrowser

        webbrowser.open(RELEASE_PAGE_URL)
        _json_response(handler, {"ok": True})
        return

    if route == "/api/state" and method == "GET":
        privacy = _privacy_enabled()
        account = _sanitize_account(db.get_account())
        sync = _sanitize_sync_state(db.get_sync_state())
        _json_response(
            handler,
            {
                "logged_in": account.get("has_token", False),
                "account": account,
                "sync": sync,
                "progress": _sanitize_progress(_sync_progress_snapshot()),
                "auth_expired": _is_auth_expired(),
                "datadir": "hidden" if privacy else db.data_dir(),
                "privacy_mode": privacy,
            },
        )
        return

    if route == "/api/sync/cancel" and method == "POST":
        _json_response(handler, {"ok": True, "cancelled": request_cancel_sync()})
        return

    if route == "/api/sync" and method == "POST":
        mode = (query.get("mode") or ["incremental"])[0]
        if mode not in ("incremental", "full"):
            _json_response(handler, {"ok": False, "error": "invalid mode"}, 400)
            return
        token = db.get_token()
        if not token:
            _json_response(handler, {"ok": False, "error": "未登录"}, 401)
            return
        wait = (query.get("wait") or ["0"])[0] == "1"
        if wait:
            # 手动刷新: 强制刷新配额缓存 + 阻塞等待用量同步完成, 返回后前端可直接重渲染
            _refresh_quota_now()
            result = sync_usage(mode, wait=True)
            if isinstance(result, dict) and result.get("error"):
                result["error"] = _safe_error(result["error"])
            _json_response(handler, result)
            return
        result = sync_all_async(mode)
        _json_response(handler, result)
        return

    if route == "/api/dashboard" and method == "GET":
        # 时间范围: today / 7d / 30d / all
        range_param = query.get("range", ["today"])[0]
        if range_param == "today":
            period, days = "today", 1
        elif range_param == "7d":
            period, days = "7d", 7
        elif range_param == "all":
            period, days = "all", 365
        else:
            period, days = "30d", 30

        privacy = _privacy_enabled()
        token = db.get_token()
        # refresh=0 只读取本地聚合与现有缓存，不发起配额/汇率网络请求；
        # 默认 refresh=1 保持原有行为（可后台刷新配额缓存）。
        refresh_local_only = (query.get("refresh") or ["1"])[0] == "0"
        if refresh_local_only:
            quota = _sanitize_quota(_quota_cache["data"] if token else None)
            exchange_rate = {"usd_cny": _exchange_cache["usd_cny"], "currency": "CNY"}
        else:
            _ensure_quota_async()
            quota = _sanitize_quota(_quota_cache["data"] if token else None)
            exchange_rate = {"usd_cny": _get_usd_cny(), "currency": "CNY"}
        _json_response(
            handler,
            {
                "logged_in": bool(token),
                "quota": quota,
                "totals": db.totals(period),
                "today": db.totals("today"),
                "today_model_trend": db.today_model_trend(),  # 固定本地今天，不受 range 影响
                "models": db.model_stats(period),
                "sync": _sanitize_sync_state(db.get_sync_state()),
                "progress": _sanitize_progress(_sync_progress_snapshot()),
                "auth_expired": _is_auth_expired(),
                "range": range_param,
                "exchange_rate": exchange_rate,
                "server_time": None if privacy else time.strftime("%Y-%m-%d %H:%M:%S"),
                "privacy_mode": privacy,
            },
        )
        return

    if route == "/api/logout" and method == "POST":
        db.clear_account()
        _json_response(handler, {"ok": True})
        return

    if route == "/api/relogin" and method == "POST":
        db.clear_account()
        if _on_open_login:
            _on_open_login()
        _json_response(handler, {"ok": True})
        return

    if route == "/api/usage/records" and method == "GET":
        try:
            page = max(1, int(query.get("page", ["1"])[0]))
        except ValueError:
            page = 1
        try:
            page_size = max(1, min(int(query.get("page_size", ["50"])[0]), 100))
        except ValueError:
            page_size = 50
        model = query.get("model", [""])[0] or None
        days_raw = query.get("days", [""])[0]
        try:
            days = max(1, min(int(days_raw), 365)) if days_raw else None
        except ValueError:
            days = None
        sort_by = query.get("sort", ["created_at"])[0]
        sort_dir = query.get("dir", ["desc"])[0]
        search = (query.get("search") or [""])[0].strip()[:100] or None
        records, total = db.usage_records_page(page, page_size, model, days, sort_by, sort_dir, search)
        _json_response(
            handler,
            {
                "records": records,
                "total": total,
                "page": page,
                "page_size": page_size,
                "models": db.list_models(),
                "filter": {"model": model, "days": days},
            },
        )
        return

    if route == "/api/usage/sessions" and method == "GET":
        try:
            page = max(1, int(query.get("page", ["1"])[0]))
        except ValueError:
            page = 1
        try:
            page_size = max(1, min(int(query.get("page_size", ["10"])[0]), 50))
        except ValueError:
            page_size = 10
        days_raw = query.get("days", [""])[0]
        try:
            days = max(1, min(int(days_raw), 365)) if days_raw else None
        except ValueError:
            days = None
        records, total = db.session_stats_page(page, page_size, days)
        _json_response(
            handler,
            {
                "records": records,
                "total": total,
                "page": page,
                "page_size": page_size,
                "filter": {"days": days},
            },
        )
        return

    if route == "/api/settings" and method == "GET":
        _json_response(handler, db.get_settings())
        return

    if route == "/api/settings" and method == "PUT":
        try:
            length = int(handler.headers.get("Content-Length") or 0)
            body = json.loads(handler.rfile.read(length).decode("utf-8", errors="replace"))
        except Exception as exc:  # noqa: BLE001
            logger.warning("settings request body invalid: %s", redact_text(exc))
            _json_response(handler, {"ok": False, "error": "无效请求体"}, 400)
            return
        saved = db.save_settings(body)
        _wake_auto_sync_scheduler()
        _json_response(handler, saved)
        return

    handler.send_error(404)


class _Handler(BaseHTTPRequestHandler):
    server_version = "ocgmonitor/1.0"

    def log_message(self, fmt: str, *args: Any) -> None:  # 静默日志
        logger.info("http %s", redact_text(fmt % args))

    def do_GET(self) -> None:
        try:
            parsed = urlparse(self.path)
            path = parsed.path
            query = parse_qs(parsed.query)
            if not _authorized(self, query):
                self.send_error(403)
                return
            if path.startswith("/api/"):
                try:
                    _handle_api(self, path, query)
                except Exception as exc:
                    logger.exception("GET %s failed", path)
                    _json_response(self, {"ok": False, "error": _safe_error(exc)}, 500)
                return
            if path == "/" or path == "":
                _static_response(self, "index.html", set_cookie=bool(query.get("token")))
            else:
                _static_response(self, path)
        finally:
            db.close_thread_db()

    def do_POST(self) -> None:
        self._handle_api_request()

    def do_PUT(self) -> None:
        self._handle_api_request()

    def _handle_api_request(self) -> None:
        try:
            parsed = urlparse(self.path)
            path = parsed.path
            query = parse_qs(parsed.query)
            if not _authorized(self, query):
                self.send_error(403)
                return
            if path.startswith("/api/"):
                try:
                    _handle_api(self, path, query)
                except Exception as exc:
                    logger.exception("%s %s failed", self.command, path)
                    _json_response(self, {"ok": False, "error": _safe_error(exc)}, 500)
                return
            self.send_error(404)
        finally:
            db.close_thread_db()


def start_server(host: str = "127.0.0.1", port: int = 0) -> tuple[str, int, str]:
    """启动 HTTP 服务与后台调度器, 返回 (host, port, session_token)."""
    global _server, _server_auth_token
    if _server is not None:
        stop_server()
    _server_auth_token = secrets.token_urlsafe(32)
    _server = ThreadingHTTPServer((host, port), _Handler)
    thread = threading.Thread(target=_server.serve_forever, daemon=True, name="ocgmonitor-http")
    thread.start()
    _start_auto_sync_scheduler()
    return _server.server_address[0], _server.server_address[1], _server_auth_token


def stop_server() -> None:
    global _server, _server_auth_token
    _stop_auto_sync_scheduler()
    with _sync_lock:
        sync_thread = _sync_thread
        if _sync_state.get("running"):
            _sync_state["cancel_requested"] = True
    if sync_thread is not None and sync_thread.is_alive() and sync_thread is not threading.current_thread():
        sync_thread.join(timeout=5.0)
    if _server:
        _server.shutdown()
        _server.server_close()
        _server = None
    _server_auth_token = ""
