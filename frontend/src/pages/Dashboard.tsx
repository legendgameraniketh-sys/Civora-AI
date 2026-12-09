import { Link } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { PlusCircle } from "lucide-react";
import { AGENTS } from "../data/agents";
import { DEMO_NEGOTIATION } from "../data/sample";
import { Badge, Button, Card, DemoBadge, Empty, PageHeader, RecommendationBadge, Stat } from "../components/ui";
import { api } from "../lib/api";
import { useAsync, useProjects, useSettings } from "../lib/store";
import type { Negotiation, Recommendation } from "../lib/types";

export default function Dashboard() {
  const [settings] = useSettings();
  const { projects } = useProjects();
  const stats = useAsync(() => api.stats(), []).data;
  const latestId = stats?.recent.find((r) => r.status === "completed")?.negotiationId;
  const latestReal = useAsync<Negotiation | null>(() => (latestId ? api.negotiation(latestId) : Promise.resolve(null)), [latestId]).data;

  const demoOn = settings.showDemo;
  const chartNeg = latestReal ?? (demoOn ? DEMO_NEGOTIATION : null);
  const s = stats ?? { totalProjects: 0, analysed: 0, supported: 0, conditional: 0, not_recommended: 0, averageSatisfaction: null, recent: [] };

  const chartData = chartNeg?.rounds.length
    ? AGENTS.map((a) => ({ name: a.short, initial: chartNeg.rounds[0].scores[a.id], final: chartNeg.rounds.at(-1)!.scores[a.id], color: a.color }))
    : [];

  return (
    <>
      <PageHeader
        title="Dashboard"
        subtitle="Overview of projects analysed by the five stakeholder agents"
        action={<Link to="/new"><Button><PlusCircle className="h-4 w-4" /> New project</Button></Link>}
      />

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
        <Stat label="Projects analysed" value={s.analysed} hint={`${s.totalProjects} submitted (excl. demo)`} />
        <Stat label="Recommended" value={s.supported} />
        <Stat label="Need modifications" value={s.conditional} />
        <Stat label="Not recommended" value={s.not_recommended} />
        <Stat label="Avg. satisfaction" value={s.averageSatisfaction ?? "—"} hint="Final round, all agents" />
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-3">
        <Card title="Latest negotiation: initial vs final scores" className="lg:col-span-2" action={chartNeg?.demo && <DemoBadge />}>
          {chartData.length ? (
            <div className="h-64">
              <ResponsiveContainer>
                <BarChart data={chartData} barGap={4}>
                  <CartesianGrid stroke="#d1fae5" vertical={false} />
                  <XAxis dataKey="name" stroke="#64748b" fontSize={12} tickLine={false} />
                  <YAxis domain={[0, 100]} stroke="#64748b" fontSize={12} tickLine={false} axisLine={false} />
                  <Tooltip contentStyle={{ background: "rgba(255,255,255,0.92)", border: "1px solid #26385e", borderRadius: 8 }} cursor={{ fill: "#ecfdf5" }} />
                  <Bar isAnimationActive={false} dataKey="initial" name="Initial" fill="#cbd5e1" radius={[3, 3, 0, 0]} />
                  <Bar isAnimationActive={false} dataKey="final" name="Final" radius={[3, 3, 0, 0]}>
                    {chartData.map((d) => <Cell key={d.name} fill={d.color} />)}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : <Empty>No completed negotiations yet.</Empty>}
        </Card>

        <Card title="Recent negotiations">
          {s.recent.length ? (
            <ul className="divide-y divide-emerald-900/10">
              {s.recent.map((r) => (
                <li key={r.negotiationId} className="py-3">
                  <Link to={`/negotiation?project=${r.projectId}`} className="block hover:text-emerald-700">
                    <div className="text-sm font-medium text-slate-900">{r.projectName}</div>
                    <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-slate-500">
                      {new Date(r.createdAt).toLocaleString()}
                      {r.status === "completed" ? <RecommendationBadge value={r.recommendation as Recommendation} /> : <Badge tone="cyan">{r.status}</Badge>}
                    </div>
                  </Link>
                </li>
              ))}
            </ul>
          ) : <Empty>No negotiations run yet.</Empty>}
        </Card>
      </div>

      <Card title="Projects" className="mt-6">
        {projects.length ? (
          <ul className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {projects.map((p) => (
              <li key={p.id}>
                <Link to={`/analysis?project=${p.id}`} className="block rounded-lg border border-white/70 p-3 hover:border-emerald-500/50">
                  <div className="flex items-start justify-between gap-2">
                    <span className="text-sm font-medium text-slate-900">{p.name}</span>
                    {p.demo && <DemoBadge />}
                  </div>
                  <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-slate-500">{p.type} <RecommendationBadge value={p.recommendation ?? undefined} /></div>
                </Link>
              </li>
            ))}
          </ul>
        ) : <Empty>No projects yet. <Link to="/new" className="text-emerald-600">Create one</Link>.</Empty>}
      </Card>
    </>
  );
}
