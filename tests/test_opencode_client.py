import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from src.opencode_client import OpenCodeClient, SessionResponse, MessageResponse


@pytest.fixture
def client():
    return OpenCodeClient(base_url="http://127.0.0.1:4096")


class TestOpenCodeClient:
    @pytest.mark.asyncio
    async def test_create_session_success(self, client):
        mock_response = {"id": "test-session-id", "title": "Test Session"}

        with patch.object(client.client, "post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = MagicMock(
                json=lambda: mock_response,
                raise_for_status=lambda: None,
            )

            result = await client.create_session(title="Test Session")

            assert isinstance(result, SessionResponse)
            assert result.id == "test-session-id"
            assert result.title == "Test Session"
            mock_post.assert_called_once()

    @pytest.mark.asyncio
    async def test_create_session_without_title(self, client):
        mock_response = {"id": "test-session-id"}

        with patch.object(client.client, "post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = MagicMock(
                json=lambda: mock_response,
                raise_for_status=lambda: None,
            )

            result = await client.create_session()

            assert result.id == "test-session-id"
            assert result.title is None

    @pytest.mark.asyncio
    async def test_send_message_with_agent(self, client):
        session_id = "test-session-id"
        mock_response = {
            "info": {"role": "assistant"},
            "parts": [{"type": "text", "text": "Hello"}],
        }

        with patch.object(client.client, "post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = MagicMock(
                json=lambda: mock_response,
                raise_for_status=lambda: None,
            )

            result = await client.send_message(
                session_id=session_id,
                parts=[{"type": "text", "text": "Hello"}],
                agent="analyzer",
            )

            assert isinstance(result, MessageResponse)
            assert result.parts[0]["text"] == "Hello"
            call_kwargs = mock_post.call_args.kwargs
            assert call_kwargs["json"]["agent"] == "analyzer"

    @pytest.mark.asyncio
    async def test_health_check(self, client):
        mock_response = {"healthy": True, "version": "1.0.0"}

        with patch.object(client.client, "get", new_callable=AsyncMock) as mock_get:
            mock_get.return_value = MagicMock(
                json=lambda: mock_response,
                raise_for_status=lambda: None,
            )

            result = await client.health()

            assert result["healthy"] is True
            assert result["version"] == "1.0.0"

    @pytest.mark.asyncio
    async def test_delete_session(self, client):
        session_id = "test-session-id"
        mock_response = True

        with patch.object(client.client, "delete", new_callable=AsyncMock) as mock_delete:
            mock_delete.return_value = MagicMock(
                json=lambda: mock_response,
                raise_for_status=lambda: None,
            )

            result = await client.delete_session(session_id)

            assert result is True
            mock_delete.assert_called_once_with(f"{client.base_url}/session/{session_id}")

    @pytest.mark.asyncio
    async def test_list_agents(self, client):
        mock_response = [
            {"name": "analyzer", "description": "User profile analyzer"},
            {"name": "searcher", "description": "Market searcher"},
        ]

        with patch.object(client.client, "get", new_callable=AsyncMock) as mock_get:
            mock_get.return_value = MagicMock(
                json=lambda: mock_response,
                raise_for_status=lambda: None,
            )

            result = await client.list_agents()

            assert len(result) == 2
            assert result[0]["name"] == "analyzer"
