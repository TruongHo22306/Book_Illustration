from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.fake_gemini import FakeGeminiClient
from app.models import Character, Project
from app.pipeline import CurrentStep, PipelineProgress, PortraitState, StepState
from app.recovery import recover_stranded_projects


def sign_in(client: TestClient, name: str = "Reader", email: str = "reader@example.com"):
    return client.post("/api/session", json={"name": name, "email": email})


def create_text_project(
    client: TestClient,
    title: str = "Wind in the Willows",
    book_text: str = "Line 1\n  Line 2\n",
):
    return client.post(
        "/api/projects",
        data={"title": title, "book_text": book_text},
    )


def run_step(
    client: TestClient,
    project_id: int,
    step: CurrentStep,
    payload: dict[str, str] | None = None,
):
    kwargs = {"json": payload} if payload is not None else {}
    return client.post(f"/api/projects/{project_id}/steps/{step.value}/run", **kwargs)


def project_detail(client: TestClient, project_id: int) -> dict:
    response = client.get(f"/api/projects/{project_id}")
    assert response.status_code == 200
    return response.json()["project"]


def stored_project(api_context, project_id: int) -> Project:
    with api_context.session_factory() as session:
        project = session.get(Project, project_id)
        assert project is not None
        return project


def character_rows(api_context, project_id: int) -> list[Character]:
    with api_context.session_factory() as session:
        return (
            session.query(Character)
            .where(Character.project_id == project_id)
            .order_by(Character.position)
            .all()
        )


def run_to_characters_step(client: TestClient, project_id: int) -> None:
    assert run_step(client, project_id, CurrentStep.STYLE).status_code == 202
    assert run_step(client, project_id, CurrentStep.CHARACTERS).status_code == 202


def run_to_portraits_step(client: TestClient, project_id: int) -> None:
    run_to_characters_step(client, project_id)
    assert run_step(client, project_id, CurrentStep.PORTRAITS).status_code == 202


def test_run_endpoint_auth_claim_validation_and_done_conflict(api_context) -> None:
    fake: FakeGeminiClient = api_context.fake_gemini
    with TestClient(api_context.app) as first_client:
        assert first_client.post("/api/projects/1/steps/STYLE/run").status_code == 401
        sign_in(first_client, email="first@example.com")
        project = create_text_project(first_client).json()["project"]
        project_id = project["id"]

        wrong_order = run_step(first_client, project_id, CurrentStep.CHARACTERS)
        style_on_wrong_step = run_step(
            first_client,
            project_id,
            CurrentStep.CHARACTERS,
            {"style": "watercolor"},
        )

        assert wrong_order.status_code == 409
        assert style_on_wrong_step.status_code == 422
        assert fake.total_generation_calls == 0

        valid = run_step(first_client, project_id, CurrentStep.STYLE, {"style": " ink "})

        assert valid.status_code == 202
        assert valid.json() == {
            "project_id": project_id,
            "step": CurrentStep.STYLE.value,
            "status": "accepted",
        }

    with TestClient(api_context.app) as second_client:
        sign_in(second_client, email="second@example.com")
        cross_user = run_step(second_client, project_id, CurrentStep.CHARACTERS)

    assert cross_user.status_code == 404

    with api_context.session_factory() as session:
        done_project = session.get(Project, project_id)
        assert done_project is not None
        done_project.pipeline_progress = PipelineProgress.DONE.value
        done_project.current_step = None
        done_project.step_state = StepState.IDLE.value
        session.commit()

    with TestClient(api_context.app) as first_client:
        sign_in(first_client, email="first@example.com")
        done_conflict = run_step(first_client, project_id, CurrentStep.ILLUSTRATIONS)

    assert done_conflict.status_code == 409


def test_claim_conflict_schedules_no_generation_call(api_client, api_context) -> None:
    fake: FakeGeminiClient = api_context.fake_gemini
    sign_in(api_client)
    project = create_text_project(api_client).json()["project"]

    with api_context.session_factory() as session:
        running = session.get(Project, project["id"])
        assert running is not None
        running.step_state = StepState.RUNNING.value
        session.commit()

    response = run_step(api_client, project["id"], CurrentStep.STYLE)

    assert response.status_code == 409
    assert fake.total_generation_calls == 0


def test_style_upload_once_failure_then_explicit_retry(
    api_client,
    api_context,
) -> None:
    fake: FakeGeminiClient = api_context.fake_gemini
    sign_in(api_client)
    project = create_text_project(api_client).json()["project"]
    project_id = project["id"]
    assert fake.upload_book_call_count == 0

    fake.fail_on_call("generate_style", 1, "style failed once")
    first = run_step(api_client, project_id, CurrentStep.STYLE, {"style": " watercolor "})
    failed = project_detail(api_client, project_id)

    assert first.status_code == 202
    assert failed["pipeline_progress"] == PipelineProgress.CREATED.value
    assert failed["current_step"] == CurrentStep.STYLE.value
    assert failed["step_state"] == StepState.FAILED.value
    assert "style failed once" in failed["last_error"]
    assert fake.upload_book_call_count == 1
    assert fake.create_book_context_call_count == 1
    assert fake.generate_style_call_count == 1

    after_failure = stored_project(api_context, project_id)
    assert after_failure.gemini_file_name is not None
    assert after_failure.gemini_file_uri is not None
    assert after_failure.text_interaction_id == "text-book-context-1"
    persisted_file_name = after_failure.gemini_file_name
    persisted_file_uri = after_failure.gemini_file_uri
    persisted_context_id = after_failure.text_interaction_id

    retry = run_step(api_client, project_id, CurrentStep.STYLE)
    succeeded = project_detail(api_client, project_id)

    assert retry.status_code == 202
    assert fake.upload_book_call_count == 1
    assert fake.create_book_context_call_count == 1
    assert fake.generate_style_call_count == 2
    assert fake.generate_style_calls[1].previous_interaction_id == persisted_context_id
    assert fake.generate_characters_call_count == 0
    assert succeeded["pipeline_progress"] == PipelineProgress.STYLE_SET.value
    assert succeeded["current_step"] == CurrentStep.CHARACTERS.value
    assert succeeded["step_state"] == StepState.IDLE.value
    assert succeeded["art_style"]

    after_retry = stored_project(api_context, project_id)
    assert after_retry.gemini_file_name == persisted_file_name
    assert after_retry.gemini_file_uri == persisted_file_uri
    assert after_retry.text_interaction_id == "text-style-2"


def test_portrait_failure_retry_skips_completed_portraits(
    api_client,
    api_context,
) -> None:
    fake: FakeGeminiClient = api_context.fake_gemini
    sign_in(api_client)
    project = create_text_project(api_client).json()["project"]
    project_id = project["id"]
    run_to_characters_step(api_client, project_id)

    fake.fail_on_call("generate_portrait", 2, "portrait 1 failed once")
    first = run_step(api_client, project_id, CurrentStep.PORTRAITS)
    failed = project_detail(api_client, project_id)
    characters_after_failure = failed["characters"]
    first_portrait_path = character_rows(api_context, project_id)[0].portrait_path

    assert first.status_code == 202
    assert failed["pipeline_progress"] == PipelineProgress.CHARACTERS_GENERATED.value
    assert failed["current_step"] == CurrentStep.PORTRAITS.value
    assert failed["step_state"] == StepState.FAILED.value
    assert characters_after_failure[0]["portrait_status"] == PortraitState.COMPLETED.value
    assert characters_after_failure[0]["portrait_available"] is True
    assert characters_after_failure[1]["portrait_status"] == PortraitState.FAILED.value
    assert characters_after_failure[1]["portrait_available"] is False
    assert fake.initialize_image_context_call_count == 1
    assert fake.generate_portrait_calls[0].previous_interaction_id == "image-style-seed-1"
    assert fake.generate_portrait_calls[1].previous_interaction_id == "image-portrait-1"
    assert fake.portrait_call_count_for("Mole") == 1
    assert fake.portrait_call_count_for("Rat") == 1

    retry = run_step(api_client, project_id, CurrentStep.PORTRAITS)
    succeeded = project_detail(api_client, project_id)
    characters_after_retry = succeeded["characters"]
    second_rows = character_rows(api_context, project_id)

    assert retry.status_code == 202
    assert succeeded["pipeline_progress"] == PipelineProgress.PORTRAITS_GENERATED.value
    assert succeeded["current_step"] == CurrentStep.CHAPTERS.value
    assert succeeded["step_state"] == StepState.IDLE.value
    assert all(
        character["portrait_status"] == PortraitState.COMPLETED.value
        for character in characters_after_retry
    )
    assert fake.portrait_call_count_for("Mole") == 1
    assert fake.portrait_call_count_for("Rat") == 2
    assert fake.initialize_image_context_call_count == 1
    assert fake.generate_portrait_calls[2].previous_interaction_id == "image-portrait-1"
    assert second_rows[0].portrait_path == first_portrait_path


def test_stranded_portrait_retry_skips_completed_portraits(
    api_client,
    api_context,
) -> None:
    fake: FakeGeminiClient = api_context.fake_gemini
    sign_in(api_client)
    project = create_text_project(api_client).json()["project"]
    project_id = project["id"]
    run_to_characters_step(api_client, project_id)

    with api_context.session_factory() as session:
        project_row = session.get(Project, project_id)
        assert project_row is not None
        characters = (
            session.query(Character)
            .where(Character.project_id == project_id)
            .order_by(Character.position)
            .all()
        )
        characters[0].portrait_status = PortraitState.COMPLETED.value
        characters[0].portrait_path = "images/seed/portraits/already.png"
        characters[1].portrait_status = PortraitState.RUNNING.value
        project_row.step_state = StepState.RUNNING.value
        session.commit()
        recovered_count = recover_stranded_projects(session)
        session.commit()

    assert recovered_count == 1

    response = run_step(api_client, project_id, CurrentStep.PORTRAITS)
    detail = project_detail(api_client, project_id)

    assert response.status_code == 202
    assert detail["pipeline_progress"] == PipelineProgress.PORTRAITS_GENERATED.value
    assert detail["current_step"] == CurrentStep.CHAPTERS.value
    assert fake.portrait_call_count_for("Mole") == 0
    assert fake.portrait_call_count_for("Rat") == 1


def test_full_five_step_fake_flow_and_cursor_chains(api_client, api_context) -> None:
    fake: FakeGeminiClient = api_context.fake_gemini
    sign_in(api_client, name="Truong", email="Truong@example.com")
    project = create_text_project(api_client, book_text="The river was quiet.").json()["project"]
    project_id = project["id"]

    style = run_step(api_client, project_id, CurrentStep.STYLE)
    after_style = project_detail(api_client, project_id)
    assert style.status_code == 202
    assert after_style["pipeline_progress"] == PipelineProgress.STYLE_SET.value
    assert after_style["current_step"] == CurrentStep.CHARACTERS.value
    assert after_style["step_state"] == StepState.IDLE.value
    assert after_style["art_style"]
    assert fake.generate_characters_call_count == 0

    characters = run_step(api_client, project_id, CurrentStep.CHARACTERS)
    after_characters = project_detail(api_client, project_id)
    assert characters.status_code == 202
    assert after_characters["pipeline_progress"] == PipelineProgress.CHARACTERS_GENERATED.value
    assert after_characters["current_step"] == CurrentStep.PORTRAITS.value
    assert len(after_characters["characters"]) == 2
    assert [character["position"] for character in after_characters["characters"]] == [0, 1]

    portraits = run_step(api_client, project_id, CurrentStep.PORTRAITS)
    after_portraits = project_detail(api_client, project_id)
    assert portraits.status_code == 202
    assert after_portraits["pipeline_progress"] == PipelineProgress.PORTRAITS_GENERATED.value
    assert after_portraits["current_step"] == CurrentStep.CHAPTERS.value
    assert all(
        character["portrait_status"] == PortraitState.COMPLETED.value
        for character in after_portraits["characters"]
    )
    assert all(character["portrait_available"] is True for character in after_portraits["characters"])

    chapters = run_step(api_client, project_id, CurrentStep.CHAPTERS)
    after_chapters = project_detail(api_client, project_id)
    assert chapters.status_code == 202
    assert after_chapters["pipeline_progress"] == PipelineProgress.CHAPTERS_GENERATED.value
    assert after_chapters["current_step"] == CurrentStep.ILLUSTRATIONS.value
    assert after_chapters["chapter_name"] == "Riverbank Morning"
    assert after_chapters["chapter_prompt"]

    illustrations = run_step(api_client, project_id, CurrentStep.ILLUSTRATIONS)
    final = project_detail(api_client, project_id)
    assert illustrations.status_code == 202
    assert final["pipeline_progress"] == PipelineProgress.DONE.value
    assert final["current_step"] is None
    assert final["step_state"] == StepState.IDLE.value
    assert final["illustration_available"] is True

    assert "book_path" not in final
    assert "illustration_path" not in final
    assert [character["name"] for character in final["characters"]] == ["Mole", "Rat"]
    for character in final["characters"]:
        assert {"id", "position", "name", "image_prompt", "portrait_status", "portrait_available", "portrait_error"}.issubset(character)
        assert "portrait_path" not in character

    project_row = stored_project(api_context, project_id)
    assert project_row.text_interaction_id == "text-chapters-1"
    assert project_row.image_interaction_id == "image-illustration-1"

    assert fake.generate_characters_calls[0].previous_interaction_id == "text-style-1"
    assert fake.generate_chapters_calls[0].previous_interaction_id == "text-characters-1"
    assert fake.create_book_context_calls[0].uploaded_book.uri == "fake://books/1"
    assert fake.generate_style_calls[0].previous_interaction_id == "text-book-context-1"
    assert fake.initialize_image_context_calls[0].art_style == final["art_style"]
    assert fake.generate_portrait_calls[0].previous_interaction_id == "image-style-seed-1"
    assert fake.generate_portrait_calls[1].previous_interaction_id == "image-portrait-1"
    assert fake.prepare_chapter_illustration_context_calls[0].previous_interaction_id == "image-portrait-2"
    assert fake.prepare_chapter_illustration_context_calls[0].art_style == final["art_style"]
    assert fake.generate_illustration_calls[0].art_style == final["art_style"]
    assert fake.generate_illustration_calls[0].previous_interaction_id == "image-chapter-transition-1"

    rows = character_rows(api_context, project_id)
    assert len(rows) == 2
    assert all((api_context.storage_root / row.portrait_path).exists() for row in rows)
    assert (api_context.storage_root / project_row.illustration_path).exists()
