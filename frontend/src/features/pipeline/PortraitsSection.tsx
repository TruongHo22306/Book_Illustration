import { useEffect, useState } from "react";

import type { CharacterRead, ProjectDetail } from "../../api/types";
import { portraitStatusLabel } from "./pipelineDisplay";

interface PortraitsSectionProps {
  project: ProjectDetail;
}

export function PortraitsSection({ project }: PortraitsSectionProps) {
  const sectionStatus = portraitSectionStatus(project.characters);

  return (
    <section className="pipeline-section" aria-labelledby="portraits-section-title">
      <div className="section-heading">
        <h3 id="portraits-section-title">Portraits</h3>
        {sectionStatus && (
          <span className={`status-label ${sectionStatus.className}`}>
            {sectionStatus.label}
          </span>
        )}
      </div>

      {project.characters.length === 0 ? (
        <p className="muted">Portraits will appear after characters are generated.</p>
      ) : (
        <div className="portrait-grid">
          {project.characters.map((character) => (
            <PortraitCard key={character.id} character={character} projectId={project.id} />
          ))}
        </div>
      )}
    </section>
  );
}

function portraitSectionStatus(characters: CharacterRead[]) {
  if (characters.length === 0) {
    return null;
  }
  if (
    characters.every(
      (character) =>
        character.portrait_status === "COMPLETED" && character.portrait_available
    )
  ) {
    return { label: "Completed", className: "status-complete" };
  }
  if (characters.some((character) => character.portrait_status === "FAILED")) {
    return { label: "Needs retry", className: "status-failed" };
  }
  if (characters.some((character) => character.portrait_status !== "PENDING")) {
    return { label: "In progress", className: "status-running" };
  }
  return null;
}

function PortraitCard({
  character,
  projectId
}: {
  character: CharacterRead;
  projectId: number;
}) {
  const portraitSrc = `/api/projects/${projectId}/characters/${character.id}/portrait`;
  const [imageFailed, setImageFailed] = useState(false);

  useEffect(() => {
    setImageFailed(false);
  }, [portraitSrc, character.portrait_available]);

  return (
    <article className="portrait-card">
      <div className="image-frame">
        {character.portrait_available && !imageFailed ? (
          <img
            src={portraitSrc}
            alt={`${character.name} portrait`}
            onError={() => setImageFailed(true)}
          />
        ) : character.portrait_available ? (
          <span className="image-fallback" role="status">
            Portrait image could not be displayed.
          </span>
        ) : (
          <span>No portrait yet</span>
        )}
      </div>
      <div className="portrait-card-body">
        <div className="section-heading">
          <h4>{character.name}</h4>
          <span className={`status-label status-${character.portrait_status.toLowerCase()}`}>
            {portraitStatusLabel(character.portrait_status)}
          </span>
        </div>
        <p>{character.image_prompt}</p>
        {character.portrait_error && (
          <p className="error-message" role="alert">
            {character.portrait_error}
          </p>
        )}
      </div>
    </article>
  );
}
