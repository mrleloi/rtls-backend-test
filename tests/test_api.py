import pytest
import os
from httpx import ASGITransport, AsyncClient
from api import app
from db import Database

TEST_DB = 'test_api.db'


@pytest.fixture(autouse=True)
async def setup_db():
    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)

    import api

    api.db = Database(TEST_DB)
    await api.db.init()

    yield

    await api.db.close()
    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)


@pytest.mark.asyncio
class TestAPI:
    async def test_health_endpoint(self):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/health")

            assert response.status_code == 200
            data = response.json()
            assert data['status'] in ['healthy', 'degraded']
            assert 'uptime_seconds' in data
            assert 'components' in data

    async def test_register_tag(self):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/tags",
                json={"id": "fa451f0755d8", "description": "Worker Helmet"}
            )

            assert response.status_code == 201
            data = response.json()
            assert data['id'] == "fa451f0755d8"
            assert data['description'] == "Worker Helmet"

    async def test_register_duplicate_tag(self):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            await client.post(
                "/tags",
                json={"id": "fa451f0755d8", "description": "First"}
            )

            response = await client.post(
                "/tags",
                json={"id": "fa451f0755d8", "description": "Second"}
            )

            assert response.status_code == 409

    async def test_register_invalid_tag_id(self):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/tags",
                json={"id": "invalid", "description": "Test"}
            )

            assert response.status_code == 422

    async def test_get_tags_empty(self):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/tags")

            assert response.status_code == 200
            data = response.json()
            assert isinstance(data, list)
            assert len(data) == 0

    async def test_get_tags(self):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            await client.post(
                "/tags",
                json={"id": "ab1234567890", "description": "Tag A"}
            )
            await client.post(
                "/tags",
                json={"id": "cd9876543210", "description": "Tag B"}
            )

            response = await client.get("/tags")

            assert response.status_code == 200
            data = response.json()
            assert len(data) == 2

    async def test_get_single_tag(self):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            await client.post(
                "/tags",
                json={"id": "fa451f0755d8", "description": "Worker Helmet"}
            )

            response = await client.get("/tag/fa451f0755d8")

            assert response.status_code == 200
            data = response.json()
            assert data['id'] == "fa451f0755d8"
            assert data['description'] == "Worker Helmet"

    async def test_get_nonexistent_tag(self):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/tag/ab0000000000")

            assert response.status_code == 404

    async def test_get_tag_invalid_id_format(self):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/tag/invalid")

            assert response.status_code == 400