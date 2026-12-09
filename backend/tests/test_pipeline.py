"""End-to-end pipeline test with a deterministic FAKE LLM (test-only; never used by the app).

It checks the orchestration: every round runs, uses the previous rounds' outputs, persists
messages/proposals/votes/scores, drops unknown evidence references, and produces the report.
"""
import io
import os
import re
import tempfile
import time

os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/test.db".replace("\\", "/")
os.environ["CIVORA_ENABLE_OSM"] = "false"
os.environ["CIVORA_FAST"] = "false"
os.environ["CIVORA_UPLOAD_DIR"] = tempfile.mkdtemp()

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.llm_schemas import (  # noqa: E402
    AnswersOut, Assessment, ConcernsOut, ConflictsOut, ContextAnalysis, FeedbackAnalysis, FinalNegotiationOut,
    FinalVoteOut, ProposalsOut, QuestionsOut, ReassessOut, Synthesis, VotingOut,
)

ROLE = {"Citizen Representative": "citizen", "Environmental Protection": "environment", "Business & Economic": "business",
        "Government & Infrastructure": "government", "Adaptive Local Context": "adaptive"}
ORDER = ["citizen", "environment", "business", "government", "adaptive"]


def rs(agent, round_name):
    """Per-round re-score for the fake LLM: varies by agent and round."""
    step = ["ConcernsOut", "QuestionsOut", "AnswersOut", "ProposalsOut", "ConflictsOut", "VotingOut", "FinalNegotiationOut"].index(round_name)
    return {"score_reason": f"{agent} after {round_name}", "score": 40 + ORDER.index(agent) * 10 + step}


class FakeLLM:
    model = "fake-test-model"

    def __init__(self):
        self.calls: list[tuple[str, str]] = []

    async def structured(self, system, context, user, schema):
        if schema.__name__.startswith("AllAgents"):  # fast mode: answer per agent
            keys = list(schema.model_fields)
            inner = schema.model_fields[keys[0]].annotation
            names = {v: k for k, v in ROLE.items()}
            out = {}
            for a in keys:
                part = user.split(f'key "{a}"', 1)[1].split("### Output for key", 1)[0] if f'key "{a}"' in user else user
                out[a] = await self.structured(f"YOUR ROLE: {names[a]} agent.", context, part, inner)
            return schema(**out)
        m = re.search(r"YOUR ROLE: (.+?) agent\.", system)
        agent = ROLE.get(m.group(1)) if m else None
        self.calls.append((schema.__name__, agent or "-"))
        ev = [{"id": "I1", "note": "project name"}, {"id": "Z99", "note": "invented reference"}]
        nxt = ORDER[(ORDER.index(agent) + 1) % 5] if agent else "citizen"
        if schema.__name__ == "RescoreFix":
            return schema(score_reason=f"{agent} reconsidered", score=33)
        if schema is ContextAnalysis:
            return ContextAnalysis(adaptive_perspective="Water Resources & Aquatic Ecosystem", adaptive_reason="River crossing (I3).",
                                   adaptive_focus=["fish breeding"], site_sensitivities=["river"], missing_information=["geotechnical survey"],
                                   assumptions=["traffic survey accurate"])
        if schema is FeedbackAnalysis:
            ids = re.findall(r"id=(\w+)", user)
            return FeedbackAnalysis(items=[{"id": i, "category": "Public safety", "duplicate_of": "", "route_to": ["citizen", "adaptive"]} for i in ids],
                                    summary="Residents worry about school safety.", frequent_issues=[{"issue": "School safety", "count": len(ids), "feedback_ids": ids}],
                                    overall_sentiment="mixed")
        if schema is Assessment:
            return Assessment(score=40 + ORDER.index(agent) * 10, summary=f"{agent} initial view", key_points=["k"], evidence=ev, confidence=0.7)
        if schema is ConcernsOut:
            return ConcernsOut(**rs(agent, "ConcernsOut"), concerns=[{"title": f"{agent} concern", "detail": "d", "severity": "high", "evidence": ev}])
        if schema is QuestionsOut:
            return QuestionsOut(**rs(agent, "QuestionsOut"), questions=[{"to": nxt, "question": f"{agent} asks {nxt}"}, {"to": agent, "question": "self question (must be dropped)"}])
        if schema is AnswersOut:
            qids = re.findall(r"(Q\d+) from", user)
            return AnswersOut(**rs(agent, "AnswersOut"), answers=[{"question_id": q, "answer": f"{agent} answers {q}", "evidence": ev} for q in qids], counterargument="I disagree.")
        if schema is ProposalsOut:
            return ProposalsOut(**rs(agent, "ProposalsOut"), proposals=[{"title": f"{agent} fix", "description": "do x", "expected_impact": "less harm"}])
        if schema is ConflictsOut:
            own = re.search(r"Your own proposals: (P\d+)", user)
            return ConflictsOut(**rs(agent, "ConflictsOut"), position="ok", compromises=[{"proposal_codes": ["P1", "P2"], "conflict": "c", "compromise": "m"}],
                                revisions_to_own_proposals=[{"proposal_code": own.group(1), "revised_description": f"revised by {agent}"}] if own else [])
        if schema is VotingOut:
            codes = re.findall(r"^(P\d+) \(by", user, re.M)
            # Everyone rejects P4; others accepted.
            return VotingOut(**rs(agent, "VotingOut"), votes=[{"proposal_code": c, "vote": "REJECT" if c == "P4" else "ACCEPT", "reason": "r"} for c in codes])
        if schema is ReassessOut:
            return ReassessOut(score=70, reason="better", remaining_concerns=["monitoring"], confidence=0.8)
        if schema is FinalNegotiationOut:
            flags = [{"category": "environmental", "description": "EIA clearance needed", "evidence": ev}] if agent == "environment" else []
            return FinalNegotiationOut(**rs(agent, "FinalNegotiationOut"), final_argument="final", unresolved_concerns=["silt plan"], remaining_risks=["delay"], critical_flags=flags)
        if schema is FinalVoteOut:
            vote = "APPROVE" if agent in ("business", "government") else "APPROVE WITH CONDITIONS"
            return FinalVoteOut(vote=vote, conditions=["c1"] if vote != "APPROVE" else [], final_score=72, rationale="because", confidence=0.8)
        if schema is Synthesis:
            return Synthesis(recommendation_text="Supported with conditions.", key_conditions=["c1"], mandatory_requirements=["EIA"],
                             unresolved_objections=["silt plan"], environmental_and_safety_risks=["river"], human_review_checklist=["verify"],
                             improved_cost_estimate="not estimated", improved_timeline_estimate="not estimated")
        raise AssertionError(schema)


@pytest.fixture(scope="module")
def client():
    main.llm_factory = FakeLLM
    with TestClient(main.app) as c:
        yield c


def make_pdf() -> bytes:
    import pymupdf as fitz
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Detailed project report. Pier foundations require a geotechnical survey near the river.")
    data = doc.tobytes()
    doc.close()
    return data


def make_docx() -> bytes:
    import docx
    d = docx.Document()
    d.add_paragraph("Traffic study: 18,000 vehicles per day on the old bridge.")
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def wait_for(client, nid, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        n = client.get(f"/negotiations/{nid}").json()
        if n["status"] in ("completed", "failed"):
            return n
        time.sleep(0.1)
    raise AssertionError("negotiation did not finish")


def test_full_pipeline(client):
    assert client.get("/health").json()["status"] == "ok"
    kb = client.get("/kb").json()
    assert all(kb[a] for a in ORDER), "seed knowledge loaded for every agent"

    p = client.post("/projects", json={"name": "Test Bridge", "type": "Bridge / Flyover", "location": "Test City river",
                                       "description": "A bridge near a school across a river.", "budget": "₹100 crore"}).json()
    pid = p["id"]
    up = client.post(f"/projects/{pid}/documents", files=[
        ("files", ("dpr.pdf", make_pdf(), "application/pdf")),
        ("files", ("traffic.docx", make_docx(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")),
        ("files", ("survey.csv", b"hour,vehicles\n8,1200\n9,1500\n", "text/csv")),
        ("files", ("map.png", b"\x89PNG\r\n", "image/png")),
    ]).json()
    assert [d["kind"] for d in up] == ["pdf", "docx", "csv", "image"]
    assert up[0]["chars"] > 20 and up[1]["chars"] > 10 and up[2]["chars"] > 10
    assert client.post(f"/projects/{pid}/documents", files=[("files", ("x.exe", b"MZ", "application/octet-stream"))]).status_code == 400

    f1 = client.post("/feedback", data={"project_id": pid, "locality": "North", "category": "Public safety", "name": "Asha Kumar",
                                        "description": "No safe crossing for school children. Call me on +91 98765 43210 or asha@example.com"}).json()
    assert f1["name"] == "Asha K." and "98765" not in f1["description"] and "example.com" not in f1["description"]
    f2 = client.post("/feedback", data={"project_id": pid, "locality": "North", "category": "Public safety",
                                        "description": "There is no safe crossing for school children near the road."}).json()
    assert f2["duplicateOf"] == f1["id"], "local duplicate detection"

    r = client.post(f"/projects/{pid}/negotiations", json={"rounds": 10})
    assert r.status_code == 201, r.text
    n = wait_for(client, r.json()["id"])
    assert n["status"] == "completed", n["error"]
    assert [x["n"] for x in n["rounds"]] == list(range(1, 11))
    assert n["adaptivePerspective"].startswith("Water")

    r1 = n["rounds"][0]
    assert r1["scores"] == {"citizen": 40, "environment": 50, "business": 60, "government": 70, "adaptive": 80}
    assert all(e["id"] != "Z99" for m in r1["messages"] for e in m["evidenceRefs"]), "invented evidence dropped"
    assert any(e["id"] == "I1" for m in r1["messages"] for e in m["evidenceRefs"])

    qs = [m for m in n["rounds"][2]["messages"] if m["kind"] == "question"]
    assert len(qs) == 5 and all(m["to"] != m["agent"] for m in qs), "self-questions dropped"
    answers = [m for m in n["rounds"][3]["messages"] if m["kind"] == "answer" and m["to"]]
    assert len(answers) == 5, "each question answered by its addressee"

    props = {p["id"]: p for p in n["proposals"]}
    assert len(props) == 5 and props["P4"]["status"] == "rejected" and props["P1"]["status"] == "accepted"
    assert "revised by" in props["P1"]["text"], "author revision applied before voting"
    assert n["rounds"][7]["scores"]["citizen"] == 70
    assert n["finalVotes"]["business"] == "APPROVE" and n["tally"]["APPROVE WITH CONDITIONS"] == 3
    assert n["recommendation"] == "conditional"
    assert any("EIA" in x for x in n["mandatory"]), "critical flags surfaced as mandatory"

    fbl = client.get(f"/projects/{pid}/feedback").json()
    assert all(f["aiCategory"] == "Public safety" and "adaptive" in f["routedTo"] for f in fbl)
    assert client.get(f"/projects/{pid}/feedback/summary").json()["summary"]

    pdf = client.get(f"/negotiations/{n['id']}/report.pdf")
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF" and len(pdf.content) > 5000
    txt = client.get(f"/negotiations/{n['id']}/transcript.txt").text
    assert "Round 10" in txt and "P4" in txt

    stats = client.get("/stats").json()
    assert stats["analysed"] == 1 and stats["conditional"] == 1
    assert client.get(f"/projects/{pid}").json()["recommendation"] == "conditional"

    alt = client.post(f"/projects/{pid}/alternatives", json={"description": "A 2-lane bridge with a bus lane."}).json()
    assert alt["parentId"] == pid and alt["budget"] == "₹100 crore"
    assert len(client.get(f"/projects/{alt['id']}/feedback").json()) == 2, "alternative shares parent feedback"


def test_eight_rounds(client):
    pid = client.post("/projects", json={"name": "Road", "type": "Road / Highway", "location": "X", "description": "A road."}).json()["id"]
    n = wait_for(client, client.post(f"/projects/{pid}/negotiations", json={"rounds": 8}).json()["id"])
    assert n["status"] == "completed", n["error"]
    assert [r["key"] for r in n["rounds"]] == ["evaluation", "concerns", "questions", "answers", "proposals", "voting", "reassessment", "final_vote"]


def test_validation(client):
    assert client.post("/projects", json={"name": "x", "type": "Spaceport", "location": "y", "description": "z"}).status_code == 400
    assert client.post("/projects/nope/negotiations", json={"rounds": 10}).status_code == 404
    pid = client.post("/projects", json={"name": "x", "type": "Other", "location": "y", "description": "z"}).json()["id"]
    assert client.post(f"/projects/{pid}/negotiations", json={"rounds": 7}).status_code == 422
    assert client.post("/feedback", data={"project_id": pid, "locality": "a", "category": "Weather", "description": "d"}).status_code == 400


def test_fast_mode(client):
    from app import config
    config.FAST_MODE = True
    try:
        pid = client.post("/projects", json={"name": "Fast", "type": "Bridge / Flyover", "location": "X", "description": "A bridge."}).json()["id"]
        n = wait_for(client, client.post(f"/projects/{pid}/negotiations", json={"rounds": 10}).json()["id"])
        assert n["status"] == "completed", n["error"]
        assert len(n["rounds"]) == 10 and n["recommendation"] == "conditional"
        assert n["rounds"][0]["scores"]["adaptive"] == 80
    finally:
        config.FAST_MODE = False


def test_five_rounds(client):
    pid = client.post("/projects", json={"name": "Five", "type": "Road / Highway", "location": "X", "description": "A road."}).json()["id"]
    n = wait_for(client, client.post(f"/projects/{pid}/negotiations", json={}).json()["id"])
    assert n["status"] == "completed", n["error"]
    assert [r["key"] for r in n["rounds"]] == ["evaluation", "questions", "proposals", "voting", "final_vote"]
    assert n["recommendation"] == "conditional"
    # Every round carries its own scores from that round's re-score, not a copy of round 1.
    assert [r["scores"]["citizen"] for r in n["rounds"]] == [40, 41, 43, 45, 72]
    assert [r["scores"]["environment"] for r in n["rounds"]][:4] == [50, 51, 53, 55]
    upd = [m for m in n["rounds"][1]["messages"] if m["kind"] == "score"]
    assert len(upd) == 5 and upd[0]["text"].startswith("Score 40 → 41: ")



def test_unchanged_score_is_followed_up(client):
    """An agent that keeps its score gets one quick follow-up so every round has its own score."""
    class StuckLLM(FakeLLM):
        async def structured(self, system, context, user, schema):
            r = await super().structured(system, context, user, schema)
            if schema is QuestionsOut:
                r.score = 40 + ORDER.index(ROLE[re.search(r"YOUR ROLE: (.+?) agent\.", system).group(1)]) * 10  # same as round 1
            return r
    main.llm_factory = StuckLLM
    try:
        pid = client.post("/projects", json={"name": "Stuck", "type": "Other", "location": "X", "description": "y"}).json()["id"]
        n = wait_for(client, client.post(f"/projects/{pid}/negotiations", json={}).json()["id"])
        assert n["status"] == "completed", n["error"]
        assert n["rounds"][1]["scores"]["citizen"] == 33 and n["rounds"][0]["scores"]["citizen"] == 40
    finally:
        main.llm_factory = FakeLLM
