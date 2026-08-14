import type { ProjectDetail } from "../../api/types";

interface CharactersSectionProps {
  project: ProjectDetail;
}

export function CharactersSection({ project }: CharactersSectionProps) {
  return (
    <section className="pipeline-section" aria-labelledby="characters-section-title">
      <div className="section-heading">
        <h3 id="characters-section-title">Characters</h3>
        {project.characters.length > 0 && (
          <span className="status-label status-complete">Completed</span>
        )}
      </div>

      {project.characters.length === 0 ? (
        <p className="muted">Characters will appear after this step completes.</p>
      ) : (
        <div className="result-grid">
          {project.characters.map((character) => (
            <article className="result-card" key={character.id}>
              <h4>{character.name}</h4>
              <p>{character.image_prompt}</p>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
