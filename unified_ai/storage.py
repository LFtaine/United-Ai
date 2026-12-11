import hashlib, json, math, re, sqlite3, time

SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts(id TEXT PRIMARY KEY, provider TEXT, label TEXT,
  enabled INT DEFAULT 1, cooldown_until REAL DEFAULT 0, monthly_budget REAL DEFAULT 0);
CREATE TABLE IF NOT EXISTS usage(id INTEGER PRIMARY KEY, account_id TEXT, agent TEXT,
  model TEXT, tokens_in INT, tokens_out INT, cost REAL, ts REAL);
CREATE TABLE IF NOT EXISTS memory(id INTEGER PRIMARY KEY, kind TEXT, project TEXT,
  content TEXT, version INT DEFAULT 1, ts REAL);
CREATE TABLE IF NOT EXISTS provider_stats(provider TEXT PRIMARY KEY, calls INT DEFAULT 0, errors INT DEFAULT 0, total_latency REAL DEFAULT 0);
CREATE TABLE IF NOT EXISTS cache(key TEXT PRIMARY KEY, text TEXT, ts REAL);
CREATE TABLE IF NOT EXISTS memory_versions(id INTEGER PRIMARY KEY, mem_id INT, version INT, content TEXT, ts REAL);
CREATE TABLE IF NOT EXISTS projects(id INTEGER PRIMARY KEY, name TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS conversations(id INTEGER PRIMARY KEY, project_id INT, title TEXT, summary TEXT, ts REAL);
CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY, conv_id INT, role TEXT, content TEXT, ts REAL);
CREATE TABLE IF NOT EXISTS memory_vec(id INTEGER PRIMARY KEY, vec TEXT);
CREATE VIRTUAL TABLE IF NOT EXISTS memory_fts USING fts5(content);
"""

def connect(path=":memory:"):
    db = sqlite3.connect(path, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    return db

class SecretStore:
    """Windows Credential Manager via `keyring`; falls back to RAM (never to disk)."""
    def __init__(self, service="UNIFIED_AI"):
        self.service, self._mem = service, {}
        try:
            import keyring
            self._kr = keyring
        except Exception:
            self._kr = None
    def set(self, k, v):
        if self._kr:
            try:
                return self._kr.set_password(self.service, k, v)
            except Exception:
                pass
        self._mem[k] = v
    def get(self, k):
        if k in self._mem:
            return self._mem[k]
        if self._kr:
            try:
                return self._kr.get_password(self.service, k)
            except Exception:
                return None
    def delete(self, k):
        self._mem.pop(k, None)
        if self._kr:
            try:
                self._kr.delete_password(self.service, k)
            except Exception:
                pass

def embed(text, dim=256):
    """Local hashed bag-of-words vector (lexical approximation, NOT a neural embedding)."""
    v = [0.0] * dim
    for w in re.findall(r"\w+", text.lower()):
        h = int(hashlib.md5(w.encode()).hexdigest(), 16)
        v[h % dim] += 1.0 if (h >> 8) & 1 else -1.0
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]

class Memory:
    def __init__(self, db):
        self.db = db
    def add(self, content, kind="note", project=None):
        cur = self.db.execute("INSERT INTO memory(kind,project,content,ts) VALUES(?,?,?,?)",
                              (kind, project, content, time.time()))
        self.db.execute("INSERT INTO memory_fts(rowid,content) VALUES(?,?)", (cur.lastrowid, content))
        self.db.execute("INSERT INTO memory_vec(id,vec) VALUES(?,?)", (cur.lastrowid, json.dumps(embed(content))))
        self.db.commit()
        return cur.lastrowid
    def search(self, query, limit=5):
        words = re.findall(r"\w+", query)
        if not words:
            return []
        q = " OR ".join(f'"{w}"' for w in words)
        rows = self.db.execute("SELECT m.* FROM memory_fts f JOIN memory m ON m.id=f.rowid "
                               "WHERE memory_fts MATCH ? ORDER BY rank LIMIT ?", (q, limit)).fetchall()
        return [dict(r) for r in rows]
    def delete(self, mid):
        self.db.execute("DELETE FROM memory WHERE id=?", (mid,))
        self.db.execute("DELETE FROM memory_fts WHERE rowid=?", (mid,))
        self.db.execute("DELETE FROM memory_vec WHERE id=?", (mid,))
        self.db.execute("DELETE FROM memory_versions WHERE mem_id=?", (mid,))
        self.db.commit()
    def export(self):
        return [dict(r) for r in self.db.execute("SELECT * FROM memory")]

    def semantic(self, query, limit=5, min_score=0.15):
        q = embed(query)
        scored = []
        for r in self.db.execute("SELECT m.*, v.vec FROM memory m JOIN memory_vec v ON v.id=m.id"):
            s = sum(a * b for a, b in zip(q, json.loads(r["vec"])))
            if s >= min_score:
                scored.append((s, r))
        scored.sort(key=lambda t: -t[0])
        out = []
        for s, r in scored[:limit]:
            d = dict(r)
            d.pop("vec")
            d["score"] = round(s, 3)
            out.append(d)
        return out
    def hybrid(self, query, limit=5, project=None):
        seen, out = set(), []
        for r in self.search(query, limit * 4) + self.semantic(query, limit * 4):
            if project is not None and r["project"] not in (None, project):
                continue
            if r["id"] not in seen:
                seen.add(r["id"])
                out.append(r)
        return out[:limit]
    def import_document(self, name, text, project=None, size=800):
        chunks, cur = [], ""
        for p in (p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()):
            if cur and len(cur) + len(p) > size:
                chunks.append(cur)
                cur = p
            else:
                cur = cur + "\n\n" + p if cur else p
        if cur:
            chunks.append(cur)
        return [self.add(f"[{name}] {c}", kind="document", project=project) for c in chunks]

    def update(self, mid, content):
        r = self.db.execute("SELECT content, version FROM memory WHERE id=?", (mid,)).fetchone()
        if not r:
            raise KeyError(mid)
        self.db.execute("INSERT INTO memory_versions(mem_id,version,content,ts) VALUES(?,?,?,?)",
                        (mid, r["version"], r["content"], time.time()))
        self.db.execute("UPDATE memory SET content=?, version=version+1, ts=? WHERE id=?", (content, time.time(), mid))
        self.db.execute("DELETE FROM memory_fts WHERE rowid=?", (mid,))
        self.db.execute("INSERT INTO memory_fts(rowid,content) VALUES(?,?)", (mid, content))
        self.db.execute("UPDATE memory_vec SET vec=? WHERE id=?", (json.dumps(embed(content)), mid))
        self.db.commit()
    def versions(self, mid):
        q = "SELECT version, content FROM memory_versions WHERE mem_id=? ORDER BY version"
        return [dict(r) for r in self.db.execute(q, (mid,))]
