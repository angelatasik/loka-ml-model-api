from datetime import UTC, datetime
from time import perf_counter
from typing import Annotated

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.auth import get_current_user_id
from app.database import get_db
from app.jobs import execute_model_job
from app.ml_model import super_chat_gpt_like_model
from app.models import AsyncJob, ModelCall
from app.quota import reserve_model_call
from app.schemas import (
    AsyncJobStatusResponse,
    AsyncModelResponse,
    ModelRequest,
    ModelResponse,
)

app = FastAPI(
    title="Loka ML Model API",
    description="REST API in front of the ML model",
    version="0.1.0",
)


@app.get("/health_check", status_code=status.HTTP_204_NO_CONTENT)
def health_check() -> Response:
    """Check whether the API is running and responding."""
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.post(
    "/call_model",
    response_model=ModelResponse,
    status_code=status.HTTP_201_CREATED,
)
def call_model(
    request: ModelRequest,
    user_id: Annotated[str, Depends(get_current_user_id)],
    db: Annotated[Session, Depends(get_db)],
) -> ModelResponse:
    """Execute the ML model and persist the invocation result."""
    reserve_model_call(db, user_id)
    db.commit()

    timestamp = datetime.now(UTC)
    start_time = perf_counter()
    response = super_chat_gpt_like_model(request.prompt)
    duration = perf_counter() - start_time

    model_call = ModelCall(
        user_id=user_id,
        timestamp=timestamp,
        prompt=request.prompt,
        response=response,
        duration=duration,
    )

    db.add(model_call)
    db.commit()

    return ModelResponse(response=response)


@app.post(
    "/async_call_model",
    response_model=AsyncModelResponse,
    status_code=status.HTTP_200_OK,
)
def async_call_model(
    request: ModelRequest,
    background_tasks: BackgroundTasks,
    user_id: Annotated[str, Depends(get_current_user_id)],
    db: Annotated[Session, Depends(get_db)],
) -> AsyncModelResponse:
    reserve_model_call(db, user_id)

    job = AsyncJob(
        user_id=user_id,
        prompt=request.prompt,
        status="pending",
    )

    db.add(job)
    db.commit()
    db.refresh(job)

    background_tasks.add_task(execute_model_job, job.id)

    return AsyncModelResponse(job_id=job.id)


@app.get(
    "/async_call_status",
    response_model=AsyncJobStatusResponse,
    status_code=status.HTTP_200_OK,
)
def async_call_status(
    job_id: str,
    user_id: Annotated[str, Depends(get_current_user_id)],
    db: Annotated[Session, Depends(get_db)],
) -> AsyncJobStatusResponse:
    """Return the status and result of an asynchronous model job."""

    job = db.get(AsyncJob, job_id)

    if job is None or job.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )

    return AsyncJobStatusResponse(
        job_status=job.status,
        response=job.response,
    )
