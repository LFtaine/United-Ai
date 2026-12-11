import { Fragment, useEffect, useRef, useState } from "react";

export type Msg = { role: "user" | "assistant" | "error"; content: string; meta?: string };
type Props = { msgs: Msg[]; busy: boolean; onSend: (t: string) => void; onFile: (f: File) => void; noAccount: boolean; onSettings: () => void };
const SUGGEST = ["Analyse ce document, fais vérifier les conclusions par plusieurs agents et prépare-moi un rapport.",
  "Explique-moi simplement un sujet complexe.", "Aide-moi à écrire et déboguer du code."];

const Rich = ({ text }: { text: string }) => (
  <>{text.split("```").map((p, i) => i % 2 ? <pre key={i}>{p.replace(/^\w*\n/, "")}</pre> : <Fragment key={i}>{p}</Fragment>)}</>
);

function Message({ m }: { m: Msg }) {
  const [open, setOpen] = useState(false);
  return (
    <div className={`msg ${m.role}`}>
      <Rich text={m.content} />
      {m.meta && <div className="meta"><button className="ghost" onClick={() => setOpen(!open)}>{open ? "Masquer les détails" : "Détails"}</button>{open && <div>{m.meta}</div>}</div>}
    </div>
  );
}

export default function Chat({ msgs, busy, onSend, onFile, noAccount, onSettings }: Props) {
  const [text, setText] = useState("");
  const end = useRef<HTMLDivElement>(null);
  const ta = useRef<HTMLTextAreaElement>(null);
  const fi = useRef<HTMLInputElement>(null);
  useEffect(() => { end.current?.scrollIntoView?.({ behavior: "smooth" }); }, [msgs, busy]);
  const submit = () => {
    const t = text.trim();
    if (t && !busy) { onSend(t); setText(""); if (ta.current) ta.current.style.height = "auto"; }
  };
  return (
    <>
      <div className="log"><div className="col">
        {msgs.length === 0 && (
          <div className="hello">
            <h1>Comment puis-je vous aider ?</h1>
            {noAccount && <div className="banner">Ajoutez d'abord un compte pour commencer. <button className="primary" onClick={onSettings}>Ajouter un compte</button></div>}
            <div className="chips">{SUGGEST.map(s => <button key={s} disabled={busy} onClick={() => onSend(s)}>{s}</button>)}</div>
          </div>
        )}
        {msgs.map((m, i) => <Message key={i} m={m} />)}
        {busy && <div className="msg s">UNIFIED AI travaille…</div>}
        <div ref={end} />
      </div></div>
      <div className="composer"><div className="box">
        <input ref={fi} type="file" hidden accept=".txt,.md,.csv,.json,.pdf,.docx"
          onChange={e => { const f = e.target.files?.[0]; e.target.value = ""; if (f) onFile(f); }} />
        <button className="ghost" title="Importer un document" onClick={() => fi.current?.click()}>📎</button>
        <textarea ref={ta} rows={1} value={text} placeholder="Écrivez votre demande…" onChange={e => setText(e.target.value)}
          onInput={e => { const t = e.currentTarget; t.style.height = "auto"; t.style.height = t.scrollHeight + "px"; }}
          onKeyDown={e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); submit(); } }} />
        <button className="primary" title="Envoyer" onClick={submit} disabled={busy || !text.trim()}>↑</button>
      </div></div>
    </>
  );
}
