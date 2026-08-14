import type {
  CreateProjectInput,
  ProjectDetailResponse,
  ProjectListResponse,
  PipelineStep,
  RunStepInput,
  RunStepResponse,
  SessionResponse
} from "./types";

export class ApiError extends Error {
  readonly status: number | null;
  readonly body: unknown;

  constructor(message: string, status: number | null = null, body: unknown = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.body = body;
  }
}

export async function getSession(): Promise<SessionResponse> {
  return requestJson<SessionResponse>("/api/session");
}

export async function createSession(
  name: string,
  email: string
): Promise<SessionResponse> {
  return requestJson<SessionResponse>("/api/session", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, email })
  });
}

export async function deleteSession(): Promise<void> {
  await requestNoContent("/api/session", { method: "DELETE" });
}

export async function getProjects(): Promise<ProjectListResponse> {
  return requestJson<ProjectListResponse>("/api/projects");
}

export async function createProject(
  input: CreateProjectInput
): Promise<ProjectDetailResponse> {
  const formData = new FormData();
  formData.append("title", input.title);
  if (input.mode === "text") {
    formData.append("book_text", input.bookText);
  } else {
    formData.append("book_file", input.bookFile);
  }

  return requestJson<ProjectDetailResponse>("/api/projects", {
    method: "POST",
    body: formData
  });
}

export async function getProject(projectId: number): Promise<ProjectDetailResponse> {
  return requestJson<ProjectDetailResponse>(`/api/projects/${projectId}`);
}

export async function runProjectStep(
  projectId: number,
  step: PipelineStep,
  input?: RunStepInput
): Promise<RunStepResponse> {
  const requestInit: RequestInit = { method: "POST" };
  if (step === "STYLE" && input !== undefined) {
    requestInit.headers = { "Content-Type": "application/json" };
    requestInit.body = JSON.stringify({ style: input.style ?? null });
  }

  return requestJson<RunStepResponse>(
    `/api/projects/${projectId}/steps/${step}/run`,
    requestInit
  );
}

async function requestJson<T>(url: string, init: RequestInit = {}): Promise<T> {
  const response = await request(url, init);
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

async function requestNoContent(url: string, init: RequestInit = {}): Promise<void> {
  await request(url, init);
}

async function request(url: string, init: RequestInit = {}): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(url, {
      ...init,
      credentials: "include"
    });
  } catch (error) {
    throw new ApiError(
      error instanceof Error ? error.message : "Network request failed",
      null,
      null
    );
  }

  if (!response.ok) {
    const body = await readErrorBody(response);
    throw new ApiError(errorMessageFromBody(body, response.status), response.status, body);
  }

  return response;
}

async function readErrorBody(response: Response): Promise<unknown> {
  const contentType = response.headers.get("content-type") ?? "";
  if (contentType.includes("application/json")) {
    try {
      return await response.json();
    } catch {
      return null;
    }
  }

  try {
    const text = await response.text();
    return text || null;
  } catch {
    return null;
  }
}

function errorMessageFromBody(body: unknown, status: number): string {
  if (isRecord(body) && typeof body.detail === "string") {
    return body.detail;
  }

  if (typeof body === "string" && body.trim()) {
    return body;
  }

  return `Request failed with status ${status}`;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}
