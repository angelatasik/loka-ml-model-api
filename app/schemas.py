from pydantic import BaseModel, Field


class ModelRequest(BaseModel):
    prompt: str = Field(min_length=1)


class ModelResponse(BaseModel):
    response: str
