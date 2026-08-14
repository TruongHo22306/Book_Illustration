from contextlib import asynccontextmanager
from collections.abc import AsyncIterator
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware

from app.database import SessionLocal, init_db
from app.recovery import recover_stranded_projects
from app.routers.images import router as images_router
from app.routers.projects import router as projects_router
from app.routers.session import router as session_router
from app.routers.steps import router as steps_router


SESSION_SECRET = os.getenv("SESSION_SECRET") or "local-development-session-secret"


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    init_db()
    with SessionLocal() as session:
        recover_stranded_projects(session)
    yield


app = FastAPI(lifespan=lifespan)

app.add_middleware(
    SessionMiddleware,
    secret_key=SESSION_SECRET,
    session_cookie="book_illustration_session",
    same_site="lax",
    https_only=False,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(session_router)
app.include_router(projects_router)
app.include_router(steps_router)
app.include_router(images_router)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
