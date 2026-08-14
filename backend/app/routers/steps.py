from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Body, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.dependencies import get_current_user, get_db
from app.models import User
from app.pipeline import CurrentStep
from app.pipeline_control import PipelineConflictError, ProjectNotFoundError, claim_step
from app.pipeline_executor import execute_pipeline_step
from app.schemas import StepRunAccepted, StepRunRequest


router = APIRouter(prefix="/api/projects", tags=["pipeline"])
UNPROCESSABLE_ENTITY = 422


@router.post(
    "/{project_id}/steps/{step}/run",
    response_model=StepRunAccepted,
    status_code=status.HTTP_202_ACCEPTED,
)
def run_project_step(
    project_id: int,
    step: str,
    background_tasks: BackgroundTasks,
    payload: StepRunRequest | None = Body(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StepRunAccepted:
    requested_step = _parse_step(step)
    style_hint = _validate_style_hint(payload, requested_step)

    try:
        claim_step(db, current_user.id, project_id, requested_step)
        db.commit()
    except ProjectNotFoundError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        ) from exc
    except PipelineConflictError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Pipeline step cannot be run",
        ) from exc

    background_tasks.add_task(
        execute_pipeline_step,
        project_id,
        requested_step,
        style_hint,
    )
    return StepRunAccepted(
        project_id=project_id,
        step=requested_step.value,
        status="accepted",
    )


def _parse_step(step: str) -> CurrentStep:
    try:
        return CurrentStep(step)
    except ValueError as exc:
        raise HTTPException(
            status_code=UNPROCESSABLE_ENTITY,
            detail="Unknown pipeline step",
        ) from exc


def _validate_style_hint(
    payload: StepRunRequest | None,
    requested_step: CurrentStep,
) -> str | None:
    if payload is None or payload.style is None:
        return None

    style_hint = payload.style.strip()
    if not style_hint:
        return None

    if requested_step != CurrentStep.STYLE:
        raise HTTPException(
            status_code=UNPROCESSABLE_ENTITY,
            detail="Style input is only valid for STYLE",
        )

    return style_hint
