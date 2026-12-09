"""Database models. SQLite by default; set DATABASE_URL to a PostgreSQL URL for production."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, Float, ForeignKey, Integer, String, Text, create_engine, DateTime
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker

from .config import DATABASE_URL

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {},
)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def new_id() -> str:
    return uuid.uuid4().hex[:12]


def now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Project(Base):
    __tablename__ = "projects"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    parent_id: Mapped[str | None] = mapped_column(String(32), ForeignKey("projects.id"), nullable=True)
    name: Mapped[str] = mapped_column(String(300))
    type: Mapped[str] = mapped_column(String(100))
    location: Mapped[str] = mapped_column(Text, default="")
    description: Mapped[str] = mapped_column(Text, default="")
    objectives: Mapped[str] = mapped_column(Text, default="")
    budget: Mapped[str] = mapped_column(String(200), default="")
    duration: Mapped[str] = mapped_column(String(200), default="")
    area: Mapped[str] = mapped_column(String(200), default="")
    affected: Mapped[str] = mapped_column(String(200), default="")
    environment: Mapped[str] = mapped_column(Text, default="")
    geo: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # OSM lookup result
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)

    documents: Mapped[list[Document]] = relationship(back_populates="project", cascade="all, delete-orphan")
    feedback: Mapped[list[Feedback]] = relationship(back_populates="project", cascade="all, delete-orphan")
    negotiations: Mapped[list[Negotiation]] = relationship(back_populates="project", cascade="all, delete-orphan")


class Document(Base):
    __tablename__ = "documents"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"))
    filename: Mapped[str] = mapped_column(String(300))
    path: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(String(20))  # pdf | docx | csv | image | other
    text: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(200), default="")  # extraction note
    project: Mapped[Project] = relationship(back_populates="documents")


class Feedback(Base):
    __tablename__ = "feedback"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"))
    name: Mapped[str | None] = mapped_column(String(200), nullable=True)  # private: never sent to the LLM
    locality: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(50))
    description: Mapped[str] = mapped_column(Text)
    suggestions: Mapped[str] = mapped_column(Text, default="")
    attachment: Mapped[str | None] = mapped_column(String(300), nullable=True)
    ai_category: Mapped[str | None] = mapped_column(String(50), nullable=True)
    duplicate_of: Mapped[str | None] = mapped_column(String(32), nullable=True)
    routed_to: Mapped[list | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    project: Mapped[Project] = relationship(back_populates="feedback")


class FeedbackSummary(Base):
    __tablename__ = "feedback_summaries"
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), primary_key=True)
    data: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Negotiation(Base):
    __tablename__ = "negotiations"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"))
    status: Mapped[str] = mapped_column(String(20), default="queued")  # queued|running|paused|completed|failed
    total_rounds: Mapped[int] = mapped_column(Integer, default=10)
    current_round: Mapped[int] = mapped_column(Integer, default=0)
    model: Mapped[str] = mapped_column(String(100))
    context: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # adaptive selection, assumptions, missing info
    outcome: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # votes, recommendation, synthesis
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    project: Mapped[Project] = relationship(back_populates="negotiations")
    rounds: Mapped[list[Round]] = relationship(back_populates="negotiation", cascade="all, delete-orphan", order_by="Round.n")
    proposals: Mapped[list[Proposal]] = relationship(back_populates="negotiation", cascade="all, delete-orphan")


class Round(Base):
    __tablename__ = "rounds"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    negotiation_id: Mapped[str] = mapped_column(ForeignKey("negotiations.id"))
    n: Mapped[int] = mapped_column(Integer)
    key: Mapped[str] = mapped_column(String(40))
    title: Mapped[str] = mapped_column(String(200))
    mode: Mapped[str] = mapped_column(String(20), default="negotiation")  # negotiation | confirmation
    summary: Mapped[str] = mapped_column(Text, default="")
    scores: Mapped[dict] = mapped_column(JSON, default=dict)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    negotiation: Mapped[Negotiation] = relationship(back_populates="rounds")
    messages: Mapped[list[AgentMessage]] = relationship(back_populates="round", cascade="all, delete-orphan", order_by="AgentMessage.id")


class AgentMessage(Base):
    """Every agent output: assessment, concern, question, answer, proposal, vote, score…"""
    __tablename__ = "agent_messages"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    round_id: Mapped[int] = mapped_column(ForeignKey("rounds.id"))
    agent: Mapped[str] = mapped_column(String(20))
    to_agent: Mapped[str | None] = mapped_column(String(20), nullable=True)
    kind: Mapped[str] = mapped_column(String(20))
    text: Mapped[str] = mapped_column(Text)
    evidence: Mapped[list | None] = mapped_column(JSON, nullable=True)
    score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    vote: Mapped[str | None] = mapped_column(String(40), nullable=True)
    ref: Mapped[str | None] = mapped_column(String(40), nullable=True)  # question id / proposal id
    raw: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # full structured agent output
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    round: Mapped[Round] = relationship(back_populates="messages")


class Proposal(Base):
    __tablename__ = "proposals"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    negotiation_id: Mapped[str] = mapped_column(ForeignKey("negotiations.id"))
    code: Mapped[str] = mapped_column(String(10))  # P1, P2…
    by_agent: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = mapped_column(String(300))
    description: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="proposed")  # proposed|accepted|rejected
    votes: Mapped[dict] = mapped_column(JSON, default=dict)  # agent -> {vote, reason}
    reason: Mapped[str] = mapped_column(Text, default="")
    negotiation: Mapped[Negotiation] = relationship(back_populates="proposals")


class KBDocument(Base):
    __tablename__ = "kb_documents"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    agent: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = mapped_column(String(300))
    source: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    chunks: Mapped[list[KBChunk]] = relationship(back_populates="document", cascade="all, delete-orphan")


class KBChunk(Base):
    __tablename__ = "kb_chunks"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("kb_documents.id"))
    agent: Mapped[str] = mapped_column(String(20))
    text: Mapped[str] = mapped_column(Text)
    document: Mapped[KBDocument] = relationship(back_populates="chunks")


def init_db() -> None:
    Base.metadata.create_all(engine)
