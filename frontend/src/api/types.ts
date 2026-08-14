export type PipelineProgress =
  | "CREATED"
  | "STYLE_SET"
  | "CHARACTERS_GENERATED"
  | "PORTRAITS_GENERATED"
  | "CHAPTERS_GENERATED"
  | "DONE";

export type PipelineStep =
  | "STYLE"
  | "CHARACTERS"
  | "PORTRAITS"
  | "CHAPTERS"
  | "ILLUSTRATIONS";

export type StepState = "IDLE" | "RUNNING" | "FAILED" | "STRANDED";

export type PortraitStatus = "PENDING" | "RUNNING" | "COMPLETED" | "FAILED";

export interface User {
  id: number;
  name: string;
  email: string;
}

export interface SessionResponse {
  user: User;
}

export interface ProjectListItem {
  id: number;
  title: string;
  pipeline_progress: PipelineProgress;
  current_step: PipelineStep | null;
  step_state: StepState;
  created_at: string;
  updated_at: string;
}

export interface ProjectListResponse {
  projects: ProjectListItem[];
}

export interface CharacterRead {
  id: number;
  position: number;
  name: string;
  image_prompt: string;
  portrait_status: PortraitStatus;
  portrait_available: boolean;
  portrait_error: string | null;
}

export interface ProjectDetail extends ProjectListItem {
  book_text: string;
  art_style: string | null;
  step_started_at: string | null;
  last_error: string | null;
  chapter_name: string | null;
  chapter_prompt: string | null;
  illustration_available: boolean;
  characters: CharacterRead[];
}

export interface ProjectDetailResponse {
  project: ProjectDetail;
}

export interface RunStepResponse {
  project_id: number;
  step: PipelineStep;
  status: "accepted";
}

export interface RunStepInput {
  style?: string | null;
}

export type CreateProjectInput =
  | { title: string; mode: "text"; bookText: string }
  | { title: string; mode: "file"; bookFile: File };
