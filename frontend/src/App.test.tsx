import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within
} from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import App from "./App";
import type { ProjectDetail, ProjectListItem, User } from "./api/types";
import { PROJECT_POLL_INTERVAL_MS } from "./features/pipeline/useProjectPolling";

type FetchMock = ReturnType<
  typeof vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>
>;

const user: User = {
  id: 1,
  name: "Truong",
  email: "truong@example.com"
};

const baseProject: ProjectListItem = {
  id: 42,
  title: "Wind in the Willows",
  pipeline_progress: "CREATED",
  current_step: "STYLE",
  step_state: "IDLE",
  created_at: "2026-08-14T08:00:00Z",
  updated_at: "2026-08-14T08:00:00Z"
};

const baseProjectDetail: ProjectDetail = {
  ...baseProject,
  book_text: "Once upon a river\nThe wind moved through the reeds.",
  art_style: null,
  step_started_at: null,
  last_error: null,
  chapter_name: null,
  chapter_prompt: null,
  illustration_available: false,
  characters: []
};

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  window.history.replaceState(null, "", "/");
});

test("shows the identity form when the session is unauthenticated", async () => {
  const fetchMock = installFetchMock();
  fetchMock.mockResolvedValueOnce(jsonResponse({ detail: "Authentication required" }, 401));

  render(<App />);

  expect(await screen.findByLabelText("Name")).toBeVisible();
  expect(screen.getByLabelText("Email")).toBeVisible();
  expect(screen.getByRole("button", { name: "Continue" })).toBeVisible();
  expect(fetchMock).toHaveBeenCalledWith(
    "/api/session",
    expect.objectContaining({ credentials: "include" })
  );
});

test("shows the authenticated empty project state", async () => {
  installAuthenticatedEmptySession();

  render(<App />);

  expect(await screen.findByText("No books yet")).toBeVisible();
  expect(screen.getByText(/Create your first project/)).toBeVisible();
  expect(screen.getByText(/truong@example.com/)).toBeVisible();
});

test("submits identity and then loads the project list", async () => {
  const fetchMock = installFetchMock();
  fetchMock.mockResolvedValueOnce(jsonResponse({ detail: "Authentication required" }, 401));

  render(<App />);

  fireEvent.change(await screen.findByLabelText("Name"), {
    target: { value: "Truong" }
  });
  fireEvent.change(screen.getByLabelText("Email"), {
    target: { value: "Truong@example.com" }
  });

  fetchMock
    .mockResolvedValueOnce(jsonResponse({ user }))
    .mockResolvedValueOnce(jsonResponse({ projects: [] }));

  fireEvent.click(screen.getByRole("button", { name: "Continue" }));

  expect(await screen.findByText("No books yet")).toBeVisible();

  const sessionPost = fetchMock.mock.calls[1];
  expect(sessionPost[0]).toBe("/api/session");
  expect(sessionPost[1]).toEqual(
    expect.objectContaining({
      method: "POST",
      credentials: "include",
      body: JSON.stringify({ name: "Truong", email: "Truong@example.com" })
    })
  );
});

test("creates a project from pasted text without sending a file", async () => {
  const fetchMock = installAuthenticatedEmptySession();

  render(<App />);
  await screen.findByText("No books yet");

  fetchMock
    .mockResolvedValueOnce(jsonResponse({ project: baseProjectDetail }, 201))
    .mockResolvedValueOnce(jsonResponse({ projects: [baseProject] }))
    .mockResolvedValueOnce(jsonResponse({ project: baseProjectDetail }));

  fireEvent.change(screen.getByLabelText("Project title"), {
    target: { value: "Wind in the Willows" }
  });
  fireEvent.change(screen.getByLabelText("Book text"), {
    target: { value: baseProjectDetail.book_text }
  });
  fireEvent.click(screen.getByRole("button", { name: "Create project" }));

  await expectBookTextVisible();

  const formData = postedProjectFormData(fetchMock);
  expect(formData.get("title")).toBe("Wind in the Willows");
  expect(formData.get("book_text")).toBe(baseProjectDetail.book_text);
  expect(formData.has("book_file")).toBe(false);
});

test("creates a project from a browser File without sending pasted text", async () => {
  const fetchMock = installAuthenticatedEmptySession();
  const file = new File(["Uploaded text"], "book.txt", { type: "text/plain" });

  render(<App />);
  await screen.findByText("No books yet");

  fetchMock
    .mockResolvedValueOnce(jsonResponse({ project: baseProjectDetail }, 201))
    .mockResolvedValueOnce(jsonResponse({ projects: [baseProject] }))
    .mockResolvedValueOnce(jsonResponse({ project: baseProjectDetail }));

  fireEvent.change(screen.getByLabelText("Project title"), {
    target: { value: "Uploaded Book" }
  });
  fireEvent.click(screen.getByLabelText("Upload .txt"));
  fireEvent.change(screen.getByLabelText("Book file"), {
    target: { files: [file] }
  });
  fireEvent.click(screen.getByRole("button", { name: "Create project" }));

  await expectBookTextVisible();

  const formData = postedProjectFormData(fetchMock);
  expect(formData.get("title")).toBe("Uploaded Book");
  expect(formData.get("book_file")).toBe(file);
  expect(formData.has("book_text")).toBe(false);
});

test("selects a project, loads detail, and updates the query string", async () => {
  const fetchMock = installFetchMock();
  fetchMock
    .mockResolvedValueOnce(jsonResponse({ user }))
    .mockResolvedValueOnce(jsonResponse({ projects: [baseProject] }))
    .mockResolvedValueOnce(jsonResponse({ project: baseProjectDetail }));

  render(<App />);

  const projectButton = await screen.findByRole("button", {
    name: /Wind in the Willows/
  });
  expect(within(projectButton).getByText("Aug 14, 2026")).toBeVisible();
  const progressStrip = within(projectButton).getByLabelText(
    "Five-step progress: 0 of 5 complete"
  );
  expect(progressStrip.children).toHaveLength(5);

  fireEvent.click(projectButton);

  await expectBookTextVisible();
  expect(screen.getByText("Created Aug 14, 2026")).toBeVisible();
  expect(window.location.search).toBe("?project=42");
  expect(fetchMock).toHaveBeenCalledWith(
    "/api/projects/42",
    expect.objectContaining({ credentials: "include" })
  );
});

test("resumes the selected project from the query string after refresh", async () => {
  window.history.replaceState(null, "", "/?project=42");
  const fetchMock = installFetchMock();
  fetchMock
    .mockResolvedValueOnce(jsonResponse({ user }))
    .mockResolvedValueOnce(jsonResponse({ projects: [baseProject] }))
    .mockResolvedValueOnce(jsonResponse({ project: baseProjectDetail }));

  render(<App />);

  await expectBookTextVisible();
  expect(fetchMock).toHaveBeenCalledWith(
    "/api/projects/42",
    expect.objectContaining({ credentials: "include" })
  );
});

test("signs out, clears selected project state, and removes the project query", async () => {
  window.history.replaceState(null, "", "/?project=42");
  const fetchMock = installFetchMock();
  fetchMock
    .mockResolvedValueOnce(jsonResponse({ user }))
    .mockResolvedValueOnce(jsonResponse({ projects: [baseProject] }))
    .mockResolvedValueOnce(jsonResponse({ project: baseProjectDetail }));

  render(<App />);
  await expectBookTextVisible();

  fetchMock.mockResolvedValueOnce(new Response(null, { status: 204 }));
  fireEvent.click(screen.getByRole("button", { name: "Sign out" }));

  expect(await screen.findByRole("button", { name: "Continue" })).toBeVisible();
  expect(screen.queryByText(/Once upon a river/)).not.toBeInTheDocument();
  expect(window.location.search).toBe("");
});

test("renders exactly the five public pipeline steps and no internal Gemini steps", async () => {
  renderSelectedProject(baseProjectDetail);

  const stepList = await screen.findByRole("list", { name: "Pipeline steps" });
  const listItems = within(stepList).getAllByRole("listitem");
  expect(listItems).toHaveLength(5);
  for (const label of ["Style", "Characters", "Portraits", "Chapters", "Illustrations"]) {
    expect(within(stepList).getByText(label)).toBeVisible();
  }
  expect(screen.queryByText(/Book Context/i)).not.toBeInTheDocument();
  expect(screen.queryByText(/Image Context/i)).not.toBeInTheDocument();
  expect(screen.queryByText(/Chapter Transition/i)).not.toBeInTheDocument();
});

test("shows only the current IDLE pipeline action", async () => {
  renderSelectedProject(
    projectDetail({
      pipeline_progress: "STYLE_SET",
      current_step: "CHARACTERS",
      art_style: "Soft watercolor"
    })
  );

  expect(await screen.findByRole("button", { name: "Generate characters" })).toBeVisible();
  expect(screen.queryByRole("button", { name: "Generate portraits" })).not.toBeInTheDocument();
  expect(pipelineActionButtons()).toHaveLength(1);
});

test("posts the current step only once during duplicate clicks", async () => {
  const fetchMock = renderSelectedProject(
    projectDetail({
      pipeline_progress: "STYLE_SET",
      current_step: "CHARACTERS",
      art_style: "Soft watercolor"
    })
  );
  await screen.findByRole("button", { name: "Generate characters" });
  fetchMock
    .mockResolvedValueOnce(jsonResponse({ project_id: 42, step: "CHARACTERS", status: "accepted" }, 202))
    .mockResolvedValueOnce(
      jsonResponse({
        project: projectDetail({
          pipeline_progress: "STYLE_SET",
          current_step: "CHARACTERS",
          step_state: "RUNNING",
          art_style: "Soft watercolor"
        })
      })
    );

  const button = screen.getByRole("button", { name: "Generate characters" });
  fireEvent.click(button);
  fireEvent.click(button);

  await screen.findByText("Generating characters...");
  expect(runStepPostCalls(fetchMock, "CHARACTERS")).toHaveLength(1);
});

test("does not automatically advance after polling completes a step", async () => {
  const fetchMock = renderSelectedProject(
    projectDetail({
      step_state: "RUNNING"
    })
  );
  expect(await screen.findByText("Generating style...")).toBeVisible();

  fetchMock.mockResolvedValueOnce(
    jsonResponse({
      project: projectDetail({
        pipeline_progress: "STYLE_SET",
        current_step: "CHARACTERS",
        step_state: "IDLE",
        art_style: "Soft watercolor"
      })
    })
  );

  await delay(PROJECT_POLL_INTERVAL_MS + 150);

  expect(await screen.findByRole("button", { name: "Generate characters" })).toBeVisible();
  expect(runStepPostCalls(fetchMock, "CHARACTERS")).toHaveLength(0);
});

test("polls project detail while RUNNING and never posts from polling", async () => {
  const fetchMock = renderSelectedProject(
    projectDetail({
      current_step: "PORTRAITS",
      pipeline_progress: "CHARACTERS_GENERATED",
      step_state: "RUNNING",
      art_style: "Soft watercolor",
      characters: [
        character({ id: 10, name: "Ada", portrait_status: "COMPLETED", portrait_available: true }),
        character({ id: 11, name: "Charles", portrait_status: "RUNNING" })
      ]
    })
  );
  expect(await screen.findByText("Generating portraits...")).toBeVisible();
  fetchMock
    .mockResolvedValueOnce(
      jsonResponse({
        project: projectDetail({
          current_step: "PORTRAITS",
          pipeline_progress: "CHARACTERS_GENERATED",
          step_state: "RUNNING",
          art_style: "Soft watercolor",
          characters: [
            character({ id: 10, name: "Ada", portrait_status: "COMPLETED", portrait_available: true }),
            character({ id: 11, name: "Charles", portrait_status: "RUNNING" })
          ]
        })
      })
    )
    .mockResolvedValueOnce(
      jsonResponse({
        project: projectDetail({
          current_step: "PORTRAITS",
          pipeline_progress: "CHARACTERS_GENERATED",
          step_state: "RUNNING",
          art_style: "Soft watercolor",
          characters: [
            character({ id: 10, name: "Ada", portrait_status: "COMPLETED", portrait_available: true }),
            character({ id: 11, name: "Charles", portrait_status: "RUNNING" })
          ]
        })
      })
    );

  await delay(PROJECT_POLL_INTERVAL_MS + 150);
  await delay(PROJECT_POLL_INTERVAL_MS + 150);

  expect(projectDetailGetCalls(fetchMock)).toHaveLength(3);
  expect(runStepPostCalls(fetchMock)).toHaveLength(0);
});

test("stops polling after project state becomes non-RUNNING", async () => {
  const fetchMock = renderSelectedProject(
    projectDetail({
      step_state: "RUNNING"
    })
  );
  await screen.findByText("Generating style...");
  fetchMock.mockResolvedValueOnce(
    jsonResponse({
      project: projectDetail({
        pipeline_progress: "STYLE_SET",
        current_step: "CHARACTERS",
        step_state: "IDLE",
        art_style: "Soft watercolor"
      })
    })
  );

  await delay(PROJECT_POLL_INTERVAL_MS + 150);
  expect(await screen.findByRole("button", { name: "Generate characters" })).toBeVisible();
  const getCountAfterStop = projectDetailGetCalls(fetchMock).length;

  await delay(PROJECT_POLL_INTERVAL_MS + 150);
  expect(projectDetailGetCalls(fetchMock)).toHaveLength(getCountAfterStop);
});

test("refresh resume while RUNNING begins GET-only polling", async () => {
  window.history.replaceState(null, "", "/?project=42");
  const fetchMock = installFetchMock();
  const runningProject = projectDetail({ step_state: "RUNNING" });
  fetchMock
    .mockResolvedValueOnce(jsonResponse({ user }))
    .mockResolvedValueOnce(jsonResponse({ projects: [projectListItem(runningProject)] }))
    .mockResolvedValueOnce(jsonResponse({ project: runningProject }))
    .mockResolvedValueOnce(jsonResponse({ project: runningProject }));

  render(<App />);

  expect(await screen.findByText("Generating style...")).toBeVisible();
  await delay(PROJECT_POLL_INTERVAL_MS + 150);

  expect(projectDetailGetCalls(fetchMock)).toHaveLength(2);
  expect(runStepPostCalls(fetchMock)).toHaveLength(0);
});

test("shows FAILED error and retries the same current step", async () => {
  const fetchMock = renderSelectedProject(
    projectDetail({
      pipeline_progress: "PORTRAITS_GENERATED",
      current_step: "CHAPTERS",
      step_state: "FAILED",
      last_error: "Chapter generation failed"
    })
  );
  expect(await screen.findByText("Chapter generation failed")).toBeVisible();
  fetchMock
    .mockResolvedValueOnce(jsonResponse({ project_id: 42, step: "CHAPTERS", status: "accepted" }, 202))
    .mockResolvedValueOnce(
      jsonResponse({
        project: projectDetail({
          pipeline_progress: "PORTRAITS_GENERATED",
          current_step: "CHAPTERS",
          step_state: "RUNNING"
        })
      })
    );

  fireEvent.click(screen.getByRole("button", { name: "Retry chapter" }));

  await screen.findByText("Generating chapter...");
  const posts = runStepPostCalls(fetchMock, "CHAPTERS");
  expect(posts).toHaveLength(1);
  expect(posts[0][1]?.body).toBeUndefined();
});

test("shows STRANDED recovery and does not post until clicked", async () => {
  const fetchMock = renderSelectedProject(
    projectDetail({
      pipeline_progress: "CHARACTERS_GENERATED",
      current_step: "PORTRAITS",
      step_state: "STRANDED",
      characters: [character({ id: 10, name: "Ada" })]
    })
  );

  expect(await screen.findByRole("button", { name: "Recover portraits" })).toBeVisible();
  expect(screen.getByText(/previous generation was interrupted/i)).toBeVisible();
  expect(runStepPostCalls(fetchMock)).toHaveLength(0);

  fetchMock
    .mockResolvedValueOnce(jsonResponse({ project_id: 42, step: "PORTRAITS", status: "accepted" }, 202))
    .mockResolvedValueOnce(
      jsonResponse({
        project: projectDetail({
          pipeline_progress: "CHARACTERS_GENERATED",
          current_step: "PORTRAITS",
          step_state: "RUNNING",
          characters: [character({ id: 10, name: "Ada", portrait_status: "RUNNING" })]
        })
      })
    );

  fireEvent.click(screen.getByRole("button", { name: "Recover portraits" }));
  expect(await screen.findByText("Generating portraits...")).toBeVisible();
  expect(runStepPostCalls(fetchMock, "PORTRAITS")).toHaveLength(1);
});

test("keeps completed stages visible without rerun actions", async () => {
  renderSelectedProject(
    projectDetail({
      pipeline_progress: "PORTRAITS_GENERATED",
      current_step: "CHAPTERS",
      art_style: "Soft watercolor",
      characters: [
        character({ id: 10, name: "Ada", portrait_status: "COMPLETED", portrait_available: true })
      ]
    })
  );

  expect(await screen.findByText("Soft watercolor")).toBeVisible();
  expect(within(screen.getByRole("region", { name: "Characters" })).getByText("Ada")).toBeVisible();
  expect(screen.getByRole("button", { name: "Generate chapter" })).toBeVisible();
  expect(screen.queryByRole("button", { name: "Generate style" })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Generate characters" })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Generate portraits" })).not.toBeInTheDocument();
});

test("sends STYLE guidance and sends null for blank STYLE guidance", async () => {
  const fetchMock = renderSelectedProject(baseProjectDetail);
  await screen.findByRole("button", { name: "Generate style" });
  fetchMock
    .mockResolvedValueOnce(jsonResponse({ project_id: 42, step: "STYLE", status: "accepted" }, 202))
    .mockResolvedValueOnce(jsonResponse({ project: projectDetail({ step_state: "RUNNING" }) }));

  fireEvent.change(screen.getByLabelText("Style guidance (optional)"), {
    target: { value: "Warm watercolor storybook" }
  });
  fireEvent.click(screen.getByRole("button", { name: "Generate style" }));

  await screen.findByText("Generating style...");
  expect(JSON.parse(String(runStepPostCalls(fetchMock, "STYLE")[0][1]?.body))).toEqual({
    style: "Warm watercolor storybook"
  });

  cleanup();
  window.history.replaceState(null, "", "/");
  const blankFetchMock = renderSelectedProject(baseProjectDetail);
  await screen.findByRole("button", { name: "Generate style" });
  blankFetchMock
    .mockResolvedValueOnce(jsonResponse({ project_id: 42, step: "STYLE", status: "accepted" }, 202))
    .mockResolvedValueOnce(jsonResponse({ project: projectDetail({ step_state: "RUNNING" }) }));

  fireEvent.click(screen.getByRole("button", { name: "Generate style" }));

  await screen.findByText("Generating style...");
  expect(JSON.parse(String(runStepPostCalls(blankFetchMock, "STYLE")[0][1]?.body))).toEqual({
    style: null
  });
});

test("renders characters with name and image prompt", async () => {
  renderSelectedProject(
    projectDetail({
      pipeline_progress: "CHARACTERS_GENERATED",
      current_step: "PORTRAITS",
      characters: [character({ id: 10, name: "Ada", image_prompt: "Ada in a green scarf" })]
    })
  );

  const charactersSection = await screen.findByRole("region", { name: "Characters" });
  expect(within(charactersSection).getByText("Ada")).toBeVisible();
  expect(within(charactersSection).getByText("Ada in a green scarf")).toBeVisible();
});

test("renders portrait image, status, and error from public fields", async () => {
  renderSelectedProject(
    projectDetail({
      pipeline_progress: "CHARACTERS_GENERATED",
      current_step: "PORTRAITS",
      step_state: "FAILED",
      characters: [
        character({ id: 10, name: "Ada", portrait_status: "COMPLETED", portrait_available: true }),
        character({
          id: 11,
          name: "Charles",
          portrait_status: "FAILED",
          portrait_error: "Portrait failed"
        })
      ]
    })
  );

  const portrait = (await screen.findByRole("img", { name: "Ada portrait" })) as HTMLImageElement;
  expect(portrait.getAttribute("src")).toBe("/api/projects/42/characters/10/portrait");
  fireEvent.error(portrait);
  expect(screen.getByText("Portrait image could not be displayed.")).toBeVisible();
  const portraitsSection = screen.getByRole("region", { name: "Portraits" });
  expect(within(portraitsSection).getByText("Failed")).toBeVisible();
  expect(within(portraitsSection).getByText("Portrait failed")).toBeVisible();
});

test("renders chapter output", async () => {
  renderSelectedProject(
    projectDetail({
      pipeline_progress: "CHAPTERS_GENERATED",
      current_step: "ILLUSTRATIONS",
      chapter_name: "Riverbank Morning",
      chapter_prompt: "Mole and Rat beside the winter river"
    })
  );

  expect(await screen.findByText("Riverbank Morning")).toBeVisible();
  expect(screen.getByText("Mole and Rat beside the winter river")).toBeVisible();
});

test("renders the final illustration endpoint when available", async () => {
  renderSelectedProject(
    projectDetail({
      pipeline_progress: "DONE",
      current_step: null,
      chapter_name: "Riverbank Morning",
      illustration_available: true
    })
  );

  const illustration = (await screen.findByRole("img", {
    name: "Chapter illustration for Riverbank Morning"
  })) as HTMLImageElement;
  expect(illustration.getAttribute("src")).toBe("/api/projects/42/illustration");
  fireEvent.error(illustration);
  expect(screen.getByText("Illustration image could not be displayed.")).toBeVisible();
});

test("renders DONE as completion with no pipeline action", async () => {
  renderSelectedProject(
    projectDetail({
      pipeline_progress: "DONE",
      current_step: null,
      illustration_available: true
    })
  );

  expect(await screen.findByText("Pipeline complete")).toBeVisible();
  expect(screen.getByText("All five illustration steps are complete.")).toBeVisible();
  const stepList = screen.getByRole("list", { name: "Pipeline steps" });
  expect(within(stepList).getAllByRole("listitem")).toHaveLength(5);
  expect(pipelineActionButtons()).toHaveLength(0);
});

function installAuthenticatedEmptySession() {
  const fetchMock = installFetchMock();
  fetchMock
    .mockResolvedValueOnce(jsonResponse({ user }))
    .mockResolvedValueOnce(jsonResponse({ projects: [] }));
  return fetchMock;
}

function installFetchMock() {
  const fetchMock = vi.fn<
    (input: RequestInfo | URL, init?: RequestInit) => Promise<Response>
  >(() =>
    Promise.reject(new Error("Unexpected fetch call"))
  );
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function renderSelectedProject(detail: ProjectDetail) {
  window.history.replaceState(null, "", `/?project=${detail.id}`);
  const fetchMock = installFetchMock();
  fetchMock
    .mockResolvedValueOnce(jsonResponse({ user }))
    .mockResolvedValueOnce(jsonResponse({ projects: [projectListItem(detail)] }))
    .mockResolvedValueOnce(jsonResponse({ project: detail }));
  render(<App />);
  return fetchMock;
}

function projectDetail(overrides: Partial<ProjectDetail> = {}): ProjectDetail {
  return {
    ...baseProjectDetail,
    ...overrides
  };
}

function projectListItem(detail: ProjectDetail): ProjectListItem {
  return {
    id: detail.id,
    title: detail.title,
    pipeline_progress: detail.pipeline_progress,
    current_step: detail.current_step,
    step_state: detail.step_state,
    created_at: detail.created_at,
    updated_at: detail.updated_at
  };
}

function character(overrides: Partial<ProjectDetail["characters"][number]> = {}) {
  return {
    id: 10,
    position: 0,
    name: "Ada",
    image_prompt: "Ada in a green scarf",
    portrait_status: "PENDING" as const,
    portrait_available: false,
    portrait_error: null,
    ...overrides
  };
}

function pipelineActionButtons() {
  return screen
    .queryAllByRole("button")
    .filter((button) => /^(Generate|Retry|Recover) /.test(button.textContent ?? ""));
}

function runStepPostCalls(fetchMock: FetchMock, step?: string) {
  return fetchMock.mock.calls.filter(([url, init]) => {
    const method = init?.method ?? "GET";
    const requestUrl = String(url);
    return (
      method === "POST" &&
      requestUrl.includes("/steps/") &&
      requestUrl.endsWith(step ? `/steps/${step}/run` : "/run")
    );
  });
}

function projectDetailGetCalls(fetchMock: FetchMock) {
  return fetchMock.mock.calls.filter(([url, init]) => {
    const method = init?.method ?? "GET";
    return method === "GET" && String(url) === "/api/projects/42";
  });
}

function delay(ms: number) {
  return new Promise((resolve) => window.setTimeout(resolve, ms));
}

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" }
  });
}

function postedProjectFormData(fetchMock: FetchMock): FormData {
  const postCall = fetchMock.mock.calls.find(
    ([url, init]) => url === "/api/projects" && init?.method === "POST"
  );
  expect(postCall).toBeDefined();
  const body = postCall?.[1]?.body;
  expect(body).toBeInstanceOf(FormData);
  return body as FormData;
}

async function expectBookTextVisible() {
  const summary = await screen.findByText("View original book");
  const details = summary.closest("details");
  if (details && !details.open) {
    fireEvent.click(summary);
  }

  await waitFor(() => {
    expect(
      screen.getByText((_content, element) => {
        return element?.textContent === baseProjectDetail.book_text;
      })
    ).toBeVisible();
  });
}
