import type { Feedback, FeedbackSummary, Negotiation, Project } from "./types";

const SETTINGS_KEY = "civora.settings";

export function apiBase(): string {
  try {
    const s = JSON.parse(localStorage.getItem(SETTINGS_KEY) ?? "{}");
    return (s.apiUrl || "http://localhost:8010").replace(/\/$/, "");
  } catch {
    return "http://localhost:8010";
  }
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${apiBase()}${path}`, init);
  } catch {
    throw new ApiError(0, `Cannot reach the CIVORA backend at ${apiBase()}. Is it running?`);
  }
  if (!res.ok) {
    let msg = res.statusText;
    try {
      const body = await res.json();
      msg = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail ?? body);
    } catch { /* not JSON */ }
    throw new ApiError(res.status, msg);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

const json = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export interface Health { status: string; llmConfigured: boolean; model: string; effort: string; osm: boolean }
export interface Stats {
  totalProjects: number; analysed: number; supported: number; conditional: number; not_recommended: number;
  averageSatisfaction: number | null;
  recent: { negotiationId: string; projectId: string; projectName: string; status: string; recommendation: string | null; createdAt: string }[];
}
export type KBList = Record<string, { id: string; title: string; source: string; chunks: number; createdAt: string }[]>;

export const api = {
  health: () => request<Health>("/health"),
  stats: () => request<Stats>("/stats"),

  projects: () => request<Project[]>("/projects"),
  project: (id: string) => request<Project>(`/projects/${id}`),
  createProject: (body: Partial<Project>) => request<Project>("/projects", json("POST", body)),
  deleteProject: (id: string) => request<void>(`/projects/${id}`, { method: "DELETE" }),
  refreshGeo: (id: string) => request<Project["geo"]>(`/projects/${id}/geo`, { method: "POST" }),
  uploadDocuments: (id: string, files: File[]) => {
    const fd = new FormData();
    files.forEach((f) => fd.append("files", f));
    return request<{ filename: string; status: string }[]>(`/projects/${id}/documents`, { method: "POST", body: fd });
  },
  alternatives: (id: string) => request<Project[]>(`/projects/${id}/alternatives`),
  createAlternative: (id: string, body: { name?: string; description: string; budget?: string; duration?: string }) =>
    request<Project>(`/projects/${id}/alternatives`, json("POST", body)),

  feedback: (projectId: string) => request<Feedback[]>(`/projects/${projectId}/feedback`),
  submitFeedback: (fd: FormData) => request<Feedback>("/feedback", { method: "POST", body: fd }),
  feedbackSummary: (projectId: string) => request<FeedbackSummary | null>(`/projects/${projectId}/feedback/summary`),
  analyzeFeedback: (projectId: string) => request<FeedbackSummary>(`/projects/${projectId}/feedback/analyze`, { method: "POST" }),

  startNegotiation: (projectId: string, rounds: number) => request<Negotiation>(`/projects/${projectId}/negotiations`, json("POST", { rounds })),
  latestNegotiation: (projectId: string) => request<Negotiation | null>(`/projects/${projectId}/negotiations/latest`),
  negotiation: (id: string) => request<Negotiation>(`/negotiations/${id}`),
  pause: (id: string) => request(`/negotiations/${id}/pause`, { method: "POST" }),
  resume: (id: string) => request(`/negotiations/${id}/resume`, { method: "POST" }),
  reportUrl: (id: string) => `${apiBase()}/negotiations/${id}/report.pdf`,
  transcriptUrl: (id: string) => `${apiBase()}/negotiations/${id}/transcript.txt`,
  socketUrl: (id: string) => `${apiBase().replace(/^http/, "ws")}/ws/negotiations/${id}`,

  kb: () => request<KBList>("/kb"),
  uploadKb: (agent: string, files: File[]) => {
    const fd = new FormData();
    files.forEach((f) => fd.append("files", f));
    return request(`/kb/${agent}`, { method: "POST", body: fd });
  },
  deleteKb: (docId: string) => request<void>(`/kb/docs/${docId}`, { method: "DELETE" }),
};
