"""ocgmonitor - OpenCode Go 用量统计面板 (Python 单文件 exe + WebView).

入口: 启动本地 HTTP 服务 → 创建 WebView 窗口 → 未登录时加载授权页登录,
登录成功后自动进入面板 (首次自动全量同步, 之后读本地数据库).
系统托盘: 关闭窗口最小化到托盘, 托盘菜单可显示窗口/退出.
"""
from __future__ import annotations

import atexit
import ctypes
import os
import sys
import tempfile
import threading

import webview

from . import db, server
from .auth import LoginWatcher, build_login_url
from .logging_utils import get_logger

logger = get_logger(__name__)

APP_TITLE = "ocgmonitor - OpenCode Go Usage Panel"
WINDOW_SIZE = (1280, 840)
WINDOW_MIN_SIZE = (1000, 680)

_quitting = False  # 托盘"退出"标志: 为 True 时关闭窗口=真正退出
_tray_ready = False  # 托盘是否成功启动 (失败时关闭窗口=直接退出, 避免无法关闭)
_INSTANCE_LOCK_HANDLE = None


def _enable_taskbar_minimize(win) -> None:
    """无边框窗口修复: 补上 WS_MINIMIZEBOX 样式, 让任务栏点击可最小化/恢复.

    pywebview frameless -> WinForms FormBorderStyle.None, 该样式不包含
    WS_MINIMIZEBOX (初始样式仅含 WS_MAXIMIZEBOX), 系统会忽略任务栏按钮的
    最小化请求 (点击无反应). 给窗口句柄补上该样式, 恢复标准任务栏行为.
    """
    try:
        # pythonnet IntPtr 需先 ToInt32() 再转 int (直接 int() 会抛 TypeError)
        hwnd = int(win.native.Handle.ToInt32())
        GWL_STYLE = -16
        WS_MINIMIZEBOX = 0x00020000
        style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_STYLE)
        if style and not (style & WS_MINIMIZEBOX):
            ctypes.windll.user32.SetWindowLongW(hwnd, GWL_STYLE, style | WS_MINIMIZEBOX)
    except Exception:
        logger.warning("taskbar minimize style setup failed", exc_info=True)

_MAIN_LOG = os.path.join(tempfile.gettempdir(), "ocgmonitor_main.log")
_INSTANCE_LOCK_FILE = os.path.join(tempfile.gettempdir(), "ocgmonitor.instance.lock")


def _mlog(msg: str) -> None:
    """主流程日志 (exe 无控制台, 落盘便于排查)."""
    try:
        with open(_MAIN_LOG, "a", encoding="utf-8") as fh:
            fh.write(msg + "\n")
    except OSError:
        logger.warning("main log write failed")


def _acquire_single_instance() -> bool:
    """Acquire a process-local file lock; safe no-op fallback on unsupported OS."""
    global _INSTANCE_LOCK_HANDLE
    if _INSTANCE_LOCK_HANDLE is not None:
        return False
    handle = None
    try:
        handle = open(_INSTANCE_LOCK_FILE, "a+", encoding="utf-8")  # noqa: SIM115 - handle must stay open while locked
        if os.name == "nt":
            import msvcrt

            handle.seek(0)
            handle.write("0")
            handle.flush()
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        _INSTANCE_LOCK_HANDLE = handle
        return True
    except OSError:
        if handle is not None:
            try:
                handle.close()
            except Exception:
                logger.exception("single-instance lock cleanup failed")
        return False


def _release_single_instance() -> None:
    global _INSTANCE_LOCK_HANDLE
    handle = _INSTANCE_LOCK_HANDLE
    _INSTANCE_LOCK_HANDLE = None
    if handle is None:
        return
    try:
        if os.name != "nt":
            import fcntl

            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        handle.close()
    except OSError:
        logger.warning("single-instance lock release failed", exc_info=True)


def _asset_path(rel: str) -> str:
    """定位资源文件 (开发/打包后通用)."""
    if getattr(sys, "frozen", False):
        base = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
        return os.path.join(base, "assets", rel)
    return os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", rel)


class TrayIcon:
    """系统托盘 (pystray): 中性图标 + 显示窗口/退出 菜单."""

    def __init__(self, icon_path: str) -> None:
        self._icon_path = icon_path
        self._icon = None
        self._win_getter = None

    def bind_window(self, getter) -> None:
        self._win_getter = getter

    def start(self) -> bool:
        global _tray_ready
        try:
            import pystray
            from PIL import Image

            if not os.path.isfile(self._icon_path):
                return False
            img = Image.open(self._icon_path).convert("RGBA")
            menu = pystray.Menu(
                pystray.MenuItem("显示窗口", self._show, default=True),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("退出", self._quit),
            )
            self._icon = pystray.Icon("ocgmonitor", img, "ocgmonitor - OpenCode Go 用量面板", menu)
            threading.Thread(target=self._icon.run, daemon=True).start()
            _tray_ready = True
            return True
        except Exception:
            logger.exception("tray start failed")
            _tray_ready = False
            return False

    def stop(self) -> None:
        if self._icon:
            try:
                self._icon.stop()
            except Exception:
                logger.warning("tray stop failed", exc_info=True)

    def _show(self, icon=None, item=None) -> None:
        if self._win_getter:
            win = self._win_getter()
            if win:
                win.show()
                win.restore()

    def _quit(self, icon=None, item=None) -> None:
        global _quitting
        _quitting = True
        if icon:
            try:
                icon.stop()
            except Exception:
                logger.warning("tray quit failed", exc_info=True)
        _destroy_all_windows()


class WindowApi:
    """通过 js_api 暴露给前端的窗口控制 (自定义标题栏按钮).

    最大化状态由前端维护 (frameless 窗口下用户只能通过按钮切换),
    后端只执行窗口操作, 避免依赖可能不同步的窗口状态属性.
    """

    def __init__(self) -> None:
        self._win = None
        self._on_open_login = None

    def bind(self, win) -> None:
        self._win = win

    def set_login_callback(self, cb) -> None:
        self._on_open_login = cb

    def open_login(self) -> bool:
        """前端"立即登录"点击: 弹出独立登录窗口."""
        if self._on_open_login:
            self._on_open_login()
        return True

    def minimize(self) -> bool:
        if self._win:
            self._win.minimize()
        return True

    def toggle_maximize(self) -> bool:
        """最大化/还原切换 (无边框窗口标题栏按钮)."""
        if not self._win:
            return False
        try:
            from System.Windows.Forms import FormWindowState

            is_max = self._win.native.WindowState == FormWindowState.Maximized
            if is_max:
                self._win.restore()
            else:
                self._win.maximize()
            return True
        except Exception:
            logger.warning("window maximize toggle failed", exc_info=True)
            return False

    def start_drag(self) -> bool:
        """标题栏左键按下: 提交一次 Windows 原生标题栏拖动.

        .tb-left 左键 mousedown -> start_drag() -> WinForms UI 线程
        BeginInvoke(Action) -> ReleaseCapture() + PostMessageW(WM_NCLBUTTONDOWN,
        HTCAPTION), 由 Windows 接管原生窗口移动循环 (含最大化还原/贴靠语义).

        使用 ToInt64 保证 64 位句柄安全; 使用 BeginInvoke (非同步 Invoke) 与
        PostMessageW (非 SendMessageW), 让后端 API 快速返回, 不等待用户拖完.
        """
        if not self._win:
            return False
        if sys.platform != "win32":
            return False

        try:
            hwnd_value = int(self._win.native.Handle.ToInt64())
        except Exception:
            logger.warning("reading native window handle failed", exc_info=True)
            return False
        if not hwnd_value:
            return False

        try:
            from ctypes import wintypes

            user32 = ctypes.WinDLL("user32", use_last_error=True)
            user32.ReleaseCapture.argtypes = []
            user32.ReleaseCapture.restype = wintypes.BOOL
            user32.PostMessageW.argtypes = [
                wintypes.HWND,
                wintypes.UINT,
                wintypes.WPARAM,
                wintypes.LPARAM,
            ]
            user32.PostMessageW.restype = wintypes.BOOL
        except Exception:
            _mlog("window drag scheduling failed")
            logger.exception("window drag API setup failed")
            return False

        wm_nclbuttondown = 0x00A1
        htcaption = 0x0002

        def _begin_drag() -> None:
            try:
                user32.ReleaseCapture()
            except Exception:
                _mlog("window drag message failed")
                logger.warning("window drag release failed", exc_info=True)
                return
            try:
                if not user32.PostMessageW(hwnd_value, wm_nclbuttondown, htcaption, 0):
                    _mlog("window drag message failed")
            except Exception:
                _mlog("window drag message failed")
                logger.warning("window drag message failed", exc_info=True)

        try:
            from System import Action

            self._win.native.BeginInvoke(Action(_begin_drag))
            return True
        except Exception:
            _mlog("window drag scheduling failed")
            logger.exception("window drag scheduling failed")
            return False

    def close(self) -> bool:
        """关闭按钮: 托盘可用时最小化到托盘, 否则真正关闭."""
        if not self._win:
            return True
        if _quitting or not _tray_ready:
            self._win.destroy()
        else:
            self._win.hide()  # 最小化到托盘
        return True

    def quit(self) -> bool:
        """退出应用 (欢迎页/设置页按钮): 真正退出, 不驻留托盘."""
        global _quitting
        _quitting = True
        _destroy_all_windows()
        return True


def _destroy_all_windows() -> None:
    """销毁所有窗口 (含隐藏登录窗), 让 pywebview 事件循环退出, 进程真正结束."""
    for w in list(webview.windows):
        try:
            w.destroy()
        except Exception:
            logger.warning("window destroy failed", exc_info=True)


def main() -> None:
    if not _acquire_single_instance():
        logger.warning("another ocgmonitor instance is already running")
        return
    # Keep cleanup reliable even when WebView startup raises.  The explicit
    # call at the normal return path below avoids waiting for interpreter exit.
    atexit.register(shutdown)
    db.get_db()  # 初始化数据库

    host, port, server_token = server.start_server()
    dashboard_url = f"http://{host}:{port}/?token={server_token}"
    watcher: dict[str, object] = {"ref": None}
    api = WindowApi()

    # 启动窗口: 始终加载本地页面; 未登录时前端显示欢迎页引导登录
    # 拖动: .tb-left 左键 -> WindowApi.start_drag() -> 原生标题栏拖动消息;
    # easy_drag 必须为 False, 防止整个网页变成拖动区域
    main_win = webview.create_window(
        APP_TITLE,
        dashboard_url,
        width=WINDOW_SIZE[0],
        height=WINDOW_SIZE[1],
        min_size=WINDOW_MIN_SIZE,
        frameless=True,  # 自定义标题栏
        easy_drag=False,
        js_api=api,
    )
    api.bind(main_win)

    # 预创建独立登录子窗口 (hidden, 系统边框含关闭按钮; 点击"立即登录"时弹出)
    # 用可变引用: 窗口被手动关闭后可重建, 回调始终指向当前登录窗
    login_win_ref: dict[str, object] = {"win": webview.create_window(
        "ocgmonitor - OpenCode Go Login",
        "about:blank",
        width=720,
        height=640,
        min_size=(560, 500),
        hidden=True,
        background_color="#f7f7f6",
    )}

    def login_win() -> object:
        return login_win_ref["win"]

    def on_login_success(auth_cookie: str, workspace_hint: str) -> None:
        """登录成功: 保存 token → 隐藏登录窗口 → 主窗口进入面板 → 首次全量同步."""
        _mlog("login completed")
        try:
            db.save_token(auth_cookie, workspace_hint)
            _mlog("  credentials saved")
        except Exception:
            logger.exception("saving login credentials failed")
            _mlog("  save_token failed")
        try:
            login_win().hide()
            _mlog("  login window hidden")
        except Exception:
            logger.warning("hiding login window failed", exc_info=True)
            _mlog("  hide failed")
        try:
            main_win.load_url(dashboard_url)
            _mlog("  dashboard load_url called")
        except Exception:
            logger.warning("loading dashboard failed", exc_info=True)
            _mlog("  load_url failed")
        server.sync_all_async("full")

    def _start_watcher(lw) -> None:
        """启动登录监听: 优先等 shown 事件 (避免 hidden 窗口调用窗口方法抛内部异常);
        复用窗口 (已显示过) 直接启动; 事件不触发时 3s 兜底启动 (LoginWatcher 对未就绪窗口有重试)."""
        w = LoginWatcher(lw, on_login_success)
        watcher["ref"] = w
        if getattr(lw, "_ocgmonitor_shown", False):
            w.start()
            _mlog("  watcher started (reused window)")
            return

        def on_shown() -> None:
            lw._ocgmonitor_shown = True
            w.start()
            _mlog("  watcher started (shown event)")

        try:
            lw.events.shown += on_shown
        except Exception:
            logger.warning("registering login shown event failed", exc_info=True)
            _mlog("  shown event register failed")
        # 兜底: shown 事件在打包环境可能不触发, 3s 后无条件启动监听
        threading.Timer(3.0, w.start).start()

    def open_login() -> None:
        """弹出独立登录窗口并开始监听 (欢迎页/设置页按钮). 单飞守卫: 已有登录流程时忽略."""
        w = watcher.get("ref")
        if isinstance(w, LoginWatcher) and w._thread and w._thread.is_alive() and not w.done:
            return  # 已有登录监听进行中
        lw = login_win()
        try:
            lw.show()
            lw.load_url(build_login_url())
        except Exception:
            logger.warning("login window reopen", exc_info=True)
            _recreate_login_window()
            return
        _start_watcher(lw)

    def _recreate_login_window() -> None:
        """登录窗口被手动关闭后重建 (回调绑定新窗口)."""
        w = watcher.get("ref")
        if isinstance(w, LoginWatcher):
            w.stop()
        try:
            login_win().destroy()
        except Exception:
            logger.warning("old login window destroy failed", exc_info=True)
        new_win = webview.create_window(
            "ocgmonitor - OpenCode Go Login",
            build_login_url(),
            width=720,
            height=640,
            min_size=(560, 500),
            background_color="#f7f7f6",
        )
        login_win_ref["win"] = new_win
        _start_watcher(new_win)

    api.set_login_callback(open_login)
    server.set_login_callback(open_login)  # /api/relogin 兼容 (浏览器环境/兜底)

    # 首次启动未登录: 主窗口欢迎页; 已登录但数据库为空: 自动全量同步
    if db.get_token() and not db.get_sync_state().get("total_records"):
        server.sync_all_async("full")

    def on_window_closed() -> None:
        w = watcher.get("ref")
        if isinstance(w, LoginWatcher):
            w.stop()

    def on_shown() -> None:
        # 窗口显示后 native 句柄才可用: 补 WS_MINIMIZEBOX, 修复任务栏点击不最小化
        _enable_taskbar_minimize(main_win)

    def on_restored() -> None:
        # 窗口最小化->恢复过程中 WinForms 可能重建句柄导致样式丢失, 恢复后重新补上
        _enable_taskbar_minimize(main_win)

    def _push_maximized(v: bool) -> None:
        """最大化状态推送到前端 (标题栏按钮图标/文案同步)."""
        try:
            main_win.evaluate_js(f"window.__setMaximized && window.__setMaximized({str(v).lower()})")
        except Exception:
            logger.warning("maximized state update failed", exc_info=True)

    main_win.events.closed += on_window_closed
    main_win.events.shown += on_shown
    main_win.events.restored += on_restored
    main_win.events.maximized += lambda: _push_maximized(True)
    main_win.events.restored += lambda: _push_maximized(False)

    # 系统托盘 (中性图标)
    tray = TrayIcon(_asset_path("ocgmonitor.ico"))
    tray.bind_window(lambda: main_win if main_win in webview.windows else None)
    tray.start()

    # 任务栏/窗口图标: 使用中性极简图标 (winforms 后端从 start(icon=...) 设置窗口 Icon)
    webview.start(icon=_asset_path("ocgmonitor.ico") if os.path.isfile(_asset_path("ocgmonitor.ico")) else None)

    if not _quitting:
        tray.stop()
    shutdown()


def shutdown() -> None:
    server.stop_server()
    db.close_db()
    _release_single_instance()


if __name__ == "__main__":
    main()
