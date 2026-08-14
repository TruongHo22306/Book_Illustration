import type { ProjectDetail } from "../../api/types";

interface ChaptersSectionProps {
  project: ProjectDetail;
}

export function ChaptersSection({ project }: ChaptersSectionProps) {
  return (
    <section className="pipeline-section" aria-labelledby="chapters-section-title">
      <div className="section-heading">
        <h3 id="chapters-section-title">Chapters</h3>
        {project.chapter_name && <span className="status-label status-complete">Completed</span>}
      </div>

      {project.chapter_name || project.chapter_prompt ? (
        <article className="result-card">
          <h4>{project.chapter_name ?? "Chapter"}</h4>
          {project.chapter_prompt && <p>{project.chapter_prompt}</p>}
        </article>
      ) : (
        <p className="muted">The chapter illustration prompt has not been generated yet.</p>
      )}
    </section>
  );
}
