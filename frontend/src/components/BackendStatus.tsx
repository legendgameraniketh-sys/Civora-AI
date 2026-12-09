import { Link } from "react-router-dom";
import { AlertTriangle } from "lucide-react";
import { api } from "../lib/api";
import { useAsync } from "../lib/store";

/** Shows a warning when the backend is offline or has no LLM credentials. */
export default function BackendStatus() {
  const { data, error, loading } = useAsync(() => api.health(), []);
  if (loading) return null;
  const msg = error
    ? "Backend offline. Showing only the demo project. Start the backend (see README) or check the API URL in Settings."
    : data && !data.llmConfigured
      ? "The backend is running, but no LLM API key is configured, so negotiations cannot run. Add GROQ_API_KEY to backend/.env and restart the backend."
      : null;
  if (!msg) return null;
  return (
    <div className="no-print mb-6 flex items-start gap-2 rounded-lg border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-sm text-amber-900">
      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
      <span>{msg} <Link to="/settings" className="underline">Settings</Link></span>
    </div>
  );
}
