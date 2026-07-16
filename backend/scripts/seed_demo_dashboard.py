"""Populate AutoDBA metadata with analyses against the Compose demo database."""

from __future__ import annotations

import asyncio
import os

import httpx

BASE_URL = os.getenv("AUTODBA_API_URL", "http://backend:8000/api/v1")
API_TOKEN = os.environ["API_TOKEN"]
CONNECTION_NAME = "Demo Store PostgreSQL"

QUERIES = (
    "SELECT * FROM demo_events WHERE customer_email = 'customer-4242@demo.local';",
    "SELECT event_id, customer_email, created_at FROM demo_events ORDER BY created_at DESC;",
    "SELECT count(*) FROM demo_orders AS o CROSS JOIN demo_regions AS r;",
    "SELECT customer_id, count(*), sum(total_amount) FROM demo_orders GROUP BY customer_id ORDER BY sum(total_amount) DESC;",
)


async def wait_for_backend(client: httpx.AsyncClient) -> None:
    for _ in range(30):
        try:
            response = await client.get(f"{BASE_URL}/health")
            if response.is_success:
                return
        except httpx.HTTPError:
            pass
        await asyncio.sleep(2)
    raise RuntimeError("AutoDBA backend did not become ready in time.")


async def get_or_create_connection(client: httpx.AsyncClient) -> str:
    headers = {"Authorization": f"Bearer {API_TOKEN}"}
    response = await client.get(f"{BASE_URL}/connections", headers=headers)
    response.raise_for_status()
    for connection in response.json()["data"]:
        if connection["name"] == CONNECTION_NAME:
            return connection["connectionId"]

    response = await client.post(
        f"{BASE_URL}/connections",
        headers=headers,
        json={
            "name": CONNECTION_NAME,
            "host": "demo-db",
            "port": 5432,
            "databaseName": "autodba_demo",
            "username": "demo_user",
            "password": "demo_password",
            "sslMode": "disable",
            "connectTimeout": 30,
        },
    )
    response.raise_for_status()
    return response.json()["data"]["connectionId"]


async def main() -> None:
    async with httpx.AsyncClient(timeout=120) as client:
        await wait_for_backend(client)
        connection_id = await get_or_create_connection(client)
        headers = {"Authorization": f"Bearer {API_TOKEN}"}
        for query in QUERIES:
            response = await client.post(
                f"{BASE_URL}/analyses",
                headers=headers,
                json={"connectionId": connection_id, "sql": query, "analyze": True},
            )
            if response.is_error:
                raise RuntimeError(
                    f"Demo analysis failed with {response.status_code}: {response.text}"
                )


if __name__ == "__main__":
    asyncio.run(main())
