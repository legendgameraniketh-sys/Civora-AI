"""Structured JSON output schemas for every agent call (enforced via Claude structured outputs)."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

AgentName = Literal["citizen", "environment", "business", "government", "adaptive"]
FeedbackCategory = Literal["Traffic", "Environment", "Public safety", "Noise", "Business impact", "Accessibility", "Displacement", "Other"]


class EvidenceRef(BaseModel):
    id: str  # bracketed evidence ID from the dossier, e.g. "D2"
    note: str  # what this evidence shows


class ContextAnalysis(BaseModel):
    adaptive_perspective: str
    adaptive_reason: str
    adaptive_focus: list[str]
    site_sensitivities: list[str]
    missing_information: list[str]
    assumptions: list[str]


class Assessment(BaseModel):
    score: int
    summary: str
    key_points: list[str]
    evidence: list[EvidenceRef]
    confidence: float  # 0-1


class Concern(BaseModel):
    title: str
    detail: str
    severity: Literal["low", "medium", "high", "critical"]
    evidence: list[EvidenceRef]


class ConcernsOut(BaseModel):
    concerns: list[Concern]
    score_reason: str  # the specific fact from this round that moved (or kept) the score
    score: int  # updated satisfaction 0-100 after this round


class Question(BaseModel):
    to: AgentName
    question: str


class QuestionsOut(BaseModel):
    questions: list[Question]
    score_reason: str  # the specific fact from this round that moved (or kept) the score
    score: int  # updated satisfaction 0-100 after this round


class Answer(BaseModel):
    question_id: str
    answer: str
    evidence: list[EvidenceRef]


class AnswersOut(BaseModel):
    answers: list[Answer]
    counterargument: str  # defence of own position against challenges, or "" if none
    score_reason: str  # the specific fact from this round that moved (or kept) the score
    score: int  # updated satisfaction 0-100 after this round


class ProposalIn(BaseModel):
    title: str
    description: str
    expected_impact: str


class ProposalsOut(BaseModel):
    proposals: list[ProposalIn]
    score_reason: str  # the specific fact from this round that moved (or kept) the score
    score: int  # updated satisfaction 0-100 after this round


class Compromise(BaseModel):
    proposal_codes: list[str]
    conflict: str
    compromise: str


class Revision(BaseModel):
    proposal_code: str
    revised_description: str


class ConflictsOut(BaseModel):
    position: str
    compromises: list[Compromise]
    revisions_to_own_proposals: list[Revision]
    score_reason: str  # the specific fact from this round that moved (or kept) the score
    score: int  # updated satisfaction 0-100 after this round


class VoteItem(BaseModel):
    proposal_code: str
    vote: Literal["ACCEPT", "REJECT"]
    reason: str


class VotingOut(BaseModel):
    votes: list[VoteItem]
    score_reason: str  # the specific fact from this round that moved (or kept) the score
    score: int  # updated satisfaction 0-100 after this round


class ReassessOut(BaseModel):
    score: int
    reason: str
    remaining_concerns: list[str]
    confidence: float


class CriticalFlag(BaseModel):
    category: Literal["safety", "legal", "environmental"]
    description: str
    evidence: list[EvidenceRef]


class FinalNegotiationOut(BaseModel):
    final_argument: str
    unresolved_concerns: list[str]
    remaining_risks: list[str]
    critical_flags: list[CriticalFlag]
    score_reason: str  # the specific fact from this round that moved (or kept) the score
    score: int  # updated satisfaction 0-100 after this round


class FinalVoteOut(BaseModel):
    vote: Literal["APPROVE", "APPROVE WITH CONDITIONS", "REJECT"]
    conditions: list[str]
    final_score: int
    rationale: str
    confidence: float


class Synthesis(BaseModel):
    recommendation_text: str
    key_conditions: list[str]
    mandatory_requirements: list[str]
    unresolved_objections: list[str]
    environmental_and_safety_risks: list[str]
    human_review_checklist: list[str]
    improved_cost_estimate: str
    improved_timeline_estimate: str


class FeedbackItemAnalysis(BaseModel):
    id: str
    category: FeedbackCategory
    duplicate_of: str  # id of an earlier similar submission, or ""
    route_to: list[AgentName]


class FrequentIssue(BaseModel):
    issue: str
    count: int
    feedback_ids: list[str]


class FeedbackAnalysis(BaseModel):
    items: list[FeedbackItemAnalysis]
    summary: str
    frequent_issues: list[FrequentIssue]
    overall_sentiment: Literal["mostly supportive", "mixed", "mostly opposed", "insufficient data"]
