import pytest
from unittest.mock import patch, AsyncMock, MagicMock

from src.auth.polymarket_oauth import PolymarketOAuth


class TestPolymarketOAuth:
    @pytest.fixture
    def oauth(self):
        return PolymarketOAuth(
            client_id="test-client-id",
            client_secret="test-client-secret",
        )

    @pytest.mark.asyncio
    async def test_get_access_token(self, oauth):
        mock_response = {"access_token": "test-token-123"}

        with patch("httpx.AsyncClient") as mock_client_class:
            mock_client = AsyncMock()
            mock_client_class.return_value.__aenter__.return_value = mock_client
            mock_client.post.return_value = MagicMock(
                json=lambda: mock_response,
                raise_for_status=lambda: None,
            )

            token = await oauth.get_access_token()

            assert token == "test-token-123"

    @pytest.mark.asyncio
    async def test_get_access_token_cached(self, oauth):
        oauth._access_token = "cached-token"

        token = await oauth.get_access_token()

        assert token == "cached-token"

    @pytest.mark.asyncio
    async def test_close_clears_token(self, oauth):
        oauth._access_token = "test-token"

        await oauth.close()

        assert oauth._access_token is None
