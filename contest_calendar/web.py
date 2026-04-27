from __future__ import annotations

from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import threading
import time
import traceback
from urllib.parse import parse_qs, urlparse

from .bootstrap import ensure_runtime
from .config import load_config
from .runner import run_once


STATIC_DIR = Path(__file__).with_name("web_static")


class RuntimeState:
    def __init__(self, config_path: Path):
        self.config_path = config_path
        self.lock = threading.Lock()
        self.running = False
        self.last_run_at: str | None = None
        self.last_result: dict | None = None
        self.last_error: str | None = None
        self.auth_flows: dict[str, object] = {}


def run_web(config_path: str | Path, host: str, port: int) -> None:
    config_path = ensure_runtime(config_path)
    state = RuntimeState(config_path)
    sync_thread = threading.Thread(target=_sync_loop, args=(state,), daemon=True)
    sync_thread.start()

    def handler(*args, **kwargs):
        ConfigUiHandler(state, *args, **kwargs)

    server = ThreadingHTTPServer((host, port), handler)
    print(f"[web] listening on http://{host}:{port}")
    server.serve_forever()


def _sync_loop(state: RuntimeState) -> None:
    next_run = time.time() + 5
    while True:
        try:
            config = load_config(state.config_path)
            if config.app.auto_sync_enabled and time.time() >= next_run:
                _run_sync(state)
                interval = max(1, config.app.run_interval_minutes) * 60
                next_run = time.time() + interval
            time.sleep(5)
        except Exception as exc:
            with state.lock:
                state.last_error = str(exc)
            time.sleep(30)


def _run_sync(state: RuntimeState) -> dict:
    with state.lock:
        if state.running:
            return {"running": True}
        state.running = True
        state.last_error = None
    try:
        config = load_config(state.config_path)
        fetched, synced = run_once(config)
        result = {
            "running": False,
            "fetched": fetched,
            "synced": synced,
            "finished_at": _iso_now(),
        }
        with state.lock:
            state.last_run_at = result["finished_at"]
            state.last_result = result
        return result
    except Exception as exc:
        with state.lock:
            state.last_error = str(exc)
        traceback.print_exc()
        raise
    finally:
        with state.lock:
            state.running = False


def _iso_now() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class ConfigUiHandler(BaseHTTPRequestHandler):
    state: RuntimeState

    def __init__(self, state: RuntimeState, *args, **kwargs):
        self.state = state
        super().__init__(*args, **kwargs)

    def log_message(self, format: str, *args) -> None:
        print("[web]", format % args)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/":
            return self._send_static("index.html", "text/html; charset=utf-8")
        if parsed.path.startswith("/assets/"):
            name = parsed.path.removeprefix("/assets/")
            content_type = "text/plain; charset=utf-8"
            if name.endswith(".css"):
                content_type = "text/css; charset=utf-8"
            elif name.endswith(".js"):
                content_type = "application/javascript; charset=utf-8"
            return self._send_static(name, content_type)
        if parsed.path == "/api/config":
            return self._send_json(_read_json(self.state.config_path))
        if parsed.path == "/api/status":
            return self._send_json(self._status())
        if parsed.path == "/api/auth/google/callback":
            return self._handle_google_callback(parsed.query)
        self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/run-once":
            try:
                result = _run_sync(self.state)
                return self._send_json(result)
            except Exception as exc:
                return self._send_json({"error": str(exc)}, HTTPStatus.INTERNAL_SERVER_ERROR)
        if parsed.path == "/api/google-credentials":
            return self._save_google_credentials()
        if parsed.path == "/api/auth/google/url":
            return self._google_auth_url()
        self.send_error(HTTPStatus.NOT_FOUND)

    def do_PUT(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path != "/api/config":
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        try:
            payload = self._read_json_body()
            _validate_config(payload)
            self.state.config_path.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            ensure_runtime(self.state.config_path)
            self._send_json({"ok": True})
        except Exception as exc:
            self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)

    def _status(self) -> dict:
        config = load_config(self.state.config_path)
        with self.state.lock:
            state = {
                "running": self.state.running,
                "last_run_at": self.state.last_run_at,
                "last_result": self.state.last_result,
                "last_error": self.state.last_error,
            }
        return {
            **state,
            "config_path": str(self.state.config_path),
            "database_path": config.app.database_path,
            "credentials_exists": Path(config.calendar.credentials_file).exists(),
            "token_exists": Path(config.calendar.token_file).exists(),
            "calendar_enabled": config.calendar.enabled,
            "dry_run": config.calendar.dry_run,
            "auto_sync_enabled": config.app.auto_sync_enabled,
        }

    def _save_google_credentials(self) -> None:
        try:
            body = self._read_json_body()
            content = body.get("content")
            if not isinstance(content, str) or not content.strip():
                raise ValueError("credentials JSON content is required")
            parsed = json.loads(content)
            if "installed" not in parsed and "web" not in parsed:
                raise ValueError("Google OAuth JSON must contain installed or web")
            config = load_config(self.state.config_path)
            path = Path(config.calendar.credentials_file)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(parsed, ensure_ascii=False, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "path": str(path)})
        except Exception as exc:
            self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)

    def _google_auth_url(self) -> None:
        try:
            from google_auth_oauthlib.flow import Flow

            config = load_config(self.state.config_path)
            credentials_path = Path(config.calendar.credentials_file)
            if not credentials_path.exists():
                raise FileNotFoundError(f"missing credentials: {credentials_path}")
            host = self.headers.get("Host", "localhost:8080")
            redirect_uri = f"http://{host}/api/auth/google/callback"
            flow = Flow.from_client_secrets_file(
                str(credentials_path),
                scopes=config.calendar.scopes,
                redirect_uri=redirect_uri,
            )
            auth_url, state = flow.authorization_url(
                access_type="offline",
                include_granted_scopes="true",
                prompt="consent",
            )
            self.state.auth_flows[state] = flow
            self._send_json({"url": auth_url, "redirect_uri": redirect_uri})
        except Exception as exc:
            self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)

    def _handle_google_callback(self, query: str) -> None:
        params = parse_qs(query)
        state = params.get("state", [""])[0]
        code = params.get("code", [""])[0]
        flow = self.state.auth_flows.pop(state, None)
        if flow is None or not code:
            self.send_error(HTTPStatus.BAD_REQUEST, "OAuth state or code is missing")
            return
        try:
            config = load_config(self.state.config_path)
            flow.fetch_token(code=code)
            token_path = Path(config.calendar.token_file)
            token_path.parent.mkdir(parents=True, exist_ok=True)
            token_path.write_text(flow.credentials.to_json(), encoding="utf-8")
            body = (
                "<!doctype html><meta charset='utf-8'>"
                "<title>Google Calendar Authorized</title>"
                "<body style='font-family:system-ui;padding:32px'>"
                "<h1>Google Calendar authorization complete</h1>"
                "<p>You can close this tab and return to Contest Calendar.</p>"
                "</body>"
            )
            self._send_bytes(body.encode("utf-8"), "text/html; charset=utf-8")
        except Exception as exc:
            self.send_error(HTTPStatus.BAD_REQUEST, str(exc))

    def _read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8")
        return json.loads(raw or "{}")

    def _send_static(self, name: str, content_type: str) -> None:
        path = (STATIC_DIR / name).resolve()
        if STATIC_DIR.resolve() not in path.parents and path != STATIC_DIR.resolve():
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        if not path.exists() or not path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        self._send_bytes(path.read_bytes(), content_type)

    def _send_json(self, payload: dict, status: HTTPStatus = HTTPStatus.OK) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_bytes(self, body: bytes, content_type: str) -> None:
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _validate_config(payload: dict) -> None:
    if not isinstance(payload.get("app"), dict):
        raise ValueError("app config is required")
    if not isinstance(payload.get("calendar"), dict):
        raise ValueError("calendar config is required")
    if not isinstance(payload.get("platforms"), list):
        raise ValueError("platforms must be a list")
