import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import httpx

from src.mcp_server.polymarket import get_market, search_markets


class TestPolymarketMcp:
    @pytest.mark.asyncio
    async def test_search_markets_uses_public_search_endpoint(self):
        mock_payload = {
            "events": [
                {
                    "id": "event-1",
                    "title": "Will NVIDIA beat earnings?",
                    "description": "NVIDIA earnings event",
                    "markets": [
                        {
                            "id": "market-1",
                            "question": "Will NVIDIA beat earnings?",
                            "description": "NVIDIA Q earnings",
                            "volume24hr": 1234,
                            "liquidity": "5678",
                            "outcomes": '["Yes", "No"]',
                            "outcomePrices": '["0.61", "0.39"]',
                            "endDate": "2026-05-01T00:00:00Z",
                        }
                    ],
                }
            ]
        }

        with patch("src.mcp_server.polymarket.httpx.AsyncClient") as mock_client_class:
            mock_client = AsyncMock()
            mock_client_class.return_value.__aenter__.return_value = mock_client
            mock_client.get.return_value = MagicMock(
                json=lambda: mock_payload,
                raise_for_status=lambda: None,
            )

            result = await search_markets("nvidia", limit=5)

            text = result[0].text
            payload = json.loads(text)
            assert payload["total"] == 1
            assert payload["markets"][0]["id"] == "market-1"

            _, kwargs = mock_client.get.call_args
            assert kwargs["params"]["q"] == "nvidia"

    @pytest.mark.asyncio
    async def test_get_market_uses_market_by_id_endpoint(self):
        mock_payload = {
            "id": "market-1",
            "question": "Will BTC hit 100k?",
            "description": "Bitcoin market",
            "volume24hr": 100,
            "liquidity": "200",
            "outcomes": '["Yes", "No"]',
            "outcomePrices": '["0.55", "0.45"]',
            "endDate": "2026-05-01T00:00:00Z",
        }

        with patch("src.mcp_server.polymarket.httpx.AsyncClient") as mock_client_class:
            mock_client = AsyncMock()
            mock_client_class.return_value.__aenter__.return_value = mock_client
            mock_client.get.return_value = MagicMock(
                json=lambda: mock_payload,
                raise_for_status=lambda: None,
            )

            result = await get_market("market-1")
            payload = json.loads(result[0].text)

            assert payload["id"] == "market-1"
            assert payload["question"] == "Will BTC hit 100k?"

    @pytest.mark.asyncio
    async def test_search_markets_filters_closed_and_zero_liquidity_markets(self):
        mock_payload = {
            "events": [
                {
                    "markets": [
                        {
                            "id": "closed-1",
                            "question": "Old closed market",
                            "closed": True,
                            "liquidity": "0",
                            "volume24hr": 0,
                            "outcomes": '["Yes", "No"]',
                            "outcomePrices": '["0.5", "0.5"]',
                        },
                        {
                            "id": "active-1",
                            "question": "Active market",
                            "closed": False,
                            "liquidity": "1000",
                            "volume24hr": 500,
                            "outcomes": '["Yes", "No"]',
                            "outcomePrices": '["0.55", "0.45"]',
                        },
                    ]
                }
            ]
        }

        with patch("src.mcp_server.polymarket.httpx.AsyncClient") as mock_client_class:
            mock_client = AsyncMock()
            mock_client_class.return_value.__aenter__.return_value = mock_client
            mock_client.get.return_value = MagicMock(
                json=lambda: mock_payload,
                raise_for_status=lambda: None,
            )

            result = await search_markets("technology", limit=5)
            payload = json.loads(result[0].text)

            assert payload["total"] == 1
            assert payload["markets"][0]["id"] == "active-1"

    @pytest.mark.asyncio
    async def test_search_markets_returns_structured_connect_error(self):
        with patch("src.mcp_server.polymarket.httpx.AsyncClient") as mock_client_class:
            mock_client = AsyncMock()
            mock_client_class.return_value.__aenter__.return_value = mock_client
            mock_client.get.side_effect = httpx.ConnectError("proxy failed")

            result = await search_markets("technology", limit=3)
            payload = json.loads(result[0].text)

            assert payload["total"] == 0
            assert payload["error"]["type"] == "connect_error"
            assert "proxy failed" in payload["error"]["message"]

    @pytest.mark.asyncio
    async def test_search_markets_returns_structured_timeout_error(self):
        with patch("src.mcp_server.polymarket.httpx.AsyncClient") as mock_client_class:
            mock_client = AsyncMock()
            mock_client_class.return_value.__aenter__.return_value = mock_client
            mock_client.get.side_effect = httpx.ReadTimeout("timed out")

            result = await search_markets("technology", limit=3)
            payload = json.loads(result[0].text)

            assert payload["total"] == 0
            assert payload["error"]["type"] == "timeout"
            assert "timed out" in payload["error"]["message"]
