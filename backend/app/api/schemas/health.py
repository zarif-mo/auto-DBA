from pydantic import BaseModel


class HealthResponse(BaseModel):
    success: bool
    data: dict[str, str]
