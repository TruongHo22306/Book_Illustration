import type { ProjectDetail } from "../../api/types";
import { actionLabel, currentStepTitle, runningCopy } from "./pipelineDisplay";

interface PipelineActionProps {
  project: ProjectDetail;
  requestError: string | null;
  pollingError: string | null;
  posting: boolean;
  onRun: () => void;
}

export function PipelineAction({
  project,
  requestError,
  pollingError,
  posting,
  onRun
}: PipelineActionProps) {
  if (project.pipeline_progress === "DONE" || project.current_step === null) {
    return (
      <section className="pipeline-action pipeline-action-done" aria-live="polite">
        <h3>Pipeline complete</h3>
        <p>All five illustration steps are complete.</p>
      </section>
    );
  }

  const currentStep = project.current_step;
  const label = actionLabel(currentStep, project.step_state);

  return (
    <section
      className={`pipeline-action pipeline-action-${project.step_state.toLowerCase()}`}
      aria-live="polite"
    >
      <div>
        <p className="eyebrow">Current step</p>
        <h3>{currentStepTitle(project)}</h3>
      </div>

      {project.step_state === "RUNNING" && (
        <p className="running-message">{runningCopy(currentStep)}</p>
      )}

      {project.step_state === "FAILED" && project.last_error && (
        <p className="error-message" role="alert">
          {project.last_error}
        </p>
      )}

      {project.step_state === "STRANDED" && (
        <p className="warning-message">
          The previous generation was interrupted. Resume this step without rerunning
          completed work.
        </p>
      )}

      {requestError && (
        <p className="error-message" role="alert">
          {requestError}
        </p>
      )}

      {pollingError && project.step_state === "RUNNING" && (
        <p className="warning-message" role="status">
          {pollingError}
        </p>
      )}

      {label && (
        <button
          type="button"
          className="primary-button pipeline-primary-action"
          onClick={onRun}
          disabled={posting}
        >
          {posting ? "Starting..." : label}
        </button>
      )}
    </section>
  );
}
