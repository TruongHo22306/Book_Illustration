from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class SessionCreate(BaseModel):
    name: str
    email: str


class UserRead(BaseModel):
    id: int
    name: str
    email: str


class SessionRead(BaseModel):
    user: UserRead


class ProjectListItem(BaseModel):
    id: int
    title: str
    pipeline_progress: str
    current_step: str | None
    step_state: str
    created_at: datetime
    updated_at: datetime


class ProjectListRead(BaseModel):
    projects: list[ProjectListItem]


class CharacterRead(BaseModel):
    id: int
    position: int
    name: str
    image_prompt: str
    portrait_status: str
    portrait_available: bool
    portrait_error: str | None


class ProjectDetailRead(ProjectListItem):
    book_text: str
    art_style: str | None
    step_started_at: datetime | None
    last_error: str | None
    chapter_name: str | None
    chapter_prompt: str | None
    illustration_available: bool
    characters: list[CharacterRead]


class ProjectRead(BaseModel):
    project: ProjectDetailRead


class StepRunRequest(BaseModel):
    style: str | None = None


class StepRunAccepted(BaseModel):
    project_id: int
    step: str
    status: str
