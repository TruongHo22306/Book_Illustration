from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dependencies import get_current_user, get_db
from app.models import User
from app.schemas import SessionCreate, SessionRead, UserRead


router = APIRouter(prefix="/api/session", tags=["session"])
UNPROCESSABLE_ENTITY = 422


def normalize_email(email: str) -> str:
    return email.strip().lower()


def validate_identity(name: str, email: str) -> tuple[str, str]:
    trimmed_name = name.strip()
    normalized_email = normalize_email(email)
    if not trimmed_name:
        raise HTTPException(status_code=UNPROCESSABLE_ENTITY, detail="Name is required")

    if (
        not normalized_email
        or normalized_email.count("@") != 1
        or any(character.isspace() for character in normalized_email)
    ):
        raise HTTPException(status_code=UNPROCESSABLE_ENTITY, detail="Valid email is required")

    local_part, domain = normalized_email.split("@", maxsplit=1)
    if not local_part or not domain or "." not in domain:
        raise HTTPException(status_code=UNPROCESSABLE_ENTITY, detail="Valid email is required")

    return trimmed_name, normalized_email


def serialize_user(user: User) -> UserRead:
    return UserRead(id=user.id, name=user.name, email=user.email)


@router.post("", response_model=SessionRead)
def create_session(
    payload: SessionCreate,
    request: Request,
    db: Session = Depends(get_db),
) -> SessionRead:
    name, email = validate_identity(payload.name, payload.email)
    user = db.scalars(select(User).where(User.email == email)).one_or_none()

    if user is None:
        user = User(name=name, email=email)
        db.add(user)
        db.commit()
        db.refresh(user)

    request.session.clear()
    request.session["user_id"] = user.id
    return SessionRead(user=serialize_user(user))


@router.get("", response_model=SessionRead)
def get_session(current_user: User = Depends(get_current_user)) -> SessionRead:
    return SessionRead(user=serialize_user(current_user))


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def delete_session(request: Request) -> Response:
    request.session.clear()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
