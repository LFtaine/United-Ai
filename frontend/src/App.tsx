import { useCallback, useEffect, useState } from "react";
import { api, setToken, Account, Conv, Memo, Project, Usage } from "./api";
import Chat, { Msg } from "./Chat";

export default function App() {
  const [tok, setTok] = useState("");
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [usage, setUsage] = useState<Usage[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [convs, setConvs] = useState<Conv[]>([]);
  const [pid, setPid] = useState<number | null>(null);
  const [cid, setCid] = useState<number | null>(null);
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [form, setForm] = useState({ provider: "anthropic", label: "", key: "" });
  const [pname, setPname] = useState("");
  const [mq, setMq] = useState("");
  const [mres, setMres] = useState<Memo[]>([]);

  const say = (content: string) => setMsgs(m => [...m, { role: "error", content }]);
  const info = (content: string) => setMsgs(m => [...m, { role: "assistant", content }]);
  const guard = async (fn: () => Promise<void>) => {
    try { await fn(); setNote(""); } catch (e) { setNote((e as Error).message); }
  };
  const refresh = useCallback(() => guard(async () => {
    setAccounts(await api.accounts());
    setUsage(await api.usage());
    setProjects(await api.projects());
    setConvs(await api.convs(pid));
  }), [pid]);
  useEffect(() => { if (tok) { setToken(tok); refresh(); } }, [tok, refresh]);
  useEffect(() => {  // desktop launcher hands the token over automatically
    type Bridge = { pywebview?: { api?: { get_token?: () => Promise<string> } } };
    const load = () => (window as unknown as Bridge).pywebview?.api?.get_token?.().then(setTok);
    load();
    window.addEventListener("pywebviewready", load);
    return () => window.removeEventListener("pywebviewready", load);
  }, []);

  const send = async (message: string) => {
    setMsgs(m => [...m, { role: "user", content: message }]);
    setBusy(true);
    try {
      const r = await api.chat({ message, conversation_id: cid, project_id: pid });
      setCid(r.conversation_id);
      const meta = `${r.calls} appel(s) · ${r.cost.toFixed(4)} $ estimé` + (r.partial ? ` · partiel : ${r.error ?? ""}` : "")
        + " · " + r.steps.map(s => `${s.agent}→${s.provider}`).join(", ");
      setMsgs(m => [...m, { role: "assistant", content: r.answer || r.error || "(vide)", meta }]);
      refresh();
    } catch (e) { say((e as Error).message); } finally { setBusy(false); }
  };
  const open = (id: number) => guard(async () => {
    setCid(id);
    setMsgs((await api.messages(id)).map(m => ({ role: m.role as Msg["role"], content: m.content })));
  });
  const reset = () => { setCid(null); setMsgs([]); };

  return (
    <>
      <aside>
        <h2>UNIFIED AI</h2>
        {!tok && <input type="password" placeholder="Jeton local (mode développeur)"
          onBlur={e => setTok(e.target.value)} onKeyDown={e => e.key === "Enter" && e.currentTarget.blur()} />}
        {note && <div className="s err">{note}</div>}

        <h3>Conversations</h3>
        <select value={pid ?? ""} onChange={e => { setPid(e.target.value ? +e.target.value : null); reset(); }}>
          <option value="">Sans projet</option>
          {projects.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
        </select>
        <input value={pname} placeholder="Nouveau projet + Entrée" onChange={e => setPname(e.target.value)}
          onKeyDown={e => e.key === "Enter" && pname.trim() && guard(async () => { await api.addProject(pname.trim()); setPname(""); await refresh(); })} />
        <button onClick={reset}>Nouvelle conversation</button>
        {convs.map(c => (
          <div key={c.id} className="s item" onClick={() => open(c.id)}>
            {c.title || "(sans titre)"}
            <button className="x" onClick={e => { e.stopPropagation(); guard(async () => { await api.delConv(c.id); if (cid === c.id) reset(); await refresh(); }); }}>×</button>
          </div>
        ))}

        <h3>Comptes</h3>
        {accounts.map(a => (
          <div key={a.id} className="s">{a.provider} · {a.label} · {a.spent.toFixed(4)} $
            <button className="x" onClick={() => guard(async () => { await api.delAccount(a.id); await refresh(); })}>Retirer</button>
          </div>
        ))}
        <select value={form.provider} onChange={e => setForm({ ...form, provider: e.target.value })}>
          <option>anthropic</option><option>openai</option><option>gemini</option><option>nvidia</option>
        </select>
        <input placeholder="Nom du compte" value={form.label} onChange={e => setForm({ ...form, label: e.target.value })} />
        <input type="password" placeholder="Clé API" value={form.key} onChange={e => setForm({ ...form, key: e.target.value })} />
        <button onClick={() => guard(async () => { await api.addAccount(form.provider, form.label, form.key); setForm({ ...form, key: "" }); await refresh(); })}>Ajouter</button>

        <h3>Optimisation</h3>
        <button onClick={() => guard(async () => {
          const h = await api.health();
          info(h.length ? "Test des comptes :\n" + h.map(x => `${x.ok ? "✓" : "✗"} ${x.provider}/${x.label} · ${x.latency}s${x.error ? " · " + x.error : ""}`).join("\n") : "Aucun compte actif.");
          await refresh();
        })}>Tester les comptes</button>
        <button onClick={() => guard(async () => {
          const r = await api.report();
          info("Rapport d'optimisation :\n" + r.providers.map(p => `${p.provider}: ${p.calls} appels, ${(p.error_rate * 100).toFixed(0)} % d'erreurs, ${p.avg_latency}s`).join("\n")
            + `\nCache : ${r.cache.hits} réussites / ${r.cache.misses} échecs\n` + (r.tips.length ? r.tips.map(t => "• " + t).join("\n") : "Aucune recommandation pour l'instant."));
        })}>Rapport d'optimisation</button>

        <h3>Dépenses estimées</h3>
        {usage.map((u, i) => <div key={i} className="s">{u.agent}/{u.model}: {u.tin}+{u.tout} tok, {u.cost.toFixed(4)} $</div>)}

        <h3>Mémoire</h3>
        <input placeholder="Rechercher" value={mq} onChange={e => setMq(e.target.value)}
          onKeyDown={e => e.key === "Enter" && guard(async () => setMres(await api.search(mq)))} />
        {mres.map(m => <div key={m.id} className="s">{m.content.slice(0, 120)}</div>)}
        <input type="file" accept=".txt,.md,.csv,.json,.pdf,.docx" onChange={e => {
          const f = e.target.files?.[0];
          e.target.value = "";
          if (f) guard(async () => {
            const r = await api.upload(f, projects.find(p => p.id === pid)?.name);
            say(`Document importé : ${r.chunks} fragment(s)`);
          });
        }} />
      </aside>
      <Chat msgs={msgs} busy={busy} onSend={send} />
    </>
  );
}
