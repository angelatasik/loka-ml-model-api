"""Background execution of asynchronous ML model jobs."""

from datetime import UTC, datetime
from time import perf_counter

from app.database import SessionLocal
from app.ml_model import super_chat_gpt_like_model
from app.models import AsyncJob, ModelCall


def execute_model_job(job_id: str) -> None:
    """Execute an ML model job and save its result."""

    with SessionLocal() as db:
        job = db.get(AsyncJob, job_id)

        if job is None:
            return

        job.status = "running"
        db.commit()

        timestamp = datetime.now(UTC)
        start_time = perf_counter()

        try:
            response = super_chat_gpt_like_model(job.prompt)
            duration = perf_counter() - start_time

            job.response = response
            job.status = "completed"

            model_call = ModelCall(
                user_id=job.user_id,
                timestamp=timestamp,
                prompt=job.prompt,
                response=response,
                duration=duration,
            )

            db.add(model_call)
            db.commit()

        except Exception:
            db.rollback()
            job.status = "failed"
            db.commit()
            raise
