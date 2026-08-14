import type { PipelineStep, PortraitStatus, ProjectDetail, StepState } from "../../api/types";

export const STEP_LABELS: Record<PipelineStep, string> = {
  STYLE: "style",
  CHARACTERS: "characters",
  PORTRAITS: "portraits",
  CHAPTERS: "chapter",
  ILLUSTRATIONS: "illustration"
};

export const STEP_TITLES: Record<PipelineStep, string> = {
  STYLE: "Style",
  CHARACTERS: "Characters",
  PORTRAITS: "Portraits",
  CHAPTERS: "Chapters",
  ILLUSTRATIONS: "Illustrations"
};

export function currentStepTitle(project: ProjectDetail): string {
  return project.current_step ? STEP_TITLES[project.current_step] : "Complete";
}

export function actionLabel(step: PipelineStep, state: StepState): string | null {
  if (state === "IDLE") {
    return `Generate ${STEP_LABELS[step]}`;
  }
  if (state === "FAILED") {
    return `Retry ${STEP_LABELS[step]}`;
  }
  if (state === "STRANDED") {
    return `Recover ${STEP_LABELS[step]}`;
  }
  return null;
}

export function runningCopy(step: PipelineStep): string {
  return `Generating ${STEP_LABELS[step]}...`;
}

export function humanizeState(state: string): string {
  return state.charAt(0) + state.slice(1).toLowerCase();
}

export function humanizeProgress(progress: string): string {
  return progress
    .toLowerCase()
    .split("_")
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(" ");
}

export function portraitStatusLabel(status: PortraitStatus): string {
  if (status === "RUNNING") {
    return "Generating";
  }
  return humanizeState(status);
}
