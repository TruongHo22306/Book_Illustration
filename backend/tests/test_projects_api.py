from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.models import Project
from app.pipeline import CurrentStep, PipelineProgress, StepState
from app.routers.projects import create_project as create_project_endpoint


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


def create_file_project(
    client: TestClient,
    filename: str = "book.txt",
    content: bytes = "Uploaded text\n".encode("utf-8"),
    title: str = "Uploaded Book",
):
    return client.post(
        "/api/projects",
        data={"title": title},
        files={"book_file": (filename, content, "text/plain")},
    )


def assert_project_response_does_not_leak_internal_path(project: dict) -> None:
    assert "book_path" not in project
    assert "illustration_path" not in project


def test_project_endpoints_require_authentication(api_client) -> None:
    assert api_client.get("/api/projects").status_code == 401
    assert create_text_project(api_client).status_code == 401
    assert api_client.get("/api/projects/1").status_code == 401


def test_authenticated_user_can_create_project_with_pasted_text(
    api_client,
    api_context,
) -> None:
    session_response = sign_in(api_client, name="Truong", email="Truong@example.com")
    user_id = session_response.json()["user"]["id"]
    original_text = "  The Mole had been working\nvery hard all the morning.\n"

    response = create_text_project(api_client, book_text=original_text)

    assert response.status_code == 201
    project = response.json()["project"]
    assert project["title"] == "Wind in the Willows"
    assert project["pipeline_progress"] == PipelineProgress.CREATED.value
    assert project["current_step"] == CurrentStep.STYLE.value
    assert project["step_state"] == StepState.IDLE.value
    assert project["illustration_available"] is False
    assert project["book_text"] == original_text
    assert_project_response_does_not_leak_internal_path(project)

    with api_context.session_factory() as session:
        stored_project = session.get(Project, project["id"])
        assert stored_project is not None
        assert stored_project.user_id == user_id
        assert stored_project.pipeline_progress == PipelineProgress.CREATED.value
        assert stored_project.current_step == CurrentStep.STYLE.value
        assert stored_project.step_state == StepState.IDLE.value
        assert stored_project.gemini_file_name is None
        assert stored_project.gemini_file_uri is None
        assert stored_project.text_interaction_id is None
        assert stored_project.image_interaction_id is None
        book_file = api_context.storage_root / stored_project.book_path

    assert book_file.exists()
    assert book_file.read_text(encoding="utf-8") == original_text


def test_txt_upload_preserves_exact_utf8_text(api_client) -> None:
    sign_in(api_client)
    uploaded_text = "Uploaded UTF-8 text\nCafé\n"

    response = create_file_project(api_client, content=uploaded_text.encode("utf-8"))

    assert response.status_code == 201
    project_id = response.json()["project"]["id"]
    detail = api_client.get(f"/api/projects/{project_id}").json()["project"]
    assert detail["book_text"] == uploaded_text


def test_uppercase_txt_extension_is_accepted(api_client) -> None:
    sign_in(api_client)

    response = create_file_project(api_client, filename="BOOK.TXT", content=b"Text")

    assert response.status_code == 201


def test_project_create_rejects_missing_or_multiple_content_sources(api_client) -> None:
    sign_in(api_client)

    neither = api_client.post("/api/projects", data={"title": "Book"})
    both = api_client.post(
        "/api/projects",
        data={"title": "Book", "book_text": "Text"},
        files={"book_file": ("book.txt", b"Text", "text/plain")},
    )

    assert neither.status_code == 422
    assert both.status_code == 422


def test_project_create_rejects_invalid_text_title_and_uploads(api_client) -> None:
    sign_in(api_client)

    blank_text = create_text_project(api_client, book_text=" \n\t")
    blank_title = create_text_project(api_client, title="  ", book_text="Text")
    non_txt = create_file_project(api_client, filename="book.pdf", content=b"Text")
    invalid_utf8 = create_file_project(api_client, filename="book.txt", content=b"\xff")
    blank_upload = create_file_project(api_client, filename="book.txt", content=b" \n")

    assert blank_text.status_code == 422
    assert blank_title.status_code == 422
    assert non_txt.status_code == 422
    assert invalid_utf8.status_code == 422
    assert blank_upload.status_code == 422


def test_user_sees_only_their_own_projects_and_detail_404_for_cross_user(
    api_context,
) -> None:
    with TestClient(api_context.app) as first_client:
        sign_in(first_client, email="first@example.com")
        first_project = create_text_project(first_client, title="First").json()["project"]

    with TestClient(api_context.app) as second_client:
        sign_in(second_client, email="second@example.com")
        second_project = create_text_project(second_client, title="Second").json()["project"]
        projects = second_client.get("/api/projects").json()["projects"]
        cross_user_detail = second_client.get(f"/api/projects/{first_project['id']}")

    assert [project["id"] for project in projects] == [second_project["id"]]
    assert cross_user_detail.status_code == 404


def test_project_list_is_newest_first_and_omits_book_text(api_client) -> None:
    sign_in(api_client)
    first = create_text_project(api_client, title="First").json()["project"]
    second = create_text_project(api_client, title="Second").json()["project"]
    third = create_text_project(api_client, title="Third").json()["project"]

    response = api_client.get("/api/projects")

    assert response.status_code == 200
    projects = response.json()["projects"]
    assert [project["id"] for project in projects] == [
        third["id"],
        second["id"],
        first["id"],
    ]
    assert all("book_text" not in project for project in projects)
    assert all("book_path" not in project for project in projects)
    assert {"id", "title", "pipeline_progress", "current_step", "step_state", "created_at", "updated_at"}.issubset(
        projects[0].keys()
    )


def test_project_detail_returns_full_book_text_and_no_book_path(api_client) -> None:
    sign_in(api_client)
    original_text = "Full text\nwith lines\n"
    project = create_text_project(api_client, book_text=original_text).json()["project"]

    response = api_client.get(f"/api/projects/{project['id']}")

    assert response.status_code == 200
    detail = response.json()["project"]
    assert detail["book_text"] == original_text
    assert detail["pipeline_progress"] == PipelineProgress.CREATED.value
    assert detail["current_step"] == CurrentStep.STYLE.value
    assert detail["step_state"] == StepState.IDLE.value
    assert detail["illustration_available"] is False
    assert_project_response_does_not_leak_internal_path(detail)


def test_sign_out_and_back_in_preserves_existing_projects(api_context) -> None:
    with TestClient(api_context.app) as client:
        sign_in(client, name="Truong", email="Truong@example.com")
        created = create_text_project(client, title="Persistent").json()["project"]
        assert client.delete("/api/session").status_code == 204
        assert client.get("/api/projects").status_code == 401

        resumed = sign_in(client, name="Other Name", email="truong@example.com")
        projects = client.get("/api/projects").json()["projects"]

    assert resumed.status_code == 200
    assert [project["id"] for project in projects] == [created["id"]]


def test_storage_ids_do_not_allow_path_traversal(api_client, api_context) -> None:
    sign_in(api_client)

    project = create_text_project(api_client).json()["project"]

    with api_context.session_factory() as session:
        stored_project = session.get(Project, project["id"])
        assert stored_project is not None
        book_file = (api_context.storage_root / stored_project.book_path).resolve()

    assert book_file.is_relative_to(api_context.storage_root.resolve())


def test_project_create_removes_book_file_when_commit_fails(
    api_context,
    monkeypatch,
) -> None:
    monkeypatch.setenv("STORAGE_ROOT", str(api_context.storage_root))

    class FailingSession:
        def __init__(self) -> None:
            self.project: Project | None = None
            self.rollback_called = False

        def add(self, project: Project) -> None:
            self.project = project

        def commit(self) -> None:
            raise RuntimeError("commit failed")

        def rollback(self) -> None:
            self.rollback_called = True

        def refresh(self, _project: Project) -> None:
            raise AssertionError("refresh should not run after commit failure")

    failing_db = FailingSession()

    with pytest.raises(RuntimeError, match="commit failed"):
        create_project_endpoint(
            title="Book",
            book_text="content",
            book_file=None,
            current_user=type("CurrentUser", (), {"id": 7})(),
            db=failing_db,
        )

    assert failing_db.project is not None
    assert failing_db.rollback_called is True
    assert not (api_context.storage_root / failing_db.project.book_path).exists()
