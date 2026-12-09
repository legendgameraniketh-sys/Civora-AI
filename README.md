# CIVORA — Multi-Agent Urban Development Decision Support

Five AI stakeholder agents (Citizen, Environment, Business, Government, Adaptive Local Context) evaluate a construction project, negotiate over 8–10 rounds, vote, and produce a PDF report. Humans keep the final decision.

## Run (2 terminals)

**Backend** (port 8010)
```bash
cd backend
python -m venv .venv && .venv/Scripts/pip install -r requirements.txt   # first time only
copy .env.example .env      # then put your GROQ_API_KEY in .env
.venv/Scripts/uvicorn app.main:app --port 8010
```

**Frontend** (port 5173)
```bash
cd frontend
npm install                 # first time only
npm run dev
```
Open http://localhost:5173

## Demo flow
1. **Create New Project**: fill in the form and upload PDF/DOCX/CSV files.
2. **Citizen Voice**: add feedback, then click **AI analyse**.
3. **Project Analysis** → **Run negotiation**. Watch it live in the **Negotiation Room**.
4. **Final Reports** → **Download PDF** / **Transcript**.
5. **Scenario Comparison**: modify the proposal and re-run.

The "Northbank River Bridge (Demo)" project is hand-written sample data for previewing the UI without a backend. It is labelled "Demo" and can be hidden in Settings.

Tip: set `CIVORA_EFFORT=low` in `.env` for faster negotiations during a live demo.

## Notes
- Stack: React + TypeScript + Tailwind + Recharts + Leaflet / FastAPI + SQLite (Postgres via `DATABASE_URL`) / Groq (Qwen3, JSON mode) — Claude optional via LLM_PROVIDER=claude / TF-IDF RAG per agent / ReportLab PDF.
- Agents are prompted and grounded with retrieved documents (RAG), not fine-tuned.
- Tests: `cd backend && .venv/Scripts/python -m pytest tests` (uses a test-only fake LLM).
