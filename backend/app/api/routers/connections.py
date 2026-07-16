from __future__ import annotations

from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException

from app.api.schemas.connections import (
    ConnectionData,
    ConnectionDetails,
    ConnectionDetailsResponse,
    ConnectionListResponse,
    ConnectionResponse,
    CreateConnectionRequest,
    UpdateConnectionRequest,
    ValidationResponse,
)
from app.core.postgres_url import build_postgres_dsn
from app.core.security import decrypt_password, encrypt_password
from app.core.settings import get_settings
from app.domain.entities.connection import PostgresConnection
from app.infrastructure.database.session import get_session
from app.infrastructure.persistence.repositories import SQLAlchemyConnectionRepository
from app.infrastructure.postgres.collector import validate_connection

router = APIRouter(prefix=f"{get_settings().api_v1_prefix}/connections", tags=["Connections"])


def _connection_payload(connection: PostgresConnection) -> dict[str, object]:
    return {
        "connectionId": str(connection.id),
        "name": connection.name,
        "host": connection.host,
        "port": connection.port,
        "databaseName": connection.database_name,
        "username": connection.username,
        "sslMode": connection.ssl_mode,
        "connectTimeout": connection.connect_timeout,
        "isActive": connection.is_active,
    }


@router.post("", response_model=ConnectionResponse)
async def create_connection(request: CreateConnectionRequest) -> ConnectionResponse:
    async with get_session() as session:
        repo = SQLAlchemyConnectionRepository(session)
        connection_string = build_postgres_dsn(
            username=request.username,
            password=request.password,
            host=request.host,
            port=request.port,
            database=request.database_name,
            ssl_mode=request.ssl_mode,
        )
        validation = await validate_connection(connection_string)
        connection = PostgresConnection(
            id=uuid4(),
            name=request.name,
            host=request.host,
            port=request.port,
            database_name=request.database_name,
            username=request.username,
            ssl_mode=request.ssl_mode,
            connect_timeout=request.connect_timeout,
            postgres_version=validation.postgres_version,
        )
        encrypted_password = encrypt_password(request.password)
        await repo.save(connection, encrypted_password)
        return ConnectionResponse(
            success=True, data=ConnectionData(connectionId=str(connection.id))
        )


@router.get("", response_model=ConnectionListResponse)
async def list_connections() -> ConnectionListResponse:
    async with get_session() as session:
        repo = SQLAlchemyConnectionRepository(session)
        connections = await repo.list_all()
        return ConnectionListResponse(
            success=True,
            data=[
                ConnectionDetails.model_validate(_connection_payload(conn)) for conn in connections
            ],
        )


@router.get("/{connection_id}", response_model=ConnectionDetailsResponse)
async def get_connection(connection_id: UUID) -> ConnectionDetailsResponse:
    async with get_session() as session:
        repo = SQLAlchemyConnectionRepository(session)
        connection = await repo.get_by_id(connection_id)
        if connection is None:
            raise HTTPException(status_code=404, detail="Connection not found.")
        return ConnectionDetailsResponse(success=True, data=_connection_payload(connection))


@router.put("/{connection_id}", response_model=ConnectionDetailsResponse)
async def update_connection(
    connection_id: UUID, request: UpdateConnectionRequest
) -> ConnectionDetailsResponse:
    async with get_session() as session:
        repo = SQLAlchemyConnectionRepository(session)
        connection = await repo.get_by_id(connection_id)
        if connection is None:
            raise HTTPException(status_code=404, detail="Connection not found.")

        encrypted_password = await repo.get_password(connection_id)
        if request.password:
            plain_password = request.password
        elif encrypted_password is not None:
            plain_password = decrypt_password(encrypted_password)
        else:
            raise HTTPException(status_code=400, detail="Connection password is unavailable.")

        connection_string = build_postgres_dsn(
            username=request.username,
            password=plain_password,
            host=request.host,
            port=request.port,
            database=request.database_name,
            ssl_mode=request.ssl_mode,
        )
        validation = await validate_connection(connection_string)

        connection.name = request.name
        connection.host = request.host
        connection.port = request.port
        connection.database_name = request.database_name
        connection.username = request.username
        connection.ssl_mode = request.ssl_mode
        connection.connect_timeout = request.connect_timeout
        connection.is_active = request.is_active
        connection.postgres_version = validation.postgres_version

        password = encrypt_password(request.password) if request.password else None
        await repo.update(connection, password=password)
        return ConnectionDetailsResponse(success=True, data=_connection_payload(connection))


@router.delete("/{connection_id}", response_model=ConnectionResponse)
async def delete_connection(connection_id: UUID) -> ConnectionResponse:
    async with get_session() as session:
        repo = SQLAlchemyConnectionRepository(session)
        deleted = await repo.delete(connection_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Connection not found.")
        return ConnectionResponse(
            success=True, data=ConnectionData(connectionId=str(connection_id))
        )


@router.post("/{connection_id}/validate", response_model=ValidationResponse)
async def validate_connection_route(connection_id: UUID) -> ValidationResponse:
    async with get_session() as session:
        repo = SQLAlchemyConnectionRepository(session)
        connection = await repo.get_by_id(connection_id)
        if connection is None:
            raise HTTPException(status_code=404, detail="Connection not found.")

        encrypted_password = await repo.get_password(connection_id)
        if encrypted_password is None:
            raise HTTPException(status_code=400, detail="Connection password is unavailable.")

        password = decrypt_password(encrypted_password)
        connection_string = build_postgres_dsn(
            username=connection.username,
            password=password,
            host=connection.host,
            port=connection.port,
            database=connection.database_name,
            ssl_mode=connection.ssl_mode,
        )
        validation = await validate_connection(connection_string)
        return ValidationResponse(success=True, data={"valid": validation.valid})
