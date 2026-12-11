import pytest
from fastapi.testclient import TestClient
from unified_ai.accounts import AccountError, AccountManager
from unified_ai.api import create_app
from unified_ai.connectors import Connector, RateLimited, Result
from unified_ai.orchestrator import Orchestrator
from unified_ai.router import NoAccountAvailable, Router
from unified_ai.storage import Memory, SecretStore, connect

class Fake(Connector):
    def __init__(self, provider, rate_limit_once=False):
        self.provider, self.rl, self.calls = provider, rate_limit_once, 0
    def complete(self, model, system, prompt, api_key):
        self.calls += 1
        if self.rl and self.calls == 1:
            raise RateLimited(30)
        if "Manager" in system:
            return Result('[{"agent":"research","task":"facts"},{"agent":"coding","task":"code"}]', 10, 20)
        if "Verification" in system:
            return Result("OK", 5, 5)
        return Result(f"{self.provider} answer", 10, 20)

def conns(**kw):
    return {p: Fake(p, **kw) for p in ("anthropic", "openai", "gemini", "nvidia")}

@pytest.fixture
def env():
    db = connect()
    acc = AccountManager(db, SecretStore())
    return db, acc, Router(acc)

def test_limit_ten_per_provider(env):
    _, acc, _ = env
    for i in range(10):
        acc.add("openai", f"a{i}", "k")
    with pytest.raises(AccountError):
        acc.add("openai", "x", "k")
    acc.add("claude", "x", "k") if False else None

def test_key_not_in_db_nor_listing(env):
    db, acc, _ = env
    acc.add("anthropic", "main", "sk-SECRET-123")
    dump = str([tuple(r) for t in ("accounts", "usage", "memory") for r in db.execute(f"select * from {t}")])
    assert "sk-SECRET-123" not in dump and "sk-SECRET-123" not in str(acc.list())

def test_router_skips_cooldown_and_disabled(env):
    _, acc, r = env
    a = acc.add("anthropic", "a", "k")
    b = acc.add("anthropic", "b", "k")
    acc.report_rate_limit(a, 100)
    assert r.pick("coding", "cheap")[0]["id"] == b
    acc.set_enabled(b, False)
    for p in ("openai", "gemini"):
        pass
    with pytest.raises(NoAccountAvailable):
        r.pick("coding", "cheap")

def test_full_orchestration_and_cost(env):
    db, acc, r = env
    for p in ("anthropic", "openai", "gemini"):
        acc.add(p, p, "k")
    res = Orchestrator(acc, r, conns(), Memory(db)).run("analyse ce document")
    assert not res["partial"] and res["answer"] and res["cost"] > 0
    ver = [s for s in res["steps"] if s["agent"] == "verification"][0]
    worked = {s["provider"] for s in res["steps"] if s["agent"] in ("research", "coding")}
    assert ver["provider"] not in worked  # cross-provider verification

def test_rate_limit_failover(env):
    db, acc, r = env
    acc.add("anthropic", "a", "k"); acc.add("anthropic", "b", "k")
    c = {"anthropic": Fake("anthropic", rate_limit_once=True)}
    res = Orchestrator(acc, r, c, Memory(db)).run("test")
    assert not res["partial"]

def test_budget_stops_loop(env):
    db, acc, r = env
    acc.add("anthropic", "a", "k")
    res = Orchestrator(acc, r, conns(), Memory(db), max_calls=2).run("analyse ce document")
    assert res["partial"] and res["calls"] <= 2

def test_memory_search_delete(env):
    db, _, _ = env
    m = Memory(db)
    i = m.add("Le projet Alpha utilise PostgreSQL")
    assert m.search("alpha postgresql")
    m.delete(i)
    assert not m.search("alpha")

def test_api_auth_and_chat():
    app = create_app(token="t", connectors=conns())
    c = TestClient(app)
    assert c.get("/accounts").status_code == 401
    h = {"X-Token": "t"}
    for p in ("anthropic", "openai", "gemini"):
        assert c.post("/accounts", json={"provider": p, "label": p, "api_key": "k"}, headers=h).status_code == 200
    assert "k\"" not in c.get("/accounts", headers=h).text
    assert c.post("/chat", json={"message": "salut"}, headers=h).json()["answer"]

def test_semantic_and_import(env):
    db, _, _ = env
    m = Memory(db)
    m.add("Le serveur de base de données PostgreSQL est lent")
    assert m.semantic("base de données lente")
    ids = m.import_document("doc", "\n\n".join(["a" * 500] * 3))
    assert len(ids) == 3
    m.delete(ids[0])
    assert db.execute("select count(*) from memory_vec").fetchone()[0] == 3

def test_simple_task_is_one_cheap_call(env):
    db, acc, r = env
    acc.add("anthropic", "a", "k")
    res = Orchestrator(acc, r, conns(), Memory(db)).run("Salut")
    assert res["calls"] == 1 and res["mode"] == "simple"
    assert res["steps"][0]["model"] == "claude-haiku-5-5"

def test_api_documents_and_ui():
    c = TestClient(create_app(token="t", connectors=conns()))
    h = {"X-Token": "t"}
    assert c.post("/documents", json={"name": "n", "text": "Alpha projet budget"}, headers=h).json()["chunks"] == 1
    assert c.get("/memory/search", params={"q": "alpha"}, headers=h).json()
    assert c.post("/documents", json={"name": "n", "text": "x"}).status_code == 401
    r = c.get("/")
    assert r.status_code == 200 and "UNIFIED AI" in r.text

def test_memory_versions_and_project_filter(env):
    db, _, _ = env
    m = Memory(db)
    i = m.add("budget initial 100", project="A")
    m.add("budget secret 999", project="B")
    m.update(i, "budget revise 200")
    assert m.versions(i)[0]["content"] == "budget initial 100"
    assert m.search("revise") and not m.search("initial")
    got = [r["content"] for r in m.hybrid("budget", 5, "A")]
    assert "budget revise 200" in got and "budget secret 999" not in got

def test_conversations_projects_and_autosummary():
    c = TestClient(create_app(token="t", connectors=conns()))
    h = {"X-Token": "t"}
    for p in ("anthropic", "openai", "gemini"):
        c.post("/accounts", json={"provider": p, "label": p, "api_key": "k"}, headers=h)
    pid = c.post("/projects", json={"name": "Alpha"}, headers=h).json()["id"]
    r = c.post("/chat", json={"message": "salut 0", "project_id": pid}, headers=h).json()
    cid = r["conversation_id"]
    for i in range(1, 6):
        c.post("/chat", json={"message": f"salut {i}", "conversation_id": cid}, headers=h)
    assert len(c.get(f"/conversations/{cid}/messages", headers=h).json()) == 12
    convs = c.get("/conversations", params={"project_id": pid}, headers=h).json()
    assert convs[0]["summary"]  # auto-summary written after 12 messages
    assert c.post("/chat", json={"message": "x", "conversation_id": 999}, headers=h).status_code == 404
    c.delete(f"/conversations/{cid}", headers=h)
    assert c.get("/conversations", headers=h).json() == []

def test_upload_docx_pdf_txt_and_react_ui():
    import io
    docx = pytest.importorskip("docx")
    c = TestClient(create_app(token="t", connectors=conns()))
    h = {"X-Token": "t"}
    d = docx.Document(); d.add_paragraph("Rapport trimestriel confidentiel"); b = io.BytesIO(); d.save(b)
    r = c.post("/documents/upload", files={"file": ("r.docx", b.getvalue())}, headers=h)
    assert r.json()["chunks"] == 1
    assert c.get("/memory/search", params={"q": "trimestriel"}, headers=h).json()
    assert c.post("/documents/upload", files={"file": ("n.txt", b"hello")}, headers=h).json()["chunks"] == 1
    assert c.post("/documents/upload", files={"file": ("bad.pdf", b"nope")}, headers=h).status_code == 400
    assert c.post("/documents/upload", files={"file": ("n.txt", b"x")}).status_code == 401
    reportlab = pytest.importorskip("reportlab.pdfgen.canvas")
    pb = io.BytesIO(); cv = reportlab.Canvas(pb); cv.drawString(72, 700, "Budget annuel previsionnel"); cv.save()
    assert c.post("/documents/upload", files={"file": ("b.pdf", pb.getvalue())}, headers=h).json()["chunks"] == 1
    page = c.get("/").text
    assert 'id="root"' in page  # React build served when frontend/ was built

def test_nvidia_connector_and_account(env, monkeypatch):
    import httpx
    from unified_ai import connectors
    seen = {}
    def fake_post(url, headers=None, json=None, timeout=None):
        seen.update(url=url, auth=headers["Authorization"], model=json["model"])
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}], "usage": {"prompt_tokens": 3, "completion_tokens": 2}})
    monkeypatch.setattr(connectors.httpx, "post", fake_post)
    res = connectors.default_connectors()["nvidia"].complete("nvidia/nemotron-3-ultra-550b-a55b", "s", "p", "nvapi-x")
    assert res.text == "ok" and seen["url"] == "https://integrate.api.nvidia.com/v1/chat/completions"
    assert seen["auth"] == "Bearer nvapi-x"
    _, acc, r = env
    acc.add("nvidia", "nv", "nvapi-x")
    a, model = r.pick("research", "strong")
    assert a["provider"] == "nvidia" and model == "nvidia/nemotron-3-ultra-550b-a55b"

def test_adaptive_routing_penalizes_failing_provider(env):
    _, acc, r = env
    acc.add("anthropic", "a", "k"); acc.add("openai", "o", "k")
    assert r.pick("coding", "cheap")[0]["provider"] == "anthropic"
    for _ in range(5):
        acc.record_call("anthropic", False, 1.0)
    assert r.pick("coding", "cheap")[0]["provider"] == "openai"

def test_compress_and_persistent_cache(env):
    from unified_ai.optimizer import TTLCache, compress
    txt = ("ligne tres repetitive qui revient souvent\n" * 5) + "\n\n\n" + "x" * 5000
    out = compress(txt, 1000)
    assert len(out) < 1100 and out.count("ligne tres repetitive") == 1 and "tronqué" in out
    db, _, _ = env
    c = TTLCache(db)
    assert c.get("k") is None
    c.set("k", "v")
    assert TTLCache(db).get("k") == "v"
    assert TTLCache(db, ttl=0).get("k") is None

def test_api_health_report_and_prompt_improver():
    c = TestClient(create_app(token="t", connectors=conns()))
    h = {"X-Token": "t"}
    for p in ("anthropic", "nvidia"):
        c.post("/accounts", json={"provider": p, "label": p, "api_key": "k"}, headers=h)
    health = c.post("/accounts/test-all", headers=h).json()
    assert len(health) == 2 and all(x["ok"] for x in health)
    rep = c.get("/optimize/report", headers=h).json()
    assert {s["provider"] for s in rep["providers"]} == {"anthropic", "nvidia"} and "tips" in rep
    assert c.post("/optimize/prompt", json={"text": "fais un truc"}, headers=h).json()["prompt"]
    assert c.get("/optimize/report").status_code == 401

def test_provider_wizard_endpoints(monkeypatch):
    import webbrowser
    opened = []
    monkeypatch.setattr(webbrowser, "open", lambda u: opened.append(u))
    c = TestClient(create_app(token="t", connectors=conns()))
    h = {"X-Token": "t"}
    plist = c.get("/providers", headers=h).json()
    assert {p["id"] for p in plist} == {"anthropic", "openai", "gemini", "nvidia"}
    assert all(p["url"].startswith("https://") and len(p["steps"]) >= 3 for p in plist)
    assert c.post("/providers/nvidia/open", headers=h).status_code == 200 and opened == [plist[3]["url"]]
    assert c.post("/providers/evil/open", headers=h).status_code == 404
    aid = c.post("/accounts", json={"provider": "gemini", "label": "g", "api_key": "k"}, headers=h).json()["id"]
    assert c.post(f"/accounts/{aid}/test", headers=h).json()["ok"] is True
    assert c.post("/accounts/nope/test", headers=h).status_code == 404

def test_provider_error_message_is_surfaced_and_redacted(monkeypatch):
    import httpx
    from unified_ai import connectors
    body = {"error": {"message": "API key not valid: AIzaSyABCDEFGHIJKLMNOPQRST. Please pass a valid API key."}}
    monkeypatch.setattr(connectors.httpx, "post", lambda *a, **k: httpx.Response(400, json=body))
    with pytest.raises(connectors.ProviderError) as e:
        connectors.GeminiConnector().complete("m", "s", "p", "AIzaSyABCDEFGHIJKLMNOPQRST")
    assert "HTTP 400" in str(e.value) and "API key not valid" in str(e.value) and "AIzaSyABC" not in str(e.value)

def test_key_normalization(env):
    _, acc, _ = env
    aid = acc.add("openai", "o", '  "sk-abc123"  ')
    assert acc.key(aid) == "sk-abc123"
    assert acc.key(acc.add("openai", "o2", "Bearer sk-zzz999")) == "sk-zzz999"
