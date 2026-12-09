"""PDF decision report (ReportLab) and plain-text transcript, built only from stored negotiation data."""
from __future__ import annotations

import io
from datetime import datetime, timezone
from xml.sax.saxutils import escape

from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.shapes import Drawing, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .agents import AGENT_IDS, AGENTS

NAVY = colors.HexColor("#0b1426")
TEAL = colors.HexColor("#0891b2")
AGENT_COLORS = {"citizen": "#f59e0b", "environment": "#10b981", "business": "#8b5cf6", "government": "#3b82f6", "adaptive": "#ec4899"}
REC_LABEL = {"supported": "Supported", "conditional": "Supported with conditions", "not_recommended": "Not recommended"}

ss = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=ss["Heading1"], textColor=NAVY, fontSize=15, spaceBefore=10, spaceAfter=6)
H2 = ParagraphStyle("H2", parent=ss["Heading2"], textColor=TEAL, fontSize=11.5, spaceBefore=8, spaceAfter=4)
BODY = ParagraphStyle("B", parent=ss["BodyText"], fontSize=9, leading=12.5)
SMALL = ParagraphStyle("S", parent=BODY, fontSize=7.8, leading=10.5, textColor=colors.HexColor("#334155"))


def fmt(iso: str | None) -> str:
    return f"{iso[:16].replace('T', ' ')} UTC" if iso else "—"


def P(text: str, style=BODY) -> Paragraph:
    return Paragraph(escape(str(text or "")).replace("\n", "<br/>"), style)


def bullets(items: list[str], empty: str = "None recorded.") -> list:
    return [P(f"• {i}") for i in items] if items else [P(empty, SMALL)]


def table(rows: list[list], widths: list[float], header: bool = True) -> Table:
    data = [[c if isinstance(c, Paragraph) else P(c, SMALL) for c in r] for r in rows]
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")), ("VALIGN", (0, 0), (-1, -1), "TOP")]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0"))]
    t.setStyle(TableStyle(style))
    return t


def score_chart(initial: dict, final: dict) -> Drawing:
    d = Drawing(16 * cm, 6 * cm)
    ch = VerticalBarChart()
    ch.x, ch.y, ch.width, ch.height = 30, 25, 15 * cm - 30, 4.6 * cm
    ch.data = [[initial.get(a, 0) for a in AGENT_IDS], [final.get(a, 0) for a in AGENT_IDS]]
    ch.valueAxis.valueMin, ch.valueAxis.valueMax, ch.valueAxis.valueStep = 0, 100, 20
    ch.categoryAxis.categoryNames = [AGENTS[a].name.split()[0] for a in AGENT_IDS]
    ch.categoryAxis.labels.fontSize = 7
    ch.valueAxis.labels.fontSize = 7
    ch.bars[0].fillColor = colors.HexColor("#94a3b8")
    ch.bars[1].fillColor = TEAL
    d.add(ch)
    d.add(String(32, 6 * cm - 10, "Grey = initial score, teal = final score", fontSize=7, fillColor=colors.HexColor("#475569")))
    return d


def build_pdf(project: dict, n: dict, feedback: list[dict], feedback_summary: dict | None) -> bytes:
    buf = io.BytesIO()
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(colors.HexColor("#64748b"))
        canvas.drawString(2 * cm, 1.2 * cm, f"CIVORA decision-support report · {project['name']} · generated {generated}")
        canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"Page {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=2 * cm, bottomMargin=2 * cm,
                            title=f"CIVORA report — {project['name']}")
    W = A4[0] - 4 * cm
    s: list = []
    rounds = n["rounds"]
    initial = rounds[0]["scores"] if rounds else {}
    final = rounds[-1]["scores"] if rounds else {}
    syn = n.get("synthesis") or {}

    # Cover
    s += [Spacer(1, 4 * cm), P("CIVORA", ParagraphStyle("c", fontSize=34, textColor=NAVY, leading=40, fontName="Helvetica-Bold")),
          P("Where Perspectives Become Better Decisions.", ParagraphStyle("t", fontSize=11, textColor=TEAL)),
          Spacer(1, 1.5 * cm), P("Multi-Agent Decision-Support Report", ParagraphStyle("r", fontSize=16, textColor=NAVY, leading=20)),
          Spacer(1, 0.4 * cm), P(project["name"], ParagraphStyle("n", fontSize=20, leading=24, fontName="Helvetica-Bold")),
          P(f"{project['type']} · {project['location']}", BODY), Spacer(1, 1 * cm),
          table([["Recommendation", REC_LABEL.get(n.get("recommendation"), "—")], ["Negotiation ID", n["id"]], ["Model", n["model"]],
                 ["Rounds", str(len(rounds))], ["Started", fmt(n["createdAt"])], ["Completed", fmt(n.get("finishedAt"))], ["Report generated", generated]],
                [5 * cm, W - 5 * cm], header=False),
          Spacer(1, 1.5 * cm),
          P("This report supports decision-making. It is not a legal authorisation. The human decision-maker has final authority. "
            "Agents are prompted language models grounded with retrieved documents (RAG); they are not fine-tuned models.", SMALL),
          PageBreak()]

    sec = iter(range(1, 30))
    def H(t: str):
        s.append(P(f"{next(sec)}. {t}", H1))

    H("CIVORA project summary")
    s += [P(syn.get("recommendation_text", ""))]
    H("Project information and location")
    s += [table([[k, project.get(f) or "UNKNOWN (not provided)"] for k, f in [("Location", "location"), ("Construction type", "type")]], [4.5 * cm, W - 4.5 * cm], header=False)]
    loc = n.get("location") or {}
    s += [Spacer(1, 4), P(f"Location data: {loc.get('display_name') or loc.get('note') or 'not available'}", SMALL)]
    if loc.get("features"):
        s += [P("; ".join(f"{k}: {', '.join(v)}" for k, v in loc["features"].items()) + f" ({loc.get('note')})", SMALL)]
    H("Construction type and description")
    s += [P(f"Type: {project['type']}"), P(f"Description: {project['description']}")]
    H("Data sources and assumptions")
    s += [P("Uploaded documents:", H2)] + bullets([f"{d['filename']} — {d['status']}" for d in project.get("documents", [])], "No documents uploaded.")
    s += [P("Missing information:", H2)] + bullets(n.get("missingInformation", []))
    s += [P("Assumptions:", H2)] + bullets(n.get("assumptions", []))
    H("Citizen feedback summary")
    s += [P(f"{len(feedback)} submissions. Citizen feedback is unverified public opinion, not established fact. Personal details are omitted.", SMALL)]
    if feedback_summary:
        s += [P(feedback_summary.get("summary", "")), P(f"Overall sentiment: {feedback_summary.get('overall_sentiment', '—')}", SMALL)]
        s += bullets([f"{i['issue']} ({i['count']})" for i in feedback_summary.get("frequent_issues", [])], "")
    H("Five stakeholder agent profiles")
    rows = [["Agent", "Perspective"]]
    for a in AGENT_IDS:
        persp = AGENTS[a].perspective if a != "adaptive" else f"{n.get('adaptivePerspective')} — {n.get('adaptiveReason')}"
        rows.append([AGENTS[a].name, persp])
    s += [table(rows, [4.5 * cm, W - 4.5 * cm])]
    H("Individual initial assessments")
    if rounds:
        s += [table([["Agent", "Score", "Assessment"]] + [[AGENTS[m["agent"]].name, str(m.get("score") or ""), m["text"]] for m in rounds[0]["messages"]],
                    [3.5 * cm, 1.3 * cm, W - 4.8 * cm])]
    H("Complete negotiation transcript")
    for r in rounds:
        s.append(P(f"Round {r['n']}: {r['title']}{' (confirmation round)' if r['mode'] == 'confirmation' else ''} — {r['startedAt'][:19]}", H2))
        s.append(P(r["summary"], SMALL))
        for m in r["messages"]:
            to = f" → {AGENTS[m['to']].name}" if m.get("to") else ""
            ev = f"<br/><font color='#64748b' size='7'>Evidence: {escape(m['evidence'])}</font>" if m.get("evidence") else ""
            s.append(Paragraph(f"<font color='{AGENT_COLORS[m['agent']]}'><b>{escape(AGENTS[m['agent']].name)}{escape(to)}</b></font> "
                               f"({m['kind']}): {escape(m['text'])}{ev}", BODY))
    H("Agent questions and counterarguments")
    qa = [m for r in rounds if r["key"] in ("questions", "answers") for m in r["messages"]]
    s += bullets([f"{AGENTS[m['agent']].name}{' → ' + AGENTS[m['to']].name if m.get('to') else ''}: {m['text']}" for m in qa])
    H("Suggested improvements")
    s += bullets([f"{p['id']} ({AGENTS[p['by']].name}): {p['text']}" for p in n["proposals"]])
    H("Accepted compromises")
    s += bullets([f"{p['id']}: {p['text']} — {p['reason']}" for p in n["proposals"] if p["status"] == "accepted"])
    H("Rejected proposals and reasons")
    s += bullets([f"{p['id']}: {p['text']} — {p['reason']}" for p in n["proposals"] if p["status"] == "rejected"])
    H("Initial versus final scores")
    s += [score_chart(initial, final),
          table([["Agent", "Initial", "Final", "Change", "Remaining concerns"]] +
                [[AGENTS[a].name, str(initial.get(a, "—")), str(final.get(a, "—")), f"{final.get(a, 0) - initial.get(a, 0):+d}", n["remainingConcerns"].get(a, "")] for a in AGENT_IDS],
                [3.6 * cm, 1.4 * cm, 1.4 * cm, 1.4 * cm, W - 7.8 * cm])]
    H("Final voting results")
    t = n.get("tally") or {}
    s += [P(f"Approve: {t.get('APPROVE', 0)} · Approve with conditions: {t.get('APPROVE WITH CONDITIONS', 0)} · Reject: {t.get('REJECT', 0)}")]
    det = n.get("finalVoteDetails", {})
    s += [table([["Agent", "Vote", "Conditions / rationale"]] +
                [[AGENTS[a].name, det.get(a, {}).get("vote", "—"), "; ".join(det.get(a, {}).get("conditions", [])) or det.get(a, {}).get("rationale", "")] for a in AGENT_IDS],
                [3.6 * cm, 3.4 * cm, W - 7 * cm])]
    H("Majority recommendation")
    s += [P(f"{REC_LABEL.get(n.get('recommendation'), '—')} (majority vote used as decision support, not as legal authorisation).")]
    H("Unresolved concerns")
    s += bullets(n.get("unresolved", []))
    H("Environmental and safety risks")
    s += bullets(syn.get("environmental_and_safety_risks", []))
    s += [P("Mandatory requirements (cannot be overridden by majority vote):", H2)] + bullets(n.get("mandatory", []))
    H("Final AI recommendation")
    s += [P(syn.get("recommendation_text", ""))] + [P("Key conditions:", H2)] + bullets(syn.get("key_conditions", []))
    H("Human review checklist")
    s += [P(f"[  ]  {c}") for c in syn.get("human_review_checklist", [])] or [P("—")]
    s += [P("The accountable human authority makes the final decision.", SMALL)]
    H("Supporting evidence and references")
    refs = sorted({(e["id"], e["label"]) for r in rounds for m in r["messages"] for e in m.get("evidenceRefs", [])}, key=lambda x: x[1])
    s += bullets([f"{label} [{eid}]" for eid, label in refs], "No evidence references were cited.")

    doc.build(s, onFirstPage=lambda c, d: None, onLaterPages=footer)
    return buf.getvalue()


def build_transcript(project: dict, n: dict) -> str:
    lines = ["CIVORA NEGOTIATION TRANSCRIPT", f"Project: {project['name']} ({project['type']})", f"Location: {project['location']}",
             f"Negotiation: {n['id']} · model {n['model']} · started {n['createdAt']} · finished {n.get('finishedAt') or '-'}",
             f"Adaptive perspective: {n.get('adaptivePerspective')} — {n.get('adaptiveReason')}", ""]
    for r in n["rounds"]:
        lines.append(f"=== Round {r['n']}: {r['title']}{' (confirmation round)' if r['mode'] == 'confirmation' else ''} [{r['startedAt']}] ===")
        lines.append(r["summary"])
        for m in r["messages"]:
            to = f" -> {AGENTS[m['to']].name}" if m.get("to") else ""
            lines.append(f"[{AGENTS[m['agent']].name}{to}] ({m['kind']}) {m['text']}")
            if m.get("evidence"):
                lines.append(f"    Evidence: {m['evidence']}")
        lines.append("Scores: " + ", ".join(f"{AGENTS[a].name} {r['scores'].get(a, '-')}" for a in AGENT_IDS))
        lines.append("")
    lines += [f"FINAL RECOMMENDATION: {REC_LABEL.get(n.get('recommendation'), '-')}", "Human decision-makers retain final authority."]
    return "\n".join(lines)
