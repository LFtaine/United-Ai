import { useCallback, useEffect, useState } from "react";
import { api, setToken, Account, Conv, Project, UpdateInfo, Usage } from "./api";
import Chat, { Msg } from "./Chat";
import Settings from "./Settings";

export default function App() {
  const [tok, setTok] = useState("");
  setToken(tok);
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [usage, setUsage] = useState<Usage[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [convs, setConvs] = useState<Conv[]>([]);
  const [pid, setPid] = useState<number | null>(null);
  const [cid, setCid] = useState<number | null>(null);
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [side, setSide] = useState(window.innerWidth > 700);
  const [settings, setSettings] = useState(false);
  const [upd, setUpd] = useState<UpdateInfo | null>(null);
  const [updating, setUpdating] = useState(false);
  const [pname, setPname] = useState("");

  const push = (m: Msg) => setMsgs(x => [...x, m]);
  const guard = async (fn: () => Promise<void>) => { try { await fn(); setNote(""); } catch (e) { setNote((e as Error).message); } };
  const refresh = useCallback(() => guard(async () => {
    setAccounts(await api.accounts()); setUsage(await api.usage());
    setProjects(await api.projects()); setConvs(await api.convs(pid));
  }), [pid]);
  useEffect(() => { if (tok) refresh(); }, [tok, refresh]);
  useEffect(() => { if (tok) api.updateCheck().then(setUpd).catch(() => undefined); }, [tok]);
  useEffect(() => {  // desktop launcher hands the token over automatically
    type B = { pywebview?: { api?: { get_token?: () => Promise<string> } } };
    const load = () => (window as unknown as B).pywebview?.api?.get_token?.().then(setTok);
    load();
    window.addEventListener("pywebviewready", load);
    return () => window.removeEventListener("pywebviewready", load);
  }, []);

  const send = async (message: string) => {
    push({ role: "user", content: message });
    setBusy(true);
    try {
      const r = await api.chat({ message, conversation_id: cid, project_id: pid });
      setCid(r.conversation_id);
      const meta = `${r.calls} appel(s) · ${r.cost.toFixed(4)} $ estimé` + (r.partial ? ` · partiel : ${r.error ?? ""}` : "")
        + " · " + r.steps.map(s => `${s.agent}→${s.provider}`).join(", ");
      push({ role: "assistant", content: r.answer || r.error || "(vide)", meta });
      refresh();
    } catch (e) { push({ role: "error", content: (e as Error).message }); } finally { setBusy(false); }
  };
  const open = (id: number) => guard(async () => {
    setCid(id);
    setMsgs((await api.messages(id)).map(m => ({ role: m.role as Msg["role"], content: m.content })));
    if (window.innerWidth <= 700) setSide(false);
  });
  const installUpdate = () => guard(async () => {
    setUpdating(true);
    try {
      const r = await api.updateInstall();
      push({ role: "assistant", content: r.restarting ? "Mise à jour en cours : l'application va se fermer puis se relancer toute seule." : "Mise à jour téléchargée : fermez puis relancez l'application." });
    } finally { setUpdating(false); }
  });
  const reset = () => { setCid(null); setMsgs([]); };
  const upload = (f: File) => guard(async () => {
    const r = await api.upload(f, projects.find(p => p.id === pid)?.name);
    push({ role: "assistant", content: `📎 « ${f.name} » importé en mémoire (${r.chunks} fragment(s)). Posez vos questions dessus.` });
  });

  if (!tok) return (
    <div className="main"><div className="hello">
      <h1>UNIFIED AI</h1><div className="s">Démarrage…</div>
      <div className="col" style={{ maxWidth: 320 }}><input type="password" placeholder="Jeton local (mode développeur)"
        onBlur={e => setTok(e.target.value)} onKeyDown={e => e.key === "Enter" && e.currentTarget.blur()} /></div>
    </div></div>
  );
  return (
    <>
      <aside className={`side ${side ? "" : "closed"}`}>
        <div className="row"><span className="brand" style={{ flex: 1 }}>UNIFIED AI</span><button className="ghost" onClick={() => setSide(false)}>«</button></div>
        <button className="primary" onClick={reset}>＋ Nouvelle conversation</button>
        <select value={pid ?? ""} onChange={e => { setPid(e.target.value ? +e.target.value : null); reset(); }}>
          <option value="">Sans projet</option>{projects.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
        </select>
        <input value={pname} placeholder="＋ Nouveau projet (Entrée)" onChange={e => setPname(e.target.value)}
          onKeyDown={e => e.key === "Enter" && pname.trim() && guard(async () => { await api.addProject(pname.trim()); setPname(""); await refresh(); })} />
        <div className="convs">
          {convs.map(c => (
            <div key={c.id} className={`conv ${c.id === cid ? "on" : ""}`} onClick={() => open(c.id)}>
              <span>{c.title || "(sans titre)"}</span>
              <button className="ghost" title="Supprimer" onClick={e => { e.stopPropagation(); guard(async () => { await api.delConv(c.id); if (cid === c.id) reset(); await refresh(); }); }}>×</button>
            </div>
          ))}
        </div>
        {upd?.available && <div className="banner"><div className="s">Mise à jour disponible (version {upd.latest}, vous avez {upd.current}).</div><button className="primary" disabled={updating} onClick={installUpdate}>{updating ? "Installation…" : "Mettre à jour"}</button></div>}
        {note && <div className="s err">{note}</div>}
        <button onClick={() => setSettings(true)}>⚙ Paramètres et comptes</button>
      </aside>
      <div className="main">
        <div className="top">
          {!side && <button className="ghost" onClick={() => setSide(true)}>☰</button>}
          <span className="s">{accounts.filter(a => a.enabled).length} compte(s) actif(s)</span>
        </div>
        <Chat msgs={msgs} busy={busy} onSend={send} onFile={upload} noAccount={accounts.length === 0} onSettings={() => setSettings(true)} />
      </div>
      {settings && <Settings accounts={accounts} usage={usage} refresh={refresh} onClose={() => setSettings(false)} />}
    </>
  );
}
