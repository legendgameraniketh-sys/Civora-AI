"""Retrieval for agent knowledge bases and project evidence.

Uses a local TF-IDF index (scikit-learn) so it runs with no extra services. The interface
(`retrieve(query, texts)`) is deliberately small so it can be swapped for pgvector + an
embedding model without touching the agents.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .config import KNOWLEDGE_DIR
from .db import KBChunk, KBDocument
from .documents import chunk


def retrieve(query: str, texts: list[str], k: int = 4, min_score: float = 0.03, use_idf: bool = True) -> list[tuple[int, float]]:
    """Return [(index, score)] of the k texts most similar to the query."""
    if not texts or not query.strip():
        return []
    vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True, use_idf=use_idf)
    try:
        m = vec.fit_transform(texts + [query])
    except ValueError:  # empty vocabulary
        return []
    sims = cosine_similarity(m[-1], m[:-1]).ravel()
    ranked = sorted(enumerate(sims), key=lambda x: -x[1])[:k]
    return [(i, float(s)) for i, s in ranked if s >= min_score]


def search_kb(db: Session, agent: str, query: str, k: int = 4) -> list[dict]:
    rows = db.execute(select(KBChunk, KBDocument).join(KBDocument).where(KBChunk.agent == agent)).all()
    hits = retrieve(query, [c.text for c, _ in rows], k)
    return [{"text": rows[i][0].text, "title": rows[i][1].title, "source": rows[i][1].source, "score": round(s, 3)} for i, s in hits]


def add_kb_document(db: Session, agent: str, title: str, text: str, source: str = "") -> KBDocument:
    doc = KBDocument(agent=agent, title=title, source=source)
    doc.chunks = [KBChunk(agent=agent, text=c) for c in chunk(text)]
    db.add(doc)
    db.commit()
    return doc


def seed_knowledge(db: Session) -> int:
    """Load knowledge/<agent>/*.md into the KB once (skips titles already present)."""
    existing = {(d.agent, d.title) for d in db.scalars(select(KBDocument))}
    added = 0
    for agent_dir in KNOWLEDGE_DIR.iterdir() if KNOWLEDGE_DIR.exists() else []:
        if not agent_dir.is_dir():
            continue
        for f in sorted(agent_dir.glob("*.md")):
            text = f.read_text(encoding="utf-8")
            title = text.splitlines()[0].lstrip("# ").strip() if text else f.stem
            if (agent_dir.name, title) in existing:
                continue
            add_kb_document(db, agent_dir.name, title, text, source=f"CIVORA seed note: knowledge/{agent_dir.name}/{f.name}")
            added += 1
    return added
