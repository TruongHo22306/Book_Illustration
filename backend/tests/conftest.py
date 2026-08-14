from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.database import create_database_engine, init_db
from app.dependencies import get_db


def sqlite_url(path: Path) -> str:
    return f"sqlite:///{path.as_posix()}"


@pytest.fixture
def api_context(tmp_path: Path, monkeypatch) -> Iterator[SimpleNamespace]:
    from app import main
    from app import pipeline_executor
    from app.fake_gemini import FakeGeminiClient
    from app.generation import set_generation_client

    engine = create_database_engine(sqlite_url(tmp_path / "api.db"))
    init_db(engine)
    testing_session_local = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
    )
    storage_root = tmp_path / "storage"
    fake_gemini = FakeGeminiClient()

    def override_get_db():
        with testing_session_local() as session:
            yield session

    monkeypatch.setenv("STORAGE_ROOT", str(storage_root))
    monkeypatch.setattr(main, "init_db", lambda: init_db(engine))
    monkeypatch.setattr(main, "SessionLocal", testing_session_local)
    monkeypatch.setattr(pipeline_executor, "SessionLocal", testing_session_local)
    set_generation_client(fake_gemini)
    main.app.dependency_overrides[get_db] = override_get_db

    try:
        yield SimpleNamespace(
            app=main.app,
            session_factory=testing_session_local,
            storage_root=storage_root,
            fake_gemini=fake_gemini,
            database_path=tmp_path / "api.db",
        )
    finally:
        set_generation_client(None)
        main.app.dependency_overrides.clear()
        engine.dispose()


@pytest.fixture
def api_client(api_context) -> Iterator[TestClient]:
    with TestClient(api_context.app) as client:
        yield client
