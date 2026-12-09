import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { Upload, X } from "lucide-react";
import { Button, Card, Notice, PageHeader } from "../components/ui";
import { api } from "../lib/api";
import { CONSTRUCTION_TYPES, type Project } from "../lib/types";

const FIELDS: { key: keyof Project; label: string; placeholder: string; textarea?: boolean; required?: boolean }[] = [
  { key: "name", label: "Project name", placeholder: "e.g. Eastside Flyover", required: true },
  { key: "location", label: "Project location", placeholder: "City, locality, landmarks", required: true },
  { key: "description", label: "Project description", placeholder: "What will be built?", textarea: true, required: true },
];

const ACCEPT = ".pdf,.docx,.csv,.txt,.png,.jpg,.jpeg,.webp";

export default function NewProject() {
  const navigate = useNavigate();
  const [form, setForm] = useState<Record<string, string>>({ type: CONSTRUCTION_TYPES[0] });
  const [files, setFiles] = useState<File[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const body: Partial<Project> = { type: form.type };
      FIELDS.forEach((f) => ((body as Record<string, string>)[f.key] = (form[f.key] ?? "").trim()));
      const project = await api.createProject(body);
      if (files.length) await api.uploadDocuments(project.id, files);
      navigate(`/analysis?project=${project.id}`);
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  };

  return (
    <>
      <PageHeader title="Create New Project" subtitle="Submit a construction proposal for multi-stakeholder evaluation" />
      <form onSubmit={submit} className="grid gap-6 lg:grid-cols-3">
        <Card title="Project information" className="lg:col-span-2">
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <label className="label">Construction type</label>
              <select className="input" value={form.type} onChange={(e) => setForm({ ...form, type: e.target.value })}>
                {CONSTRUCTION_TYPES.map((t) => <option key={t}>{t}</option>)}
              </select>
            </div>
            {FIELDS.map((f) => (
              <div key={f.key} className={f.textarea ? "sm:col-span-2" : ""}>
                <label className="label">{f.label}{f.required && " *"}</label>
                {f.textarea ? (
                  <textarea className="input min-h-20" placeholder={f.placeholder} required={f.required}
                    value={form[f.key] ?? ""} onChange={(e) => setForm({ ...form, [f.key]: e.target.value })} />
                ) : (
                  <input className="input" placeholder={f.placeholder} required={f.required}
                    value={form[f.key] ?? ""} onChange={(e) => setForm({ ...form, [f.key]: e.target.value })} />
                )}
              </div>
            ))}
          </div>
        </Card>

        <div className="flex flex-col gap-6">
          <Card title="Supporting documents">
            <label className="flex cursor-pointer flex-col items-center gap-2 rounded-lg border border-dashed border-emerald-900/15 p-6 text-center text-sm text-slate-500 hover:border-emerald-500">
              <Upload className="h-6 w-6 text-emerald-600" />
              Reports, maps, images
              <span className="text-xs text-slate-500">PDF, DOCX, CSV, PNG, JPG</span>
              <input type="file" multiple accept={ACCEPT} className="hidden"
                onChange={(e) => setFiles([...files, ...Array.from(e.target.files ?? [])])} />
            </label>
            {files.length > 0 && (
              <ul className="mt-3 space-y-1">
                {files.map((f, i) => (
                  <li key={i} className="flex items-center justify-between rounded bg-white/70 px-2 py-1 text-xs">
                    <span className="truncate">{f.name}</span>
                    <button type="button" onClick={() => setFiles(files.filter((_, j) => j !== i))}><X className="h-3 w-3" /></button>
                  </li>
                ))}
              </ul>
            )}
          </Card>
          <Notice>
            Fields you leave empty are marked <b>Unknown</b> during analysis. CIVORA does not invent missing project data. Text is extracted from PDF, DOCX and CSV files and used as evidence. The project location is looked up on OpenStreetMap to find nearby schools, rivers, hospitals and similar features.
          </Notice>
          {error && <p className="text-sm text-red-700">{error}</p>}
          <Button type="submit" className="justify-center" disabled={busy}>{busy ? "Submitting and extracting documents…" : "Submit project"}</Button>
        </div>
      </form>
    </>
  );
}
