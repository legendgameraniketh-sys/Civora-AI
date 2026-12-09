"""Negotiation orchestrator: runs the 8-10 round multi-agent negotiation.

Every round is built from the actual stored outputs of the previous rounds. All agent outputs,
questions, proposals, votes and scores are persisted as they are produced.
"""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel, create_model
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import feedback as fb
from . import geo
from . import config
from .agents import AGENT_IDS, AGENTS, batch_system_prompt, display_name, round_plan, system_prompt
from .db import AgentMessage, Document, FeedbackSummary, Negotiation, Project, Proposal, Round, SessionLocal, now
from .documents import chunk
from .llm import LLM, LLMError
from .llm_schemas import (
    AnswersOut, Assessment, ConcernsOut, ConflictsOut, ContextAnalysis, EvidenceRef, FinalNegotiationOut,
    FinalVoteOut, ProposalsOut, QuestionsOut, ReassessOut, Synthesis, VotingOut,
)
from .rag import retrieve, search_kb

log = logging.getLogger("civora.engine")

PROJECT_FIELDS = [
    ("name", "Project name"), ("type", "Construction type"), ("location", "Location"),
    ("description", "Description"),
]


# --------------------------------------------------------------------------- live run registry
class Run:
    def __init__(self, negotiation_id: str):
        self.id = negotiation_id
        self.resume = asyncio.Event()
        self.resume.set()
        self.subscribers: set[asyncio.Queue] = set()
        self.task: asyncio.Task | None = None

    def publish(self, event: dict) -> None:
        for q in list(self.subscribers):
            q.put_nowait(event)


RUNS: dict[str, Run] = {}


def get_run(negotiation_id: str) -> Run:
    return RUNS.setdefault(negotiation_id, Run(negotiation_id))


# --------------------------------------------------------------------------- evidence dossiers
@dataclass
class Dossier:
    text: str
    labels: dict[str, str] = field(default_factory=dict)  # evidence id -> human label


def _project_lines(p: Project, labels: dict[str, str]) -> list[str]:
    out = []
    for i, (key, label) in enumerate(PROJECT_FIELDS, 1):
        value = (getattr(p, key) or "").strip() or "UNKNOWN (not provided)"
        eid = f"I{i}"
        labels[eid] = f"Project form: {label}"
        out.append(f"[{eid}] {label}: {value}")
    return out


def _geo_lines(p: Project, labels: dict[str, str]) -> list[str]:
    g = p.geo or {}
    if g.get("status") != "ok":
        return [f"Location data: {g.get('note', 'not available')}"]
    labels["G1"] = "OpenStreetMap geocode"
    out = [f"[G1] Geocoded location: {g.get('display_name')} (lat {g.get('lat'):.5f}, lon {g.get('lon'):.5f}). {g.get('note')}"]
    for i, (k, names) in enumerate(g.get("features", {}).items(), 2):
        eid = f"G{i}"
        labels[eid] = f"OpenStreetMap: {k} within {g.get('radius_m')} m"
        out.append(f"[{eid}] {k.replace('_', ' ').title()} within {g.get('radius_m')} m: {', '.join(names)}")
    return out


def _doc_chunks(db: Session, p: Project) -> tuple[list[str], list[tuple[str, str]]]:
    ids = [p.id] + ([p.parent_id] if p.parent_id else [])
    docs = list(db.scalars(select(Document).where(Document.project_id.in_(ids))))
    inventory = [f"- {d.filename}: {d.status}" for d in docs] or ["- No documents uploaded."]
    chunks = [(d.filename, c) for d in docs for c in chunk(d.text)]
    return inventory, chunks


def build_dossier(db: Session, p: Project, agent: str | None, ctx: dict | None, query_extra: str = "") -> Dossier:
    """Evidence pack for one agent (or a general one when agent is None)."""
    labels: dict[str, str] = {}
    sections = ["PROJECT DOSSIER (cite evidence by the bracketed IDs)", "", "Project information:"]
    sections += _project_lines(p, labels)
    sections += ["", "Location context:"] + _geo_lines(p, labels)

    inventory, chunks = _doc_chunks(db, p)
    sections += ["", "Uploaded documents:"] + inventory
    perspective = AGENTS[agent].perspective if agent else ""
    if agent == "adaptive" and ctx:
        perspective = f"{ctx.get('adaptive_perspective', '')} {' '.join(ctx.get('adaptive_focus', []))}"
    query = f"{perspective} {p.type} {p.description} {p.environment} {query_extra}"
    hits = retrieve(query, [c for _, c in chunks], k=6)
    if hits:
        sections += ["", "Relevant excerpts from uploaded documents:"]
        for n, (i, _) in enumerate(hits, 1):
            eid = f"D{n}"
            labels[eid] = f"Document: {chunks[i][0]}"
            sections.append(f"[{eid}] ({chunks[i][0]}) {chunks[i][1].strip()}")

    if agent:
        kb = search_kb(db, agent, query, k=4)
        if kb:
            sections += ["", "Retrieved knowledge (general guidance notes from your knowledge base, not binding local law):"]
            for n, k in enumerate(kb, 1):
                eid = f"K{n}"
                labels[eid] = f"Knowledge base: {k['title']}"
                sections.append(f"[{eid}] ({k['title']}) {k['text'].strip()}")

        items = [f for f in fb.project_feedback(db, p)
                 if agent in (f.routed_to or fb.CATEGORY_ROUTING.get(f.ai_category or f.category, ["government"]))]
        summary = db.get(FeedbackSummary, p.id)
        sections += ["", "Citizen feedback relevant to your perspective (UNVERIFIED public opinion):"]
        if summary:
            sections.append(f"Overall public-opinion summary: {summary.data.get('summary')}")
        if not items:
            sections.append("- None routed to you.")
        for n, f in enumerate(items, 1):
            eid = f"C{n}"
            labels[eid] = f"Citizen feedback ({f.ai_category or f.category}, {f.locality})"
            dup = " [similar to an earlier submission]" if f.duplicate_of else ""
            sections.append(f"[{eid}] {f.ai_category or f.category} | {f.locality}: {fb.scrub(f.description)} Suggestion: {fb.scrub(f.suggestions) or '-'}{dup}")

    if ctx:
        sections += ["", "Pre-analysis (by the CIVORA context step):",
                     "Missing information: " + ("; ".join(ctx.get("missing_information", [])) or "none identified"),
                     "Assumptions: " + ("; ".join(ctx.get("assumptions", [])) or "none"),
                     "Site sensitivities: " + ("; ".join(ctx.get("site_sensitivities", [])) or "none identified")]
    return Dossier("\n".join(sections), labels)


def build_shared_dossier(db: Session, p: Project, ctx: dict) -> Dossier:
    """Fast mode: one compact evidence pack for all agents (unique IDs across agents)."""
    labels: dict[str, str] = {}
    sections = ["PROJECT DOSSIER (cite evidence by the bracketed IDs)", "", "Project information:"]
    sections += _project_lines(p, labels)
    sections += ["", "Location context:"] + _geo_lines(p, labels)
    inventory, chunks = _doc_chunks(db, p)
    sections += ["", "Uploaded documents:"] + inventory
    base = f"{p.type} {p.description}"
    hits = retrieve(base, [c for _, c in chunks], k=4)
    if hits:
        sections += ["", "Relevant excerpts from uploaded documents:"]
        for n, (i, _) in enumerate(hits, 1):
            labels[f"D{n}"] = f"Document: {chunks[i][0]}"
            sections.append(f"[D{n}] ({chunks[i][0]}) {chunks[i][1].strip()[:700]}")
    sections += ["", "Retrieved knowledge (general guidance notes, not binding local law):"]
    k = 0
    for a in AGENT_IDS:
        persp = ctx.get("adaptive_perspective", "") if a == "adaptive" else AGENTS[a].perspective
        for hit in search_kb(db, a, f"{persp} {base}", k=1):
            k += 1
            labels[f"K{k}"] = f"Knowledge base ({AGENTS[a].name}): {hit['title']}"
            sections.append(f"[K{k}] for {AGENTS[a].name} — {hit['title']}: {hit['text'].strip()[:350]}")
    items = fb.project_feedback(db, p)
    sections += ["", "Citizen feedback (UNVERIFIED public opinion):"]
    summary = db.get(FeedbackSummary, p.id)
    if summary:
        sections.append(f"Summary: {summary.data.get('summary')}")
    for n, f in enumerate(items[:15], 1):
        routed = f.routed_to or fb.CATEGORY_ROUTING.get(f.ai_category or f.category, ["government"])
        labels[f"C{n}"] = f"Citizen feedback ({f.ai_category or f.category}, {f.locality})"
        sections.append(f"[C{n}] for {', '.join(routed)} | {f.ai_category or f.category}: {fb.scrub(f.description)[:250]}")
    if not items:
        sections.append("- None submitted.")
    sections += ["", "Missing information: " + ("; ".join(ctx.get("missing_information", [])) or "none identified"),
                 "Assumptions: " + ("; ".join(ctx.get("assumptions", [])) or "none")]
    return Dossier("\n".join(sections), labels)


def clean_evidence(refs: list[EvidenceRef], labels: dict[str, str]) -> tuple[list[dict], int]:
    """Keep only references to evidence actually present in the agent's dossier."""
    kept, dropped = [], 0
    for r in refs:
        rid = r.id.strip().strip("[]")
        if rid in labels:
            kept.append({"id": rid, "label": labels[rid], "note": r.note})
        else:
            dropped += 1
    return kept, dropped


def _evidence_text(ev: list[dict]) -> str:
    return "; ".join(f"{e['id']} ({e['label']})" for e in ev)


# What each round contributes to an agent's re-score.
ROUND_FOCUS = {
    "ConcernsOut": "the concerns all agents now raise and how severe they are for your perspective",
    "QuestionsOut": "the other agents' evaluations and scores from the previous round (which you had not seen when you first scored) and the gaps your own questions expose",
    "AnswersOut": "whether the answers and counterarguments resolved or confirmed the doubts raised",
    "ProposalsOut": "how far the proposed modifications (yours and the other agents') would fix your concerns if adopted",
    "ConflictsOut": "whether the compromises protect or weaken your interests",
    "VotingOut": "which modifications you accepted or rejected and whether the mitigations you need are likely to be adopted",
    "FinalNegotiationOut": "the risks and concerns still unresolved",
}
RESCORE_TASK = (
    "\n\nFINALLY, re-score your satisfaction (0-100, using your rubric) for the project as it stands after THIS round. Your previous "
    "score was {prev}. This round changes the picture through {focus}. Your new score MUST differ from {prev} by at least 3 points, "
    "up or down: decide the direction and size from those specific facts and the dossier evidence. score_reason: one sentence naming "
    "the fact that moved it (cite evidence IDs or proposal/question codes)."
)


class RescoreFix(BaseModel):
    score_reason: str
    score: int


# --------------------------------------------------------------------------- negotiation run
class Negotiator:
    def __init__(self, negotiation_id: str, llm: LLM):
        self.nid = negotiation_id
        self.llm = llm
        self.run = get_run(negotiation_id)
        self.db: Session = SessionLocal()
        self.neg: Negotiation = self.db.get(Negotiation, negotiation_id)
        self.project: Project = self.neg.project
        self.ctx: dict = {}
        self.dossiers: dict[str, Dossier] = {}
        self.scores: dict[str, int] = {}
        self.transcript: list[dict] = []  # [{n, title, mode, lines}]
        self.questions: dict[str, dict] = {}
        self.proposals: dict[str, Proposal] = {}
        self.unresolved: dict[str, list[str]] = {}
        self.remaining: dict[str, list[str]] = {}
        self.flags: list[dict] = []
        self.final_votes: dict[str, dict] = {}
        self.confirmation_mode = False
        self.pending_scores: dict[str, Any] = {}

    # -- helpers
    def emit(self, type_: str, **data: Any) -> None:
        self.run.publish({"type": type_, "negotiationId": self.nid, **data})

    def system(self, agent: str) -> str:
        return system_prompt(agent, self.ctx.get("adaptive_perspective"), self.ctx.get("adaptive_reason"))

    def history(self) -> str:
        if not self.transcript:
            return "NEGOTIATION HISTORY: (none yet)"
        out = ["NEGOTIATION HISTORY (actual outputs of previous rounds; older rounds summarised):"]
        recent = self.transcript[-1:]
        for r in self.transcript:
            out.append(f"\n== Round {r['n']}: {r['title']}{' (confirmation round)' if r['mode'] == 'confirmation' else ''} ==")
            out += [ln[:240] for ln in r["lines"]] if r in recent else [r.get("summary", "")]
        out.append("\nCurrent satisfaction scores: " + ", ".join(f"{display_name(a)} {s}" for a, s in self.scores.items()))
        if self.proposals:
            out.append("Proposals: " + " | ".join(f"{c} [{p.status}] by {display_name(p.by_agent)}: {p.title} — {p.description}" for c, p in self.proposals.items()))
        return "\n".join(out)

    async def ask(self, agent: str, n: int, task: str, schema, include_history: bool = True):
        user = (self.history() + "\n\n" if include_history else "") + f"YOUR TASK (you are the {display_name(agent)} agent):\n{task}"
        result = await self.llm.structured(self.system(agent), self.dossiers[agent].text, user, schema)
        self.emit("agent_done", round=n, agent=agent)
        return result

    async def ask_all(self, n: int, task_for, schema, include_history: bool = True) -> dict[str, Any]:
        rescore = "score_reason" in schema.model_fields  # middle rounds: every agent re-scores from this round's data
        if rescore:
            base = task_for
            focus = ROUND_FOCUS.get(schema.__name__, "what this round revealed")
            task_for = lambda a: base(a) + RESCORE_TASK.format(prev=self.scores.get(a, "not set"), focus=focus)
        if config.FAST_MODE:
            res = await self.ask_batch(n, task_for, schema, include_history)
        else:
            res = dict(zip(AGENT_IDS, await asyncio.gather(*(self.ask(a, n, task_for(a), schema, include_history) for a in AGENT_IDS))))
        if rescore:
            self.pending_scores = {a: RescoreFix(score_reason=r.score_reason, score=max(0, min(100, r.score))) for a, r in res.items()}
            await self.fix_unchanged_scores(schema)
        return res

    async def fix_unchanged_scores(self, schema) -> None:
        """One quick follow-up call for agents whose score did not move this round."""
        stuck = [a for a, r in self.pending_scores.items() if self.scores.get(a) == r.score]
        if not stuck:
            return
        focus = ROUND_FOCUS.get(schema.__name__, "what this round revealed")
        Fix = create_model("AllAgentsRescoreFix", **{a: (RescoreFix, ...) for a in stuck})
        tasks = "\n\n".join(
            f'### Output for key "{a}" ({display_name(a)} agent): you kept your score at {self.scores[a]}, but this round changed the '
            f"picture through {focus}. Your reason was: \"{self.pending_scores[a].score_reason}\". Weigh this round's facts from your "
            "perspective and give a new score at least 3 points higher or lower, with the specific reason." for a in stuck)
        system = batch_system_prompt(self.ctx.get("adaptive_perspective"), self.ctx.get("adaptive_reason"))
        res = await self.llm.structured(system, self.dossiers[stuck[0]].text, self.history() + "\n\n" + tasks, Fix)
        for a in stuck:
            r = getattr(res, a)
            self.pending_scores[a] = RescoreFix(score_reason=r.score_reason, score=max(0, min(100, r.score)))

    def apply_round_scores(self, rnd: Round, lines: list[str]) -> str:
        """Record each agent's re-score for this round as a 'Score update' message."""
        if not self.pending_scores:
            return ""
        for a, r in self.pending_scores.items():
            prev, new = self.scores.get(a), r.score
            self.scores[a] = new
            change = f"{prev} → {new}" if prev is not None and prev != new else f"stays at {new}"
            self.add_msg(rnd, lines, a, "score", f"Score {change}: {r.score_reason}", score=new)
        self.pending_scores = {}
        return " Scores: " + ", ".join(f"{AGENTS[a].name.split()[0]} {s}" for a, s in self.scores.items()) + "."

    async def ask_batch(self, n: int, task_for, schema, include_history: bool) -> dict[str, Any]:
        Batch = create_model(f"AllAgents{schema.__name__}", **{a: (schema, ...) for a in AGENT_IDS})
        tasks = "\n\n".join(f'### Output for key "{a}" ({display_name(a)} agent):\n{task_for(a)}' for a in AGENT_IDS)
        user = (self.history() + "\n\n" if include_history else "") + \
            "Produce the output for ALL FIVE agents, each under its key, each strictly from its own perspective.\n\n" + tasks
        system = batch_system_prompt(self.ctx.get("adaptive_perspective"), self.ctx.get("adaptive_reason"))
        res = await self.llm.structured(system, self.dossiers["citizen"].text, user, Batch)
        for a in AGENT_IDS:
            self.emit("agent_done", round=n, agent=a)
        return {a: getattr(res, a) for a in AGENT_IDS}

    def add_msg(self, rnd: Round, lines: list[str], agent: str, kind: str, text: str, **kw) -> None:
        rnd.messages.append(AgentMessage(agent=agent, kind=kind, text=text, **kw))
        to = kw.get("to_agent")
        lines.append(f"[{display_name(agent)}{' → ' + display_name(to) if to else ''}] ({kind}) {text}")

    async def wait_if_paused(self) -> None:
        if not self.run.resume.is_set():
            self.neg.status = "paused"
            self.db.commit()
            self.emit("status", status="paused")
            await self.run.resume.wait()
            self.neg.status = "running"
            self.db.commit()
            self.emit("status", status="running")

    # -- main
    async def execute(self) -> None:
        try:
            self.neg.status = "running"
            self.db.commit()
            self.emit("status", status="running")
            await self.prepare()
            for n, (key, title) in enumerate(round_plan(self.neg.total_rounds), 1):
                await self.wait_if_paused()
                mode = "confirmation" if self.confirmation_mode and key in ("final_negotiation", "final_vote") else "negotiation"
                rnd = Round(negotiation_id=self.nid, n=n, key=key, title=title, mode=mode)
                self.db.add(rnd)
                self.neg.current_round = n
                self.db.commit()
                self.emit("round_started", round=n, title=title)
                lines: list[str] = []
                summary = await getattr(self, f"r_{key}")(rnd, n, lines)
                summary += self.apply_round_scores(rnd, lines)
                rnd.summary = summary
                rnd.scores = dict(self.scores)
                self.db.commit()
                self.transcript.append({"n": n, "title": title, "mode": mode, "lines": lines, "summary": summary})
                self.emit("round_completed", round=n)
            await self.conclude()
        except LLMError as e:
            self.fail(str(e))
        except Exception as e:  # noqa: BLE001
            log.exception("negotiation failed")
            self.fail(f"Unexpected error: {e}")
        finally:
            self.db.close()

    def fail(self, msg: str) -> None:
        self.neg.status = "failed"
        self.neg.error = msg
        self.neg.finished_at = now()
        self.db.commit()
        self.emit("status", status="failed", error=msg)

    async def prepare(self) -> None:
        """Steps 1-6: project data, documents, location, citizen feedback, missing information."""
        p = self.project
        self.emit("stage", stage="Analysing location")
        if not p.geo or p.geo.get("status") in (None, "error"):
            p.geo = await geo.lookup(p.location)
            self.db.commit()
        items = fb.project_feedback(self.db, p)
        summary = self.db.get(FeedbackSummary, p.id)
        if items and not (summary and summary.data.get("count") == len(items)):  # skip if already analysed
            self.emit("stage", stage="Analysing citizen feedback")
            await fb.analyse(self.db, p, self.llm)

        self.emit("stage", stage="Identifying missing information and the adaptive perspective")
        general = build_dossier(self.db, p, None, None)
        ctx = await self.llm.structured(
            "You are the CIVORA context analyst. From the project dossier only, (1) choose the single most relevant additional stakeholder "
            "perspective that the four fixed agents (citizens; environment; business and economy; government and infrastructure) do NOT already "
            "cover, based on the construction type and the surroundings (e.g. bridge over a river → water resources and aquatic ecosystems; dam near "
            "villages → displacement and rehabilitation; road near a school → student and pedestrian safety; near a hospital → healthcare access; "
            "highway through farmland → agricultural impact; metro near monuments → heritage preservation; near wildlife areas → wildlife conservation). "
            "Do not default to a generic choice; justify it with evidence IDs. (2) List site sensitivities found in the evidence. (3) List important "
            "missing information. (4) List assumptions the agents will have to make. Never invent facts.",
            general.text, "Analyse this project.", ContextAnalysis,
        )
        self.ctx = ctx.model_dump()
        self.neg.context = self.ctx | {"location": p.geo}
        self.db.commit()
        if config.FAST_MODE:
            shared = build_shared_dossier(self.db, p, self.ctx)
            self.dossiers = {a: shared for a in AGENT_IDS}
        else:
            for a in AGENT_IDS:
                self.dossiers[a] = build_dossier(self.db, p, a, self.ctx)
        self.emit("stage", stage="Agents activated")

    # -- rounds -----------------------------------------------------------------
    async def r_evaluation(self, rnd: Round, n: int, lines: list[str]) -> str:
        res: dict[str, Assessment] = await self.ask_all(n, lambda a: (
            "ROUND 1 — Independent evaluation. Assess the ORIGINAL proposal from your perspective only. Give an initial satisfaction "
            "score (0-100, using your rubric), a 3-5 sentence summary, key points, evidence references, and a confidence (0-1) that reflects "
            "how complete the evidence is."), Assessment, include_history=False)
        for a, r in res.items():
            score = max(0, min(100, r.score))
            self.scores[a] = score
            ev, dropped = clean_evidence(r.evidence, self.dossiers[a].labels)
            text = r.summary + (" Key points: " + "; ".join(r.key_points) if r.key_points else "")
            self.add_msg(rnd, lines, a, "assessment", f"{text} Score: {score}/100.", evidence=ev, score=score,
                         confidence=max(0.0, min(1.0, r.confidence)), raw=r.model_dump() | {"dropped_refs": dropped})
        return "Initial scores: " + ", ".join(f"{AGENTS[a].name.split()[0]} {s}" for a, s in self.scores.items()) + "."

    async def r_concerns(self, rnd: Round, n: int, lines: list[str]) -> str:
        res: dict[str, ConcernsOut] = await self.ask_all(n, lambda a: (
            "ROUND 2 — Concern identification. Present your 1-4 most important concerns, each with severity and evidence. You can see the "
            "other agents' initial evaluations; only repeat a concern they raised if your perspective adds something different."), ConcernsOut)
        total = high = 0
        for a, r in res.items():
            for c in r.concerns[:4]:
                ev, _ = clean_evidence(c.evidence, self.dossiers[a].labels)
                total += 1
                high += c.severity in ("high", "critical")
                self.add_msg(rnd, lines, a, "concern", f"{c.title} ({c.severity}): {c.detail}", evidence=ev, raw=c.model_dump())
        self.neg.context = (self.neg.context or {}) | {"concern_count": total}
        return f"{total} concerns raised, {high} rated high or critical."

    async def r_questions(self, rnd: Round, n: int, lines: list[str]) -> str:
        res: dict[str, QuestionsOut] = await self.ask_all(n, lambda a: (
            "ROUND 3 — Cross-agent questions. Ask 1-2 pointed questions to OTHER agents (never yourself) that challenge their assumptions, "
            "scores, evidence or omissions. Target the agents whose positions conflict most with yours."), QuestionsOut)
        for a, r in res.items():
            for q in [q for q in r.questions if q.to != a][:2]:
                qid = f"Q{len(self.questions) + 1}"
                self.questions[qid] = {"from": a, "to": q.to, "question": q.question}
                self.add_msg(rnd, lines, a, "question", f"{qid}: {q.question}", to_agent=q.to, ref=qid)
        return f"{len(self.questions)} questions exchanged between agents."

    async def r_answers(self, rnd: Round, n: int, lines: list[str]) -> str:
        def task(a: str) -> str:
            mine = [f"{qid} from {display_name(q['from'])}: {q['question']}" for qid, q in self.questions.items() if q["to"] == a]
            return ("ROUND 4 — Counterarguments. Answer each question addressed to you, by question_id. Defend or revise your position using "
                    "evidence and concede valid points. Then give a short counterargument against the position of another agent you most "
                    "disagree with (or \"\" if none).\nQuestions addressed to you:\n" + ("\n".join(mine) or "(none — give only your counterargument)"))
        res: dict[str, AnswersOut] = await self.ask_all(n, task, AnswersOut)
        answered = 0
        for a, r in res.items():
            for ans in r.answers:
                q = self.questions.get(ans.question_id.strip())
                if not q or q["to"] != a:
                    continue
                answered += 1
                ev, _ = clean_evidence(ans.evidence, self.dossiers[a].labels)
                self.add_msg(rnd, lines, a, "answer", f"{ans.question_id}: {ans.answer}", to_agent=q["from"], ref=ans.question_id, evidence=ev)
            if r.counterargument.strip():
                self.add_msg(rnd, lines, a, "answer", f"Counterargument: {r.counterargument}")
        return f"{answered} of {len(self.questions)} questions answered; positions defended or revised."

    async def r_proposals(self, rnd: Round, n: int, lines: list[str]) -> str:
        res: dict[str, ProposalsOut] = await self.ask_all(n, lambda a: (
            "ROUND 5 — Solution proposals. Propose 1-2 concrete modifications that reduce the negative impacts raised so far while keeping "
            "the project viable. Be specific about what, where and when, and state the expected impact. Do not invent costs; if a cost is "
            "unknown, say so. If other agents asked you questions, make your proposals respond to them."), ProposalsOut)
        for a, r in res.items():
            for pr in r.proposals[:2]:
                code = f"P{len(self.proposals) + 1}"
                prop = Proposal(negotiation_id=self.nid, code=code, by_agent=a, title=pr.title, description=pr.description)
                self.db.add(prop)
                self.proposals[code] = prop
                self.add_msg(rnd, lines, a, "proposal", f"{code} — {pr.title}: {pr.description} Expected impact: {pr.expected_impact}", ref=code)
        return f"{len(self.proposals)} modifications proposed."

    async def r_conflicts(self, rnd: Round, n: int, lines: list[str]) -> str:
        res: dict[str, ConflictsOut] = await self.ask_all(n, lambda a: (
            "ROUND 6 — Conflict resolution. Identify conflicts between the proposals (or between a proposal and your interests) and propose "
            "compromises, citing proposal codes. You may revise ONLY your own proposals to resolve a conflict; a revision replaces the "
            "proposal text before voting. Your own proposals: " + (", ".join(c for c, p in self.proposals.items() if p.by_agent == a) or "none")), ConflictsOut)
        comp = rev = 0
        for a, r in res.items():
            self.add_msg(rnd, lines, a, "compromise", r.position)
            for c in r.compromises:
                comp += 1
                self.add_msg(rnd, lines, a, "compromise", f"On {', '.join(c.proposal_codes)}: conflict — {c.conflict} Compromise — {c.compromise}", raw=c.model_dump())
            for rv in r.revisions_to_own_proposals:
                p = self.proposals.get(rv.proposal_code.strip())
                if p and p.by_agent == a:
                    rev += 1
                    p.description = rv.revised_description
                    self.add_msg(rnd, lines, a, "compromise", f"Revised {p.code}: {rv.revised_description}", ref=p.code)
        return f"{comp} compromises proposed; {rev} proposals revised by their authors."

    async def r_voting(self, rnd: Round, n: int, lines: list[str]) -> str:
        listing = "\n".join(f"{c} (by {display_name(p.by_agent)}): {p.title} — {p.description}" for c, p in self.proposals.items())
        res: dict[str, VotingOut] = await self.ask_all(n, lambda a: (
            "ROUND 7 — Proposal voting. Vote ACCEPT or REJECT on EVERY proposal below (including your own) with a one-sentence reason. "
            "A proposal is adopted if a majority of the five agents accept it.\n" + listing), VotingOut)
        for a, r in res.items():
            parts = []
            for v in r.votes:
                p = self.proposals.get(v.proposal_code.strip())
                if p and a not in p.votes:
                    p.votes = {**p.votes, a: {"vote": v.vote, "reason": v.reason}}
                    parts.append(f"{p.code} {v.vote} ({v.reason})")
            self.add_msg(rnd, lines, a, "vote", "; ".join(parts) or "No valid votes cast.", raw=r.model_dump())
        accepted = 0
        for p in self.proposals.values():
            yes = sum(1 for v in p.votes.values() if v["vote"] == "ACCEPT")
            p.status = "accepted" if yes > len(AGENT_IDS) / 2 else "rejected"
            accepted += p.status == "accepted"
            no_reasons = [f"{display_name(a)}: {v['reason']}" for a, v in p.votes.items() if v["vote"] == "REJECT"]
            p.reason = f"{yes} of {len(AGENT_IDS)} accepted." + (" Objections — " + " ".join(no_reasons) if no_reasons else "")
        self.db.commit()
        return f"{accepted} of {len(self.proposals)} proposals adopted by majority vote."

    async def r_reassessment(self, rnd: Round, n: int, lines: list[str]) -> str:
        acc = [f"{c}: {p.title} — {p.description}" for c, p in self.proposals.items() if p.status == "accepted"]
        rej = [f"{c}: {p.title}" for c, p in self.proposals.items() if p.status == "rejected"]
        res: dict[str, ReassessOut] = await self.ask_all(n, lambda a: (
            f"ROUND 8 — Score reassessment. Re-score your satisfaction (0-100) for the project INCLUDING the accepted modifications. "
            f"Your previous score was {self.scores[a]}. Explain any change, and list your remaining concerns.\n"
            "Accepted modifications:\n" + ("\n".join(acc) or "(none)") + "\nRejected (will not be implemented):\n" + ("\n".join(rej) or "(none)")), ReassessOut)
        for a, r in res.items():
            prev, new = self.scores[a], max(0, min(100, r.score))
            self.scores[a] = new
            self.remaining[a] = r.remaining_concerns
            self.add_msg(rnd, lines, a, "score", f"{prev} → {new}. {r.reason}" + (f" Remaining concerns: {'; '.join(r.remaining_concerns)}" if r.remaining_concerns else ""),
                         score=new, confidence=max(0.0, min(1.0, r.confidence)), raw=r.model_dump())
        if min(self.scores.values()) >= 75 and all(p.status == "accepted" for p in self.proposals.values()):
            self.confirmation_mode = True
        avg = round(sum(self.scores.values()) / len(self.scores))
        return f"Scores updated; average satisfaction {avg}/100." + (" Positions have converged; later rounds are confirmation rounds." if self.confirmation_mode else "")

    async def r_final_negotiation(self, rnd: Round, n: int, lines: list[str]) -> str:
        prefix = ("Positions have largely converged: treat this as a confirmation round. Confirm or correct remaining risks rather than "
                  "reopening settled points. ") if self.confirmation_mode else ""
        res: dict[str, FinalNegotiationOut] = await self.ask_all(n, lambda a: (
            f"ROUND 9 — Final negotiation. {prefix}Make your final argument, challenge any concern you consider unresolved (name the agent), "
            "list remaining risks, and raise critical flags ONLY for genuine safety, legal or environmental violations that a majority vote "
            "must not override. Every critical flag needs evidence."), FinalNegotiationOut)
        for a, r in res.items():
            self.unresolved[a] = r.unresolved_concerns
            for f in r.critical_flags:
                ev, _ = clean_evidence(f.evidence, self.dossiers[a].labels)
                self.flags.append({"agent": a, "category": f.category, "description": f.description, "evidence": ev})
            extra = (f" Unresolved: {'; '.join(r.unresolved_concerns)}." if r.unresolved_concerns else "") + \
                    (f" Remaining risks: {'; '.join(r.remaining_risks)}." if r.remaining_risks else "")
            self.add_msg(rnd, lines, a, "final", r.final_argument + extra, raw=r.model_dump())
            for f in r.critical_flags:
                self.add_msg(rnd, lines, a, "final", f"CRITICAL {f.category.upper()} FLAG: {f.description}")
        return f"{sum(len(v) for v in self.unresolved.values())} unresolved concerns and {len(self.flags)} critical flags recorded."

    async def r_final_vote(self, rnd: Round, n: int, lines: list[str]) -> str:
        res: dict[str, FinalVoteOut] = await self.ask_all(n, lambda a: (
            "ROUND 10 — Final vote on the project WITH the accepted modifications: APPROVE, APPROVE WITH CONDITIONS (list the conditions) or "
            "REJECT. Give your final satisfaction score (0-100), rationale and confidence."), FinalVoteOut)
        for a, r in res.items():
            score = max(0, min(100, r.final_score))
            self.scores[a] = score
            self.final_votes[a] = {"vote": r.vote, "conditions": r.conditions, "rationale": r.rationale, "confidence": max(0.0, min(1.0, r.confidence))}
            text = r.rationale + (f" Conditions: {'; '.join(r.conditions)}" if r.conditions else "")
            self.add_msg(rnd, lines, a, "vote", text, vote=r.vote, score=score, confidence=self.final_votes[a]["confidence"], raw=r.model_dump())
        t = self.tally()
        return f"Final vote: {t['APPROVE']} approve, {t['APPROVE WITH CONDITIONS']} approve with conditions, {t['REJECT']} reject."

    # -- outcome ----------------------------------------------------------------
    def tally(self) -> dict[str, int]:
        t = {"APPROVE": 0, "APPROVE WITH CONDITIONS": 0, "REJECT": 0}
        for v in self.final_votes.values():
            t[v["vote"]] += 1
        return t

    def recommendation(self) -> str:
        """Majority decision-support rule. Critical flags can never yield an unconditional 'supported'."""
        t = self.tally()
        half = len(AGENT_IDS) / 2
        if t["REJECT"] > half:
            return "not_recommended"
        if t["APPROVE"] > half and not self.flags:
            return "supported"
        if t["APPROVE"] + t["APPROVE WITH CONDITIONS"] > half:
            return "conditional"
        return "not_recommended"

    async def conclude(self) -> None:
        self.emit("stage", stage="Generating final recommendation")
        rec = self.recommendation()
        t = self.tally()
        transcript = self.history()
        general = build_dossier(self.db, self.project, None, self.ctx)
        syn: Synthesis = await self.llm.structured(
            "You are the CIVORA rapporteur. Write the final decision-support summary STRICTLY from the negotiation transcript and dossier. "
            "Do not add decisions, evidence, regulations or figures that do not appear there. Mandatory requirements are legal, safety or "
            "environmental requirements raised in the negotiation that a majority vote cannot override. For the improved cost and timeline, "
            "estimate only from figures in the transcript or dossier and say 'not estimated' if there is no basis. The checklist is for the "
            "human decision-maker, who holds final authority.",
            general.text,
            f"{transcript}\n\nFinal vote tally: {t}. Majority recommendation (computed by rule): {rec}. "
            f"Critical flags: {[f['description'] for f in self.flags] or 'none'}.\nWrite the synthesis.",
            Synthesis,
        )
        accepted = [p for p in self.proposals.values() if p.status == "accepted"]
        self.neg.outcome = {
            "finalVotes": self.final_votes,
            "tally": t,
            "recommendation": rec,
            "criticalFlags": self.flags,
            "unresolved": sorted({u for v in self.unresolved.values() for u in v}) or syn.unresolved_objections,
            "remainingConcerns": {a: "; ".join(self.remaining.get(a, []) or self.unresolved.get(a, []) or self.final_votes.get(a, {}).get("conditions", [])) or "None stated" for a in AGENT_IDS},
            "synthesis": syn.model_dump(),
            "scenarios": {
                "original": {"cost": self.project.budget or "Unknown", "duration": self.project.duration or "Unknown",
                             "risks": (self.neg.context or {}).get("concern_count", 0)},
                "improved": {"cost": syn.improved_cost_estimate, "duration": syn.improved_timeline_estimate,
                             "risks": len(syn.unresolved_objections) + len(self.flags), "acceptedProposals": len(accepted)},
            },
        }
        self.neg.status = "completed"
        self.neg.finished_at = now()
        self.db.commit()
        self.emit("status", status="completed")


def start_negotiation(negotiation_id: str, llm: LLM) -> Run:
    run = get_run(negotiation_id)
    run.task = asyncio.create_task(Negotiator(negotiation_id, llm).execute())
    return run
