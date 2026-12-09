import { useState } from "react";
import { CheckCircle2, XCircle } from "lucide-react";
import { Button, Card, PageHeader } from "../components/ui";
import { api, type Health } from "../lib/api";
import { useSettings } from "../lib/store";

export default function SettingsPage() {
  const [settings, setSettings] = useSettings();
  const [health, setHealth] = useState<Health | null>(null);
  const [error, setError] = useState<string | null>(null);

  const test = async () => {
    setHealth(null);
    setError(null);
    try {
      setHealth(await api.health());
    } catch (e) {
      setError((e as Error).message);
    }
  };

  return (
    <>
      <PageHeader title="Settings" subtitle="Backend connection and negotiation preferences" />
      <div className="grid max-w-3xl gap-6">
        <Card title="CIVORA backend">
          <div className="space-y-4">
            <div>
              <label className="label">Backend API URL</label>
              <div className="flex gap-2">
                <input className="input" value={settings.apiUrl} onChange={(e) => { setSettings({ ...settings, apiUrl: e.target.value }); setHealth(null); setError(null); }} />
                <Button variant="ghost" onClick={test}>Test</Button>
              </div>
              {health && (
                <div className="mt-2 space-y-1 text-sm">
                  <p className="flex items-center gap-1 text-emerald-700"><CheckCircle2 className="h-4 w-4" /> Backend connected</p>
                  <p className={`flex items-center gap-1 ${health.llmConfigured ? "text-emerald-700" : "text-amber-700"}`}>
                    {health.llmConfigured ? <CheckCircle2 className="h-4 w-4" /> : <XCircle className="h-4 w-4" />}
                    {health.llmConfigured ? "LLM API key found" : "No API key. Set GROQ_API_KEY in backend/.env"}
                  </p>
                  <p className="text-slate-500">Model: {health.model} · effort: {health.effort} · OpenStreetMap: {health.osm ? "on" : "off"}</p>
                  <p className="text-xs text-slate-500">The model is set in backend/.env (GROQ_MODEL).</p>
                </div>
              )}
              {error && <p className="mt-2 flex items-center gap-1 text-sm text-red-700"><XCircle className="h-4 w-4" /> {error}</p>}
            </div>
          </div>
        </Card>
        <Card title="Data">
          <label className="flex items-center justify-between gap-4 text-sm">
            <span>Show the demo project (Northbank River Bridge)<span className="block text-xs text-slate-500">Fictional, hand-written sample data for previewing the UI without a backend. Labelled "Demo" everywhere.</span></span>
            <input type="checkbox" className="h-4 w-4 accent-emerald-500" checked={settings.showDemo} onChange={(e) => setSettings({ ...settings, showDemo: e.target.checked })} />
          </label>
          <p className="mt-4 text-xs text-slate-500">Projects, documents, feedback, negotiations and knowledge are stored by the backend database. Delete a project from its Project Analysis page.</p>
        </Card>
      </div>
    </>
  );
}
