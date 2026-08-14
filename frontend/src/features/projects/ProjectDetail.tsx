import { useEffect, useRef, useState } from "react";

import { ApiError, getProject, runProjectStep } from "../../api/client";
import type { ProjectDetail as ProjectDetailType } from "../../api/types";
import { Stepper } from "../../components/Stepper";
import { CharactersSection } from "../pipeline/CharactersSection";
import { ChaptersSection } from "../pipeline/ChaptersSection";
import { IllustrationSection } from "../pipeline/IllustrationSection";
import { PipelineAction } from "../pipeline/PipelineAction";
import { PortraitsSection } from "../pipeline/PortraitsSection";
import { StyleSection } from "../pipeline/StyleSection";
import {
  currentStepTitle,
  humanizeProgress,
  humanizeState
} from "../pipeline/pipelineDisplay";
import { useProjectPolling } from "../pipeline/useProjectPolling";
import { formatProjectDate } from "./projectDates";

interface ProjectDetailProps {
  project: ProjectDetailType | null;
  loading: boolean;
  error: string | null;
  onProjectUpdated: (project: ProjectDetailType) => void;
  onUnauthorized: () => void;
  onProjectUnavailable: (message: string) => void;
}

export function ProjectDetail({
  project,
  loading,
  error,
  onProjectUpdated,
  onUnauthorized,
  onProjectUnavailable
}: ProjectDetailProps) {
  const [posting, setPosting] = useState(false);
  const [requestError, setRequestError] = useState<string | null>(null);
  const [pollingError, setPollingError] = useState<string | null>(null);
  const [styleGuidance, setStyleGuidance] = useState("");
  const postingRef = useRef(false);

  useProjectPolling({
    project,
    onProjectUpdated,
    onPollingError: setPollingError,
    onUnauthorized,
    onProjectUnavailable
  });

  useEffect(() => {
    setRequestError(null);
    setPollingError(null);
    if (project?.current_step !== "STYLE") {
      setStyleGuidance("");
    }
  }, [project?.current_step, project?.id]);

  async function handleRunCurrentStep() {
    if (!project || project.current_step === null || postingRef.current) {
      return;
    }

    postingRef.current = true;
    setPosting(true);
    setRequestError(null);

    try {
      const currentStep = project.current_step;
      await runProjectStep(
        project.id,
        currentStep,
        currentStep === "STYLE" ? { style: styleGuidance.trim() || null } : undefined
      );
      await refreshProject(project.id);
    } catch (caughtError) {
      if (caughtError instanceof ApiError && caughtError.status === 401) {
        onUnauthorized();
        return;
      }
      if (caughtError instanceof ApiError && caughtError.status === 404) {
        onProjectUnavailable("Project is no longer available.");
        return;
      }
      if (caughtError instanceof ApiError && caughtError.status === 409) {
        setRequestError("That step is already running or no longer available.");
        await refreshProject(project.id);
        return;
      }

      setRequestError(
        caughtError instanceof Error ? caughtError.message : "Could not start this step."
      );
    } finally {
      postingRef.current = false;
      setPosting(false);
    }
  }

  async function refreshProject(projectId: number) {
    try {
      const response = await getProject(projectId);
      onProjectUpdated(response.project);
    } catch (caughtError) {
      if (caughtError instanceof ApiError && caughtError.status === 401) {
        onUnauthorized();
        return;
      }
      if (caughtError instanceof ApiError && caughtError.status === 404) {
        onProjectUnavailable("Project is no longer available.");
        return;
      }
      setRequestError(
        caughtError instanceof Error ? caughtError.message : "Could not refresh project state."
      );
    }
  }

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
          <time className="detail-created-date" dateTime={project.created_at}>
            Created {formatProjectDate(project.created_at)}
          </time>
        </div>
        {loading && <span className="subtle-status">Refreshing</span>}
      </div>

      <Stepper project={project} />

      <dl className="state-grid" aria-label="Project state">
        <div>
          <dt>Progress</dt>
          <dd>{humanizeProgress(project.pipeline_progress)}</dd>
        </div>
        <div>
          <dt>Current step</dt>
          <dd>{currentStepTitle(project)}</dd>
        </div>
        <div>
          <dt>State</dt>
          <dd>{humanizeState(project.step_state)}</dd>
        </div>
      </dl>

      <PipelineAction
        project={project}
        requestError={requestError}
        pollingError={pollingError}
        posting={posting}
        onRun={handleRunCurrentStep}
      />

      <div className="pipeline-sections">
        <StyleSection
          project={project}
          styleGuidance={styleGuidance}
          onStyleGuidanceChange={setStyleGuidance}
          disabled={posting}
        />
        <CharactersSection project={project} />
        <PortraitsSection project={project} />
        <ChaptersSection project={project} />
        <IllustrationSection project={project} />
      </div>

      <details className="book-text-section">
        <summary id="book-text-title">View original book</summary>
        <pre className="book-text" aria-labelledby="book-text-title">{project.book_text}</pre>
      </details>
    </article>
  );
}
