"""Enforce the per-user ML model call limit."""

from fastapi import HTTPException, status
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models import User

MAX_MODEL_CALLS = 3


def reserve_model_call(db: Session, user_id: str) -> None:
    """Reserve a model call within the current database transaction."""

    statement = (
        update(User)
        .where(
            User.id == user_id,
            User.calls_used < MAX_MODEL_CALLS,
        )
        .values(calls_used=User.calls_used + 1)
        .returning(User.id)
    )

    reserved_user_id = db.scalar(statement)

    if reserved_user_id is None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Model call limit exceeded. Maximum 3 calls per user.",
        )
