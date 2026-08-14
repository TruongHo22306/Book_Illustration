from __future__ import annotations

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dependencies import get_current_user, get_db
from app.models import Project, User
from app.schemas import CharacterRead, ProjectDetailRead, ProjectListItem, ProjectListRead, ProjectRead
from app.storage import delete_book_text, read_book_text, write_book_text


router = APIRouter(prefix="/api/projects", tags=["projects"])
UNPROCESSABLE_ENTITY = 422


def validate_title(title: str) -> str:
    trimmed_title = title.strip()
    if not trimmed_title:
        raise HTTPException(status_code=UNPROCESSABLE_ENTITY, detail="Title is required")
    return trimmed_title


def decode_uploaded_text(book_file: UploadFile) -> str:
    filename = book_file.filename or ""
    if Path(filename).suffix.lower() != ".txt":
        raise HTTPException(status_code=UNPROCESSABLE_ENTITY, detail="Only .txt files are supported")

    contents = book_file.file.read()
    try:
        text = contents.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise HTTPException(
            status_code=UNPROCESSABLE_ENTITY,
            detail="Uploaded file must be valid UTF-8",
        ) from exc

    if not text.strip():
        raise HTTPException(status_code=UNPROCESSABLE_ENTITY, detail="Book text is required")

    return text


def extract_book_text(book_text: str | None, book_file: UploadFile | None) -> str:
    has_text = book_text is not None
    has_file = book_file is not None
    if has_text == has_file:
        raise HTTPException(
            status_code=UNPROCESSABLE_ENTITY,
            detail="Supply exactly one of book_text or book_file",
        )

    if book_text is not None:
        if not book_text.strip():
            raise HTTPException(status_code=UNPROCESSABLE_ENTITY, detail="Book text is required")
        return book_text

    assert book_file is not None
    return decode_uploaded_text(book_file)


def serialize_project_list_item(project: Project) -> ProjectListItem:
    return ProjectListItem(
        id=project.id,
        title=project.title,
        pipeline_progress=project.pipeline_progress,
        current_step=project.current_step,
        step_state=project.step_state,
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


def serialize_project_detail(project: Project) -> ProjectDetailRead:
    return ProjectDetailRead(
        **serialize_project_list_item(project).model_dump(),
        book_text=read_book_text(project.book_path),
        art_style=project.art_style,
        step_started_at=project.step_started_at,
        last_error=project.last_error,
        chapter_name=project.chapter_name,
        chapter_prompt=project.chapter_prompt,
        illustration_available=project.illustration_path is not None,
        characters=[
            CharacterRead(
                id=character.id,
                position=character.position,
                name=character.name,
                image_prompt=character.image_prompt,
                portrait_status=character.portrait_status,
                portrait_available=character.portrait_path is not None,
                portrait_error=character.portrait_error,
            )
            for character in sorted(project.characters, key=lambda item: item.position)
        ],
    )


@router.get("", response_model=ProjectListRead)
def list_projects(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectListRead:
    projects = db.scalars(
        select(Project)
        .where(Project.user_id == current_user.id)
        .order_by(Project.created_at.desc(), Project.id.desc())
    ).all()
    return ProjectListRead(
        projects=[serialize_project_list_item(project) for project in projects]
    )


@router.post("", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
def create_project(
    title: Annotated[str, Form()],
    book_text: Annotated[str | None, Form()] = None,
    book_file: Annotated[UploadFile | None, File()] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectRead:
    trimmed_title = validate_title(title)
    text = extract_book_text(book_text, book_file)
    book_path = write_book_text(current_user.id, text)

    project = Project(
        user_id=current_user.id,
        title=trimmed_title,
        book_path=book_path,
    )
    try:
        db.add(project)
        db.commit()
    except Exception:
        db.rollback()
        delete_book_text(book_path)
        raise

    db.refresh(project)
    return ProjectRead(project=serialize_project_detail(project))


@router.get("/{project_id}", response_model=ProjectRead)
def get_project(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectRead:
    project = db.scalars(
        select(Project).where(
            Project.id == project_id,
            Project.user_id == current_user.id,
        )
    ).one_or_none()
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    return ProjectRead(project=serialize_project_detail(project))
