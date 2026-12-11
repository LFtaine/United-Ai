import { useEffect, useRef, useState } from "react";

export type Msg = { role: "user" | "assistant" | "error"; content: string; meta?: string };
type Props = { msgs: Msg[]; busy: boolean; onSend: (t: string) => void };

export default function Chat({ msgs, busy, onSend }: Props) {
  const [text, setText] = useState("");
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { end.current?.scrollIntoView?.(); }, [msgs]);
  const submit = () => {
    const t = text.trim();
    if (t && !busy) { onSend(t); setText(""); }
  };
  return (
    <main>
      <div className="log">
        {msgs.map((m, i) => (
          <div key={i} className={`m ${m.role}`}>{m.content}{m.meta && <div className="s">{m.meta}</div>}</div>
        ))}
        {busy && <div className="m s">Travail en cours…</div>}
        <div ref={end} />
      </div>
      <div className="row">
        <input value={text} placeholder="Votre demande…" onChange={e => setText(e.target.value)}
          onKeyDown={e => e.key === "Enter" && submit()} />
        <button onClick={submit} disabled={busy}>Envoyer</button>
      </div>
    </main>
  );
}
