from datetime import UTC, datetime
from time import perf_counter
from typing import Annotated

from fastapi import Depends, FastAPI, Response, status
from sqlalchemy.orm import Session

from app.auth import get_current_user_id
from app.database import get_db
from app.ml_model import super_chat_gpt_like_model
from app.models import ModelCall
from app.schemas import ModelRequest, ModelResponse

app = FastAPI(
    title="Loka ML Model API",
    description="REST API in front of the ML model",
    version="0.1.0",
)


@app.get("/health_check", status_code=status.HTTP_204_NO_CONTENT)
def health_check() -> Response:
    """Check whether the API is running and responding."""
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.post("/call_model", response_model=ModelResponse, status_code=201)
def call_model(
    request: ModelRequest,
    user_id: Annotated[str, Depends(get_current_user_id)],
    db: Annotated[Session, Depends(get_db)],
) -> ModelResponse:
    """Execute the ML model and persist the invocation result."""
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
