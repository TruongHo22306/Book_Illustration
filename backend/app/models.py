from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.pipeline import CurrentStep, PipelineProgress, PortraitState, StepState


def values_for_check(enum_type: type) -> str:
    return ", ".join(f"'{item.value}'" for item in enum_type)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    email: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    projects: Mapped[list[Project]] = relationship(
        back_populates="user",
        passive_deletes=True,
    )


class Project(Base):
    __tablename__ = "projects"
    __table_args__ = (
        CheckConstraint(
            f"pipeline_progress IN ({values_for_check(PipelineProgress)})",
            name="ck_projects_pipeline_progress",
        ),
        CheckConstraint(
            f"current_step IS NULL OR current_step IN ({values_for_check(CurrentStep)})",
            name="ck_projects_current_step",
        ),
        CheckConstraint(
            f"step_state IN ({values_for_check(StepState)})",
            name="ck_projects_step_state",
        ),
        CheckConstraint(
            "("
            "pipeline_progress = 'DONE' AND current_step IS NULL"
            ") OR ("
            "pipeline_progress != 'DONE' AND current_step IS NOT NULL"
            ")",
            name="ck_projects_current_step_done_consistency",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String, nullable=False)
    book_path: Mapped[str] = mapped_column(Text, nullable=False)

    art_style: Mapped[str | None] = mapped_column(Text)

    pipeline_progress: Mapped[str] = mapped_column(
        String,
        nullable=False,
        default=PipelineProgress.CREATED.value,
        server_default=PipelineProgress.CREATED.value,
    )
    current_step: Mapped[str | None] = mapped_column(
        String,
        nullable=True,
        default=CurrentStep.STYLE.value,
        server_default=CurrentStep.STYLE.value,
    )
    step_state: Mapped[str] = mapped_column(
        String,
        nullable=False,
        default=StepState.IDLE.value,
        server_default=StepState.IDLE.value,
    )
    step_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)

    gemini_file_name: Mapped[str | None] = mapped_column(String)
    gemini_file_uri: Mapped[str | None] = mapped_column(String)

    text_interaction_id: Mapped[str | None] = mapped_column(String)
    image_interaction_id: Mapped[str | None] = mapped_column(String)

    chapter_name: Mapped[str | None] = mapped_column(String)
    chapter_prompt: Mapped[str | None] = mapped_column(Text)
    illustration_path: Mapped[str | None] = mapped_column(String)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    user: Mapped[User] = relationship(back_populates="projects")
    characters: Mapped[list[Character]] = relationship(
        back_populates="project",
        passive_deletes=True,
    )


class Character(Base):
    __tablename__ = "characters"
    __table_args__ = (
        UniqueConstraint("project_id", "position", name="uq_characters_project_position"),
        CheckConstraint("position IN (0, 1)", name="ck_characters_position"),
        CheckConstraint(
            f"portrait_status IN ({values_for_check(PortraitState)})",
            name="ck_characters_portrait_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    image_prompt: Mapped[str] = mapped_column(Text, nullable=False)

    portrait_status: Mapped[str] = mapped_column(
        String,
        nullable=False,
        default=PortraitState.PENDING.value,
        server_default=PortraitState.PENDING.value,
    )
    portrait_path: Mapped[str | None] = mapped_column(String)
    portrait_error: Mapped[str | None] = mapped_column(Text)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    project: Mapped[Project] = relationship(back_populates="characters")
