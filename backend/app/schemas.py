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


class ProjectDetailRead(ProjectListItem):
    book_text: str
    art_style: str | None
    step_started_at: datetime | None
    last_error: str | None
    chapter_name: str | None
    chapter_prompt: str | None
    illustration_available: bool


class ProjectRead(BaseModel):
    project: ProjectDetailRead
