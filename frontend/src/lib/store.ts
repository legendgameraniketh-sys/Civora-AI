import { useCallback, useEffect, useRef, useState } from "react";
import { DEMO_FEEDBACK, DEMO_NEGOTIATION, DEMO_PROJECT } from "../data/sample";
import { api } from "./api";
import type { Feedback, Negotiation, Project } from "./types";

export interface Settings {
  apiUrl: string;
  rounds: number;
  showDemo: boolean;
}

const DEFAULT_SETTINGS: Settings = { apiUrl: "http://localhost:8010", rounds: 5, showDemo: true };

export function useSettings() {
  const [value, setValue] = useState<Settings>(() => {
    try {
      return { ...DEFAULT_SETTINGS, ...JSON.parse(localStorage.getItem("civora.settings") ?? "{}") };
    } catch {
      return DEFAULT_SETTINGS;
    }
  });
  const set = useCallback((next: Settings) => {
    localStorage.setItem("civora.settings", JSON.stringify(next));
    setValue(next);
  }, []);
  return [value, set] as const;
}

/** Generic async loader with reload + error state. */
export function useAsync<T>(fn: () => Promise<T>, deps: unknown[]) {
  const [data, setData] = useState<T | undefined>();
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const fnRef = useRef(fn);
  fnRef.current = fn;
  const reload = useCallback(async () => {
    setLoading(true);
    try {
      setData(await fnRef.current());
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }, []);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { reload(); }, deps);
  return { data, error, loading, reload, setData };
}

export const isDemo = (id?: string) => id === DEMO_PROJECT.id;

/** Backend projects, plus the frontend-only demo project when enabled. */
export function useProjects() {
  const [settings] = useSettings();
  const { data, error, loading, reload } = useAsync(() => api.projects(), []);
  const projects: Project[] = [...(data ?? []), ...(settings.showDemo ? [DEMO_PROJECT] : [])];
  return { projects, error, loading, reload, online: !error && !loading };
}

export function useFeedback(projectId?: string) {
  const res = useAsync<Feedback[]>(
    () => (!projectId ? Promise.resolve([]) : isDemo(projectId) ? Promise.resolve(DEMO_FEEDBACK) : api.feedback(projectId)),
    [projectId],
  );
  return { ...res, feedback: res.data ?? [] };
}

/** Latest negotiation for a project, kept live over the WebSocket while it runs. */
export function useNegotiation(projectId?: string) {
  const res = useAsync<Negotiation | null>(
    () => (!projectId ? Promise.resolve(null) : isDemo(projectId) ? Promise.resolve(DEMO_NEGOTIATION) : api.latestNegotiation(projectId)),
    [projectId],
  );
  const [stage, setStage] = useState<string | null>(null);
  const [responded, setResponded] = useState<string[]>([]);
  const n = res.data;
  const live = !!n && !n.demo && (n.status === "running" || n.status === "queued" || n.status === "paused");
  const nid = n?.id;

  useEffect(() => {
    if (!live || !nid) return;
    const ws = new WebSocket(api.socketUrl(nid));
    let timer: number | undefined;
    const refresh = () => {
      clearTimeout(timer);
      timer = window.setTimeout(() => api.negotiation(nid).then(res.setData).catch(() => undefined), 150);
    };
    ws.onmessage = (ev) => {
      const e = JSON.parse(ev.data);
      if (e.type === "stage") setStage(e.stage);
      if (e.type === "round_started") { setResponded([]); setStage(null); }
      if (e.type === "agent_done") setResponded((r) => [...r, e.agent]);
      if (["round_started", "round_completed", "status"].includes(e.type)) refresh();
    };
    // Fallback polling in case the socket drops.
    const poll = window.setInterval(refresh, 8000);
    return () => { ws.close(); clearInterval(poll); clearTimeout(timer); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [live, nid]);

  return { ...res, negotiation: n ?? undefined, live, stage, responded };
}

export function download(url: string) {
  const a = Object.assign(document.createElement("a"), { href: url, rel: "noopener" });
  document.body.appendChild(a);
  a.click();
  a.remove();
}
