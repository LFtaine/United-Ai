import { useEffect, useState } from "react";
import { api, Health, ProviderInfo } from "./api";

export default function AddAccount({ onDone }: { onDone: () => void }) {
  const [list, setList] = useState<ProviderInfo[]>([]);
  const [sel, setSel] = useState<ProviderInfo | null>(null);
  const [label, setLabel] = useState("");
  const [key, setKey] = useState("");
  const [res, setRes] = useState<(Health & { id: string }) | null>(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => { api.providers().then(setList).catch(e => setErr((e as Error).message)); }, []);

  const reset = () => { setSel(null); setKey(""); setLabel(""); setRes(null); setErr(""); };
  const submit = async () => {
    if (!sel || !key.trim()) return;
    setBusy(true); setErr(""); setRes(null);
    try {
      const { id } = await api.addAccount(sel.id, label.trim() || sel.label, key.trim());
      setKey("");
      setRes(await api.testAccount(id));
      onDone();
    } catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
  };
  const removeFailed = async () => { if (res) { await api.delAccount(res.id); reset(); onDone(); } };

  if (!sel) return (
    <div>
      <div className="s">Ajouter un compte :</div>
      {list.map(p => <button key={p.id} onClick={() => setSel(p)}>{p.label}</button>)}
      {err && <div className="s err">{err}</div>}
    </div>
  );
  const weak = key.trim() !== "" && !key.trim().startsWith(sel.prefix);
  return (
    <div>
      <b>{sel.label}</b>
      <div className="s">{sel.note}</div>
      <ol className="s steps">{sel.steps.map((t, i) => <li key={i}>{t}</li>)}</ol>
      <button onClick={() => api.openProvider(sel.id).catch(e => setErr((e as Error).message))}>1. Ouvrir la page de la clé</button>
      <input placeholder="Nom du compte (facultatif)" value={label} onChange={e => setLabel(e.target.value)} />
      <input type="password" placeholder="2. Collez la clé ici" value={key} onChange={e => setKey(e.target.value)} />
      {weak && <div className="s err">Cette clé ne commence pas par « {sel.prefix} » : vérifiez-la.</div>}
      <button className="primary" onClick={submit} disabled={busy || !key.trim()}>{busy ? "Test en cours…" : "3. Ajouter et tester"}</button>
      {res && (res.ok
        ? <div className="s">✓ Compte opérationnel ({res.latency}s). La clé est enregistrée dans le Gestionnaire d'identifiants de Windows.</div>
        : <div className="s err">✗ Le test a échoué ({res.error ?? "erreur"}). Clé erronée, crédit absent ou quota atteint ?
            <button className="x" onClick={removeFailed}>Supprimer ce compte</button></div>)}
      {err && <div className="s err">{err}</div>}
      <button className="x" onClick={reset}>{res?.ok ? "Terminer" : "Retour"}</button>
    </div>
  );
}
