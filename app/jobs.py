"""Background execution of asynchronous ML model jobs."""

from sqlalchemy import update

from app.database import SessionLocal
from app.inference import run_model_call
from app.models import AsyncJob


def execute_model_job(job_id: str) -> None:
    """Claim a pending job, execute it, and save its outcome."""
    with SessionLocal() as db:
        statement = (
            update(AsyncJob)
            .where(AsyncJob.id == job_id, AsyncJob.status == "pending")
            .values(status="running")
            .returning(AsyncJob)
        )
        job = db.scalar(statement)

        if job is None:
            return

        user_id = job.user_id
        prompt = job.prompt
        db.commit()

        model_call = run_model_call(user_id, prompt)

        job.status = model_call.status
        job.response = model_call.response
        db.add(model_call)
        db.commit()
