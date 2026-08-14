import type { PipelineProgress, PipelineStep, ProjectDetail } from "../api/types";

const STEPS: Array<{ step: PipelineStep; label: string }> = [
  { step: "STYLE", label: "Style" },
  { step: "CHARACTERS", label: "Characters" },
  { step: "PORTRAITS", label: "Portraits" },
  { step: "CHAPTERS", label: "Chapters" },
  { step: "ILLUSTRATIONS", label: "Illustrations" }
];

const COMPLETED_STEP_COUNT_BY_PROGRESS: Record<PipelineProgress, number> = {
  CREATED: 0,
  STYLE_SET: 1,
  CHARACTERS_GENERATED: 2,
  PORTRAITS_GENERATED: 3,
  CHAPTERS_GENERATED: 4,
  DONE: 5
};

interface StepperProps {
  project: ProjectDetail;
}

export function Stepper({ project }: StepperProps) {
  const completedCount = COMPLETED_STEP_COUNT_BY_PROGRESS[project.pipeline_progress];

  return (
    <ol className="stepper" aria-label="Pipeline steps">
      {STEPS.map((item, index) => {
        const isComplete = index < completedCount;
        const isCurrent = project.current_step === item.step;
        const state = isComplete ? "complete" : isCurrent ? "current" : "pending";

        return (
          <li
            key={item.step}
            className={`stepper-item stepper-item-${state}${
              isCurrent ? ` stepper-item-${project.step_state.toLowerCase()}` : ""
            }`}
            aria-current={isCurrent ? "step" : undefined}
          >
            <span className="stepper-marker">{index + 1}</span>
            <span className="stepper-label">{item.label}</span>
          </li>
        );
      })}
    </ol>
  );
}
