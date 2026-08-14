from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.database import create_database_engine, init_db
from app.models import Character, Project, User
from app.pipeline import CurrentStep, PipelineProgress, PortraitState, StepState
from app.recovery import recover_stranded_projects


def sqlite_url(path: Path) -> str:
    return f"sqlite:///{path.as_posix()}"


@pytest.fixture
def db_engine(tmp_path: Path):
    engine = create_database_engine(sqlite_url(tmp_path / "test.db"))
    init_db(engine)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def db_session(db_engine) -> Iterator[Session]:
    testing_session_local = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=db_engine,
    )
    with testing_session_local() as session:
        yield session


def create_user(session: Session, email: str = "reader@example.com") -> User:
    user = User(name="Reader", email=email)
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def create_project(session: Session, user: User, **overrides: str) -> Project:
    project = Project(
        user_id=user.id,
        title=overrides.pop("title", "Book"),
        book_path=overrides.pop("book_path", "books/book.txt"),
        **overrides,
    )
    session.add(project)
    session.commit()
    session.refresh(project)
    return project


def test_database_initialization_creates_expected_schema(db_engine) -> None:
    inspector = inspect(db_engine)

    assert set(inspector.get_table_names()) == {"users", "projects", "characters"}
    assert {"text_interaction_id", "image_interaction_id"}.issubset(
        {column["name"] for column in inspector.get_columns("projects")}
    )
    assert {"portrait_status", "portrait_path", "portrait_error"}.issubset(
        {column["name"] for column in inspector.get_columns("characters")}
    )


def test_project_required_fields_produce_pipeline_defaults(db_session: Session) -> None:
    user = create_user(db_session)

    project = create_project(db_session, user)

    assert project.pipeline_progress == PipelineProgress.CREATED.value
    assert project.current_step == CurrentStep.STYLE.value
    assert project.step_state == StepState.IDLE.value
    assert project.step_started_at is None
    assert project.last_error is None


def test_user_email_uniqueness_is_enforced(db_session: Session) -> None:
    create_user(db_session, email="duplicate@example.com")
    db_session.add(User(name="Other Reader", email="duplicate@example.com"))

    with pytest.raises(IntegrityError):
        db_session.commit()


def test_character_positions_zero_and_one_succeed(db_session: Session) -> None:
    user = create_user(db_session)
    project = create_project(db_session, user)
    db_session.add_all(
        [
            Character(
                project_id=project.id,
                position=0,
                name="First",
                image_prompt="First prompt",
            ),
            Character(
                project_id=project.id,
                position=1,
                name="Second",
                image_prompt="Second prompt",
            ),
        ]
    )

    db_session.commit()

    characters = db_session.query(Character).order_by(Character.position).all()
    assert [character.position for character in characters] == [0, 1]
    assert all(
        character.portrait_status == PortraitState.PENDING.value
        for character in characters
    )


def test_character_position_two_is_rejected(db_session: Session) -> None:
    user = create_user(db_session)
    project = create_project(db_session, user)
    db_session.add(
        Character(
            project_id=project.id,
            position=2,
            name="Third",
            image_prompt="Third prompt",
        )
    )

    with pytest.raises(IntegrityError):
        db_session.commit()


def test_project_position_uniqueness_is_enforced(db_session: Session) -> None:
    user = create_user(db_session)
    project = create_project(db_session, user)
    db_session.add(
        Character(
            project_id=project.id,
            position=0,
            name="First",
            image_prompt="First prompt",
        )
    )
    db_session.commit()
    db_session.add(
        Character(
            project_id=project.id,
            position=0,
            name="Duplicate",
            image_prompt="Duplicate prompt",
        )
    )

    with pytest.raises(IntegrityError):
        db_session.commit()


def test_schema_cannot_persist_third_character_in_valid_slots(
    db_session: Session,
) -> None:
    user = create_user(db_session)
    project = create_project(db_session, user)
    db_session.add_all(
        [
            Character(
                project_id=project.id,
                position=0,
                name="First",
                image_prompt="First prompt",
            ),
            Character(
                project_id=project.id,
                position=1,
                name="Second",
                image_prompt="Second prompt",
            ),
        ]
    )
    db_session.commit()
    db_session.add(
        Character(
            project_id=project.id,
            position=1,
            name="Third",
            image_prompt="Third prompt",
        )
    )

    with pytest.raises(IntegrityError):
        db_session.commit()


def test_invalid_pipeline_execution_state_is_rejected(db_session: Session) -> None:
    user = create_user(db_session)
    db_session.add(
        Project(
            user_id=user.id,
            title="Invalid State",
            book_path="books/invalid.txt",
            step_state="BOGUS",
        )
    )

    with pytest.raises(IntegrityError):
        db_session.commit()


def test_done_pipeline_progress_requires_null_current_step(
    db_session: Session,
) -> None:
    user = create_user(db_session)
    db_session.add(
        Project(
            user_id=user.id,
            title="Done With Step",
            book_path="books/done.txt",
            pipeline_progress=PipelineProgress.DONE.value,
            current_step=CurrentStep.ILLUSTRATIONS.value,
        )
    )

    with pytest.raises(IntegrityError):
        db_session.commit()


def test_non_done_pipeline_progress_requires_current_step(
    db_session: Session,
) -> None:
    user = create_user(db_session)
    with pytest.raises(IntegrityError):
        db_session.execute(
            text(
                """
                INSERT INTO projects (
                    user_id,
                    title,
                    book_path,
                    pipeline_progress,
                    current_step,
                    step_state
                )
                VALUES (
                    :user_id,
                    'Created Without Step',
                    'books/created.txt',
                    :pipeline_progress,
                    NULL,
                    :step_state
                )
                """
            ),
            {
                "user_id": user.id,
                "pipeline_progress": PipelineProgress.CREATED.value,
                "step_state": StepState.IDLE.value,
            },
        )
        db_session.commit()


def test_deleting_user_deletes_their_projects(db_session: Session) -> None:
    user = create_user(db_session)
    project = create_project(db_session, user)
    project_id = project.id

    db_session.delete(user)
    db_session.commit()

    assert db_session.get(Project, project_id) is None


def test_deleting_project_deletes_its_characters(db_session: Session) -> None:
    user = create_user(db_session)
    project = create_project(db_session, user)
    character = Character(
        project_id=project.id,
        position=0,
        name="First",
        image_prompt="First prompt",
    )
    db_session.add(character)
    db_session.commit()
    character_id = character.id

    db_session.delete(project)
    db_session.commit()

    assert db_session.get(Character, character_id) is None


def test_recover_stranded_projects_moves_running_to_stranded(
    db_session: Session,
) -> None:
    user = create_user(db_session)
    running = create_project(db_session, user, step_state=StepState.RUNNING.value)

    recovered_count = recover_stranded_projects(db_session)
    db_session.refresh(running)

    assert recovered_count == 1
    assert running.step_state == StepState.STRANDED.value
    assert running.pipeline_progress == PipelineProgress.CREATED.value
    assert running.current_step == CurrentStep.STYLE.value


def test_recover_stranded_projects_does_not_alter_non_running_states(
    db_session: Session,
) -> None:
    user = create_user(db_session)
    idle = create_project(db_session, user, title="Idle", step_state=StepState.IDLE.value)
    failed = create_project(
        db_session,
        user,
        title="Failed",
        step_state=StepState.FAILED.value,
    )
    stranded = create_project(
        db_session,
        user,
        title="Stranded",
        step_state=StepState.STRANDED.value,
    )

    recovered_count = recover_stranded_projects(db_session)
    db_session.refresh(idle)
    db_session.refresh(failed)
    db_session.refresh(stranded)

    assert recovered_count == 0
    assert idle.step_state == StepState.IDLE.value
    assert failed.step_state == StepState.FAILED.value
    assert stranded.step_state == StepState.STRANDED.value


def test_fastapi_startup_runs_database_recovery(db_engine, monkeypatch) -> None:
    from app import main

    testing_session_local = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=db_engine,
    )
    with testing_session_local() as session:
        user = create_user(session)
        project = create_project(session, user, step_state=StepState.RUNNING.value)
        project_id = project.id

    monkeypatch.setattr(main, "init_db", lambda: init_db(db_engine))
    monkeypatch.setattr(main, "SessionLocal", testing_session_local)

    with TestClient(main.app) as client:
        assert client.get("/api/health").status_code == 200

    with testing_session_local() as session:
        recovered = session.get(Project, project_id)
        assert recovered is not None
        assert recovered.step_state == StepState.STRANDED.value
