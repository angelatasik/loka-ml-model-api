"""Tests for asynchronous ML model jobs."""

from unittest.mock import patch

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.jobs import execute_model_job
from app.models import AsyncJob, ModelCall, User


def test_async_call_model_creates_job(client, db_session, auth_headers):
    """An authenticated request creates a job and returns its ID."""

    with patch("app.main.execute_model_job"):
        response = client.post(
            "/async_call_model",
            json={"prompt": "Hello async"},
            headers=auth_headers,
        )

    assert response.status_code == 200

    job_id = response.json()["job_id"]
    assert isinstance(job_id, str)

    job = db_session.get(AsyncJob, job_id)

    assert job is not None
    assert job.prompt == "Hello async"
    assert job.status == "pending"
    assert job.response is None


def test_async_call_model_end_to_end(client, db_session, auth_headers, monkeypatch):
    engine = db_session.get_bind()
    monkeypatch.setattr("app.jobs.SessionLocal", lambda: Session(engine))

    submitted = client.post(
        "/async_call_model", json={"prompt": "Hello"}, headers=auth_headers
    )
    assert submitted.status_code == 200

    result = client.get(
        "/async_call_status",
        params={"job_id": submitted.json()["job_id"]},
        headers=auth_headers,
    )
    expected = "dummy response from prompt: Hello"

    assert result.status_code == 200
    assert result.json() == {"job_status": "completed", "response": expected}

    saved = db_session.scalars(select(ModelCall)).one()
    assert saved.status == "completed"
    assert saved.prompt == "Hello"
    assert saved.response == expected


def test_async_call_model_requires_authentication(client):
    """Requests without an API key are rejected."""

    response = client.post(
        "/async_call_model",
        json={"prompt": "Hello"},
    )

    assert response.status_code == 401


def test_async_call_model_rejects_empty_prompt(client, auth_headers):
    """An empty prompt is rejected."""

    response = client.post(
        "/async_call_model",
        json={"prompt": ""},
        headers=auth_headers,
    )

    assert response.status_code == 422


def test_execute_model_job_completes_and_saves_result(db_session, monkeypatch):
    """A background job saves its result and execution details."""

    user = User()
    db_session.add(user)
    db_session.flush()

    job = AsyncJob(
        user_id=user.id,
        prompt="Hello background",
        status="pending",
    )

    db_session.add(job)
    db_session.commit()

    user_id = user.id
    job_id = job.id

    # Give the background function its own database session.
    from app import jobs

    monkeypatch.setattr(
        jobs,
        "SessionLocal",
        lambda: Session(db_session.get_bind()),
    )

    execute_model_job(job_id)

    # Reload the updated job from the database.
    db_session.expire_all()

    updated_job = db_session.get(AsyncJob, job_id)

    assert updated_job is not None
    assert updated_job.status == "completed"
    assert updated_job.response == "dummy response from prompt: Hello background"

    model_call = db_session.scalar(
        select(ModelCall).where(ModelCall.user_id == user_id)
    )

    assert model_call is not None
    assert model_call.prompt == "Hello background"
    assert model_call.response == updated_job.response
    assert model_call.duration >= 0
    assert model_call.timestamp is not None


def test_execute_model_job_marks_failed_on_model_error(db_session, monkeypatch):
    """A model error marks the job as failed and saves one failed model call."""

    user = User()
    db_session.add(user)
    db_session.flush()

    job = AsyncJob(
        user_id=user.id,
        prompt="Failing prompt",
        status="pending",
    )

    db_session.add(job)
    db_session.commit()

    job_id = job.id

    engine = db_session.get_bind()
    monkeypatch.setattr("app.jobs.SessionLocal", lambda: Session(engine))

    def failing_model(prompt: str) -> str:
        raise RuntimeError("Model execution failed")

    monkeypatch.setattr("app.inference.super_chat_gpt_like_model", failing_model)

    execute_model_job(job_id)
    db_session.expire_all()

    updated_job = db_session.get(AsyncJob, job_id)

    assert updated_job is not None
    assert updated_job.status == "failed"
    assert updated_job.response is None

    model_call = db_session.scalars(select(ModelCall)).one()

    assert model_call.user_id == updated_job.user_id
    assert model_call.prompt == "Failing prompt"
    assert model_call.status == "failed"
    assert model_call.response is None
    assert model_call.timestamp is not None
    assert model_call.duration >= 0


def test_async_call_status_returns_completed_job(client, db_session, auth_headers):
    """Return the status and response of a completed job."""

    user = db_session.query(User).first()

    job = AsyncJob(
        user_id=user.id,
        prompt="Hello",
        status="completed",
        response="dummy response from prompt: Hello",
    )
    db_session.add(job)
    db_session.commit()

    response = client.get(
        "/async_call_status",
        params={"job_id": job.id},
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.json() == {
        "job_status": "completed",
        "response": "dummy response from prompt: Hello",
    }


def test_async_call_status_returns_pending_job(client, db_session, auth_headers):
    """Return a pending job with no model response."""

    user = db_session.query(User).first()

    job = AsyncJob(
        user_id=user.id,
        prompt="Hello",
        status="pending",
    )
    db_session.add(job)
    db_session.commit()

    response = client.get(
        "/async_call_status",
        params={"job_id": job.id},
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.json() == {
        "job_status": "pending",
        "response": None,
    }


def test_async_call_status_returns_404_for_unknown_job(client, auth_headers):
    """Reject requests for jobs that do not exist."""

    response = client.get(
        "/async_call_status",
        params={"job_id": "nonexistent-job"},
        headers=auth_headers,
    )

    assert response.status_code == 404


def test_async_call_status_rejects_other_users_job(client, db_session, auth_headers):
    """Prevent users from accessing another user's jobs."""

    another_user = User()
    db_session.add(another_user)
    db_session.flush()

    job = AsyncJob(
        user_id=another_user.id,
        prompt="Private prompt",
        status="completed",
        response="Private response",
    )

    db_session.add(job)
    db_session.commit()

    response = client.get(
        "/async_call_status",
        params={"job_id": job.id},
        headers=auth_headers,
    )

    assert response.status_code == 404


def test_async_call_status_requires_authentication(client):
    """Reject status requests without an API key."""

    response = client.get(
        "/async_call_status",
        params={"job_id": "some-job-id"},
    )

    assert response.status_code == 401
