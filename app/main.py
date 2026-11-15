from fastapi import FastAPI, Response, status

from app.ml_model import super_chat_gpt_like_model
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


@app.post(
    "/call_model",
    response_model=ModelResponse,
    status_code=status.HTTP_201_CREATED,
)
def call_model(request: ModelRequest) -> ModelResponse:
    """Run model inference for the supplied prompt."""
    result = super_chat_gpt_like_model(request.prompt)
    return ModelResponse(response=result)
