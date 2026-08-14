import { useCallback, useEffect, useState } from "react";

import {
  ApiError,
  createProject,
  createSession,
  deleteSession,
  getProject,
  getProjects,
  getSession
} from "./api/client";
import type {
  CreateProjectInput,
  ProjectDetail,
  ProjectListItem,
  User
} from "./api/types";
import "./App.css";
import { IdentityForm } from "./features/auth/IdentityForm";
import { ProjectCreateForm } from "./features/projects/ProjectCreateForm";
import { ProjectDetail as ProjectDetailView } from "./features/projects/ProjectDetail";
import { ProjectList } from "./features/projects/ProjectList";

export default function App() {
  const [bootstrapping, setBootstrapping] = useState(true);
  const [bootstrapError, setBootstrapError] = useState<string | null>(null);
  const [user, setUser] = useState<User | null>(null);
  const [projects, setProjects] = useState<ProjectListItem[]>([]);
  const [projectsLoading, setProjectsLoading] = useState(false);
  const [projectsError, setProjectsError] = useState<string | null>(null);
  const [selectedProjectId, setSelectedProjectId] = useState<number | null>(null);
  const [projectDetail, setProjectDetail] = useState<ProjectDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [signingOut, setSigningOut] = useState(false);

  const resetAuthenticatedState = useCallback((clearUrl = true) => {
    setUser(null);
    setProjects([]);
    setProjectsError(null);
    setProjectsLoading(false);
    setSelectedProjectId(null);
    setProjectDetail(null);
    setDetailError(null);
    setDetailLoading(false);
    if (clearUrl) {
      writeProjectIdToUrl(null, "replace");
    }
  }, []);

  const handleApiError = useCallback(
    (error: unknown, fallbackMessage: string): string => {
      if (error instanceof ApiError && error.status === 401) {
        resetAuthenticatedState();
        return "Your session has ended. Continue again to resume.";
      }
      return error instanceof Error ? error.message : fallbackMessage;
    },
    [resetAuthenticatedState]
  );

  const loadProjects = useCallback(async (): Promise<ProjectListItem[]> => {
    setProjectsLoading(true);
    setProjectsError(null);
    try {
      const response = await getProjects();
      setProjects(response.projects);
      return response.projects;
    } catch (error) {
      const message = handleApiError(error, "Could not load projects.");
      setProjectsError(message);
      return [];
    } finally {
      setProjectsLoading(false);
    }
  }, [handleApiError]);

  const applyQuerySelection = useCallback((projectList: ProjectListItem[]) => {
    const queryProjectId = readProjectIdFromUrl();
    if (queryProjectId === null) {
      setSelectedProjectId(null);
      setProjectDetail(null);
      setDetailError(null);
      return;
    }

    if (projectList.some((project) => project.id === queryProjectId)) {
      setSelectedProjectId(queryProjectId);
      return;
    }

    setSelectedProjectId(null);
    setProjectDetail(null);
    setDetailError("That project is not available for this session.");
    writeProjectIdToUrl(null, "replace");
  }, []);

  const handleProjectUpdated = useCallback((project: ProjectDetail) => {
    setProjectDetail(project);
    setProjects((currentProjects) =>
      currentProjects.map((currentProject) =>
        currentProject.id === project.id ? projectListItemFromDetail(project) : currentProject
      )
    );
  }, []);

  const handleProjectUnavailable = useCallback((message: string) => {
    setSelectedProjectId(null);
    setProjectDetail(null);
    setDetailError(message);
    writeProjectIdToUrl(null, "replace");
  }, []);

  useEffect(() => {
    let cancelled = false;

    async function bootstrap() {
      setBootstrapping(true);
      setBootstrapError(null);
      try {
        const session = await getSession();
        if (cancelled) {
          return;
        }
        setUser(session.user);
        const response = await getProjects();
        if (cancelled) {
          return;
        }
        setProjects(response.projects);
        applyQuerySelection(response.projects);
      } catch (error) {
        if (cancelled) {
          return;
        }
        if (error instanceof ApiError && error.status === 401) {
          resetAuthenticatedState(false);
        } else {
          setBootstrapError(
            error instanceof Error ? error.message : "Could not start the application."
          );
        }
      } finally {
        if (!cancelled) {
          setBootstrapping(false);
        }
      }
    }

    bootstrap();
    return () => {
      cancelled = true;
    };
  }, [applyQuerySelection, resetAuthenticatedState]);

  useEffect(() => {
    if (!user || selectedProjectId === null) {
      return;
    }

    let cancelled = false;
    setDetailLoading(true);
    setDetailError(null);

    getProject(selectedProjectId)
      .then((response) => {
        if (!cancelled) {
          setProjectDetail(response.project);
        }
      })
      .catch((error) => {
        if (cancelled) {
          return;
        }
        if (error instanceof ApiError && error.status === 404) {
          handleProjectUnavailable("Project is no longer available.");
          return;
        }
        const message = handleApiError(error, "Could not load project detail.");
        setProjectDetail(null);
        setDetailError(message);
      })
      .finally(() => {
        if (!cancelled) {
          setDetailLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [handleApiError, handleProjectUnavailable, selectedProjectId, user]);

  useEffect(() => {
    if (!user) {
      return;
    }

    function handlePopState() {
      const queryProjectId = readProjectIdFromUrl();
      if (
        queryProjectId !== null &&
        projects.some((project) => project.id === queryProjectId)
      ) {
        setSelectedProjectId(queryProjectId);
        return;
      }

      setSelectedProjectId(null);
      setProjectDetail(null);
      setDetailError(queryProjectId === null ? null : "That project is not available.");
    }

    window.addEventListener("popstate", handlePopState);
    return () => window.removeEventListener("popstate", handlePopState);
  }, [projects, user]);

  async function handleContinue(name: string, email: string) {
    const session = await createSession(name, email);
    setUser(session.user);
    setBootstrapError(null);
    const projectList = await loadProjects();
    applyQuerySelection(projectList);
  }

  async function handleSignOut() {
    if (signingOut) {
      return;
    }

    setSigningOut(true);
    try {
      await deleteSession();
    } finally {
      setSigningOut(false);
      resetAuthenticatedState();
    }
  }

  async function handleCreateProject(input: CreateProjectInput) {
    const created = await createProject(input);
    await loadProjects();
    selectProject(created.project.id, "push");
    setProjectDetail(created.project);
  }

  function selectProject(projectId: number, mode: "push" | "replace" = "push") {
    setSelectedProjectId(projectId);
    setProjectDetail(null);
    setDetailError(null);
    writeProjectIdToUrl(projectId, mode);
  }

  if (bootstrapping) {
    return (
      <main className="startup-shell">
        <p className="loading-state">Starting Book Illustration Studio...</p>
      </main>
    );
  }

  if (!user) {
    return (
      <main className="identity-shell">
        {bootstrapError && <p className="error-message">{bootstrapError}</p>}
        <IdentityForm onContinue={handleContinue} />
      </main>
    );
  }

  return (
    <div className="app-shell">
      <header className="app-header">
        <div>
          <p className="eyebrow">Book Illustration Studio</p>
          <h1>Projects</h1>
        </div>
        <div className="user-actions">
          <span>
            {user.name} <span className="muted">({user.email})</span>
          </span>
          <button
            type="button"
            className="secondary-button"
            onClick={handleSignOut}
            disabled={signingOut}
          >
            {signingOut ? "Signing out..." : "Sign out"}
          </button>
        </div>
      </header>

      <main className="workspace-layout">
        <aside className="sidebar">
          <ProjectList
            projects={projects}
            selectedProjectId={selectedProjectId}
            loading={projectsLoading}
            error={projectsError}
            onSelect={selectProject}
          />
          <ProjectCreateForm onCreate={handleCreateProject} />
        </aside>

        <ProjectDetailView
          project={projectDetail}
          loading={detailLoading}
          error={detailError}
          onProjectUpdated={handleProjectUpdated}
          onUnauthorized={resetAuthenticatedState}
          onProjectUnavailable={handleProjectUnavailable}
        />
      </main>
    </div>
  );
}

function projectListItemFromDetail(project: ProjectDetail): ProjectListItem {
  return {
    id: project.id,
    title: project.title,
    pipeline_progress: project.pipeline_progress,
    current_step: project.current_step,
    step_state: project.step_state,
    created_at: project.created_at,
    updated_at: project.updated_at
  };
}

function readProjectIdFromUrl(): number | null {
  const value = new URLSearchParams(window.location.search).get("project");
  if (value === null) {
    return null;
  }

  const parsed = Number(value);
  return Number.isInteger(parsed) && parsed > 0 ? parsed : null;
}

function writeProjectIdToUrl(
  projectId: number | null,
  mode: "push" | "replace"
) {
  const url = new URL(window.location.href);
  if (projectId === null) {
    url.searchParams.delete("project");
  } else {
    url.searchParams.set("project", String(projectId));
  }

  const nextPath = `${url.pathname}${url.search}${url.hash}`;
  if (mode === "push") {
    window.history.pushState(null, "", nextPath);
  } else {
    window.history.replaceState(null, "", nextPath);
  }
}
