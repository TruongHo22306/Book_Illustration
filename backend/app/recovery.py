from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models import Project
from app.pipeline import StepState


def recover_stranded_projects(session: Session) -> int:
    result = session.execute(
        update(Project)
        .where(Project.step_state == StepState.RUNNING.value)
        .values(step_state=StepState.STRANDED.value)
    )
    session.commit()
    return result.rowcount or 0
