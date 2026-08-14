from __future__ import annotations

import base64
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.generation import set_generation_client
from app.models import Character, Project
from app.pipeline import CurrentStep, PipelineProgress, PortraitState, StepState
from app.real_gemini import RealGeminiClient


JPEG_BYTES = b"\xff\xd8\xff\xe0test jpeg bytes"


class StubInteractions:
    def __init__(self, responses: list[SimpleNamespace | Exception]) -> None:
        self.create_calls: list[dict] = []
        self.responses = responses

    def create(self, **kwargs):
        self.create_calls.append(kwargs)
        if not self.responses:
            raise AssertionError("No stub image response configured")

        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


class StubGoogleClient:
    def __init__(self, responses: list[SimpleNamespace | Exception]) -> None:
        self.interactions = StubInteractions(responses)


def image_response(interaction_id: str) -> SimpleNamespace:
    return SimpleNamespace(
        id=interaction_id,
        output_image=SimpleNamespace(
            data=base64.b64encode(JPEG_BYTES).decode("ascii"),
        ),
    )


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


def run_step(client: TestClient, project_id: int, step: CurrentStep):
    return client.post(f"/api/projects/{project_id}/steps/{step.value}/run")


def seed_portraits_state(
    api_context,
    project_id: int,
    character_count: int = 2,
) -> None:
    with api_context.session_factory() as session:
        project = session.get(Project, project_id)
        assert project is not None
        project.art_style = "storybook watercolor"
        project.pipeline_progress = PipelineProgress.CHARACTERS_GENERATED.value
        project.current_step = CurrentStep.PORTRAITS.value
        project.step_state = StepState.IDLE.value
        project.text_interaction_id = "text-characters-1"
        for position, name in enumerate(["Mole", "Rat"][:character_count]):
            session.add(
                Character(
                    project_id=project_id,
                    position=position,
                    name=name,
                    image_prompt=f"Adult {name} portrait prompt",
                    portrait_status=PortraitState.PENDING.value,
                )
            )
        session.commit()


def test_real_image_executor_chains_portraits_then_illustration_with_stub_sdk(
    api_client,
    api_context,
) -> None:
    sign_in(api_client)
    project = create_text_project(api_client).json()["project"]
    project_id = project["id"]
    seed_portraits_state(api_context, project_id)
    sdk = StubGoogleClient(
        [
            SimpleNamespace(id="image-seed-1", output_text="image context ready"),
            image_response("image-portrait-1"),
            image_response("image-portrait-2"),
            SimpleNamespace(id="image-transition-1", output_text="transition ready"),
            image_response("image-illustration-1"),
        ]
    )
    set_generation_client(
        RealGeminiClient(
            client=sdk,
            text_model="unused-text-model",
            image_model="stub-image-model",
        )
    )

    portraits = run_step(api_client, project_id, CurrentStep.PORTRAITS)

    assert portraits.status_code == 202
    seed_call, first_portrait_call, second_portrait_call = sdk.interactions.create_calls[:3]
    assert seed_call["model"] == "stub-image-model"
    assert "previous_interaction_id" not in seed_call
    assert "storybook watercolor" in seed_call["input"].lower()
    assert "shared image instructions" in seed_call["input"].lower()
    assert first_portrait_call["previous_interaction_id"] == "image-seed-1"
    assert second_portrait_call["previous_interaction_id"] == "image-portrait-1"

    with api_context.session_factory() as session:
        project_row = session.get(Project, project_id)
        assert project_row is not None
        rows = (
            session.query(Character)
            .where(Character.project_id == project_id)
            .order_by(Character.position)
            .all()
        )
        assert project_row.pipeline_progress == PipelineProgress.PORTRAITS_GENERATED.value
        assert project_row.current_step == CurrentStep.CHAPTERS.value
        assert project_row.step_state == StepState.IDLE.value
        assert project_row.image_interaction_id == "image-portrait-2"
        assert project_row.text_interaction_id == "text-characters-1"
        assert [row.portrait_status for row in rows] == [
            PortraitState.COMPLETED.value,
            PortraitState.COMPLETED.value,
        ]
        assert all(row.portrait_path for row in rows)
        assert all(row.portrait_path.endswith(".jpg") for row in rows)
        assert all((api_context.storage_root / row.portrait_path).exists() for row in rows)

        project_row.pipeline_progress = PipelineProgress.CHAPTERS_GENERATED.value
        project_row.current_step = CurrentStep.ILLUSTRATIONS.value
        project_row.step_state = StepState.IDLE.value
        project_row.chapter_name = "Riverbank Morning"
        project_row.chapter_prompt = "Mole and Rat beside a quiet river"
        project_row.text_interaction_id = "text-chapters-1"
        session.commit()

    illustrations = run_step(api_client, project_id, CurrentStep.ILLUSTRATIONS)

    assert illustrations.status_code == 202
    transition_call = sdk.interactions.create_calls[3]
    illustration_call = sdk.interactions.create_calls[4]
    assert transition_call["previous_interaction_id"] == "image-portrait-2"
    assert "chapter illustration phase" in transition_call["input"].lower()
    assert "previously generated character illustrations" in transition_call["input"].lower()
    assert illustration_call["previous_interaction_id"] == "image-transition-1"
    assert "consistency" in illustration_call["input"].lower()

    with api_context.session_factory() as session:
        project_row = session.get(Project, project_id)
        assert project_row is not None
        assert project_row.pipeline_progress == PipelineProgress.DONE.value
        assert project_row.current_step is None
        assert project_row.step_state == StepState.IDLE.value
        assert project_row.image_interaction_id == "image-illustration-1"
        assert project_row.text_interaction_id == "text-chapters-1"
        assert project_row.illustration_path is not None
        assert project_row.illustration_path.endswith(".jpg")
        assert (api_context.storage_root / project_row.illustration_path).exists()


def test_real_image_portrait_failure_persists_seed_and_retry_does_not_reseed(
    api_client,
    api_context,
) -> None:
    sign_in(api_client)
    project = create_text_project(api_client).json()["project"]
    project_id = project["id"]
    seed_portraits_state(api_context, project_id, character_count=1)
    sdk = StubGoogleClient(
        [
            SimpleNamespace(id="image-seed-1", output_text="image context ready"),
            RuntimeError("429 quota exhausted"),
            image_response("image-portrait-1"),
        ]
    )
    set_generation_client(
        RealGeminiClient(
            client=sdk,
            text_model="unused-text-model",
            image_model="stub-image-model",
        )
    )

    response = run_step(api_client, project_id, CurrentStep.PORTRAITS)

    assert response.status_code == 202
    assert len(sdk.interactions.create_calls) == 2
    assert "previous_interaction_id" not in sdk.interactions.create_calls[0]
    assert sdk.interactions.create_calls[1]["previous_interaction_id"] == "image-seed-1"
    with api_context.session_factory() as session:
        project_row = session.get(Project, project_id)
        character = (
            session.query(Character)
            .where(Character.project_id == project_id)
            .one()
        )
        assert project_row is not None
        assert project_row.pipeline_progress == PipelineProgress.CHARACTERS_GENERATED.value
        assert project_row.current_step == CurrentStep.PORTRAITS.value
        assert project_row.step_state == StepState.FAILED.value
        assert project_row.image_interaction_id == "image-seed-1"
        assert "429 quota exhausted" in (project_row.last_error or "")
        assert character.portrait_status == PortraitState.FAILED.value
        assert character.portrait_path is None
        assert "429 quota exhausted" in (character.portrait_error or "")

    retry = run_step(api_client, project_id, CurrentStep.PORTRAITS)

    assert retry.status_code == 202
    assert len(sdk.interactions.create_calls) == 3
    assert sdk.interactions.create_calls[2]["previous_interaction_id"] == "image-seed-1"
    with api_context.session_factory() as session:
        project_row = session.get(Project, project_id)
        character = (
            session.query(Character)
            .where(Character.project_id == project_id)
            .one()
        )
        assert project_row is not None
        assert project_row.pipeline_progress == PipelineProgress.PORTRAITS_GENERATED.value
        assert project_row.current_step == CurrentStep.CHAPTERS.value
        assert project_row.step_state == StepState.IDLE.value
        assert project_row.image_interaction_id == "image-portrait-1"
        assert character.portrait_status == PortraitState.COMPLETED.value


def test_zero_character_portraits_seed_then_illustration_transition(
    api_client,
    api_context,
) -> None:
    sign_in(api_client)
    project = create_text_project(api_client).json()["project"]
    project_id = project["id"]
    seed_portraits_state(api_context, project_id, character_count=0)
    sdk = StubGoogleClient(
        [
            SimpleNamespace(id="image-seed-1", output_text="image context ready"),
            SimpleNamespace(id="image-transition-1", output_text="transition ready"),
            image_response("image-illustration-1"),
        ]
    )
    set_generation_client(
        RealGeminiClient(
            client=sdk,
            text_model="unused-text-model",
            image_model="stub-image-model",
        )
    )

    portraits = run_step(api_client, project_id, CurrentStep.PORTRAITS)

    assert portraits.status_code == 202
    assert len(sdk.interactions.create_calls) == 1
    assert "previous_interaction_id" not in sdk.interactions.create_calls[0]
    with api_context.session_factory() as session:
        project_row = session.get(Project, project_id)
        assert project_row is not None
        assert project_row.pipeline_progress == PipelineProgress.PORTRAITS_GENERATED.value
        assert project_row.current_step == CurrentStep.CHAPTERS.value
        assert project_row.image_interaction_id == "image-seed-1"

        project_row.pipeline_progress = PipelineProgress.CHAPTERS_GENERATED.value
        project_row.current_step = CurrentStep.ILLUSTRATIONS.value
        project_row.step_state = StepState.IDLE.value
        project_row.chapter_name = "Riverbank Morning"
        project_row.chapter_prompt = "Mole and Rat beside a quiet river"
        session.commit()

    illustrations = run_step(api_client, project_id, CurrentStep.ILLUSTRATIONS)

    assert illustrations.status_code == 202
    transition_call = sdk.interactions.create_calls[1]
    illustration_call = sdk.interactions.create_calls[2]
    assert transition_call["previous_interaction_id"] == "image-seed-1"
    assert illustration_call["previous_interaction_id"] == "image-transition-1"
    with api_context.session_factory() as session:
        project_row = session.get(Project, project_id)
        assert project_row is not None
        assert project_row.pipeline_progress == PipelineProgress.DONE.value
        assert project_row.current_step is None
        assert project_row.image_interaction_id == "image-illustration-1"
