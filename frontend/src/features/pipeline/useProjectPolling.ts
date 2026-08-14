import { useEffect } from "react";

import { ApiError, getProject } from "../../api/client";
import type { ProjectDetail } from "../../api/types";

export const PROJECT_POLL_INTERVAL_MS = 2000;

interface UseProjectPollingOptions {
  project: ProjectDetail | null;
  onProjectUpdated: (project: ProjectDetail) => void;
  onPollingError: (message: string | null) => void;
  onUnauthorized: () => void;
  onProjectUnavailable: (message: string) => void;
}

export function useProjectPolling({
  project,
  onProjectUpdated,
  onPollingError,
  onUnauthorized,
  onProjectUnavailable
}: UseProjectPollingOptions) {
  useEffect(() => {
    if (!project || project.step_state !== "RUNNING") {
      return;
    }

    const projectId = project.id;
    let cancelled = false;
    let timeoutId: ReturnType<typeof setTimeout> | null = null;

    async function pollProject() {
      try {
        const response = await getProject(projectId);
        if (cancelled) {
          return;
        }

        onPollingError(null);
        onProjectUpdated(response.project);
        if (response.project.step_state === "RUNNING") {
          timeoutId = setTimeout(pollProject, PROJECT_POLL_INTERVAL_MS);
        }
      } catch (error) {
        if (cancelled) {
          return;
        }

        if (error instanceof ApiError && error.status === 401) {
          onUnauthorized();
          return;
        }
        if (error instanceof ApiError && error.status === 404) {
          onProjectUnavailable("Project is no longer available.");
          return;
        }

        onPollingError(
          error instanceof Error ? error.message : "Could not refresh project state."
        );
        timeoutId = setTimeout(pollProject, PROJECT_POLL_INTERVAL_MS);
      }
    }

    timeoutId = setTimeout(pollProject, PROJECT_POLL_INTERVAL_MS);

    return () => {
      cancelled = true;
      if (timeoutId !== null) {
        clearTimeout(timeoutId);
      }
    };
  }, [
    onPollingError,
    onProjectUnavailable,
    onProjectUpdated,
    onUnauthorized,
    project?.id,
    project?.step_state
  ]);
}
