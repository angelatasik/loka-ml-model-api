from pydantic import BaseModel, Field, field_validator


class ModelRequest(BaseModel):
    prompt: str = Field(min_length=1)

    @field_validator("prompt")
    @classmethod
    def validate_prompt(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Prompt cannot be empty or whitespace-only")
        return value


class ModelResponse(BaseModel):
    response: str


class AsyncModelResponse(BaseModel):
    """Response returned when an asynchronous model job is created."""

    job_id: str


class AsyncJobStatusResponse(BaseModel):
    """Response containing the status and result of an asynchronous job."""

    job_status: str
    response: str | None
