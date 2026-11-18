"""PostgreSQL integration tests for model call quotas."""

import os
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.models import User
from app.quota import MAX_MODEL_CALLS, reserve_model_call


@pytest.mark.postgres
def test_concurrent_requests_cannot_exceed_quota():
    database_url = os.environ.get("DATABASE_URL", "")
    if not database_url.startswith("postgresql"):
        pytest.skip("requires a PostgreSQL DATABASE_URL")

    engine = create_engine(
        database_url,
        pool_size=5,
        max_overflow=5,
    )

    user_id = str(uuid4())

    try:
        # Create an isolated user for this test.
        with Session(engine) as db:
            db.add(User(id=user_id))
            db.commit()

        def attempt_reservation():
            with Session(engine) as db:
                try:
                    reserve_model_call(db, user_id)
                    db.commit()
                    return True
                except Exception:
                    db.rollback()
                    raise

        # Ten concurrent requests compete for three available slots.
        def run_attempt():
            from fastapi import HTTPException

            try:
                return attempt_reservation()
            except HTTPException as exc:
                if exc.status_code == 429:
                    return False
                raise

        with ThreadPoolExecutor(max_workers=10) as executor:
            results = list(executor.map(lambda _: run_attempt(), range(10)))

        assert results.count(True) == MAX_MODEL_CALLS
        assert results.count(False) == 10 - MAX_MODEL_CALLS

        with Session(engine) as db:
            user = db.scalar(select(User).where(User.id == user_id))
            assert user is not None
            assert user.calls_used == MAX_MODEL_CALLS

    finally:
        with Session(engine) as db:
            user = db.get(User, user_id)
            if user is not None:
                db.delete(user)
                db.commit()

        engine.dispose()
