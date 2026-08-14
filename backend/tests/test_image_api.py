from __future__ import annotations

from fastapi.testclient import TestClient

from app.models import Character, Project
from app.pipeline import PortraitState
from app.storage import write_generated_image


JPEG_BYTES = b"\xff\xd8\xff\xe0test jpeg bytes"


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


def seed_completed_images(api_context, project_id: int) -> int:
    with api_context.session_factory() as session:
        project = session.get(Project, project_id)
        assert project is not None
        character = Character(
            project_id=project_id,
            position=0,
            name="Mole",
            image_prompt="Adult Mole portrait prompt",
            portrait_status=PortraitState.COMPLETED.value,
        )
        session.add(character)
        session.flush()
        character.portrait_path = write_generated_image(
            project_id=project_id,
            category="portraits",
            image_bytes=JPEG_BYTES,
            mime_type="image/jpeg",
        )
        project.illustration_path = write_generated_image(
            project_id=project_id,
            category="illustrations",
            image_bytes=JPEG_BYTES,
            mime_type="image/jpeg",
        )
        character_id = character.id
        session.commit()
        return character_id


def seed_unavailable_portrait(api_context, project_id: int) -> int:
    with api_context.session_factory() as session:
        character = Character(
            project_id=project_id,
            position=0,
            name="Mole",
            image_prompt="Adult Mole portrait prompt",
            portrait_status=PortraitState.PENDING.value,
        )
        session.add(character)
        session.commit()
        return character.id


def test_image_endpoints_require_authentication(api_client) -> None:
    assert api_client.get("/api/projects/1/characters/1/portrait").status_code == 401
    assert api_client.get("/api/projects/1/illustration").status_code == 401


def test_owner_can_fetch_portrait_and_illustration_bytes(api_client, api_context) -> None:
    sign_in(api_client)
    project = create_text_project(api_client).json()["project"]
    project_id = project["id"]
    character_id = seed_completed_images(api_context, project_id)

    portrait = api_client.get(
        f"/api/projects/{project_id}/characters/{character_id}/portrait"
    )
    illustration = api_client.get(f"/api/projects/{project_id}/illustration")

    assert portrait.status_code == 200
    assert portrait.content == JPEG_BYTES
    assert portrait.headers["content-type"].startswith("image/jpeg")
    assert illustration.status_code == 200
    assert illustration.content == JPEG_BYTES
    assert illustration.headers["content-type"].startswith("image/jpeg")


def test_unavailable_images_return_404(api_client, api_context) -> None:
    sign_in(api_client)
    project = create_text_project(api_client).json()["project"]
    project_id = project["id"]
    character_id = seed_unavailable_portrait(api_context, project_id)

    portrait = api_client.get(
        f"/api/projects/{project_id}/characters/{character_id}/portrait"
    )
    illustration = api_client.get(f"/api/projects/{project_id}/illustration")

    assert portrait.status_code == 404
    assert illustration.status_code == 404


def test_cross_user_image_access_returns_404(api_context) -> None:
    with TestClient(api_context.app) as owner_client:
        sign_in(owner_client, email="owner@example.com")
        project = create_text_project(owner_client).json()["project"]
        project_id = project["id"]
        character_id = seed_completed_images(api_context, project_id)

    with TestClient(api_context.app) as other_client:
        sign_in(other_client, email="other@example.com")
        portrait = other_client.get(
            f"/api/projects/{project_id}/characters/{character_id}/portrait"
        )
        illustration = other_client.get(f"/api/projects/{project_id}/illustration")

    assert portrait.status_code == 404
    assert illustration.status_code == 404


def test_character_from_different_project_cannot_be_fetched_through_project_id(
    api_client,
    api_context,
) -> None:
    sign_in(api_client)
    first_project = create_text_project(api_client, title="First").json()["project"]
    second_project = create_text_project(api_client, title="Second").json()["project"]
    character_id = seed_completed_images(api_context, first_project["id"])

    response = api_client.get(
        f"/api/projects/{second_project['id']}/characters/{character_id}/portrait"
    )

    assert response.status_code == 404


def test_project_detail_json_still_omits_internal_image_paths(
    api_client,
    api_context,
) -> None:
    sign_in(api_client)
    project = create_text_project(api_client).json()["project"]
    project_id = project["id"]
    seed_completed_images(api_context, project_id)

    response = api_client.get(f"/api/projects/{project_id}")

    assert response.status_code == 200
    detail = response.json()["project"]
    assert detail["illustration_available"] is True
    assert "book_path" not in detail
    assert "illustration_path" not in detail
    assert detail["characters"][0]["portrait_available"] is True
    assert "portrait_path" not in detail["characters"][0]
