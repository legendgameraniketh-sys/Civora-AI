import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, ArrowRight, ChevronLeft, ChevronRight, Loader2, Pause, Play, Radio, ShieldAlert, UserCheck } from "lucide-react";
import ProjectPicker, { useSelectedProject } from "../components/ProjectPicker";
import { Badge, Button, Card, DemoBadge, Empty, Notice, PageHeader, RecommendationBadge, ScoreBar, VoteBadge } from "../components/ui";
import { AGENTS, agentById } from "../data/agents";
import { api } from "../lib/api";
import { useNegotiation } from "../lib/store";
import type { Message, Negotiation } from "../lib/types";

const KIND_LABEL: Record<Message["kind"], string> = {
  assessment: "Assessment", concern: "Concern", question: "Question", answer: "Response", proposal: "Proposal",
  compromise: "Compromise", vote: "Vote", score: "Score update", final: "Final argument",
};

/** Split an agent message into short key bullet points. */
function toBullets(text: string): string[] {
  return text
    .replace(/Key points:/gi, ";")
    .split(/;\s+|(?<=[.!?])\s+(?=[A-Z0-9])/)
    .map((t) => t.trim().replace(/^[-•]\s*/, "").replace(/[.;]$/, ""))
    .filter((t) => t.length > 2)
    .slice(0, 5);
}

const roundKey = (r: { key?: string; title: string }) => r.key ?? (r.title.includes("Proposal Voting") ? "voting" : "");

export default function NegotiationRoom() {
  const { project } = useSelectedProject();
  const { negotiation, live, stage, responded, loading, error } = useNegotiation(project?.id);

  return (
    <>
      <PageHeader title="Negotiation Room" subtitle="Evidence-based debate between the five stakeholder agents" action={<ProjectPicker />} />
      {error ? <Notice>{error}</Notice>
        : loading && !negotiation ? <Empty>Loading…</Empty>
        : negotiation ? <Room key={negotiation.id ?? project!.id} n={negotiation} live={live} stage={stage} responded={responded} />
        : (
          <Empty>
            No negotiation has been run for this project yet.
            <div className="mt-2"><Link to={`/analysis?project=${project?.id ?? ""}`} className="text-emerald-600">Start one from Project Analysis →</Link></div>
          </Empty>
        )}
    </>
  );
}

function Room({ n, live, stage, responded }: { n: Negotiation; live: boolean; stage: string | null; responded: string[] }) {
  const done = n.rounds.length;
  const planned = n.totalRounds ?? Math.max(done, 10);
  const [current, setCurrent] = useState(Math.max(1, live ? done : 1));
  const [follow, setFollow] = useState(live);
  const [playing, setPlaying] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  // Follow the newest round while the negotiation is live.
  useEffect(() => { if (live && follow && done) setCurrent(done); }, [live, follow, done]);

  useEffect(() => {
    if (!playing) return;
    if (current >= done) { setPlaying(false); return; }
    const t = setTimeout(() => setCurrent((c) => c + 1), 2500);
    return () => clearTimeout(t);
  }, [playing, current, done]);

  const round = n.rounds[current - 1];
  const scoresAt = round && Object.keys(round.scores ?? {}).length ? round.scores : n.rounds[current - 2]?.scores ?? {};
  const initial = n.rounds[0]?.scores ?? {};
  const votingReached = n.rounds.slice(0, current).some((r) => roundKey(r) === "voting") && n.proposals.some((p) => Object.keys(p.votes).length);
  const roundInProgress = live && current === done && round && !round.messages.length;

  const backend = async (fn: () => Promise<unknown>) => {
    setActionError(null);
    try { await fn(); } catch (e) { setActionError((e as Error).message); }
  };

  return (
    <div className="space-y-6">
      {/* Status */}
      {!n.demo && (n.status !== "completed" || actionError) && (
        <Card>
          <div className="flex flex-wrap items-center gap-3 text-sm">
            <StatusBadge status={n.status} />
            {live && <span className="flex items-center gap-1 text-emerald-700"><Radio className="h-4 w-4 animate-pulse" /> Live</span>}
            {stage && live && <span className="text-slate-500">{stage}</span>}
            <div className="ml-auto flex gap-2">
              {n.status === "running" && <Button variant="ghost" onClick={() => backend(() => api.pause(n.id!))}><Pause className="h-4 w-4" /> Pause after this round</Button>}
              {n.status === "paused" && <Button onClick={() => backend(() => api.resume(n.id!))}><Play className="h-4 w-4" /> Resume</Button>}
            </div>
          </div>
          {n.status === "failed" && <div className="mt-3"><Notice>Negotiation failed: {n.error}. Completed rounds are kept below for the audit trail.</Notice></div>}
          {actionError && <p className="mt-2 text-sm text-red-700">{actionError}</p>}
          {live && (
            <div className="mt-3 flex flex-wrap items-center gap-2 text-xs text-slate-500">
              <span>Agents responded this round:</span>
              {AGENTS.map((a) => (
                <span key={a.id} className={`rounded px-2 py-0.5 ${responded.includes(a.id) ? "text-white" : "bg-white/70 text-slate-500"}`}
                  style={responded.includes(a.id) ? { background: a.color } : undefined}>{a.short}</span>
              ))}
            </div>
          )}
        </Card>
      )}

      {/* Controls */}
      <Card>
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <Button variant="ghost" onClick={() => { setFollow(false); setCurrent(Math.max(1, current - 1)); }} disabled={current <= 1} aria-label="Previous round"><ChevronLeft className="h-4 w-4" /></Button>
            {!live && done > 0 && (
              <Button onClick={() => { if (current >= done) setCurrent(1); setPlaying(!playing); }}>
                {playing ? <><Pause className="h-4 w-4" /> Pause</> : <><Play className="h-4 w-4" /> {current >= done ? "Replay" : "Play"}</>}
              </Button>
            )}
            <Button variant="ghost" onClick={() => setCurrent(Math.min(done, current + 1))} disabled={current >= done} aria-label="Next round"><ChevronRight className="h-4 w-4" /></Button>
            {live && !follow && <Button variant="ghost" onClick={() => setFollow(true)}><Radio className="h-4 w-4" /> Follow live</Button>}
          </div>
          {n.demo && <DemoBadge />}
        </div>
        <div className="mt-4 grid grid-cols-5 gap-1.5 sm:grid-cols-10">
          {Array.from({ length: planned }, (_, i) => i + 1).map((rn) => {
            const r = n.rounds[rn - 1];
            return (
              <button key={rn} disabled={!r} onClick={() => { setPlaying(false); setFollow(false); setCurrent(rn); }} title={r?.title ?? "Not started"}
                className={`rounded-md px-2 py-2 text-xs font-medium transition-colors disabled:cursor-not-allowed ${
                  rn === current ? "bg-emerald-500 text-white" : r ? "bg-emerald-500/20 text-emerald-800" : "bg-white/70 text-slate-400"
                } ${live && rn === done ? "animate-pulse" : ""}`}>
                R{rn}
              </button>
            );
          })}
        </div>
      </Card>

      {/* Agent cards */}
      <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
        {AGENTS.map((a) => {
          const score = scoresAt[a.id];
          const delta = score !== undefined && initial[a.id] !== undefined ? score - initial[a.id] : 0;
          return (
            <div key={a.id} className="rounded-xl border border-white/70 bg-white/55 p-4" style={{ borderTopColor: a.color, borderTopWidth: 3 }}>
              <div className="flex items-center gap-2">
                <a.icon className="h-4 w-4" style={{ color: a.color }} />
                <span className="text-sm font-medium text-slate-900">{a.short}</span>
              </div>
              {a.id === "adaptive" && n.adaptivePerspective && <div className="mt-1 text-[11px] leading-tight text-pink-700">{n.adaptivePerspective}</div>}
              <div className="mt-3 flex items-baseline gap-2">
                <span className="text-2xl font-semibold tabular-nums">{score ?? "—"}</span>
                <span className="text-xs text-slate-500">/100</span>
                {delta !== 0 && <span className={`text-xs ${delta > 0 ? "text-emerald-600" : "text-red-600"}`}>{delta > 0 ? "+" : ""}{delta}</span>}
              </div>
              <div className="mt-2"><ScoreBar value={score ?? 0} from={initial[a.id]} color={a.color} /></div>
            </div>
          );
        })}
      </div>

      {/* Timeline */}
      {round ? (
        <Card>
          <div className="mb-4">
            <div className="flex flex-wrap items-center gap-2 text-xs uppercase tracking-wide text-emerald-600">
              Round {round.n} of {planned}
              {round.mode === "confirmation" && <Badge tone="amber">Confirmation round</Badge>}
            </div>
            <h2 className="text-lg font-semibold text-slate-900">{round.title}</h2>
            {round.summary && <p className="text-sm text-slate-500">{round.summary}</p>}
          </div>
          {roundInProgress ? (
            <div className="flex items-center gap-2 py-6 text-sm text-slate-500"><Loader2 className="h-4 w-4 animate-spin" /> Agents are deliberating ({responded.length}/5 responded)…</div>
          ) : (
            <ol className="space-y-3">{round.messages.map((m, i) => <MessageRow key={`${round.n}-${i}`} m={m} />)}</ol>
          )}
        </Card>
      ) : (
        <Card><div className="flex items-center gap-2 py-6 text-sm text-slate-500"><Loader2 className="h-4 w-4 animate-spin" /> {stage ?? "Preparing analysis"}…</div></Card>
      )}

      {votingReached && <ProposalTable n={n} />}
      {n.status === "completed" && current === done && <FinalDecision n={n} />}
    </div>
  );
}

function StatusBadge({ status }: { status?: string }) {
  const tone = status === "completed" ? "green" : status === "failed" ? "red" : status === "paused" ? "amber" : "cyan";
  return <Badge tone={tone}>{status ?? "unknown"}</Badge>;
}

function MessageRow({ m }: { m: Message }) {
  const a = agentById(m.agent);
  const to = m.to && m.to !== "all" ? agentById(m.to) : undefined;
  return (
    <li className="flex gap-3 rounded-lg border border-white/70 bg-white/50 p-3">
      <div className="mt-1 h-8 w-1 shrink-0 rounded-full" style={{ background: a.color }} />
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className="font-semibold" style={{ color: a.color }}>{a.short}</span>
          {to && <><ArrowRight className="h-3 w-3 text-slate-500" /><span style={{ color: to.color }}>{to.short}</span></>}
          <Badge tone={m.kind === "question" ? "cyan" : m.kind === "proposal" ? "green" : "slate"}>{KIND_LABEL[m.kind]}</Badge>
          {m.vote && m.vote !== "ACCEPT" && m.vote !== "REJECT" && <VoteBadge value={m.vote} />}
        </div>
        <ul className="mt-1.5 list-disc space-y-0.5 pl-5 text-sm text-slate-800 marker:text-emerald-500">
          {toBullets(m.text).map((b, i) => <li key={i}>{b}</li>)}
        </ul>
        {m.evidence && <p className="mt-1 text-xs text-slate-500">Evidence: {m.evidence}</p>}
      </div>
    </li>
  );
}

function ProposalTable({ n }: { n: Negotiation }) {
  return (
    <Card title="Proposals & votes">
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-white/70 text-left text-xs uppercase text-slate-500">
              <th className="py-2 pr-3">ID</th><th className="py-2 pr-3">Proposal</th>
              {AGENTS.map((a) => <th key={a.id} className="px-2 py-2 text-center" style={{ color: a.color }}>{a.short}</th>)}
              <th className="py-2 pl-3">Result</th>
            </tr>
          </thead>
          <tbody>
            {n.proposals.map((p) => (
              <tr key={p.id} className="border-b border-emerald-900/10 align-top">
                <td className="py-2 pr-3 font-mono text-xs text-slate-500">{p.id}</td>
                <td className="py-2 pr-3">
                  <div>{p.text}</div>
                  <div className="text-xs text-slate-500">{p.reason}</div>
                </td>
                {AGENTS.map((a) => (
                  <td key={a.id} className="px-2 py-2 text-center" title={p.voteReasons?.[a.id]}>
                    {p.votes[a.id] ? <span className={p.votes[a.id] === "ACCEPT" ? "text-emerald-600" : "text-red-600"}>{p.votes[a.id] === "ACCEPT" ? "✓" : "✗"}</span> : <span className="text-slate-400">–</span>}
                  </td>
                ))}
                <td className="py-2 pl-3"><Badge tone={p.status === "accepted" ? "green" : "red"}>{p.status}</Badge></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
}

export function FinalDecision({ n }: { n: Negotiation }) {
  const votes = Object.values(n.finalVotes);
  const tally = {
    APPROVE: votes.filter((v) => v === "APPROVE").length,
    CONDITIONS: votes.filter((v) => v === "APPROVE WITH CONDITIONS").length,
    REJECT: votes.filter((v) => v === "REJECT").length,
  };
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <Card title="Final vote">
        <div className="mb-4 grid grid-cols-3 gap-3 text-center">
          <div className="rounded-md bg-emerald-500/10 p-3"><div className="text-2xl font-semibold text-emerald-700">{tally.APPROVE}</div><div className="text-xs text-slate-500">Approve</div></div>
          <div className="rounded-md bg-amber-500/10 p-3"><div className="text-2xl font-semibold text-amber-700">{tally.CONDITIONS}</div><div className="text-xs text-slate-500">With conditions</div></div>
          <div className="rounded-md bg-red-500/10 p-3"><div className="text-2xl font-semibold text-red-700">{tally.REJECT}</div><div className="text-xs text-slate-500">Reject</div></div>
        </div>
        <ul className="space-y-2">
          {AGENTS.map((a) => (
            <li key={a.id} className="flex items-center justify-between text-sm">
              <span style={{ color: a.color }}>{a.name}</span>{n.finalVotes[a.id] ? <VoteBadge value={n.finalVotes[a.id]!} /> : <span className="text-slate-400">–</span>}
            </li>
          ))}
        </ul>
        <div className="mt-4 flex items-center justify-between border-t border-white/70 pt-4">
          <span className="text-sm text-slate-500">Majority recommendation</span>
          <RecommendationBadge value={n.recommendation ?? undefined} />
        </div>
        {n.synthesis?.recommendation_text && <p className="mt-4 text-sm leading-relaxed text-slate-700">{n.synthesis.recommendation_text}</p>}
      </Card>
      <div className="space-y-6">
        <Card title="Mandatory regulatory requirements">
          <p className="mb-2 text-xs text-slate-500">Majority voting cannot override these requirements.</p>
          {!n.mandatory.length && <p className="text-sm text-slate-500">None identified.</p>}
          <ul className="space-y-2">{n.mandatory.map((m) => <li key={m} className="flex gap-2 text-sm text-red-800"><ShieldAlert className="h-4 w-4 shrink-0 text-red-600" />{m}</li>)}</ul>
        </Card>
        <Card title="Unresolved objections">
          {!n.unresolved.length && <p className="text-sm text-slate-500">None recorded.</p>}
          <ul className="space-y-2">{n.unresolved.map((m) => <li key={m} className="flex gap-2 text-sm text-amber-800"><AlertTriangle className="h-4 w-4 shrink-0 text-amber-600" />{m}</li>)}</ul>
        </Card>
        <div className="flex gap-2 rounded-lg border border-white/70 bg-white/55 p-4 text-sm text-slate-700">
          <UserCheck className="h-5 w-5 shrink-0 text-emerald-600" />
          This is a decision-support recommendation, not a legal authorisation. The human decision-maker has final authority.
        </div>
      </div>
    </div>
  );
}
