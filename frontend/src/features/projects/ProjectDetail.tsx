import { Stepper } from "../../components/Stepper";
import type { ProjectDetail as ProjectDetailType } from "../../api/types";

interface ProjectDetailProps {
  project: ProjectDetailType | null;
  loading: boolean;
  error: string | null;
}

export function ProjectDetail({ project, loading, error }: ProjectDetailProps) {
  if (!project && loading) {
    return (
      <section className="detail-panel">
        <p className="loading-state">Loading project...</p>
      </section>
    );
  }

  if (error) {
    return (
      <section className="detail-panel">
        <div className="empty-state">
          <h2>Project unavailable</h2>
          <p>{error}</p>
        </div>
      </section>
    );
  }

  if (!project) {
    return (
      <section className="detail-panel">
        <div className="empty-state">
          <h2>Select a project</h2>
          <p>Open a project or create a new one to review its book text.</p>
        </div>
      </section>
    );
  }

  return (
    <article className="detail-panel" aria-labelledby="project-detail-title">
      <div className="detail-header">
        <div>
          <p className="eyebrow">Project</p>
          <h2 id="project-detail-title">{project.title}</h2>
        </div>
        {loading && <span className="subtle-status">Refreshing</span>}
      </div>

      <Stepper project={project} />

      <dl className="state-grid" aria-label="Project state">
        <div>
          <dt>Progress</dt>
          <dd>{formatProgress(project.pipeline_progress)}</dd>
        </div>
        <div>
          <dt>Current step</dt>
          <dd>{project.current_step ? formatStep(project.current_step) : "Complete"}</dd>
        </div>
        <div>
          <dt>State</dt>
          <dd>{formatState(project.step_state)}</dd>
        </div>
      </dl>

      {project.last_error && (
        <p className="error-message" role="alert">
          {project.last_error}
        </p>
      )}

      <section className="book-text-section" aria-labelledby="book-text-title">
        <h3 id="book-text-title">Original Book Text</h3>
        <pre className="book-text">{project.book_text}</pre>
      </section>
    </article>
  );
}

function formatProgress(progress: string): string {
  return progress
    .toLowerCase()
    .split("_")
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(" ");
}

function formatStep(step: string): string {
  return formatProgress(step);
}

function formatState(state: string): string {
  return state.charAt(0) + state.slice(1).toLowerCase();
}
