import secrets as pysecrets
import time
import threading
import webbrowser

import httpx
from pathlib import Path
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import Field
from pydantic import BaseModel
from .accounts import AccountError, AccountManager
from .connectors import ProviderError, RateLimited, default_connectors
from .conversations import Conversations
from .documents import extract_text
from .orchestrator import BudgetExceeded, Orchestrator
from . import updater
from .providers_info import PROVIDER_INFO
from .optimizer import TTLCache, report
from .router import TIERS, NoAccountAvailable, Router
from .storage import Memory, SecretStore, connect

class NewAccount(BaseModel):
    provider: str
    label: str
    api_key: str
    monthly_budget: float = 0.0

class Chat(BaseModel):
    message: str
    conversation_id: int | None = None
    project_id: int | None = None

class ProjectIn(BaseModel):
    name: str

class PromptIn(BaseModel):
    text: str

class Note(BaseModel):
    content: str
    project: str | None = None

class DocIn(BaseModel):
    name: str
    text: str = Field(max_length=1_000_000)
    project: str | None = None

def create_app(db_path=":memory:", token=None, connectors=None, secret_store=None, max_calls=8, exit_fn=None, exit_delay=1.5):
    token = token or pysecrets.token_urlsafe(24)
    db = connect(db_path)
    acc = AccountManager(db, secret_store or SecretStore())
    mem = Memory(db)
    convs = Conversations(db)
    conns = connectors or default_connectors()
    cache = TTLCache(db)
    orch = Orchestrator(acc, Router(acc), conns, mem, max_calls, cache)
    app = FastAPI(title="UNIFIED AI core")
    app.state.token = token

    def auth(x_token: str = Header(default="")):
        if not pysecrets.compare_digest(x_token, token):
            raise HTTPException(401, "bad token")

    @app.post("/accounts", dependencies=[Depends(auth)])
    def add_account(a: NewAccount):
        try:
            return {"id": acc.add(a.provider, a.label, a.api_key, a.monthly_budget)}
        except AccountError as e:
            raise HTTPException(400, str(e))

    @app.get("/accounts", dependencies=[Depends(auth)])
    def list_accounts():
        return acc.list()

    @app.delete("/accounts/{aid}", dependencies=[Depends(auth)])
    def del_account(aid: str):
        acc.remove(aid)
        return {"ok": True}

    @app.post("/chat", dependencies=[Depends(auth)])
    def chat(c: Chat):
        cid = c.conversation_id
        if cid is None:
            cid = convs.create(c.message[:40], c.project_id)
        conv = convs.get(cid)
        if not conv:
            raise HTTPException(404, "conversation not found")
        hist = convs.messages(cid)[-4:]
        convs.add_message(cid, "user", c.message)
        res = orch.run(c.message, project=convs.project_name(conv["project_id"]), history=hist,
                       summary=conv["summary"] or "")
        if res["answer"]:
            convs.add_message(cid, "assistant", res["answer"])
        msgs = convs.messages(cid)
        if len(msgs) >= 12 and len(msgs) % 6 == 0:  # auto-summary every 6 messages
            try:
                text = (conv["summary"] or "") + "\n" + "\n".join(f"{m['role']}: {m['content']}" for m in msgs[-12:])
                convs.set_summary(cid, orch.summarize(text[-6000:]))
            except (BudgetExceeded, NoAccountAvailable):
                pass
        return {**res, "conversation_id": cid}

    def _ping(a):
        t0 = time.monotonic()
        try:
            conns[a["provider"]].complete(TIERS[a["provider"]]["cheap"], "Reply with OK.", "ping", acc.key(a["id"]))
            ok, err = True, None
        except RateLimited:
            ok, err = False, "rate_limited"
        except ProviderError as e:
            ok, err = False, str(e)
        except Exception as e:
            ok, err = False, type(e).__name__
        lat = time.monotonic() - t0
        acc.record_call(a["provider"], ok, lat)
        return {"id": a["id"], "provider": a["provider"], "label": a["label"], "ok": ok, "latency": round(lat, 2), "error": err}

    @app.post("/accounts/test-all", dependencies=[Depends(auth)])
    def test_all():
        return [_ping(a) for a in acc.list() if a["enabled"]]

    @app.get("/optimize/report", dependencies=[Depends(auth)])
    def opt_report():
        return report(acc, cache)

    @app.post("/optimize/prompt", dependencies=[Depends(auth)])
    def opt_prompt(p: PromptIn):
        try:
            return {"prompt": orch.improve_prompt(p.text)}
        except (BudgetExceeded, NoAccountAvailable) as e:
            raise HTTPException(503, str(e))

    @app.get("/update/check", dependencies=[Depends(auth)])
    def update_check():
        return updater.check()

    @app.post("/update/install", dependencies=[Depends(auth)])
    def update_install():
        info = updater.check()  # re-checked server-side: the client never chooses the URL
        if info.get("error") or not info.get("available"):
            raise HTTPException(409, info.get("error") or "Vous avez déjà la dernière version.")
        try:
            path = updater.fetch_installer(info)
        except (ValueError, httpx.HTTPError) as e:
            raise HTTPException(502, str(e))
        updater.launch_installer(path)
        if exit_fn:
            threading.Timer(exit_delay, exit_fn).start()
        return {"ok": True, "restarting": bool(exit_fn)}

    @app.post("/accounts/{aid}/test", dependencies=[Depends(auth)])
    def test_one(aid: str):
        a = next((x for x in acc.list() if x["id"] == aid), None)
        if not a:
            raise HTTPException(404, "account not found")
        return _ping(a)

    @app.get("/providers", dependencies=[Depends(auth)])
    def providers():
        return [{"id": k, **v} for k, v in PROVIDER_INFO.items()]

    @app.post("/providers/{pid}/open", dependencies=[Depends(auth)])
    def open_provider(pid: str):
        info = PROVIDER_INFO.get(pid)
        if not info:
            raise HTTPException(404, "unknown provider")
        webbrowser.open(info["url"])  # whitelisted URLs only, opened on the user's own machine
        return {"ok": True}

    @app.post("/projects", dependencies=[Depends(auth)])
    def add_project(p: ProjectIn):
        return {"id": convs.create_project(p.name)}

    @app.get("/projects", dependencies=[Depends(auth)])
    def list_projects():
        return convs.projects()

    @app.get("/conversations", dependencies=[Depends(auth)])
    def list_convs(project_id: int | None = None):
        return convs.list(project_id)

    @app.get("/conversations/{cid}/messages", dependencies=[Depends(auth)])
    def conv_messages(cid: int):
        return convs.messages(cid)

    @app.delete("/conversations/{cid}", dependencies=[Depends(auth)])
    def del_conv(cid: int):
        convs.delete(cid)
        return {"ok": True}

    @app.get("/usage", dependencies=[Depends(auth)])
    def usage():
        return acc.usage_summary()

    @app.post("/memory", dependencies=[Depends(auth)])
    def add_note(n: Note):
        return {"id": mem.add(n.content, project=n.project)}

    @app.get("/memory/search", dependencies=[Depends(auth)])
    def search(q: str):
        return mem.hybrid(q)

    @app.post("/documents", dependencies=[Depends(auth)])
    def import_doc(d: DocIn):
        return {"chunks": len(mem.import_document(d.name, d.text, d.project))}

    @app.post("/documents/upload", dependencies=[Depends(auth)])
    async def upload(file: UploadFile = File(...), project: str | None = Form(None)):
        data = await file.read()
        if len(data) > 10_000_000:
            raise HTTPException(413, "file too large (10 MB max)")
        try:
            text = extract_text(file.filename or "", data)
        except Exception:
            raise HTTPException(400, "unreadable file")
        if not text.strip():
            raise HTTPException(400, "no extractable text (scanned PDFs need OCR, not supported)")
        return {"chunks": len(mem.import_document(file.filename or "document", text, project))}

    @app.get("/")
    def index():
        static = Path(__file__).parent / "static"
        page = static / "app" / "index.html"
        return FileResponse(page if page.exists() else static / "index.html")

    assets = Path(__file__).parent / "static" / "app" / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")
    return app
