export type Account = { id: string; provider: string; label: string; spent: number; enabled: number };
export type Usage = { agent: string; model: string; tin: number; tout: number; cost: number };
export type Project = { id: number; name: string };
export type Conv = { id: number; title: string; project_id: number | null };
export type Step = { agent: string; provider: string; model: string; account: string };
export type ChatResult = { answer: string; partial: boolean; error?: string; calls: number; cost: number; steps: Step[]; conversation_id: number };
export type Health = { id: string; provider: string; label: string; ok: boolean; latency: number; error: string | null };
export type ProviderInfo = { id: string; label: string; url: string; prefix: string; note: string; steps: string[] };
export type UpdateInfo = { current: number; latest?: number; available?: boolean; error?: string };
export type Report = { providers: { provider: string; calls: number; error_rate: number; avg_latency: number }[]; cache: { hits: number; misses: number }; tips: string[] };
export type Memo = { id: number; content: string };

let token = "";
export const setToken = (t: string) => { token = t; };

async function call<T>(path: string, init: RequestInit = {}, json = true): Promise<T> {
  const headers: Record<string, string> = { "X-Token": token };
  if (json) headers["Content-Type"] = "application/json";
  const r = await fetch(path, { ...init, headers });
  if (!r.ok) {
    let d = "";
    try { d = (await r.json()).detail; } catch { /* no body */ }
    throw new Error(r.status === 401 ? "Jeton invalide" : (typeof d === "string" && d) || `Erreur ${r.status}`);
  }
  return r.json() as Promise<T>;
}
const post = <T,>(p: string, b: unknown) => call<T>(p, { method: "POST", body: JSON.stringify(b) });

export const api = {
  accounts: () => call<Account[]>("/accounts"),
  addAccount: (provider: string, label: string, api_key: string) => post<{ id: string }>("/accounts", { provider, label, api_key }),
  delAccount: (id: string) => call<unknown>(`/accounts/${id}`, { method: "DELETE" }),
  usage: () => call<Usage[]>("/usage"),
  projects: () => call<Project[]>("/projects"),
  addProject: (name: string) => post<{ id: number }>("/projects", { name }),
  convs: (pid: number | null) => call<Conv[]>("/conversations" + (pid ? `?project_id=${pid}` : "")),
  messages: (id: number) => call<{ role: string; content: string }[]>(`/conversations/${id}/messages`),
  delConv: (id: number) => call<unknown>(`/conversations/${id}`, { method: "DELETE" }),
  chat: (b: { message: string; conversation_id: number | null; project_id: number | null }) => post<ChatResult>("/chat", b),
  providers: () => call<ProviderInfo[]>("/providers"),
  openProvider: (id: string) => post<{ ok: boolean }>(`/providers/${id}/open`, {}),
  testAccount: (id: string) => post<Health>(`/accounts/${id}/test`, {}),
  updateCheck: () => call<UpdateInfo>("/update/check"),
  updateInstall: () => post<{ ok: boolean; restarting: boolean }>("/update/install", {}),
  health: () => post<Health[]>("/accounts/test-all", {}),
  report: () => call<Report>("/optimize/report"),
  search: (q: string) => call<Memo[]>(`/memory/search?q=${encodeURIComponent(q)}`),
  upload: (f: File, project?: string) => {
    const fd = new FormData();
    fd.append("file", f);
    if (project) fd.append("project", project);
    return call<{ chunks: number }>("/documents/upload", { method: "POST", body: fd }, false);
  },
};
