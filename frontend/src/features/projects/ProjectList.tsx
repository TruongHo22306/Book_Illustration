import type { ProjectListItem } from "../../api/types";

interface ProjectListProps {
  projects: ProjectListItem[];
  selectedProjectId: number | null;
  loading: boolean;
  error: string | null;
  onSelect: (projectId: number) => void;
}

export function ProjectList({
  projects,
  selectedProjectId,
  loading,
  error,
  onSelect
}: ProjectListProps) {
  return (
    <section className="panel" aria-labelledby="projects-title">
      <div className="panel-heading">
        <h2 id="projects-title">Projects</h2>
        {loading && <span className="subtle-status">Loading</span>}
      </div>

      {error && <p className="error-message">{error}</p>}

      {!loading && projects.length === 0 ? (
        <div className="empty-state">
          <h3>No books yet</h3>
          <p>Create your first project to begin illustrating a book.</p>
        </div>
      ) : (
        <ul className="project-list" aria-label="Projects">
          {projects.map((project) => (
            <li key={project.id}>
              <button
                type="button"
                className="project-list-item"
                data-selected={project.id === selectedProjectId}
                onClick={() => onSelect(project.id)}
              >
                <span className="project-title">{project.title}</span>
                <span className="project-meta">
                  {formatProjectStatus(project)}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function formatProjectStatus(project: ProjectListItem): string {
  if (project.pipeline_progress === "DONE") {
    return "Done";
  }

  const step = project.current_step ? formatStep(project.current_step) : "Pipeline";
  return `${step} / ${formatState(project.step_state)}`;
}

function formatStep(step: string): string {
  return step
    .toLowerCase()
    .split("_")
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(" ");
}

function formatState(state: string): string {
  return state.charAt(0) + state.slice(1).toLowerCase();
}
