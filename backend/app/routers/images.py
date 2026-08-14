from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dependencies import get_current_user, get_db
from app.models import Character, Project, User
from app.storage import media_type_for_storage_path, read_storage_bytes


router = APIRouter(prefix="/api/projects", tags=["images"])


@router.get("/{project_id}/characters/{character_id}/portrait")
def get_character_portrait(
    project_id: int,
    character_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    character = db.scalars(
        select(Character)
        .join(Project, Character.project_id == Project.id)
        .where(
            Project.id == project_id,
            Project.user_id == current_user.id,
            Character.id == character_id,
            Character.project_id == project_id,
        )
    ).one_or_none()
    if character is None or character.portrait_path is None:
        raise _not_found()

    return _image_response(character.portrait_path)


@router.get("/{project_id}/illustration")
def get_project_illustration(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    project = db.scalars(
        select(Project).where(
            Project.id == project_id,
            Project.user_id == current_user.id,
        )
    ).one_or_none()
    if project is None or project.illustration_path is None:
        raise _not_found()

    return _image_response(project.illustration_path)


def _image_response(relative_path: str) -> Response:
    try:
        image_bytes = read_storage_bytes(relative_path)
        media_type = media_type_for_storage_path(relative_path)
    except (FileNotFoundError, ValueError) as exc:
        raise _not_found() from exc

    return Response(content=image_bytes, media_type=media_type)


def _not_found() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image not found")
