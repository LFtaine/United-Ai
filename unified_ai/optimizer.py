import re, time

def compress(text, max_chars=4000):
    """Cheap prompt compression: collapse blanks, drop repeated long lines, keep head+tail."""
    out, seen = [], set()
    for ln in text.split("\n"):
        ln = re.sub(r"[ \t]+", " ", ln).rstrip()
        key = ln.strip().lower()
        if len(key) > 20 and key in seen:
            continue
        if key:
            seen.add(key)
        if not ln and out and not out[-1]:
            continue
        out.append(ln)
    t = "\n".join(out).strip()
    if len(t) > max_chars:
        head = max_chars * 2 // 3
        t = t[:head] + "\n…[contenu tronqué]…\n" + t[-(max_chars - head):]
    return t

class TTLCache:
    """Response cache (SQLite-backed when a db is given, else in memory)."""
    def __init__(self, db=None, ttl=86400):
        self.db, self.ttl, self.mem, self.hits, self.misses = db, ttl, {}, 0, 0
    def get(self, key):
        if self.db is None:
            v = self.mem.get(key)
        else:
            r = self.db.execute("SELECT text, ts FROM cache WHERE key=?", (key,)).fetchone()
            v = r["text"] if r and time.time() - r["ts"] < self.ttl else None
        self.hits += v is not None
        self.misses += v is None
        return v
    def set(self, key, text):
        if self.db is None:
            self.mem[key] = text
        else:
            self.db.execute("INSERT OR REPLACE INTO cache(key,text,ts) VALUES(?,?,?)", (key, text, time.time()))
            self.db.commit()
    def clear(self):
        self.mem.clear()
        if self.db is not None:
            self.db.execute("DELETE FROM cache")
            self.db.commit()

def report(accounts, cache):
    stats, usage, tips = accounts.stats(), accounts.usage_summary(), []
    for s in stats:
        if s["calls"] >= 5 and s["error_rate"] > 0.2:
            tips.append(f"{s['provider']} : {s['error_rate']:.0%} d'erreurs, vérifier clés et quotas.")
        if s["calls"] >= 5 and s["avg_latency"] > 20:
            tips.append(f"{s['provider']} : latence moyenne élevée ({s['avg_latency']}s), le routage le pénalise.")
    for a in accounts.list():
        if a["monthly_budget"] and a["spent"] >= 0.8 * a["monthly_budget"]:
            tips.append(f"Compte {a['label']} : 80 % du budget atteint.")
    total = sum(u["cost"] or 0 for u in usage)
    for u in usage:
        if total > 0 and (u["cost"] or 0) / total > 0.5:
            tips.append(f"{u['agent']}/{u['model']} = {(u['cost'] / total):.0%} des dépenses : envisager un modèle économique.")
    return {"providers": stats, "usage": usage, "cache": {"hits": cache.hits, "misses": cache.misses}, "tips": tips}
