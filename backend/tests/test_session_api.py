from fastapi.testclient import TestClient

from app.models import User


def sign_in(client: TestClient, name: str = "Reader", email: str = "reader@example.com"):
    return client.post("/api/session", json={"name": name, "email": email})


def test_creating_session_with_new_email_creates_one_user(api_client, api_context) -> None:
    response = sign_in(api_client, name=" Reader ", email=" Reader@Example.com ")

    assert response.status_code == 200
    assert response.json()["user"]["name"] == "Reader"
    assert response.json()["user"]["email"] == "reader@example.com"
    with api_context.session_factory() as session:
        assert session.query(User).count() == 1


def test_email_normalization_resolves_to_same_user(api_context) -> None:
    with TestClient(api_context.app) as first_client:
        first = sign_in(first_client, email="Reader@Example.com")
        first_user_id = first.json()["user"]["id"]

    with TestClient(api_context.app) as second_client:
        second = sign_in(second_client, email="reader@example.com")

    assert second.status_code == 200
    assert second.json()["user"]["id"] == first_user_id
    with api_context.session_factory() as session:
        assert session.query(User).count() == 1


def test_existing_email_does_not_create_or_rename_user(api_context) -> None:
    with TestClient(api_context.app) as first_client:
        first = sign_in(first_client, name="Original", email="reader@example.com")
        first_user_id = first.json()["user"]["id"]

    with TestClient(api_context.app) as second_client:
        second = sign_in(second_client, name="Changed", email="READER@example.com")

    assert second.status_code == 200
    assert second.json()["user"] == {
        "id": first_user_id,
        "name": "Original",
        "email": "reader@example.com",
    }
    with api_context.session_factory() as session:
        user = session.get(User, first_user_id)
        assert user is not None
        assert user.name == "Original"
        assert session.query(User).count() == 1


def test_get_session_returns_authenticated_user(api_client) -> None:
    sign_in(api_client, name="Reader", email="reader@example.com")

    response = api_client.get("/api/session")

    assert response.status_code == 200
    assert response.json()["user"]["email"] == "reader@example.com"


def test_get_session_without_authentication_returns_401(api_client) -> None:
    assert api_client.get("/api/session").status_code == 401


def test_delete_session_clears_authentication(api_client) -> None:
    sign_in(api_client)

    logout = api_client.delete("/api/session")

    assert logout.status_code == 204
    assert api_client.get("/api/session").status_code == 401
    assert api_client.get("/api/projects").status_code == 401


def test_session_rejects_blank_name_and_invalid_email(api_client) -> None:
    blank_name = sign_in(api_client, name="  ", email="reader@example.com")
    invalid_email = sign_in(api_client, name="Reader", email="not-an-email")
    blank_email = sign_in(api_client, name="Reader", email="  ")

    assert blank_name.status_code == 422
    assert invalid_email.status_code == 422
    assert blank_email.status_code == 422
