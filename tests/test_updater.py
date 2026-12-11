import hashlib, time
import pytest
from fastapi.testclient import TestClient
from test_core import conns
from unified_ai import updater
from unified_ai.api import create_app

class R:
    def __init__(self, code=200, js=None, content=b""):
        self.status_code, self._js, self.content = code, js, content
    def json(self):
        return self._js

def rel(n):
    return {"tag_name": f"build-{n}", "assets": [{"name": "UnifiedAI-Setup.exe", "size": 1,
            "browser_download_url": updater.PREFIX + f"build-{n}/UnifiedAI-Setup.exe", "digest": None}]}

def test_check(monkeypatch):
    monkeypatch.setattr(updater, "current_build", lambda: 5)
    assert updater.check(lambda *a, **k: R(js=rel(9)))["available"] is True
    assert updater.check(lambda *a, **k: R(js=rel(5)))["available"] is False
    assert "public" in updater.check(lambda *a, **k: R(404))["error"]

def test_fetch_installer_validation(tmp_path):
    good = b"MZ" + b"x" * 1_500_000
    info = {"url": updater.PREFIX + "build-9/UnifiedAI-Setup.exe", "digest": "sha256:" + hashlib.sha256(good).hexdigest()}
    p = updater.fetch_installer(info, str(tmp_path), lambda *a, **k: R(content=good))
    assert open(p, "rb").read() == good
    with pytest.raises(ValueError):
        updater.fetch_installer({"url": "https://evil.example/x.exe"}, str(tmp_path), lambda *a, **k: R(content=good))
    with pytest.raises(ValueError):
        updater.fetch_installer({**info, "digest": "sha256:" + "0" * 64}, str(tmp_path), lambda *a, **k: R(content=good))
    with pytest.raises(ValueError):
        updater.fetch_installer({"url": info["url"]}, str(tmp_path), lambda *a, **k: R(content=b"not an exe"))

def test_launch_is_silent_and_detached():
    calls = []
    updater.launch_installer("C:/tmp/UnifiedAI-Setup.exe", lambda cmd, **k: calls.append(cmd))
    assert "/SILENT" in calls[0] and "ping" in calls[0]

def test_api_update_flow(monkeypatch):
    exited, launched = [], []
    monkeypatch.setattr(updater, "check", lambda: {"current": 1, "latest": 2, "available": True, "url": updater.PREFIX + "x"})
    monkeypatch.setattr(updater, "fetch_installer", lambda info: "/tmp/setup.exe")
    monkeypatch.setattr(updater, "launch_installer", lambda p: launched.append(p))
    c = TestClient(create_app(token="t", connectors=conns(), exit_fn=lambda: exited.append(1), exit_delay=0.01))
    h = {"X-Token": "t"}
    assert c.get("/update/check").status_code == 401
    assert c.get("/update/check", headers=h).json()["available"] is True
    assert c.post("/update/install", headers=h).json() == {"ok": True, "restarting": True}
    time.sleep(0.3)
    assert launched == ["/tmp/setup.exe"] and exited == [1]
    monkeypatch.setattr(updater, "check", lambda: {"current": 2, "latest": 2, "available": False})
    assert c.post("/update/install", headers=h).status_code == 409
