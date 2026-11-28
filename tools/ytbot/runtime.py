"""Hidden Xvfb Chrome runtime and profile setup for the YouTube bot."""

from __future__ import annotations
import contextlib
import fcntl
import hashlib
import json
import os
import shlex
import shutil
import socket
import sqlite3
import subprocess
import time
import urllib.request
from contextvars import ContextVar
from datetime import datetime
from pathlib import Path
from . import browser_install, config


def log(message: str) -> None:
    print(f"[runtime] {message}", flush=True)


def _browser_processes():
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            arguments = [
                argument
                for argument in (entry / "cmdline").read_bytes().split(b"\0")
                if argument
            ]
            # Some Chrome builds rewrite argv as one shell-quoted command line.
            if len(arguments) == 1:
                arguments = [
                    os.fsencode(arg)
                    for arg in shlex.split(os.fsdecode(arguments[0]))
                ]
            executable = (entry / "exe").resolve()
        except (OSError, ValueError):
            continue
        if executable.name in ("chrome", "chromium") and not any(
            arg.startswith(b"--type=") for arg in arguments
        ):
            yield int(entry.name), arguments


def _profile_argument() -> bytes:
    return f"--user-data-dir={config.PROFILE}".encode()


def _chrome_pids() -> list[int]:
    marker = _profile_argument()
    return [pid for pid, arguments in _browser_processes() if marker in arguments]


def _assert_cdp_owner() -> None:
    marker = _profile_argument()
    port = f"--remote-debugging-port={config.CDP_PORT}".encode()
    if any(
        port in arguments and marker not in arguments
        for _pid, arguments in _browser_processes()
    ):
        raise RuntimeError(
            "the debug port belongs to another browser profile; choose a separate registered account"
        )


def stop_hidden_chrome() -> None:
    for pid in _chrome_pids():
        try:
            os.kill(pid, 15)
        except OSError:
            pass
    for _ in range(60):
        if not _chrome_pids():
            break
        time.sleep(0.5)
    if _chrome_pids():
        # Chrome can ignore SIGTERM when a tab is mid-download or showing a native
        # dialog; the profile then keeps its lock and no visible login window can
        # open. Force-kill only this dedicated profile's processes.
        for pid in _chrome_pids():
            try:
                os.kill(pid, 9)
            except OSError:
                pass
        for _ in range(20):
            if not _chrome_pids():
                break
            time.sleep(0.5)
    if _chrome_pids():
        raise RuntimeError("the dedicated browser is still running; profile locks were preserved")
    for name in ("SingletonLock", "SingletonSocket", "SingletonCookie"):
        (config.PROFILE / name).unlink(missing_ok=True)
    for _ in range(20):
        if not chrome_running():
            break
        time.sleep(0.5)


def record_login_request(url: str, reason: str, profile: Path) -> dict:
    from .accounts_store import write_private

    entry = {"profile": str(profile), "name": profile.name, "url": url,
             "reason": reason, "at": datetime.now().isoformat(timespec="seconds")}
    write_private(_profile_login_marker(profile), entry)
    marker = config.DATA / "needs-login.json"
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text(json.dumps(entry, indent=2), encoding="utf-8")
    marker.chmod(0o600)
    return entry


def _profile_login_marker(profile: Path) -> Path:
    key = hashlib.sha256(os.fsencode(profile)).hexdigest()[:24]
    return config.DATA / "login-requests" / f"{key}.json"


def _read_login_marker(path: Path) -> dict:
    try:
        entry = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return entry if isinstance(entry, dict) else {}


def clear_login_request(url_prefix: str) -> None:
    paths = (_profile_login_marker(config.PROFILE), config.DATA / "needs-login.json")
    if not any(path.is_file() for path in paths):
        return
    with _browser_start_lock():
        for path in paths:
            entry = _read_login_marker(path)
            if (entry.get("profile") == str(config.PROFILE)
                    and str(entry.get("url", "")).startswith(url_prefix)):
                path.unlink(missing_ok=True)


class DeferredLogin(RuntimeError):
    def __init__(self, url: str, reason: str):
        super().__init__(reason)
        self.url = url


_DEFER_LOGIN = ContextVar("ytbot_defer_login", default=False)


@contextlib.contextmanager
def defer_login_requests():
    """Report a login to the coordinator that owns browser profile selection."""
    token = _DEFER_LOGIN.set(True)
    try:
        yield
    finally:
        _DEFER_LOGIN.reset(token)


def request_login(url: str, reason: str) -> dict:
    """Only for an expired session: stop the hidden browser and open a visible window."""
    if _DEFER_LOGIN.get():
        raise DeferredLogin(url, reason)
    with _browser_start_lock():
        return _open_login_window(url, reason)


def _open_login_window(url: str, reason: str) -> dict:
    profile = config.PROFILE
    existing = _visible_login_request()
    if existing:
        return existing
    try:
        stop_hidden_chrome()
    except RuntimeError:
        pass
    entry = record_login_request(url, reason, profile)
    subprocess.Popen(
        [browser_install.executable(), *browser_install.arguments(),
         f"--user-data-dir={profile}", "--profile-directory=Default",
         "--no-first-run", "--no-default-browser-check", "--new-window", url],
        env=browser_install.environment(), start_new_session=True,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        subprocess.run(["notify-send", "YoutubeBot",
                        f"Sessão expirada ({profile.name}). Faça login na janela aberta."],
                       timeout=5, check=False)
    except Exception:
        pass
    print(f"[login] {reason}: a visible window opened for {profile}", flush=True)
    return entry


def _visible_login_request() -> dict:
    existing = (_read_login_marker(_profile_login_marker(config.PROFILE))
                or _read_login_marker(config.DATA / "needs-login.json"))
    profile_arg = _profile_argument()
    if (existing.get("profile") == str(config.PROFILE) and
            any(profile_arg in args and b"--new-window" in args
                for _pid, args in _browser_processes())):
        return existing
    return {}


def chrome_running() -> bool:
    _assert_cdp_owner()
    try:
        urllib.request.urlopen(
            f"http://127.0.0.1:{config.CDP_PORT}/json/version", timeout=2
        )
        return True
    except Exception:
        return False


def _display_running(path: Path) -> bool:
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.settimeout(1)
        try:
            connection.connect(str(path))
            return True
        except (FileNotFoundError, ConnectionRefusedError):
            return False


def ensure_xvfb() -> None:
    display_socket = Path(f"/tmp/.X11-unix/X{config.DISPLAY.lstrip(':')}")
    if _display_running(display_socket):
        return
    subprocess.Popen(
        ["Xvfb", config.DISPLAY, "-screen", "0", "1920x1080x24", "-nolisten", "tcp"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    for _ in range(20):
        time.sleep(0.5)
        if _display_running(display_socket):
            return
    raise RuntimeError("Xvfb did not start")


def _chrome_env() -> dict:
    return dict(
        browser_install.environment(),
        DISPLAY=config.DISPLAY,
        WAYLAND_DISPLAY="",
        XDG_RUNTIME_DIR=os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"),
    )


@contextlib.contextmanager
def _browser_start_lock():
    config.DATA.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(
        config.DATA / "browser-start.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600,
    )
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        yield
    finally:
        os.close(descriptor)


def start_hidden_chrome() -> None:
    with _browser_start_lock():
        _start_hidden_chrome()


def _start_hidden_chrome() -> None:
    if _visible_login_request():
        raise RuntimeError("Session expired; finish sign-in and close the visible window to resume")
    ensure_xvfb()
    if chrome_running():
        return
    subprocess.Popen(
        [
            browser_install.executable(),
            *browser_install.arguments(),
            "--ozone-platform=x11",
            f"--user-data-dir={config.PROFILE}",
            "--profile-directory=Default",
            f"--remote-debugging-port={config.CDP_PORT}",
            "--no-first-run",
            "--no-default-browser-check",
            "--window-position=0,0",
            "--window-size=1600,1000",
        ],
        env=_chrome_env(),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    for _ in range(60):
        time.sleep(1)
        if chrome_running():
            return
    raise RuntimeError("hidden Chrome did not start")


def _copy_cookies() -> None:
    (config.PROFILE / "Default").mkdir(parents=True, exist_ok=True)
    shutil.copy2(config.MAIN_LOCAL_STATE, config.PROFILE / "Local State")
    source = sqlite3.connect(f"file:{config.MAIN_CHROME}/Cookies?mode=ro", uri=True)
    target_path = config.PROFILE / "Default" / "Cookies"
    target_path.unlink(missing_ok=True)
    target = sqlite3.connect(target_path)
    source.backup(target)
    target.close()
    source.close()


def _write_preferences() -> None:
    prefs_path = config.PROFILE / "Default" / "Preferences"
    if prefs_path.is_file():
        data = json.loads(prefs_path.read_text(encoding="utf-8"))
    elif (
        config.ACCOUNT_ID == "legacy" and (config.MAIN_CHROME / "Preferences").is_file()
    ):
        shutil.copy2(config.MAIN_CHROME / "Preferences", prefs_path)
        data = json.loads(prefs_path.read_text(encoding="utf-8"))
    else:
        data = {}
    data.setdefault("extensions", {}).setdefault("ui", {})["developer_mode"] = True
    # Extension registration belongs to Chrome. Replacing it loses persisted state.
    data.setdefault("download", {})["default_directory"] = str(config.DOWNLOADS)
    data["download"]["prompt_for_download"] = False
    prefs_path.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    prefs_path.chmod(0o600)


def setup_profile() -> None:
    if (
        config.PROFILE == config.LEGACY_PROFILE
        and (config.PROFILE / "Default" / "Cookies").is_file()
    ):
        stop_hidden_chrome()
        log("using existing working profile")
        return
    if not config.EXT_PATH.is_dir():
        subprocess.run(
            ["python3", str(config.ROOT / "scripts" / "build-chrome.py")], check=True
        )
    stop_hidden_chrome()
    if config.ACCOUNT_ID == "legacy":
        _copy_cookies()
    else:
        (config.PROFILE / "Default").mkdir(parents=True, exist_ok=True)
    _write_preferences()
    config.DOWNLOADS.mkdir(parents=True, exist_ok=True)
    log("profile configured")


def connect_hidden(playwright):
    _assert_cdp_owner()
    browser = playwright.chromium.connect_over_cdp(
        f"http://127.0.0.1:{config.CDP_PORT}"
    )
    context = browser.contexts[0]
    try:
        context.grant_permissions(
            ["clipboard-read", "clipboard-write"], origin="https://chatgpt.com"
        )
    except Exception:
        log("clipboard permission not granted")
    return browser, context


def configure_downloads(browser) -> None:
    config.DOWNLOADS.mkdir(parents=True, exist_ok=True)
    session = browser.new_browser_cdp_session()
    session.send(
        "Browser.setDownloadBehavior",
        {
            "behavior": "allow",
            "downloadPath": str(config.DOWNLOADS),
            "eventsEnabled": True,
        },
    )


def configure_extension(context) -> None:
    page = context.new_page()
    try:
        page.goto(f"chrome-extension://{config.EXT_ID}/popup.html", timeout=20000)
        page.evaluate("chrome.storage.local.set({autoDownload: true, subfolder: ''})")
    except Exception:
        log("could not configure the capture extension")
    page.close()


def launch_upload_context(playwright):
    ensure_xvfb()
    last_error = None
    for attempt in range(3):
        stop_hidden_chrome()
        try:
            return playwright.chromium.launch_persistent_context(
                str(config.PROFILE),
                executable_path=browser_install.executable(),
                chromium_sandbox=True,
                headless=False,
                args=[
                    *browser_install.arguments(),
                    "--ozone-platform=x11",
                    "--profile-directory=Default",
                    "--no-first-run",
                    "--no-default-browser-check",
                    "--window-position=0,0",
                    "--window-size=1600,1000",
                ],
                ignore_default_args=["--password-store=basic", "--use-mock-keychain", "--disable-extensions"],
                env=_chrome_env(),
                accept_downloads=True,
            )
        except Exception as error:
            last_error = error
            log(f"upload browser launch failed ({attempt + 1}): {error}")
            time.sleep(2)
    raise RuntimeError(f"could not launch the upload browser: {last_error}")


def select_channel(page) -> None:
    page.wait_for_timeout(8000)
    body = page.locator("body").inner_text()
    if (
        "Selecione um canal" in body
        or "Select a channel" in body
        or "signin_prompt" in page.url
    ):
        link = page.get_by_text(config.CHANNEL_NAME, exact=True)
        if link.count():
            link.first.click()
            page.wait_for_timeout(6000)
        page.goto(config.STUDIO_UPLOAD, timeout=90000)
        page.wait_for_timeout(8000)
