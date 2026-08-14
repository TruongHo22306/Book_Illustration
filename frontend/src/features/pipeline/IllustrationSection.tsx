import type { ProjectDetail } from "../../api/types";

interface IllustrationSectionProps {
  project: ProjectDetail;
}

export function IllustrationSection({ project }: IllustrationSectionProps) {
  return (
    <section className="pipeline-section" aria-labelledby="illustration-section-title">
      <div className="section-heading">
        <h3 id="illustration-section-title">Illustrations</h3>
        {project.illustration_available && (
          <span className="status-label status-complete">Completed</span>
        )}
      </div>

      {project.illustration_available ? (
        <figure className="illustration-frame">
          <img
            src={`/api/projects/${project.id}/illustration`}
            alt={`Chapter illustration for ${project.chapter_name ?? project.title}`}
          />
          <figcaption>
            {project.chapter_name ?? "Final chapter illustration"}
          </figcaption>
        </figure>
      ) : (
        <p className="muted">The final illustration has not been generated yet.</p>
      )}
    </section>
  );
}
