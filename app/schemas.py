from pydantic import BaseModel, Field


class ModelRequest(BaseModel):
    prompt: str = Field(min_length=1)


class ModelResponse(BaseModel):
    response: str


class AsyncModelResponse(BaseModel):
    """Response returned when an asynchronous model job is created."""

    job_id: str


class AsyncJobStatusResponse(BaseModel):
    """Response containing the status and result of an asynchronous job."""

    job_status: str
    response: str | None
