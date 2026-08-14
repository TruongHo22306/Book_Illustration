from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from queue import Empty, Queue
from threading import Barrier, Thread

import pytest
from sqlalchemy.orm import Session, sessionmaker

from app.database import create_database_engine, init_db
from app.models import Character, Project, User
from app.pipeline import CurrentStep, PipelineProgress, PortraitState, StepState
from app.pipeline_control import (
    PipelineConflictError,
    ProjectNotFoundError,
    claim_step,
    mark_step_failed,
    mark_step_succeeded,
)
from app.recovery import recover_stranded_projects


def sqlite_url(path: Path) -> str:
    return f"sqlite:///{path.as_posix()}"


@pytest.fixture
def db_engine(tmp_path: Path):
    engine = create_database_engine(sqlite_url(tmp_path / "pipeline_control.db"))
    init_db(engine)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def session_factory(db_engine):
    return sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=db_engine,
    )


@pytest.fixture
def db_session(session_factory) -> Iterator[Session]:
    with session_factory() as session:
        yield session


def create_user(
    session: Session,
    email: str = "reader@example.com",
    name: str = "Reader",
) -> User:
    user = User(name=name, email=email)
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def create_project(session: Session, user: User, **overrides: object) -> Project:
    project = Project(
        user_id=user.id,
        title=str(overrides.pop("title", "Book")),
        book_path=str(overrides.pop("book_path", "books/book.txt")),
        **overrides,
    )
    session.add(project)
    session.commit()
    session.refresh(project)
    return project


def test_claim_initial_style_succeeds_from_created_idle(db_session: Session) -> None:
    user = create_user(db_session)
    project = create_project(db_session, user)

    claim_step(db_session, user.id, project.id, CurrentStep.STYLE)
    db_session.refresh(project)

    assert project.pipeline_progress == PipelineProgress.CREATED.value
    assert project.current_step == CurrentStep.STYLE.value
    assert project.step_state == StepState.RUNNING.value
    assert project.step_started_at is not None
    assert project.last_error is None


def test_cannot_claim_characters_while_current_step_is_style(
    db_session: Session,
) -> None:
    user = create_user(db_session)
    project = create_project(db_session, user)

    with pytest.raises(PipelineConflictError):
        claim_step(db_session, user.id, project.id, CurrentStep.CHARACTERS)

    db_session.refresh(project)
    assert project.pipeline_progress == PipelineProgress.CREATED.value
    assert project.current_step == CurrentStep.STYLE.value
    assert project.step_state == StepState.IDLE.value


def test_cannot_claim_future_step(db_session: Session) -> None:
    user = create_user(db_session)
    project = create_project(db_session, user)

    with pytest.raises(PipelineConflictError):
        claim_step(db_session, user.id, project.id, CurrentStep.PORTRAITS)

    db_session.refresh(project)
    assert project.pipeline_progress == PipelineProgress.CREATED.value
    assert project.current_step == CurrentStep.STYLE.value
    assert project.step_state == StepState.IDLE.value


def test_cannot_claim_completed_step_after_progression_advances(
    db_session: Session,
) -> None:
    user = create_user(db_session)
    project = create_project(db_session, user)
    claim_step(db_session, user.id, project.id, CurrentStep.STYLE)
    mark_step_succeeded(db_session, project.id, CurrentStep.STYLE)

    with pytest.raises(PipelineConflictError):
        claim_step(db_session, user.id, project.id, CurrentStep.STYLE)

    db_session.refresh(project)
    assert project.pipeline_progress == PipelineProgress.STYLE_SET.value
    assert project.current_step == CurrentStep.CHARACTERS.value
    assert project.step_state == StepState.IDLE.value


def test_duplicate_claim_conflicts_and_preserves_started_at(
    db_session: Session,
) -> None:
    user = create_user(db_session)
    project = create_project(db_session, user)
    claim_step(db_session, user.id, project.id, CurrentStep.STYLE)
    db_session.refresh(project)
    first_started_at = project.step_started_at

    with pytest.raises(PipelineConflictError):
        claim_step(db_session, user.id, project.id, CurrentStep.STYLE)

    db_session.refresh(project)
    assert project.step_state == StepState.RUNNING.value
    assert project.step_started_at == first_started_at


def test_claimed_step_can_transition_to_failed(db_session: Session) -> None:
    user = create_user(db_session)
    project = create_project(db_session, user)
    claim_step(db_session, user.id, project.id, CurrentStep.STYLE)

    mark_step_failed(db_session, project.id, CurrentStep.STYLE, "Renderer timed out")
    db_session.refresh(project)

    assert project.pipeline_progress == PipelineProgress.CREATED.value
    assert project.current_step == CurrentStep.STYLE.value
    assert project.step_state == StepState.FAILED.value
    assert project.last_error == "Renderer timed out"
    assert project.step_started_at is None


def test_failed_current_step_can_be_explicitly_claimed_again(
    db_session: Session,
) -> None:
    user = create_user(db_session)
    project = create_project(db_session, user)
    claim_step(db_session, user.id, project.id, CurrentStep.STYLE)
    mark_step_failed(db_session, project.id, CurrentStep.STYLE, "Temporary failure")
    db_session.refresh(project)
    assert project.step_state == StepState.FAILED.value

    claim_step(db_session, user.id, project.id, CurrentStep.STYLE)
    db_session.refresh(project)

    assert project.pipeline_progress == PipelineProgress.CREATED.value
    assert project.current_step == CurrentStep.STYLE.value
    assert project.step_state == StepState.RUNNING.value
    assert project.last_error is None
    assert project.step_started_at is not None


def test_stranded_current_step_can_be_explicitly_claimed_again(
    db_session: Session,
) -> None:
    user = create_user(db_session)
    project = create_project(
        db_session,
        user,
        step_state=StepState.STRANDED.value,
    )

    claim_step(db_session, user.id, project.id, CurrentStep.STYLE)
    db_session.refresh(project)

    assert project.pipeline_progress == PipelineProgress.CREATED.value
    assert project.current_step == CurrentStep.STYLE.value
    assert project.step_state == StepState.RUNNING.value


@pytest.mark.parametrize(
    (
        "before_progress",
        "step",
        "after_progress",
        "after_step",
    ),
    [
        (
            PipelineProgress.CREATED,
            CurrentStep.STYLE,
            PipelineProgress.STYLE_SET,
            CurrentStep.CHARACTERS,
        ),
        (
            PipelineProgress.STYLE_SET,
            CurrentStep.CHARACTERS,
            PipelineProgress.CHARACTERS_GENERATED,
            CurrentStep.PORTRAITS,
        ),
        (
            PipelineProgress.CHARACTERS_GENERATED,
            CurrentStep.PORTRAITS,
            PipelineProgress.PORTRAITS_GENERATED,
            CurrentStep.CHAPTERS,
        ),
        (
            PipelineProgress.PORTRAITS_GENERATED,
            CurrentStep.CHAPTERS,
            PipelineProgress.CHAPTERS_GENERATED,
            CurrentStep.ILLUSTRATIONS,
        ),
        (
            PipelineProgress.CHAPTERS_GENERATED,
            CurrentStep.ILLUSTRATIONS,
            PipelineProgress.DONE,
            None,
        ),
    ],
)
def test_success_transition_table_advances_exactly_one_step(
    db_session: Session,
    before_progress: PipelineProgress,
    step: CurrentStep,
    after_progress: PipelineProgress,
    after_step: CurrentStep | None,
) -> None:
    user = create_user(db_session)
    project = create_project(
        db_session,
        user,
        pipeline_progress=before_progress.value,
        current_step=step.value,
        step_state=StepState.RUNNING.value,
        step_started_at=None,
        last_error="old failure",
    )

    mark_step_succeeded(db_session, project.id, step)
    db_session.refresh(project)

    assert project.pipeline_progress == after_progress.value
    assert project.current_step == (after_step.value if after_step else None)
    assert project.step_state == StepState.IDLE.value
    assert project.step_started_at is None
    assert project.last_error is None


@pytest.mark.parametrize("state", [StepState.IDLE, StepState.FAILED, StepState.STRANDED])
def test_success_requires_running_state(
    db_session: Session,
    state: StepState,
) -> None:
    user = create_user(db_session)
    project = create_project(db_session, user, step_state=state.value)

    with pytest.raises(PipelineConflictError):
        mark_step_succeeded(db_session, project.id, CurrentStep.STYLE)

    db_session.refresh(project)
    assert project.pipeline_progress == PipelineProgress.CREATED.value
    assert project.current_step == CurrentStep.STYLE.value
    assert project.step_state == state.value


def test_success_rejects_wrong_current_step(db_session: Session) -> None:
    user = create_user(db_session)
    project = create_project(
        db_session,
        user,
        step_state=StepState.RUNNING.value,
    )

    with pytest.raises(PipelineConflictError):
        mark_step_succeeded(db_session, project.id, CurrentStep.CHARACTERS)

    db_session.refresh(project)
    assert project.pipeline_progress == PipelineProgress.CREATED.value
    assert project.current_step == CurrentStep.STYLE.value
    assert project.step_state == StepState.RUNNING.value


def test_success_cannot_skip_pipeline_order(db_session: Session) -> None:
    user = create_user(db_session)
    project = create_project(
        db_session,
        user,
        pipeline_progress=PipelineProgress.CREATED.value,
        current_step=CurrentStep.CHARACTERS.value,
        step_state=StepState.RUNNING.value,
    )

    with pytest.raises(PipelineConflictError):
        mark_step_succeeded(db_session, project.id, CurrentStep.CHARACTERS)

    db_session.refresh(project)
    assert project.pipeline_progress == PipelineProgress.CREATED.value
    assert project.current_step == CurrentStep.CHARACTERS.value
    assert project.step_state == StepState.RUNNING.value


def test_failure_requires_running_state(db_session: Session) -> None:
    user = create_user(db_session)
    project = create_project(db_session, user)

    with pytest.raises(PipelineConflictError):
        mark_step_failed(db_session, project.id, CurrentStep.STYLE, "Failure")

    db_session.refresh(project)
    assert project.pipeline_progress == PipelineProgress.CREATED.value
    assert project.current_step == CurrentStep.STYLE.value
    assert project.step_state == StepState.IDLE.value
    assert project.last_error is None


def test_failure_rejects_different_step_than_current_step(
    db_session: Session,
) -> None:
    user = create_user(db_session)
    project = create_project(
        db_session,
        user,
        step_state=StepState.RUNNING.value,
    )

    with pytest.raises(PipelineConflictError):
        mark_step_failed(db_session, project.id, CurrentStep.CHARACTERS, "Failure")

    db_session.refresh(project)
    assert project.pipeline_progress == PipelineProgress.CREATED.value
    assert project.current_step == CurrentStep.STYLE.value
    assert project.step_state == StepState.RUNNING.value
    assert project.last_error is None


def test_done_project_cannot_claim_any_pipeline_step(db_session: Session) -> None:
    user = create_user(db_session)
    project = create_project(db_session, user)
    project.pipeline_progress = PipelineProgress.DONE.value
    project.current_step = None
    db_session.commit()
    db_session.refresh(project)

    for step in CurrentStep:
        with pytest.raises(PipelineConflictError):
            claim_step(db_session, user.id, project.id, step)

    db_session.refresh(project)
    assert project.pipeline_progress == PipelineProgress.DONE.value
    assert project.current_step is None
    assert project.step_state == StepState.IDLE.value


def test_other_user_cannot_claim_project_and_receives_not_found(
    db_session: Session,
) -> None:
    first_user = create_user(db_session, email="first@example.com")
    second_user = create_user(db_session, email="second@example.com")
    project = create_project(db_session, first_user)

    with pytest.raises(ProjectNotFoundError):
        claim_step(db_session, second_user.id, project.id, CurrentStep.STYLE)

    db_session.refresh(project)
    assert project.step_state == StepState.IDLE.value


def test_recovered_stranded_step_can_be_claimed_explicitly(
    db_session: Session,
) -> None:
    user = create_user(db_session)
    project = create_project(
        db_session,
        user,
        step_state=StepState.RUNNING.value,
    )

    recovered_count = recover_stranded_projects(db_session)
    db_session.refresh(project)

    assert recovered_count == 1
    assert project.pipeline_progress == PipelineProgress.CREATED.value
    assert project.current_step == CurrentStep.STYLE.value
    assert project.step_state == StepState.STRANDED.value

    claim_step(db_session, user.id, project.id, CurrentStep.STYLE)
    db_session.refresh(project)

    assert project.pipeline_progress == PipelineProgress.CREATED.value
    assert project.current_step == CurrentStep.STYLE.value
    assert project.step_state == StepState.RUNNING.value


def test_concurrent_style_claim_has_exactly_one_winner(
    session_factory,
    db_session: Session,
) -> None:
    user = create_user(db_session)
    project = create_project(db_session, user)
    user_id = user.id
    project_id = project.id
    barrier = Barrier(2)
    results = Queue()

    def attempt_claim() -> None:
        with session_factory() as session:
            try:
                barrier.wait(timeout=5)
                claim_step(session, user_id, project_id, CurrentStep.STYLE)
                session.commit()
                results.put("winner")
            except PipelineConflictError:
                session.rollback()
                results.put("conflict")
            except BaseException as exc:
                session.rollback()
                results.put(exc)

    threads = [Thread(target=attempt_claim) for _ in range(2)]
    for thread in threads:
        thread.start()

    for thread in threads:
        thread.join(timeout=10)

    assert all(not thread.is_alive() for thread in threads)

    outcomes = []
    for _thread in threads:
        try:
            outcomes.append(results.get_nowait())
        except Empty:
            outcomes.append("missing-result")

    unexpected = [outcome for outcome in outcomes if outcome not in {"winner", "conflict"}]
    assert unexpected == []
    assert outcomes.count("winner") == 1
    assert outcomes.count("conflict") == 1

    db_session.expire_all()
    persisted_project = db_session.get(Project, project_id)
    assert persisted_project is not None
    assert persisted_project.pipeline_progress == PipelineProgress.CREATED.value
    assert persisted_project.current_step == CurrentStep.STYLE.value
    assert persisted_project.step_state == StepState.RUNNING.value


def test_pipeline_control_does_not_mutate_output_data(db_session: Session) -> None:
    user = create_user(db_session)
    project = create_project(
        db_session,
        user,
        art_style="Ink wash",
        gemini_file_name="files/book",
        gemini_file_uri="https://example.test/book",
        text_interaction_id="text-1",
        image_interaction_id="image-1",
        chapter_name="Chapter 1",
        chapter_prompt="A riverbank scene",
        illustration_path="illustrations/1.png",
        step_state=StepState.RUNNING.value,
    )
    character = Character(
        project_id=project.id,
        position=0,
        name="Mole",
        image_prompt="Adult mole",
        portrait_status=PortraitState.COMPLETED.value,
        portrait_path="portraits/1.png",
        portrait_error="old portrait warning",
    )
    db_session.add(character)
    db_session.commit()

    mark_step_failed(db_session, project.id, CurrentStep.STYLE, "Style failed")
    db_session.refresh(project)
    db_session.refresh(character)

    assert project.art_style == "Ink wash"
    assert project.gemini_file_name == "files/book"
    assert project.gemini_file_uri == "https://example.test/book"
    assert project.text_interaction_id == "text-1"
    assert project.image_interaction_id == "image-1"
    assert project.chapter_name == "Chapter 1"
    assert project.chapter_prompt == "A riverbank scene"
    assert project.illustration_path == "illustrations/1.png"
    assert character.portrait_status == PortraitState.COMPLETED.value
    assert character.portrait_path == "portraits/1.png"
    assert character.portrait_error == "old portrait warning"
