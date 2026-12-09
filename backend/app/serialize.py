"""Convert DB rows to the JSON shapes used by the frontend."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from .agents import AGENT_IDS
from .db import Negotiation, Project

KIND_FOR_ROUND = {"final_vote": "vote"}


def project_dict(db: Session, p: Project) -> dict:
    latest = latest_negotiation(db, p.id)
    completed = latest if latest and latest.status == "completed" else None
    return {
        "id": p.id,
        "parentId": p.parent_id,
        "name": p.name,
        "type": p.type,
        "location": p.location,
        "description": p.description,
        "objectives": p.objectives,
        "budget": p.budget,
        "duration": p.duration,
        "area": p.area,
        "affected": p.affected,
        "environment": p.environment,
        "files": [d.filename for d in p.documents],
        "documents": [{"id": d.id, "filename": d.filename, "kind": d.kind, "status": d.status, "chars": len(d.text)} for d in p.documents],
        "geo": p.geo,
        "createdAt": p.created_at.isoformat(),
        "status": "analysed" if completed else "submitted",
        "recommendation": completed.outcome.get("recommendation") if completed and completed.outcome else None,
        "latestNegotiation": {"id": latest.id, "status": latest.status} if latest else None,
    }


def latest_negotiation(db: Session, project_id: str) -> Negotiation | None:
    return db.scalars(
        select(Negotiation).where(Negotiation.project_id == project_id).order_by(Negotiation.created_at.desc()).limit(1)
    ).first()


def negotiation_dict(n: Negotiation) -> dict:
    ctx = n.context or {}
    out = n.outcome or {}
    rounds = []
    for r in n.rounds:
        rounds.append({
            "n": r.n,
            "key": r.key,
            "title": r.title,
            "mode": r.mode,
            "summary": r.summary,
            "scores": r.scores or {},
            "startedAt": r.started_at.isoformat(),
            "messages": [
                {
                    "agent": m.agent,
                    "to": m.to_agent,
                    "kind": m.kind,
                    "text": m.text,
                    "evidence": "; ".join(f"{e['id']} — {e['label']}: {e['note']}" for e in (m.evidence or [])) or None,
                    "evidenceRefs": m.evidence or [],
                    "score": m.score,
                    "confidence": m.confidence,
                    "vote": m.vote,
                    "proposalId": m.ref if m.ref and m.ref.startswith("P") else None,
                    "createdAt": m.created_at.isoformat(),
                }
                for m in r.messages
            ],
        })
    proposals = [
        {
            "id": p.code,
            "by": p.by_agent,
            "title": p.title,
            "text": f"{p.title}: {p.description}",
            "status": p.status,
            "votes": {a: v["vote"] for a, v in (p.votes or {}).items()},
            "voteReasons": {a: v["reason"] for a, v in (p.votes or {}).items()},
            "reason": p.reason,
        }
        for p in sorted(n.proposals, key=lambda p: int(p.code[1:]))
    ]
    syn = out.get("synthesis", {})
    return {
        "id": n.id,
        "projectId": n.project_id,
        "status": n.status,
        "error": n.error,
        "model": n.model,
        "totalRounds": n.total_rounds,
        "currentRound": n.current_round,
        "createdAt": n.created_at.isoformat(),
        "finishedAt": n.finished_at.isoformat() if n.finished_at else None,
        "adaptivePerspective": ctx.get("adaptive_perspective", ""),
        "adaptiveReason": ctx.get("adaptive_reason", ""),
        "adaptiveFocus": ctx.get("adaptive_focus", []),
        "siteSensitivities": ctx.get("site_sensitivities", []),
        "missingInformation": ctx.get("missing_information", []),
        "assumptions": ctx.get("assumptions", []),
        "location": ctx.get("location"),
        "rounds": rounds,
        "proposals": proposals,
        "finalVotes": {a: v["vote"] for a, v in out.get("finalVotes", {}).items()},
        "finalVoteDetails": out.get("finalVotes", {}),
        "tally": out.get("tally"),
        "recommendation": out.get("recommendation"),
        "criticalFlags": out.get("criticalFlags", []),
        "unresolved": out.get("unresolved", []),
        "mandatory": syn.get("mandatory_requirements", []) + [f"[{f['category']}] {f['description']}" for f in out.get("criticalFlags", [])],
        "remainingConcerns": out.get("remainingConcerns", {a: "" for a in AGENT_IDS}),
        "synthesis": syn,
        "scenarios": out.get("scenarios"),
        "demo": False,
    }
