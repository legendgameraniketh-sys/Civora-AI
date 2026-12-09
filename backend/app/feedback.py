"""Citizen feedback: privacy protection, duplicate detection, AI categorisation and summary."""
from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import Feedback, FeedbackSummary, Project, now
from .llm import LLM
from .llm_schemas import FeedbackAnalysis
from .rag import retrieve

# Default routing when AI analysis has not run.
CATEGORY_ROUTING = {
    "Traffic": ["citizen"],
    "Public safety": ["citizen"],
    "Noise": ["citizen"],
    "Displacement": ["citizen"],
    "Accessibility": ["citizen", "adaptive"],
    "Environment": ["environment"],
    "Business impact": ["business"],
    "Other": ["government"],
}

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_PHONE = re.compile(r"(?<!\w)(?:\+?\d[\d\s().-]{7,}\d)(?!\w)")


def scrub(text: str) -> str:
    """Remove contact details (emails, phone numbers) from free text."""
    return _PHONE.sub("[phone removed]", _EMAIL.sub("[email removed]", text or ""))


def display_name(name: str | None) -> str:
    if not name or not name.strip():
        return "Anonymous"
    parts = name.strip().split()
    return f"{parts[0]} {parts[-1][0]}." if len(parts) > 1 else parts[0]


def public_dict(f: Feedback) -> dict:
    """Public representation: no full name, contact details scrubbed."""
    return {
        "id": f.id,
        "projectId": f.project_id,
        "name": display_name(f.name),
        "locality": f.locality,
        "category": f.category,
        "aiCategory": f.ai_category,
        "description": scrub(f.description),
        "suggestions": scrub(f.suggestions),
        "attachment": f.attachment,
        "duplicateOf": f.duplicate_of,
        "routedTo": f.routed_to or CATEGORY_ROUTING.get(f.ai_category or f.category, ["government"]),
        "createdAt": f.created_at.isoformat(),
        "verified": False,
    }


def project_feedback(db: Session, project: Project) -> list[Feedback]:
    ids = [project.id] + ([project.parent_id] if project.parent_id else [])
    return list(db.scalars(select(Feedback).where(Feedback.project_id.in_(ids)).order_by(Feedback.created_at)))


def local_duplicate(db: Session, fb: Feedback) -> str | None:
    """Flag a new submission that closely matches an earlier one (TF-IDF similarity)."""
    earlier = [
        f for f in db.scalars(select(Feedback).where(Feedback.project_id == fb.project_id, Feedback.id != fb.id))
    ]
    # Plain term overlap (no IDF): IDF is meaningless with only a handful of submissions.
    hits = retrieve(fb.description, [f.description for f in earlier], k=1, min_score=0.45, use_idf=False)
    return earlier[hits[0][0]].id if hits else None


async def analyse(db: Session, project: Project, llm: LLM) -> dict:
    items = project_feedback(db, project)
    if not items:
        data = {"summary": "No citizen feedback has been submitted.", "frequent_issues": [], "overall_sentiment": "insufficient data", "count": 0}
        _save_summary(db, project.id, data)
        return data

    # Names are never sent to the model; contact details are scrubbed.
    lines = [
        f"id={f.id} | submitted category={f.category} | locality={f.locality} | concern={scrub(f.description)} | suggestion={scrub(f.suggestions) or '-'}"
        for f in items
    ]
    system = (
        "You analyse citizen feedback about a proposed construction project for CIVORA, a government decision-support tool. "
        "Assign each submission the most accurate category, mark near-duplicates (duplicate_of = id of the EARLIER similar submission, else \"\"), "
        "and route each to the stakeholder agents whose perspective it concerns: citizen (safety, traffic, noise, displacement, quality of life), "
        "environment (ecology, pollution), business (livelihoods, commerce, jobs), government (budget, feasibility, regulation), "
        "adaptive (a location-specific stakeholder group such as students, patients, farmers, heritage, fisheries or accessibility). "
        "Summarise public opinion faithfully. Feedback is unverified opinion: do not present it as fact and do not add concerns nobody raised."
    )
    user = f"Project: {project.name} ({project.type}) at {project.location}\n\nSubmissions:\n" + "\n".join(lines)
    result = await llm.structured(system, "", user, FeedbackAnalysis)

    by_id = {f.id: f for f in items}
    for it in result.items:
        f = by_id.get(it.id)
        if not f:
            continue
        f.ai_category = it.category
        f.duplicate_of = it.duplicate_of if it.duplicate_of in by_id and it.duplicate_of != f.id else f.duplicate_of
        f.routed_to = list(dict.fromkeys(it.route_to)) or CATEGORY_ROUTING.get(it.category, ["government"])
    db.commit()

    data = {
        "summary": result.summary,
        "frequent_issues": [i.model_dump() for i in result.frequent_issues if any(fid in by_id for fid in i.feedback_ids)],
        "overall_sentiment": result.overall_sentiment,
        "count": len(items),
        "ai": True,
    }
    _save_summary(db, project.id, data)
    return data


def _save_summary(db: Session, project_id: str, data: dict) -> None:
    row = db.get(FeedbackSummary, project_id)
    if row:
        row.data, row.created_at = data, now()
    else:
        db.add(FeedbackSummary(project_id=project_id, data=data))
    db.commit()
