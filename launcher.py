"""UNIFIED AI desktop launcher: local server + native window (no browser, no console)."""
import os, secrets, socket, threading, time, traceback
from pathlib import Path
import uvicorn
from unified_ai.api import create_app

def data_dir():
    d = Path(os.environ.get("APPDATA", Path.home())) / "UnifiedAI"
    d.mkdir(parents=True, exist_ok=True)
    return d

def start_server(db_path, token=None, exit_fn=None):
    token = token or secrets.token_urlsafe(24)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(create_app(db_path, token, exit_fn=exit_fn), host="127.0.0.1", port=port, log_config=None))
    threading.Thread(target=server.run, daemon=True).start()
    for _ in range(100):
        if server.started:
            return server, port, token
        time.sleep(0.1)
    raise RuntimeError("local server did not start")

class Bridge:
    """Exposed to the UI only inside the app window; hands over the per-launch token."""
    def __init__(self, token):
        self._token = token
    def get_token(self):
        return self._token

def main():
    d = data_dir()
    try:
        import webview
        server, port, token = start_server(str(d / "unified.db"), exit_fn=lambda: os._exit(0))
        webview.create_window("UNIFIED AI", f"http://127.0.0.1:{port}/", js_api=Bridge(token), width=1200, height=800)
        webview.start()
        server.should_exit = True
    except Exception:
        (d / "launcher.log").write_text(traceback.format_exc(), encoding="utf-8")  # no secrets are logged
        raise

if __name__ == "__main__":
    main()
