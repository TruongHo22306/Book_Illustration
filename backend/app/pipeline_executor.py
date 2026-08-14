from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.generation import GenerationClient, UploadedBook, get_generation_client
from app.models import Character, Project
from app.pipeline import CurrentStep, PipelineProgress, PortraitState, StepState
from app.pipeline_control import (
    PipelineConflictError,
    ProjectNotFoundError,
    mark_step_failed,
    mark_step_succeeded,
)
from app.storage import (
    delete_generated_file,
    resolve_storage_path,
    write_generated_image,
)


MAX_CHARACTERS = 2
MAX_CHAPTERS = 1
MAX_ERROR_LENGTH = 1000


def execute_pipeline_step(
    project_id: int,
    step: CurrentStep | str,
    style_hint: str | None = None,
) -> None:
    requested_step = _normalize_step(step)
    with SessionLocal() as session:
        try:
            client = get_generation_client()
            if requested_step == CurrentStep.STYLE:
                _execute_style(session, client, project_id, style_hint)
            elif requested_step == CurrentStep.CHARACTERS:
                _execute_characters(session, client, project_id)
            elif requested_step == CurrentStep.PORTRAITS:
                _execute_portraits(session, client, project_id)
            elif requested_step == CurrentStep.CHAPTERS:
                _execute_chapters(session, client, project_id)
            elif requested_step == CurrentStep.ILLUSTRATIONS:
                _execute_illustrations(session, client, project_id)
        except Exception as exc:
            session.rollback()
            _mark_failed_if_possible(session, project_id, requested_step, exc)


def _execute_style(
    session: Session,
    client: GenerationClient,
    project_id: int,
    style_hint: str | None,
) -> None:
    project = _load_running_project(
        session,
        project_id,
        CurrentStep.STYLE,
        PipelineProgress.CREATED,
    )

    if project.gemini_file_name is None or project.gemini_file_uri is None:
        uploaded_book = client.upload_book(resolve_storage_path(project.book_path))
        project.gemini_file_name = uploaded_book.name
        project.gemini_file_uri = uploaded_book.uri
        session.commit()
        project = _load_running_project(
            session,
            project_id,
            CurrentStep.STYLE,
            PipelineProgress.CREATED,
        )

    if project.text_interaction_id is None:
        uploaded_book = UploadedBook(
            name=project.gemini_file_name or "",
            uri=project.gemini_file_uri or "",
        )
        book_context = client.create_book_context(uploaded_book)
        project.text_interaction_id = book_context.interaction_id
        session.commit()
        project = _load_running_project(
            session,
            project_id,
            CurrentStep.STYLE,
            PipelineProgress.CREATED,
        )

    result = client.generate_style(project.text_interaction_id, style_hint)
    project.art_style = result.text
    project.text_interaction_id = result.interaction_id
    mark_step_succeeded(session, project.id, CurrentStep.STYLE)
    session.commit()


def _execute_characters(
    session: Session,
    client: GenerationClient,
    project_id: int,
) -> None:
    project = _load_running_project(
        session,
        project_id,
        CurrentStep.CHARACTERS,
        PipelineProgress.STYLE_SET,
    )
    result = client.generate_characters(
        art_style=project.art_style,
        previous_interaction_id=project.text_interaction_id,
    )
    items = result.items[:MAX_CHARACTERS]
    if not items:
        raise RuntimeError("Character generation returned no characters")

    for position, item in enumerate(items):
        session.add(
            Character(
                project_id=project.id,
                position=position,
                name=item.name,
                image_prompt=item.prompt,
                portrait_status=PortraitState.PENDING.value,
            )
        )

    project.text_interaction_id = result.interaction_id
    mark_step_succeeded(session, project.id, CurrentStep.CHARACTERS)
    session.commit()


def _execute_portraits(
    session: Session,
    client: GenerationClient,
    project_id: int,
) -> None:
    project = _load_running_project(
        session,
        project_id,
        CurrentStep.PORTRAITS,
        PipelineProgress.CHARACTERS_GENERATED,
    )
    if project.image_interaction_id is None:
        image_context = client.initialize_image_context(project.art_style)
        project.image_interaction_id = image_context.interaction_id
        session.commit()
        project = _load_running_project(
            session,
            project_id,
            CurrentStep.PORTRAITS,
            PipelineProgress.CHARACTERS_GENERATED,
        )

    character_ids = session.scalars(
        select(Character.id)
        .where(Character.project_id == project.id)
        .order_by(Character.position.asc())
    ).all()

    for character_id in character_ids:
        character = session.get(Character, character_id)
        if character is None:
            continue
        if character.portrait_status == PortraitState.COMPLETED.value:
            continue

        character.portrait_status = PortraitState.RUNNING.value
        character.portrait_error = None
        session.commit()

        project = _load_running_project(
            session,
            project_id,
            CurrentStep.PORTRAITS,
            PipelineProgress.CHARACTERS_GENERATED,
        )
        character = session.get(Character, character_id)
        if character is None:
            continue

        try:
            result = client.generate_portrait(
                character_name=character.name,
                image_prompt=character.image_prompt,
                art_style=project.art_style,
                previous_interaction_id=project.image_interaction_id,
            )
            portrait_path = write_generated_image(
                project_id=project.id,
                category="portraits",
                image_bytes=result.image_bytes,
                mime_type=result.mime_type,
            )
            character.portrait_status = PortraitState.COMPLETED.value
            character.portrait_path = portrait_path
            character.portrait_error = None
            project.image_interaction_id = result.interaction_id
            try:
                session.commit()
            except Exception:
                session.rollback()
                delete_generated_file(portrait_path)
                raise
        except Exception as exc:
            session.rollback()
            _mark_portrait_failed(session, project_id, character_id, exc)
            return

    project = _load_running_project(
        session,
        project_id,
        CurrentStep.PORTRAITS,
        PipelineProgress.CHARACTERS_GENERATED,
    )
    mark_step_succeeded(session, project.id, CurrentStep.PORTRAITS)
    session.commit()


def _execute_chapters(
    session: Session,
    client: GenerationClient,
    project_id: int,
) -> None:
    project = _load_running_project(
        session,
        project_id,
        CurrentStep.CHAPTERS,
        PipelineProgress.PORTRAITS_GENERATED,
    )
    result = client.generate_chapters(
        previous_interaction_id=project.text_interaction_id,
    )
    chapters = result.items[:MAX_CHAPTERS]
    if not chapters:
        raise RuntimeError("Chapter generation returned no chapter")

    chapter = chapters[0]
    project.chapter_name = chapter.name
    project.chapter_prompt = chapter.prompt
    project.text_interaction_id = result.interaction_id
    mark_step_succeeded(session, project.id, CurrentStep.CHAPTERS)
    session.commit()


def _execute_illustrations(
    session: Session,
    client: GenerationClient,
    project_id: int,
) -> None:
    project = _load_running_project(
        session,
        project_id,
        CurrentStep.ILLUSTRATIONS,
        PipelineProgress.CHAPTERS_GENERATED,
    )
    if not project.chapter_prompt:
        raise RuntimeError("Chapter prompt is required before illustration generation")

    illustration_context = client.prepare_chapter_illustration_context(
        chapter_name=project.chapter_name or "Chapter",
        chapter_prompt=project.chapter_prompt,
        art_style=project.art_style,
        previous_interaction_id=project.image_interaction_id,
    )
    result = client.generate_illustration(
        chapter_name=project.chapter_name or "Chapter",
        chapter_prompt=project.chapter_prompt,
        art_style=project.art_style,
        previous_interaction_id=illustration_context.interaction_id,
    )
    illustration_path = write_generated_image(
        project_id=project.id,
        category="illustrations",
        image_bytes=result.image_bytes,
        mime_type=result.mime_type,
    )
    project.illustration_path = illustration_path
    project.image_interaction_id = result.interaction_id
    try:
        mark_step_succeeded(session, project.id, CurrentStep.ILLUSTRATIONS)
        session.commit()
    except Exception:
        session.rollback()
        delete_generated_file(illustration_path)
        raise


def _load_running_project(
    session: Session,
    project_id: int,
    expected_step: CurrentStep,
    expected_progress: PipelineProgress,
) -> Project:
    project = session.get(Project, project_id)
    if project is None:
        raise ProjectNotFoundError("Project not found")

    if (
        project.pipeline_progress != expected_progress.value
        or project.current_step != expected_step.value
        or project.step_state != StepState.RUNNING.value
    ):
        raise PipelineConflictError("Project is not claimed for this step")

    return project


def _mark_portrait_failed(
    session: Session,
    project_id: int,
    character_id: int,
    exc: Exception,
) -> None:
    message = _bounded_error_message(exc)
    character = session.get(Character, character_id)
    if character is not None:
        character.portrait_status = PortraitState.FAILED.value
        character.portrait_error = message

    mark_step_failed(session, project_id, CurrentStep.PORTRAITS, message)
    session.commit()


def _mark_failed_if_possible(
    session: Session,
    project_id: int,
    step: CurrentStep,
    exc: Exception,
) -> None:
    project = session.get(Project, project_id)
    if (
        project is None
        or project.current_step != step.value
        or project.step_state != StepState.RUNNING.value
    ):
        return

    try:
        mark_step_failed(session, project_id, step, _bounded_error_message(exc))
        session.commit()
    except Exception:
        session.rollback()


def _normalize_step(step: CurrentStep | str) -> CurrentStep:
    return step if isinstance(step, CurrentStep) else CurrentStep(step)


def _bounded_error_message(exc: Exception) -> str:
    message = str(exc).strip()
    if not message:
        message = "Pipeline step failed"
    return message[:MAX_ERROR_LENGTH]
