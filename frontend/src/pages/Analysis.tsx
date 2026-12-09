import { lazy, Suspense, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { FileText, MapPin, Play, RefreshCw, Trash2 } from "lucide-react";
import ProjectPicker, { useSelectedProject } from "../components/ProjectPicker";
import { Badge, Button, Card, DemoBadge, Empty, Notice, PageHeader, RecommendationBadge } from "../components/ui";
import { AGENTS, previewAdaptivePerspective } from "../data/agents";
import { api } from "../lib/api";
import { useFeedback, useNegotiation } from "../lib/store";
import type { AgentId, Project } from "../lib/types";

const SiteMap = lazy(() => import("../components/SiteMap"));

/** Default routing of feedback categories to agents (the backend AI refines this). */
export const FEEDBACK_ROUTING: Record<string, AgentId[]> = {
  Traffic: ["citizen"],
  "Public safety": ["citizen"],
  Noise: ["citizen"],
  Displacement: ["citizen"],
  Accessibility: ["citizen", "adaptive"],
  Environment: ["environment"],
  "Business impact": ["business"],
  Other: ["government"],
};

const INFO: [keyof Project, string][] = [
  ["type", "Construction type"], ["location", "Location"],
];

export default function Analysis() {
  const { project, reload } = useSelectedProject();
  const { feedback } = useFeedback(project?.id);
  const { negotiation } = useNegotiation(project?.id);
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!project) return <Empty>No projects yet. <Link className="text-emerald-600" to="/new">Create one</Link>.</Empty>;

  const missing = INFO.filter(([k]) => !String(project[k] ?? "").trim()).map(([, l]) => l);
  const adaptive = negotiation?.adaptivePerspective
    ? { perspective: negotiation.adaptivePerspective, reason: negotiation.adaptiveReason, ai: true }
    : { ...previewAdaptivePerspective(`${project.location} ${project.description} ${project.environment}`, project.type), ai: false };
  const running = negotiation && ["running", "queued", "paused"].includes(negotiation.status ?? "");
  const geo = project.geo;

  const run = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.startNegotiation(project.id, 5);
      navigate(`/negotiation?project=${project.id}`);
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  };

  const remove = async () => {
    if (!confirm(`Delete "${project.name}" and all its negotiations, documents and feedback?`)) return;
    try {
      await api.deleteProject(project.id);
      navigate("/analysis");
      reload();
    } catch (e) {
      setError((e as Error).message);
    }
  };

  return (
    <>
      <PageHeader title="Project Analysis" subtitle="Project data, evidence, gaps and agent inputs" action={<ProjectPicker />} />

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
            <div>
              <h2 className="text-lg font-semibold text-slate-900">{project.name}</h2>
              <div className="mt-1 flex items-center gap-1 text-sm text-slate-500"><MapPin className="h-4 w-4" />{project.location || "Unknown location"}</div>
              {project.parentId && <div className="mt-1 text-xs text-slate-500">Alternative proposal of another project</div>}
            </div>
            <div className="flex gap-2">{project.demo && <DemoBadge />}<RecommendationBadge value={project.recommendation ?? undefined} /></div>
          </div>
          <p className="mb-4 text-sm leading-relaxed text-slate-700">{project.description}</p>
          <dl className="grid gap-3 sm:grid-cols-2">
            {INFO.map(([k, label]) => (
              <div key={k} className="rounded-md bg-white/70 p-3">
                <dt className="text-xs uppercase tracking-wide text-slate-500">{label}</dt>
                <dd className="mt-1 text-sm">{String(project[k] ?? "").trim() || <Badge tone="amber">Unknown — not provided</Badge>}</dd>
              </div>
            ))}
          </dl>
        </Card>

        <div className="flex flex-col gap-6">
          <Card title="Location (OpenStreetMap)" action={!project.demo && (
            <button title="Refresh location lookup" onClick={() => api.refreshGeo(project.id).then(reload)} className="text-slate-500 hover:text-emerald-700"><RefreshCw className="h-4 w-4" /></button>
          )}>
            {project.demo ? <p className="text-sm text-slate-500">Demo project: fictional location.</p>
              : geo?.status === "ok" && geo.lat && geo.lon ? (
                <>
                  <Suspense fallback={<div className="h-56" />}><SiteMap lat={geo.lat} lon={geo.lon} radius={geo.radius_m ?? 1500} /></Suspense>
                  <p className="mt-2 text-xs text-slate-500">{geo.display_name}</p>
                  {Object.entries(geo.features ?? {}).map(([k, v]) => (
                    <p key={k} className="mt-1 text-xs"><span className="text-slate-700">{k.replace("_", " ")}:</span> <span className="text-slate-500">{v.join(", ")}</span></p>
                  ))}
                  <p className="mt-2 text-[11px] text-slate-500">{geo.note}</p>
                </>
              ) : <p className="text-sm text-slate-500">{geo?.note ?? "Location lookup pending…"}</p>}
          </Card>
          <Card title="Adaptive agent perspective">
            <div className="text-sm font-medium text-pink-700">{adaptive.perspective}</div>
            <p className="mt-1 text-sm text-slate-500">{adaptive.reason}</p>
            {!adaptive.ai && <p className="mt-2 text-xs text-slate-500">Rule-based preview. The AI context analyst makes the final selection when the negotiation starts.</p>}
          </Card>
        </div>
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-3">
        <Card title="Uploaded evidence">
          {project.documents?.length ? (
            <ul className="space-y-2">
              {project.documents.map((d) => (
                <li key={d.id} className="text-sm">
                  <div className="flex items-center gap-2"><FileText className="h-4 w-4 text-emerald-600" />{d.filename}</div>
                  <div className="ml-6 text-xs text-slate-500">{d.status}</div>
                </li>
              ))}
            </ul>
          ) : project.files.length ? (
            <ul className="space-y-2">{project.files.map((f) => <li key={f} className="flex items-center gap-2 text-sm"><FileText className="h-4 w-4 text-emerald-600" />{f}</li>)}</ul>
          ) : <p className="text-sm text-slate-500">No documents uploaded.</p>}
        </Card>
        <Card title="Missing information">
          {(negotiation?.missingInformation?.length ? negotiation.missingInformation : missing).length ? (
            <ul className="list-inside list-disc space-y-1 text-sm text-amber-800">
              {(negotiation?.missingInformation?.length ? negotiation.missingInformation : missing.map((m) => `${m} not provided`)).map((m) => <li key={m}>{m}</li>)}
            </ul>
          ) : <p className="text-sm text-emerald-700">All core fields provided.</p>}
          {negotiation?.missingInformation?.length ? <p className="mt-2 text-xs text-slate-500">Identified by the AI context analyst.</p> : null}
        </Card>
        <Card title="Data sources & assumptions">
          {negotiation?.assumptions?.length ? (
            <ul className="list-inside list-disc space-y-1 text-sm text-slate-700">{negotiation.assumptions.map((a) => <li key={a}>{a}</li>)}</ul>
          ) : <p className="text-sm text-slate-500">Assumptions are listed after the analysis runs.</p>}
        </Card>
      </div>

      <Card title="Citizen feedback routed to agents" className="mt-6">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          {AGENTS.map((a) => {
            const items = feedback.filter((f) => (f.routedTo ?? FEEDBACK_ROUTING[f.aiCategory ?? f.category] ?? ["government"]).includes(a.id));
            return (
              <div key={a.id} className="rounded-md border border-white/70 p-3" style={{ borderTopColor: a.color, borderTopWidth: 3 }}>
                <div className="text-sm font-medium" style={{ color: a.color }}>{a.short}</div>
                <div className="mt-1 text-2xl font-semibold">{items.length}</div>
                <div className="text-xs text-slate-500">submissions</div>
              </div>
            );
          })}
        </div>
      </Card>

      <div className="mt-6 flex flex-wrap items-center gap-3">
        {project.demo ? (
          <Link to={`/negotiation?project=${project.id}`}><Button><Play className="h-4 w-4" /> Open demo negotiation</Button></Link>
        ) : running ? (
          <Link to={`/negotiation?project=${project.id}`}><Button><Play className="h-4 w-4" /> Watch live negotiation</Button></Link>
        ) : (
          <>
            <Button onClick={run} disabled={busy}><Play className="h-4 w-4" /> {busy ? "Starting…" : `${negotiation ? "Re-run" : "Run"} 5-round negotiation`}</Button>
            {negotiation && <Link to={`/negotiation?project=${project.id}`}><Button variant="ghost">View last negotiation</Button></Link>}
          </>
        )}
        {!project.demo && <Button variant="ghost" className="text-red-700" onClick={remove} disabled={!!running}><Trash2 className="h-4 w-4" /> Delete</Button>}
      </div>
      {error && <div className="mt-3"><Notice>{error}</Notice></div>}
    </>
  );
}
