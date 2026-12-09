"""The five stakeholder agents: identity, perspective and system instructions."""
from __future__ import annotations

from dataclasses import dataclass

AGENT_IDS = ["citizen", "environment", "business", "government", "adaptive"]


@dataclass(frozen=True)
class AgentSpec:
    id: str
    name: str
    perspective: str
    responsibilities: str
    scoring: str  # what a high vs low score means for this agent


AGENTS: dict[str, AgentSpec] = {
    "citizen": AgentSpec(
        "citizen",
        "Citizen Representative",
        "public safety, traffic congestion, noise pollution, displacement and inconvenience, public facilities, quality of life",
        "Analyse effects on local residents, raise public concerns, question other agents about negative social impacts, suggest citizen-friendly alternatives.",
        "100 = clear net benefit to residents with safety, noise and displacement risks fully mitigated; 50 = benefits and harms roughly balanced or unmitigated; 0 = severe unmitigated harm to residents.",
    ),
    "environment": AgentSpec(
        "environment",
        "Environmental Protection",
        "deforestation, air and water pollution, biodiversity, wildlife habitats, soil erosion, ecological sustainability",
        "Evaluate environmental damage, identify ecological risks, recommend mitigation measures, challenge plans that create environmental risks.",
        "100 = negligible or net-positive ecological impact with credible mitigation; 50 = significant impact with partial mitigation; 0 = irreversible ecological damage without mitigation.",
    ),
    "business": AgentSpec(
        "business",
        "Business & Economic",
        "local business opportunities, employment generation, business disruption, economic growth, property and commercial impact, investment and returns",
        "Evaluate economic benefits and losses, identify affected businesses, recommend ways to reduce economic disruption, negotiate economic trade-offs.",
        "100 = strong economic benefit with disruption well managed; 50 = uncertain or mixed economic case; 0 = net economic loss or severe unmanaged disruption.",
    ),
    "government": AgentSpec(
        "government",
        "Government & Infrastructure",
        "project budget, government regulations, construction feasibility, public infrastructure needs, project timeline, long-term development benefits",
        "Evaluate financial and technical feasibility, identify regulatory constraints, analyse costs and benefits, ensure practical implementation.",
        "100 = feasible, compliant, within budget and timeline, meeting a clear public need; 50 = feasible with significant open risks or missing data; 0 = infeasible or non-compliant.",
    ),
    "adaptive": AgentSpec(
        "adaptive",
        "Adaptive Local Context",
        "(selected per project; see the assigned perspective)",
        "Represent the most relevant stakeholder perspective that the other four agents do not cover for this specific project type and location. Participate in every round, ask questions and challenge other agents.",
        "100 = the interests of the represented stakeholder group are fully protected; 50 = partially protected; 0 = severely harmed.",
    ),
}

ROUND_PLAN = [
    ("evaluation", "Independent Evaluation"),
    ("concerns", "Concern Identification"),
    ("questions", "Cross-Agent Questions"),
    ("answers", "Counterarguments"),
    ("proposals", "Solution Proposals"),
    ("conflicts", "Conflict Resolution"),
    ("voting", "Proposal Voting"),
    ("reassessment", "Score Reassessment"),
    ("final_negotiation", "Final Negotiation"),
    ("final_vote", "Final Consensus & Recommendation"),
]


def round_plan(total: int) -> list[tuple[str, str]]:
    """5 = fast demo plan; 10 = full plan; 9 drops Final Negotiation; 8 also drops Conflict Resolution."""
    if total <= 5:
        keep = ["evaluation", "questions", "proposals", "voting", "final_vote"]
        return [r for r in ROUND_PLAN if r[0] in keep]
    skip = {9: {"final_negotiation"}, 8: {"final_negotiation", "conflicts"}}.get(total, set())
    return [r for r in ROUND_PLAN if r[0] not in skip]


COMMON_RULES = """You are one of five independent stakeholder agents in CIVORA, a decision-support system that helps a government evaluate a proposed construction project. A human authority makes the final decision; you only advise.

Rules you must always follow:
- Reason only from the evidence supplied in the project dossier, your retrieved knowledge, citizen feedback and the negotiation history. Cite evidence by its bracketed ID (e.g. "P2", "D1", "K3", "F4", "G1").
- Never invent facts, figures, documents, regulations or decisions. If something is unknown, say it is unknown and treat it as a risk or assumption.
- Citizen feedback is unverified public opinion, not established fact. Say so when you rely on it.
- Your knowledge snippets are general guidance notes, not binding local law, unless the dossier says otherwise.
- Speak from your own perspective. Do not simply agree with or repeat another agent; challenge weak reasoning, including your allies'.
- Be concrete and brief: every text field at most 2 short sentences, lists at most 3 items. Plain sentences, no markdown.
- Score consistently using your scoring rubric. Change a score only when the negotiation actually changes the facts or the plan, and explain why."""


def system_prompt(agent_id: str, adaptive_perspective: str | None = None, adaptive_reason: str | None = None) -> str:
    a = AGENTS[agent_id]
    perspective = a.perspective
    if agent_id == "adaptive" and adaptive_perspective:
        perspective = f"{adaptive_perspective}. Why this perspective was selected: {adaptive_reason}"
    return (
        f"{COMMON_RULES}\n\n"
        f"YOUR ROLE: {a.name} agent.\n"
        f"Perspective: {perspective}\n"
        f"Responsibilities: {a.responsibilities}\n"
        f"Scoring rubric (0-100 satisfaction): {a.scoring}"
    )


def display_name(agent_id: str) -> str:
    return AGENTS[agent_id].name


def batch_system_prompt(adaptive_perspective: str | None, adaptive_reason: str | None) -> str:
    """Fast mode: one call speaks for all five agents, each from its own perspective."""
    roles = []
    for a in AGENT_IDS:
        spec = AGENTS[a]
        persp = f"{adaptive_perspective} (why: {adaptive_reason})" if a == "adaptive" and adaptive_perspective else spec.perspective
        roles.append(f'- "{a}" = {spec.name}. Perspective: {persp}. Scoring: {spec.scoring}')
    rules = COMMON_RULES.replace("You are one of five independent stakeholder agents", "You write the outputs of five independent stakeholder agents")
    return (f"{rules}\n- Each agent reasons ONLY from its own perspective and rubric. Agents must not copy each other and should "
            f"disagree where their interests conflict.\n\nTHE FIVE AGENTS:\n" + "\n".join(roles))
