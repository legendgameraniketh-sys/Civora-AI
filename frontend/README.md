# CIVORA — Frontend (UI)

AI-powered multi-agent urban development decision support. This folder is the **UI only**.

## Run

```bash
cd frontend
npm install
npm run dev      # http://localhost:5173
```

## Stack
React 19 + TypeScript, Vite, Tailwind CSS v4, Recharts, lucide-react, React Router (hash routing).

## Pages
Dashboard · Create New Project · Project Analysis · Stakeholder Agents · Negotiation Room ·
Scenario Comparison · Citizen Voice · Final Reports · Knowledge Base · Settings

## Data
- Projects, feedback and knowledge-base entries you add are saved in `localStorage` (`src/lib/store.ts`).
- **Northbank River Bridge** is a fictional demo project (`src/data/sample.ts`). Its 10-round negotiation is
  hand-written sample data for previewing the UI and is labelled "Demo data" everywhere. Turn it off in Settings.
- Real negotiations, AI categorisation, RAG and PDF generation need the FastAPI backend (not built yet).
  Point the UI at it in Settings → Backend API URL (expects `GET /health`).

## Where to connect the backend
Replace `getNegotiation`, `useProjects` and `useFeedback` in `src/lib/store.ts` with API calls,
and enable the "Run negotiation" / "Re-run negotiation" buttons in `Analysis.tsx` and `Compare.tsx`.
