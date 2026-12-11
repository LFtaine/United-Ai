import { useState } from "react";
import { api, Account, Memo, UpdateInfo, Usage } from "./api";
import AddAccount from "./AddAccount";

type Props = { accounts: Account[]; usage: Usage[]; refresh: () => void; onClose: () => void };
const TABS = { acc: "Comptes", cost: "Dépenses et optimisation", mem: "Mémoire", upd: "Mise à jour" } as const;

export default function Settings({ accounts, usage, refresh, onClose }: Props) {
  const [tab, setTab] = useState<keyof typeof TABS>("acc");
  const [out, setOut] = useState("");
  const [upd, setUpd] = useState<UpdateInfo | null>(null);
  const [mq, setMq] = useState("");
  const [mres, setMres] = useState<Memo[]>([]);
  const run = async (fn: () => Promise<string>) => { try { setOut(await fn()); } catch (e) { setOut((e as Error).message); } };
  const total = usage.reduce((a, u) => a + (u.cost || 0), 0);
  return (
    <div className="modal" onClick={onClose}>
      <div className="sheet" onClick={e => e.stopPropagation()}>
        <header>
          {(Object.keys(TABS) as (keyof typeof TABS)[]).map(k => <button key={k} className={`ghost tab ${tab === k ? "on" : ""}`} onClick={() => { setTab(k); setOut(""); }}>{TABS[k]}</button>)}
          <span style={{ flex: 1 }} /><button className="ghost" onClick={onClose}>✕</button>
        </header>
        <div className="body">
          {tab === "acc" && <>
            {accounts.length === 0 && <div className="s">Aucun compte pour l'instant.</div>}
            {accounts.map(a => (
              <div key={a.id} className="row"><span style={{ flex: 1 }}>{a.provider} · {a.label} <span className="s">({a.spent.toFixed(4)} $)</span></span>
                <button onClick={() => run(async () => { const r = await api.testAccount(a.id); refresh(); return `${r.ok ? "✓" : "✗"} ${a.label} : ${r.latency}s${r.error ? " · " + r.error : ""}`; })}>Tester</button>
                <button onClick={async () => { await api.delAccount(a.id); refresh(); }}>Retirer</button></div>
            ))}
            {out && <div className="out">{out}</div>}
            <hr /><AddAccount onDone={refresh} />
          </>}
          {tab === "cost" && <>
            <p>Dépenses estimées : <b>{total.toFixed(4)} $</b></p>
            {usage.map((u, i) => <div key={i} className="s">{u.agent} / {u.model} : {u.tin}+{u.tout} jetons, {u.cost.toFixed(4)} $</div>)}
            <div className="row">
              <button onClick={() => run(async () => { const h = await api.health(); refresh(); return h.length ? h.map(x => `${x.ok ? "✓" : "✗"} ${x.provider}/${x.label} · ${x.latency}s${x.error ? " · " + x.error : ""}`).join("\n") : "Aucun compte actif."; })}>Tester tous les comptes</button>
              <button onClick={() => run(async () => { const r = await api.report();
                return r.providers.map(p => `${p.provider} : ${p.calls} appels, ${(p.error_rate * 100).toFixed(0)} % d'erreurs, ${p.avg_latency}s`).join("\n")
                  + `\nCache : ${r.cache.hits} réussites / ${r.cache.misses} échecs\n` + (r.tips.length ? r.tips.map(t => "• " + t).join("\n") : "Aucune recommandation."); })}>Rapport d'optimisation</button>
            </div>
            {out && <div className="out">{out}</div>}
          </>}
          {tab === "upd" && <>
            <p>Version installée : <b>{upd ? upd.current : "…"}</b></p>
            <div className="row">
              <button onClick={() => run(async () => { const u = await api.updateCheck(); setUpd(u); return u.error ?? (u.available ? `Nouvelle version disponible : ${u.latest}.` : "Vous avez la dernière version."); })}>Rechercher une mise à jour</button>
              {upd?.available && <button className="primary" onClick={() => run(async () => { const r = await api.updateInstall(); return r.restarting ? "Installation lancée : l'application va se fermer puis se relancer toute seule." : "Mise à jour téléchargée : fermez puis relancez l'application."; })}>Installer maintenant</button>}
            </div>
            {out && <div className="out">{out}</div>}
          </>}
          {tab === "mem" && <>
            <input placeholder="Rechercher dans la mémoire (Entrée)" value={mq} onChange={e => setMq(e.target.value)}
              onKeyDown={e => e.key === "Enter" && run(async () => { setMres(await api.search(mq)); return ""; })} />
            {mres.map(m => <div key={m.id} className="s" style={{ margin: "6px 0" }}>{m.content.slice(0, 200)}</div>)}
            <p className="s">Pour ajouter des documents, utilisez le trombone 📎 dans la zone de saisie (PDF, Word, texte).</p>
          </>}
        </div>
      </div>
    </div>
  );
}
