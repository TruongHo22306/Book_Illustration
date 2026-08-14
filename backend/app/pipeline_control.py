from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Final

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import Project
from app.pipeline import CurrentStep, PipelineProgress, StepState


CLAIMABLE_STEP_STATES: Final[tuple[str, ...]] = (
    StepState.IDLE.value,
    StepState.FAILED.value,
    StepState.STRANDED.value,
)
MAX_LAST_ERROR_LENGTH: Final[int] = 1000


class PipelineControlError(Exception):
    """Base exception for internal pipeline-control failures."""


class ProjectNotFoundError(PipelineControlError):
    """Raised when a project is absent or not owned by the supplied user."""


class PipelineConflictError(PipelineControlError):
    """Raised when a project exists but the requested state change is invalid."""


@dataclass(frozen=True)
class StepSuccessTransition:
    before_progress: PipelineProgress
    before_step: CurrentStep
    after_progress: PipelineProgress
    after_step: CurrentStep | None


SUCCESS_TRANSITIONS: Final[dict[CurrentStep, StepSuccessTransition]] = {
    CurrentStep.STYLE: StepSuccessTransition(
        before_progress=PipelineProgress.CREATED,
        before_step=CurrentStep.STYLE,
        after_progress=PipelineProgress.STYLE_SET,
        after_step=CurrentStep.CHARACTERS,
    ),
    CurrentStep.CHARACTERS: StepSuccessTransition(
        before_progress=PipelineProgress.STYLE_SET,
        before_step=CurrentStep.CHARACTERS,
        after_progress=PipelineProgress.CHARACTERS_GENERATED,
        after_step=CurrentStep.PORTRAITS,
    ),
    CurrentStep.PORTRAITS: StepSuccessTransition(
        before_progress=PipelineProgress.CHARACTERS_GENERATED,
        before_step=CurrentStep.PORTRAITS,
        after_progress=PipelineProgress.PORTRAITS_GENERATED,
        after_step=CurrentStep.CHAPTERS,
    ),
    CurrentStep.CHAPTERS: StepSuccessTransition(
        before_progress=PipelineProgress.PORTRAITS_GENERATED,
        before_step=CurrentStep.CHAPTERS,
        after_progress=PipelineProgress.CHAPTERS_GENERATED,
        after_step=CurrentStep.ILLUSTRATIONS,
    ),
    CurrentStep.ILLUSTRATIONS: StepSuccessTransition(
        before_progress=PipelineProgress.CHAPTERS_GENERATED,
        before_step=CurrentStep.ILLUSTRATIONS,
        after_progress=PipelineProgress.DONE,
        after_step=None,
    ),
}


def claim_step(
    session: Session,
    user_id: int,
    project_id: int,
    requested_step: CurrentStep | str,
) -> None:
    step = _normalize_step(requested_step)
    result = session.execute(
        update(Project)
        .where(
            Project.id == project_id,
            Project.user_id == user_id,
            Project.current_step == step.value,
            Project.step_state.in_(CLAIMABLE_STEP_STATES),
        )
        .values(
            step_state=StepState.RUNNING.value,
            step_started_at=_utc_now(),
            last_error=None,
        )
    )

    if result.rowcount == 1:
        return

    _raise_claim_failure(session, user_id, project_id)


def mark_step_succeeded(
    session: Session,
    project_id: int,
    expected_step: CurrentStep | str,
) -> None:
    step = _normalize_step(expected_step)
    transition = SUCCESS_TRANSITIONS[step]
    project = _get_project_for_transition(session, project_id)

    if (
        project.pipeline_progress != transition.before_progress.value
        or project.current_step != transition.before_step.value
        or project.step_state != StepState.RUNNING.value
    ):
        raise PipelineConflictError("Pipeline step cannot be marked successful")

    project.pipeline_progress = transition.after_progress.value
    project.current_step = (
        transition.after_step.value if transition.after_step is not None else None
    )
    project.step_state = StepState.IDLE.value
    project.step_started_at = None
    project.last_error = None
    session.flush()


def mark_step_failed(
    session: Session,
    project_id: int,
    expected_step: CurrentStep | str,
    error_message: str,
) -> None:
    step = _normalize_step(expected_step)
    project = _get_project_for_transition(session, project_id)

    if (
        project.current_step != step.value
        or project.step_state != StepState.RUNNING.value
    ):
        raise PipelineConflictError("Pipeline step cannot be marked failed")

    project.step_state = StepState.FAILED.value
    project.step_started_at = None
    project.last_error = _bounded_error_message(error_message)
    session.flush()


def _normalize_step(step: CurrentStep | str) -> CurrentStep:
    try:
        return step if isinstance(step, CurrentStep) else CurrentStep(step)
    except ValueError as exc:
        raise PipelineConflictError("Unknown pipeline step") from exc


def _raise_claim_failure(session: Session, user_id: int, project_id: int) -> None:
    owned_project_id = session.scalar(
        select(Project.id).where(
            Project.id == project_id,
            Project.user_id == user_id,
        )
    )
    if owned_project_id is None:
        raise ProjectNotFoundError("Project not found")

    raise PipelineConflictError("Pipeline step is not claimable")


def _get_project_for_transition(session: Session, project_id: int) -> Project:
    project = session.get(Project, project_id)
    if project is None:
        raise ProjectNotFoundError("Project not found")
    return project


def _bounded_error_message(error_message: str) -> str:
    message = str(error_message).strip()
    if not message:
        message = "Pipeline step failed"
    return message[:MAX_LAST_ERROR_LENGTH]


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)
