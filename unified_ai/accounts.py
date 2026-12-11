import time, uuid

PROVIDERS = ("anthropic", "openai", "gemini", "nvidia")
MAX_PER_PROVIDER = 10
# ESTIMATED prices (USD per 1M tokens: in, out). To be verified/edited by the user.
# NVIDIA hosted prototyping endpoints are reported free (rate-limited): verify, production NIM may be billed.
PRICES = {"default": (3.0, 15.0), "nvidia/nemotron-3-ultra-550b-a55b": (0.0, 0.0),
          "nvidia/nemotron-3.5-lightning-30b-a3b": (0.0, 0.0)}

class AccountError(Exception):
    pass

class AccountManager:
    def __init__(self, db, secrets, prices=None):
        self.db, self.secrets, self.prices = db, secrets, prices or PRICES
    def add(self, provider, label, api_key, monthly_budget=0.0):
        if provider not in PROVIDERS:
            raise AccountError("unknown provider")
        n = self.db.execute("SELECT COUNT(*) FROM accounts WHERE provider=?", (provider,)).fetchone()[0]
        if n >= MAX_PER_PROVIDER:
            raise AccountError(f"max {MAX_PER_PROVIDER} accounts for {provider}")
        api_key = api_key.strip().strip("\"'").strip()
        if api_key.lower().startswith("bearer "):
            api_key = api_key[7:].strip()
        aid = uuid.uuid4().hex[:8]
        self.secrets.set(aid, api_key)
        self.db.execute("INSERT INTO accounts(id,provider,label,monthly_budget) VALUES(?,?,?,?)",
                        (aid, provider, label, monthly_budget))
        self.db.commit()
        return aid
    def remove(self, aid):
        self.db.execute("DELETE FROM accounts WHERE id=?", (aid,))
        self.db.commit()
        self.secrets.delete(aid)
    def set_enabled(self, aid, enabled):
        self.db.execute("UPDATE accounts SET enabled=? WHERE id=?", (int(enabled), aid))
        self.db.commit()
    def key(self, aid):
        return self.secrets.get(aid)
    def spent(self, aid):
        return self.db.execute("SELECT COALESCE(SUM(cost),0) FROM usage WHERE account_id=?", (aid,)).fetchone()[0]
    def list(self):  # never exposes keys
        out = []
        for r in self.db.execute("SELECT * FROM accounts"):
            d = dict(r)
            d["spent"] = self.spent(r["id"])
            out.append(d)
        return out
    def report_rate_limit(self, aid, retry_after=60):
        self.db.execute("UPDATE accounts SET cooldown_until=? WHERE id=?", (time.time() + retry_after, aid))
        self.db.commit()
    def available(self, provider, exclude=()):
        rows = self.db.execute("SELECT * FROM accounts WHERE provider=? AND enabled=1 AND cooldown_until<?",
                               (provider, time.time())).fetchall()
        res = []
        for r in rows:
            if r["id"] in exclude:
                continue
            if r["monthly_budget"] and self.spent(r["id"]) >= r["monthly_budget"]:
                continue
            res.append(dict(r))
        return sorted(res, key=lambda a: self.spent(a["id"]))  # least-used first
    def record(self, aid, agent, model, tin, tout):
        pi, po = self.prices.get(model, self.prices["default"])
        cost = (tin * pi + tout * po) / 1e6
        self.db.execute("INSERT INTO usage(account_id,agent,model,tokens_in,tokens_out,cost,ts) VALUES(?,?,?,?,?,?,?)",
                        (aid, agent, model, tin, tout, cost, time.time()))
        self.db.commit()
        return cost
    def usage_summary(self):
        q = "SELECT agent, model, SUM(tokens_in) tin, SUM(tokens_out) tout, SUM(cost) cost FROM usage GROUP BY agent, model"
        return [dict(r) for r in self.db.execute(q)]

    def record_call(self, provider, ok, latency):
        self.db.execute("INSERT OR IGNORE INTO provider_stats(provider) VALUES(?)", (provider,))
        self.db.execute("UPDATE provider_stats SET calls=calls+1, errors=errors+?, total_latency=total_latency+? WHERE provider=?",
                        (0 if ok else 1, latency, provider))
        self.db.commit()
    def stats(self):
        out = []
        for r in self.db.execute("SELECT * FROM provider_stats"):
            n = r["calls"] or 1
            out.append({"provider": r["provider"], "calls": r["calls"], "errors": r["errors"],
                        "error_rate": round(r["errors"] / n, 3), "avg_latency": round(r["total_latency"] / n, 2)})
        return out
    def penalty(self, provider):
        r = self.db.execute("SELECT calls, errors, total_latency FROM provider_stats WHERE provider=?", (provider,)).fetchone()
        if not r or r["calls"] < 3:
            return 0.0
        return 3 * r["errors"] / r["calls"] + min(r["total_latency"] / r["calls"], 60) / 30
