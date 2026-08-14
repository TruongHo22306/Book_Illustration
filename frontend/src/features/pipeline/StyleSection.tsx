import type { ProjectDetail } from "../../api/types";

interface StyleSectionProps {
  project: ProjectDetail;
  styleGuidance: string;
  onStyleGuidanceChange: (value: string) => void;
  disabled: boolean;
}

export function StyleSection({
  project,
  styleGuidance,
  onStyleGuidanceChange,
  disabled
}: StyleSectionProps) {
  const canEditStyle =
    project.current_step === "STYLE" && project.step_state !== "RUNNING";

  return (
    <section className="pipeline-section" aria-labelledby="style-section-title">
      <div className="section-heading">
        <h3 id="style-section-title">Style</h3>
        {project.art_style && <span className="status-label status-complete">Completed</span>}
      </div>

      {project.art_style ? (
        <p className="result-text">{project.art_style}</p>
      ) : (
        <p className="muted">The art style has not been generated yet.</p>
      )}

      {canEditStyle && (
        <label className="field compact-field">
          <span>Style guidance (optional)</span>
          <input
            value={styleGuidance}
            onChange={(event) => onStyleGuidanceChange(event.target.value)}
            placeholder="Warm watercolor storybook"
            disabled={disabled}
          />
        </label>
      )}
    </section>
  );
}
