import { useState, type FormEvent } from "react";
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { CheckCircle2, Copy, Paperclip, Sparkles } from "lucide-react";
import { Badge, Button, Card, DemoBadge, Empty, Notice, PageHeader } from "../components/ui";
import { agentById } from "../data/agents";
import { api } from "../lib/api";
import { isDemo, useAsync, useFeedback, useProjects } from "../lib/store";
import { FEEDBACK_CATEGORIES, type FeedbackSummary } from "../lib/types";
import { FEEDBACK_ROUTING } from "./Analysis";

export default function CitizenVoice() {
  const { projects } = useProjects();
  const [selected, setSelected] = useState<string>("");
  const projectId = selected || projects[0]?.id || "";
  const demo = isDemo(projectId);
  const { feedback, reload } = useFeedback(projectId);
  const summary = useAsync<FeedbackSummary | null>(() => (projectId && !demo ? api.feedbackSummary(projectId) : Promise.resolve(null)), [projectId]);

  const [form, setForm] = useState({ name: "", locality: "", category: FEEDBACK_CATEGORIES[0] as string, description: "", suggestions: "" });
  const [file, setFile] = useState<File | null>(null);
  const [status, setStatus] = useState<{ ok?: string; error?: string }>({});
  const [busy, setBusy] = useState(false);
  const [analysing, setAnalysing] = useState(false);

  const byCategory = FEEDBACK_CATEGORIES.map((c) => ({ category: c, count: feedback.filter((f) => (f.aiCategory ?? f.category) === c).length })).filter((d) => d.count);
  const top = [...byCategory].sort((a, b) => b.count - a.count).slice(0, 3);
  const dupes = feedback.filter((f) => f.duplicateOf).length;

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (demo) { setStatus({ error: "The demo project is read-only. Select or create a real project." }); return; }
    setBusy(true);
    setStatus({});
    const fd = new FormData();
    fd.append("project_id", projectId);
    Object.entries(form).forEach(([k, v]) => fd.append(k, v));
    if (file) fd.append("file", file);
    try {
      const saved = await api.submitFeedback(fd);
      setForm({ ...form, description: "", suggestions: "" });
      setFile(null);
      setStatus({ ok: saved.duplicateOf ? "Thank you. Your feedback was recorded. A similar concern had already been reported." : "Thank you. Your feedback was recorded." });
      reload();
    } catch (err) {
      setStatus({ error: (err as Error).message });
    } finally {
      setBusy(false);
    }
  };

  const analyse = async () => {
    setAnalysing(true);
    setStatus({});
    try {
      summary.setData(await api.analyzeFeedback(projectId));
      reload();
    } catch (err) {
      setStatus({ error: (err as Error).message });
    } finally {
      setAnalysing(false);
    }
  };

  return (
    <>
      <PageHeader title="Citizen Voice" subtitle="Public feedback on proposed projects. Feedback is passed to the relevant stakeholder agents." />

      <div className="grid gap-6 lg:grid-cols-3">
        <Card title="Submit feedback">
          <form onSubmit={submit} className="space-y-3">
            <div>
              <label className="label">Project *</label>
              <select className="input" value={projectId} onChange={(e) => setSelected(e.target.value)} required>
                {projects.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
              </select>
            </div>
            <div>
              <label className="label">Name (optional)</label>
              <input className="input" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Shown publicly as first name + initial" />
            </div>
            <div>
              <label className="label">Area / locality *</label>
              <input className="input" required value={form.locality} onChange={(e) => setForm({ ...form, locality: e.target.value })} />
            </div>
            <div>
              <label className="label">Category *</label>
              <select className="input" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
                {FEEDBACK_CATEGORIES.map((c) => <option key={c}>{c}</option>)}
              </select>
            </div>
            <div>
              <label className="label">Concern *</label>
              <textarea className="input min-h-20" required value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
            </div>
            <div>
              <label className="label">Suggestions</label>
              <textarea className="input min-h-16" value={form.suggestions} onChange={(e) => setForm({ ...form, suggestions: e.target.value })} />
            </div>
            <label className="flex cursor-pointer items-center gap-2 text-sm text-slate-500 hover:text-emerald-700">
              <Paperclip className="h-4 w-4" />{file ? file.name : "Attach image or document (optional)"}
              <input type="file" className="hidden" accept=".pdf,.docx,.png,.jpg,.jpeg,.webp" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
            </label>
            <p className="text-[11px] text-slate-500">Please do not include phone numbers or email addresses. Any found are removed automatically before your text is published.</p>
            <Button type="submit" className="w-full justify-center" disabled={!projectId || busy}>{busy ? "Submitting…" : "Submit feedback"}</Button>
            {status.ok && <p className="flex items-center gap-2 text-sm text-emerald-700"><CheckCircle2 className="h-4 w-4" /> {status.ok}</p>}
          </form>
        </Card>

        <div className="space-y-6 lg:col-span-2">
          {status.error && <Notice>{status.error}</Notice>}
          <div className="grid gap-6 md:grid-cols-2">
            <Card title="Feedback by category">
              {byCategory.length ? (
                <div className="h-48">
                  <ResponsiveContainer>
                    <BarChart data={byCategory} layout="vertical" margin={{ left: 10 }}>
                      <XAxis type="number" allowDecimals={false} stroke="#64748b" fontSize={11} />
                      <YAxis type="category" dataKey="category" stroke="#64748b" fontSize={11} width={95} />
                      <Tooltip contentStyle={{ background: "rgba(255,255,255,0.92)", border: "1px solid #26385e", borderRadius: 8 }} cursor={{ fill: "#ecfdf5" }} />
                      <Bar isAnimationActive={false} dataKey="count" fill="#10b981" radius={[0, 3, 3, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : <Empty>No feedback yet.</Empty>}
            </Card>
            <Card title="Public opinion summary" action={demo ? <DemoBadge /> : (
              <Button variant="ghost" className="px-2 py-1 text-xs" onClick={analyse} disabled={analysing || !feedback.length}>
                <Sparkles className="h-3.5 w-3.5" /> {analysing ? "Analysing…" : "AI analyse"}
              </Button>
            )}>
              <div className="text-3xl font-semibold">{feedback.length}</div>
              <div className="text-xs text-slate-500">submissions · {dupes} similar to an earlier concern</div>
              {summary.data ? (
                <div className="mt-3 space-y-2">
                  <p className="text-sm text-slate-700">{summary.data.summary}</p>
                  <p className="text-xs text-slate-500">Sentiment: {summary.data.overall_sentiment}{summary.data.createdAt ? ` · analysed ${new Date(summary.data.createdAt).toLocaleString()}` : ""}</p>
                  {summary.data.frequent_issues.length > 0 && (
                    <ol className="space-y-1 text-sm">
                      {summary.data.frequent_issues.map((t, i) => <li key={t.issue}>{i + 1}. {t.issue} <span className="text-slate-500">({t.count})</span></li>)}
                    </ol>
                  )}
                </div>
              ) : top.length > 0 && (
                <div className="mt-4">
                  <div className="label">Most reported (by category)</div>
                  <ol className="space-y-1 text-sm">{top.map((t, i) => <li key={t.category}>{i + 1}. {t.category} <span className="text-slate-500">({t.count})</span></li>)}</ol>
                  {!demo && <p className="mt-2 text-xs text-slate-500">Run AI analysis for categorisation, routing and a summary.</p>}
                </div>
              )}
            </Card>
          </div>

          <Card title="Submissions" action={<Badge tone="amber">Citizen-submitted, not verified</Badge>}>
            {feedback.length ? (
              <ul className="space-y-3">
                {feedback.map((f) => {
                  const routed = f.routedTo ?? FEEDBACK_ROUTING[f.aiCategory ?? f.category] ?? ["government"];
                  return (
                    <li key={f.id} className="rounded-lg border border-white/70 p-3">
                      <div className="flex flex-wrap items-center gap-2 text-xs">
                        <Badge tone="cyan">{f.category}</Badge>
                        {f.aiCategory && f.aiCategory !== f.category && <Badge tone="pink">AI: {f.aiCategory}</Badge>}
                        <span className="text-slate-500">{f.name || "Anonymous"} · {f.locality}</span>
                        <span className="text-slate-400">{new Date(f.createdAt).toLocaleDateString()}</span>
                        {f.duplicateOf && <Badge tone="amber"><Copy className="mr-1 h-3 w-3" />Similar concern</Badge>}
                        <span className="ml-auto flex gap-2">
                          {routed.map((id) => { const a = agentById(id); return <span key={id} style={{ color: a.color }}>→ {a.short}</span>; })}
                        </span>
                      </div>
                      <p className="mt-2 text-sm">{f.description}</p>
                      {f.suggestions && <p className="mt-1 text-sm text-slate-500">Suggestion: {f.suggestions}</p>}
                      {f.attachment && <p className="mt-1 flex items-center gap-1 text-xs text-slate-500"><Paperclip className="h-3 w-3" />{f.attachment}</p>}
                    </li>
                  );
                })}
              </ul>
            ) : <Empty>No feedback for this project yet.</Empty>}
          </Card>
        </div>
      </div>
    </>
  );
}
