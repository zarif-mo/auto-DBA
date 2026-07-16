from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class CreateConnectionRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    name: str = Field(min_length=1, max_length=120)
    host: str = Field(min_length=1, max_length=255, pattern=r"^[A-Za-z0-9._:\-\[\]]+$")
    port: int = Field(ge=1, le=65535)
    database_name: str = Field(alias="databaseName", min_length=1, max_length=120)
    username: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=1, max_length=4096)
    ssl_mode: Literal["disable", "allow", "prefer", "require", "verify-ca", "verify-full"] = Field(
        "prefer", alias="sslMode"
    )
    connect_timeout: int = Field(10, alias="connectTimeout", ge=1, le=120)


class UpdateConnectionRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    name: str = Field(min_length=1, max_length=120)
    host: str = Field(min_length=1, max_length=255, pattern=r"^[A-Za-z0-9._:\-\[\]]+$")
    port: int = Field(ge=1, le=65535)
    database_name: str = Field(alias="databaseName", min_length=1, max_length=120)
    username: str = Field(min_length=1, max_length=120)
    password: str | None = Field(default=None, min_length=1, max_length=4096)
    ssl_mode: Literal["disable", "allow", "prefer", "require", "verify-ca", "verify-full"] = Field(
        "prefer", alias="sslMode"
    )
    connect_timeout: int = Field(10, alias="connectTimeout", ge=1, le=120)
    is_active: bool = Field(True, alias="isActive")


class ConnectionData(BaseModel):
    connectionId: str


class ConnectionDetails(BaseModel):
    connectionId: UUID
    name: str
    host: str
    port: int
    databaseName: str
    username: str
    sslMode: str
    connectTimeout: int
    isActive: bool


class ConnectionResponse(BaseModel):
    success: bool
    data: ConnectionData


class ConnectionDetailsResponse(BaseModel):
    success: bool
    data: ConnectionDetails


class ConnectionListResponse(BaseModel):
    success: bool
    data: list[ConnectionDetails]


class ValidationResponse(BaseModel):
    success: bool
    data: dict[str, bool]
