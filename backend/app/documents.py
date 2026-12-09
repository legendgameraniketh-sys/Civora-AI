"""Extract text from uploaded project documents (PDF, DOCX, CSV, images)."""
from __future__ import annotations

from pathlib import Path

ALLOWED = {".pdf": "pdf", ".docx": "docx", ".csv": "csv", ".png": "image", ".jpg": "image", ".jpeg": "image", ".webp": "image", ".txt": "text"}


def kind_of(filename: str) -> str | None:
    return ALLOWED.get(Path(filename).suffix.lower())


def extract(path: Path, kind: str) -> tuple[str, str]:
    """Return (text, status_note). Never raises: failures are reported in the note."""
    try:
        if kind == "pdf":
            import pymupdf as fitz

            with fitz.open(path) as doc:
                pages = [p.get_text() for p in doc]
            text = "\n".join(f"[page {i + 1}]\n{t}" for i, t in enumerate(pages) if t.strip())
            if not text.strip():
                return "", f"No text layer found in {len(pages)} page(s); scanned PDF needs OCR (not run)."
            return text, f"Extracted text from {len(pages)} page(s)."
        if kind == "docx":
            import docx

            d = docx.Document(str(path))
            parts = [p.text for p in d.paragraphs if p.text.strip()]
            for table in d.tables:
                for row in table.rows:
                    parts.append(" | ".join(c.text.strip() for c in row.cells))
            return "\n".join(parts), f"Extracted {len(parts)} paragraph/table rows."
        if kind == "csv":
            import pandas as pd

            df = pd.read_csv(path)
            summary = [f"CSV with {len(df)} rows and columns: {', '.join(map(str, df.columns))}."]
            numeric = df.select_dtypes("number")
            if not numeric.empty:
                summary.append("Numeric column statistics:\n" + numeric.describe().round(2).to_string())
            summary.append("First rows:\n" + df.head(20).to_string(index=False))
            return "\n\n".join(summary), f"Parsed {len(df)} rows × {len(df.columns)} columns."
        if kind == "text":
            return path.read_text(encoding="utf-8", errors="replace"), "Plain text."
        if kind == "image":
            return "", "Image stored as supporting evidence. Image content is not analysed (no OCR/vision step)."
    except Exception as e:  # noqa: BLE001 - report any parser failure to the user
        return "", f"Extraction failed: {e}"
    return "", "Unsupported file type."


def chunk(text: str, size: int = 900, overlap: int = 150) -> list[str]:
    text = text.strip()
    if not text:
        return []
    out, i = [], 0
    while i < len(text):
        out.append(text[i : i + size])
        i += size - overlap
    return out
