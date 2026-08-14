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

  fireEvent.click(await screen.findByRole("button", { name: /Wind in the Willows/ }));

  await expectBookTextVisible();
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
  const fetchMock = installFetchMock();
  fetchMock
    .mockResolvedValueOnce(jsonResponse({ user }))
    .mockResolvedValueOnce(jsonResponse({ projects: [baseProject] }))
    .mockResolvedValueOnce(jsonResponse({ project: baseProjectDetail }));

  render(<App />);

  fireEvent.click(await screen.findByRole("button", { name: /Wind in the Willows/ }));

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
  await waitFor(() => {
    expect(
      screen.getByText((_content, element) => {
        return element?.textContent === baseProjectDetail.book_text;
      })
    ).toBeVisible();
  });
}
