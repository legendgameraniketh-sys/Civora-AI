import { useSearchParams } from "react-router-dom";
import { useProjects } from "../lib/store";

/** Selected project is kept in the URL (?project=id) so pages can link to each other. */
export function useSelectedProject() {
  const { projects, reload, loading } = useProjects();
  const [params, setParams] = useSearchParams();
  const id = params.get("project");
  const project = projects.find((p) => p.id === id) ?? projects[0];
  const select = (pid: string) => setParams({ project: pid });
  return { project, projects, select, reload, loading };
}

export default function ProjectPicker() {
  const { project, projects, select } = useSelectedProject();
  if (!projects.length) return null;
  return (
    <select className="input max-w-xs" value={project?.id} onChange={(e) => select(e.target.value)}>
      {projects.map((p) => (
        <option key={p.id} value={p.id}>
          {p.name}
        </option>
      ))}
    </select>
  );
}
