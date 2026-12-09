"""CIVORA API."""
from __future__ import annotations

import asyncio
import logging
import shutil
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Callable, Literal

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import feedback as fb
from . import geo
from .agents import AGENT_IDS, AGENTS
from .config import CORS_ORIGINS, EFFORT, ENABLE_OSM, MODEL, UPLOAD_DIR, llm_configured
from .db import Document, Feedback, FeedbackSummary, KBChunk, KBDocument, Negotiation, Project, SessionLocal, init_db
from .documents import extract, kind_of
from .engine import RUNS, get_run, start_negotiation
from .llm import LLM, LLMError, current_model, default_llm
from .rag import add_kb_document, seed_knowledge
from .report import build_pdf, build_transcript
from .serialize import latest_negotiation, negotiation_dict, project_dict

logging.basicConfig(level=logging.INFO)

CONSTRUCTION_TYPES = ["Road / Highway", "Bridge / Flyover", "Dam / Reservoir", "Metro / Railway", "Residential / Commercial Building",
                      "Industrial Development", "Smart City Infrastructure", "Other"]
FEEDBACK_CATEGORIES = ["Traffic", "Environment", "Public safety", "Noise", "Business impact", "Accessibility", "Displacement", "Other"]
MAX_UPLOAD = 25 * 1024 * 1024

# Overridable in tests.
llm_factory: Callable[[], LLM] = default_llm


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    with SessionLocal() as db:
        seed_knowledge(db)
        # Runs cannot survive a restart: mark them failed so the audit trail stays honest.
        for n in db.scalars(select(Negotiation).where(Negotiation.status.in_(["queued", "running", "paused"]))):
            n.status, n.error = "failed", "Interrupted by a server restart. Start a new negotiation."
        db.commit()
    yield


app = FastAPI(title="CIVORA API", version="0.1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_project(db: Session, project_id: str) -> Project:
    p = db.get(Project, project_id)
    if not p:
        raise HTTPException(404, "Project not found")
    return p


def require_llm() -> LLM:
    if llm_factory is default_llm and not llm_configured():
        raise HTTPException(503, "No LLM API key configured. Set GROQ_API_KEY in backend/.env and restart the backend.")
    return llm_factory()


async def save_upload(file: UploadFile, folder: Path) -> tuple[Path, str]:
    kind = kind_of(file.filename or "")
    if not kind:
        raise HTTPException(400, f"Unsupported file type: {file.filename}. Allowed: PDF, DOCX, CSV, TXT, PNG, JPG, WEBP.")
    folder.mkdir(parents=True, exist_ok=True)
    safe = Path(file.filename).name.replace("..", "_")
    dest = folder / safe
    size = 0
    with dest.open("wb") as out:
        while chunk := await file.read(1024 * 1024):
            size += len(chunk)
            if size > MAX_UPLOAD:
                out.close()
                dest.unlink(missing_ok=True)
                raise HTTPException(413, f"{file.filename} is larger than 25 MB.")
            out.write(chunk)
    return dest, kind


# ----------------------------------------------------------------------------- meta
@app.get("/health")
def health():
    return {"status": "ok", "llmConfigured": llm_configured() or llm_factory is not default_llm, "model": current_model(), "effort": EFFORT, "osm": ENABLE_OSM}


@app.get("/meta")
def meta():
    return {"constructionTypes": CONSTRUCTION_TYPES, "feedbackCategories": FEEDBACK_CATEGORIES,
            "agents": [{"id": a, "name": AGENTS[a].name, "perspective": AGENTS[a].perspective, "scoring": AGENTS[a].scoring} for a in AGENT_IDS]}


@app.get("/stats")
def stats(db: Session = Depends(get_db)):
    projects = list(db.scalars(select(Project)))
    recs = {"supported": 0, "conditional": 0, "not_recommended": 0}
    finals = []
    recent = []
    for p in projects:
        n = latest_negotiation(db, p.id)
        if n and n.status == "completed" and n.outcome:
            recs[n.outcome["recommendation"]] += 1
            if n.rounds:
                finals += list(n.rounds[-1].scores.values())
        if n:
            recent.append({"negotiationId": n.id, "projectId": p.id, "projectName": p.name, "status": n.status,
                           "recommendation": (n.outcome or {}).get("recommendation"), "createdAt": n.created_at.isoformat()})
    recent.sort(key=lambda r: r["createdAt"], reverse=True)
    return {"totalProjects": len(projects), "analysed": sum(recs.values()), **recs,
            "averageSatisfaction": round(sum(finals) / len(finals)) if finals else None, "recent": recent[:8]}


# ----------------------------------------------------------------------------- projects
class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=300)
    type: str
    location: str = Field(min_length=1)
    description: str = Field(min_length=1)
    objectives: str = ""
    budget: str = ""
    duration: str = ""
    area: str = ""
    affected: str = ""
    environment: str = ""


async def _geo_task(project_id: str, location: str):
    result = await geo.lookup(location)
    with SessionLocal() as db:
        p = db.get(Project, project_id)
        if p:
            p.geo = result
            db.commit()


@app.get("/projects")
def list_projects(db: Session = Depends(get_db)):
    return [project_dict(db, p) for p in db.scalars(select(Project).order_by(Project.created_at.desc()))]


@app.post("/projects", status_code=201)
async def create_project(body: ProjectIn, db: Session = Depends(get_db)):
    if body.type not in CONSTRUCTION_TYPES:
        raise HTTPException(400, f"type must be one of {CONSTRUCTION_TYPES}")
    p = Project(**body.model_dump())
    db.add(p)
    db.commit()
    asyncio.create_task(_geo_task(p.id, p.location))
    return project_dict(db, p)


@app.get("/projects/{project_id}")
def read_project(project_id: str, db: Session = Depends(get_db)):
    return project_dict(db, get_project(db, project_id))


@app.delete("/projects/{project_id}", status_code=204)
def delete_project(project_id: str, db: Session = Depends(get_db)):
    p = get_project(db, project_id)
    if any(n.status in ("running", "paused", "queued") for n in p.negotiations):
        raise HTTPException(409, "A negotiation is still running for this project.")
    for child in db.scalars(select(Project).where(Project.parent_id == p.id)):
        child.parent_id = None
    db.query(FeedbackSummary).filter(FeedbackSummary.project_id == p.id).delete()
    db.delete(p)
    db.commit()
    shutil.rmtree(UPLOAD_DIR / project_id, ignore_errors=True)


@app.post("/projects/{project_id}/geo")
async def refresh_geo(project_id: str, db: Session = Depends(get_db)):
    p = get_project(db, project_id)
    p.geo = await geo.lookup(p.location)
    db.commit()
    return p.geo


@app.post("/projects/{project_id}/documents")
async def upload_documents(project_id: str, files: list[UploadFile] = File(...), db: Session = Depends(get_db)):
    p = get_project(db, project_id)
    out = []
    for f in files:
        path, kind = await save_upload(f, UPLOAD_DIR / project_id)
        text, status = await asyncio.to_thread(extract, path, kind)
        d = Document(project_id=p.id, filename=path.name, path=str(path), kind=kind, text=text, status=status)
        db.add(d)
        out.append(d)
    db.commit()
    return [{"id": d.id, "filename": d.filename, "kind": d.kind, "status": d.status, "chars": len(d.text)} for d in out]


class AlternativeIn(BaseModel):
    name: str | None = None
    description: str = Field(min_length=1)
    objectives: str | None = None
    budget: str | None = None
    duration: str | None = None
    area: str | None = None
    affected: str | None = None
    environment: str | None = None


@app.post("/projects/{project_id}/alternatives", status_code=201)
def create_alternative(project_id: str, body: AlternativeIn, db: Session = Depends(get_db)):
    """A modified proposal. It shares the parent's documents and citizen feedback."""
    parent = get_project(db, project_id)
    fields = {k: getattr(parent, k) for k in ("type", "location", "objectives", "budget", "duration", "area", "affected", "environment")}
    fields.update({k: v for k, v in body.model_dump().items() if v is not None and k != "name"})
    alt = Project(parent_id=parent.id, name=body.name or f"{parent.name} — alternative", geo=parent.geo, **fields)
    db.add(alt)
    db.commit()
    return project_dict(db, alt)


@app.get("/projects/{project_id}/alternatives")
def list_alternatives(project_id: str, db: Session = Depends(get_db)):
    return [project_dict(db, p) for p in db.scalars(select(Project).where(Project.parent_id == project_id).order_by(Project.created_at.desc()))]


# ----------------------------------------------------------------------------- citizen feedback
@app.get("/projects/{project_id}/feedback")
def list_feedback(project_id: str, db: Session = Depends(get_db)):
    p = get_project(db, project_id)
    return [fb.public_dict(f) for f in reversed(fb.project_feedback(db, p))]


@app.post("/feedback", status_code=201)
async def submit_feedback(
    project_id: str = Form(...), locality: str = Form(...), category: str = Form(...), description: str = Form(...),
    suggestions: str = Form(""), name: str = Form(""), file: UploadFile | None = File(None), db: Session = Depends(get_db),
):
    p = get_project(db, project_id)
    if category not in FEEDBACK_CATEGORIES:
        raise HTTPException(400, f"category must be one of {FEEDBACK_CATEGORIES}")
    if not description.strip() or not locality.strip():
        raise HTTPException(400, "Locality and description are required.")
    attachment = None
    if file and file.filename:
        path, _ = await save_upload(file, UPLOAD_DIR / p.id / "feedback")
        attachment = path.name
    f = Feedback(project_id=p.id, name=name.strip() or None, locality=locality.strip(), category=category,
                 description=description.strip(), suggestions=suggestions.strip(), attachment=attachment)
    db.add(f)
    db.commit()
    f.duplicate_of = fb.local_duplicate(db, f)
    db.commit()
    return fb.public_dict(f)


@app.get("/projects/{project_id}/feedback/summary")
def feedback_summary(project_id: str, db: Session = Depends(get_db)):
    get_project(db, project_id)
    row = db.get(FeedbackSummary, project_id)
    return row.data | {"createdAt": row.created_at.isoformat()} if row else None


@app.post("/projects/{project_id}/feedback/analyze")
async def analyze_feedback(project_id: str, db: Session = Depends(get_db), llm: LLM = Depends(require_llm)):
    p = get_project(db, project_id)
    try:
        return await fb.analyse(db, p, llm)
    except LLMError as e:
        raise HTTPException(502, str(e)) from e


# ----------------------------------------------------------------------------- negotiations
class NegotiationIn(BaseModel):
    rounds: Literal[5, 8, 9, 10] = 5


@app.post("/projects/{project_id}/negotiations", status_code=201)
async def create_negotiation(project_id: str, body: NegotiationIn, db: Session = Depends(get_db), llm: LLM = Depends(require_llm)):
    p = get_project(db, project_id)
    if any(n.status in ("running", "paused", "queued") for n in p.negotiations):
        raise HTTPException(409, "A negotiation is already running for this project.")
    n = Negotiation(project_id=p.id, total_rounds=body.rounds, model=getattr(llm, "model", current_model()))
    db.add(n)
    db.commit()
    start_negotiation(n.id, llm)
    return negotiation_dict(n)


@app.get("/projects/{project_id}/negotiations/latest")
def latest(project_id: str, db: Session = Depends(get_db)):
    get_project(db, project_id)
    n = latest_negotiation(db, project_id)
    return negotiation_dict(n) if n else None


@app.get("/negotiations/{negotiation_id}")
def read_negotiation(negotiation_id: str, db: Session = Depends(get_db)):
    n = db.get(Negotiation, negotiation_id)
    if not n:
        raise HTTPException(404, "Negotiation not found")
    return negotiation_dict(n)


@app.post("/negotiations/{negotiation_id}/pause")
def pause(negotiation_id: str, db: Session = Depends(get_db)):
    n = db.get(Negotiation, negotiation_id)
    if not n or negotiation_id not in RUNS or n.status not in ("running", "queued"):
        raise HTTPException(409, "Negotiation is not running.")
    RUNS[negotiation_id].resume.clear()
    return {"status": "pausing", "note": "The negotiation pauses after the current round finishes."}


@app.post("/negotiations/{negotiation_id}/resume")
def resume(negotiation_id: str):
    if negotiation_id not in RUNS:
        raise HTTPException(409, "Negotiation is not active.")
    RUNS[negotiation_id].resume.set()
    return {"status": "running"}


@app.websocket("/ws/negotiations/{negotiation_id}")
async def negotiation_ws(ws: WebSocket, negotiation_id: str):
    await ws.accept()
    run = get_run(negotiation_id)
    q: asyncio.Queue = asyncio.Queue()
    run.subscribers.add(q)
    try:
        await ws.send_json({"type": "hello", "negotiationId": negotiation_id})
        while True:
            event = await q.get()
            await ws.send_json(event)
    except WebSocketDisconnect:
        pass
    finally:
        run.subscribers.discard(q)


def _report_inputs(db: Session, negotiation_id: str):
    n = db.get(Negotiation, negotiation_id)
    if not n:
        raise HTTPException(404, "Negotiation not found")
    if n.status != "completed":
        raise HTTPException(409, "The report is available after the negotiation completes.")
    p = n.project
    summary = db.get(FeedbackSummary, p.id)
    return project_dict(db, p), negotiation_dict(n), [fb.public_dict(f) for f in fb.project_feedback(db, p)], summary.data if summary else None


@app.get("/negotiations/{negotiation_id}/report.pdf")
async def report_pdf(negotiation_id: str, db: Session = Depends(get_db)):
    project, n, feedback, summary = _report_inputs(db, negotiation_id)
    pdf = await asyncio.to_thread(build_pdf, project, n, feedback, summary)
    name = "".join(c if c.isalnum() else "_" for c in project["name"])[:60]
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="CIVORA_{name}.pdf"'})


@app.get("/negotiations/{negotiation_id}/transcript.txt", response_class=PlainTextResponse)
def transcript(negotiation_id: str, db: Session = Depends(get_db)):
    n = db.get(Negotiation, negotiation_id)
    if not n:
        raise HTTPException(404, "Negotiation not found")
    text = build_transcript(project_dict(db, n.project), negotiation_dict(n))
    return PlainTextResponse(text, headers={"Content-Disposition": f'attachment; filename="CIVORA_transcript_{n.id}.txt"'})


# ----------------------------------------------------------------------------- knowledge base
@app.get("/kb")
def list_kb(db: Session = Depends(get_db)):
    counts = dict(db.execute(select(KBChunk.document_id, func.count()).group_by(KBChunk.document_id)).all())
    out = {a: [] for a in AGENT_IDS}
    for d in db.scalars(select(KBDocument).order_by(KBDocument.created_at)):
        out.setdefault(d.agent, []).append({"id": d.id, "title": d.title, "source": d.source, "chunks": counts.get(d.id, 0), "createdAt": d.created_at.isoformat()})
    return out


@app.post("/kb/{agent}", status_code=201)
async def upload_kb(agent: str, files: list[UploadFile] = File(...), source: str = Form(""), db: Session = Depends(get_db)):
    if agent not in AGENT_IDS:
        raise HTTPException(404, "Unknown agent")
    out = []
    for f in files:
        path, kind = await save_upload(f, UPLOAD_DIR / "kb" / agent)
        text, status = await asyncio.to_thread(extract, path, kind)
        if not text.strip():
            raise HTTPException(400, f"No text could be extracted from {f.filename}: {status}")
        d = add_kb_document(db, agent, path.stem, text, source=source or f"Uploaded: {path.name}")
        out.append({"id": d.id, "title": d.title, "chunks": len(d.chunks)})
    return out


@app.delete("/kb/docs/{doc_id}", status_code=204)
def delete_kb(doc_id: str, db: Session = Depends(get_db)):
    d = db.get(KBDocument, doc_id)
    if not d:
        raise HTTPException(404, "Not found")
    db.delete(d)
    db.commit()
