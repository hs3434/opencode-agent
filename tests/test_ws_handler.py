import pytest
from unittest.mock import AsyncMock, MagicMock

from src.ws_handler import WebSocketHandler, ConnectionState


class TestConnectionState:
    def test_initial_state(self):
        websocket = MagicMock()
        state = ConnectionState(websocket, "customer-123")

        assert state.websocket == websocket
        assert state.customer_id == "customer-123"
        assert state.request_id is None


class TestWebSocketHandler:
    @pytest.fixture
    def handler(self):
        return WebSocketHandler()

    @pytest.mark.asyncio
    async def test_connect(self, handler):
        websocket = AsyncMock()

        await handler.connect(websocket, "customer-123")

        assert "customer-123" in handler._connections
        assert handler._connections["customer-123"].customer_id == "customer-123"
        websocket.accept.assert_called_once()

    @pytest.mark.asyncio
    async def test_disconnect(self, handler):
        websocket = AsyncMock()
        await handler.connect(websocket, "customer-123")

        await handler.disconnect("customer-123")

        assert "customer-123" not in handler._connections

    @pytest.mark.asyncio
    async def test_handle_ping(self, handler):
        websocket = AsyncMock()
        await handler.connect(websocket, "customer-123")

        await handler.handle_message("customer-123", {"type": "ping"})

        websocket.send_json.assert_called_with({"type": "pong"})

    @pytest.mark.asyncio
    async def test_handle_recommend_without_profile(self, handler):
        websocket = AsyncMock()
        await handler.connect(websocket, "customer-123")

        await handler.handle_message(
            "customer-123",
            {"type": "recommend", "request_id": "req-123"},
        )

        call_args = websocket.send_json.call_args
        error_msg = call_args[0][0]
        assert error_msg["type"] == "error"
        assert "profile or user_profile is required" in error_msg["message"]

    @pytest.mark.asyncio
    async def test_handle_recommend_accepts_profile_payload(self, handler):
        websocket = AsyncMock()
        await handler.connect(websocket, "customer-123")
        handler._orchestrator = AsyncMock()

        await handler.handle_message(
            "customer-123",
            {
                "type": "recommend",
                "request_id": "req-123",
                "profile": {
                    "occupation": "Uber司机",
                    "concerns": ["油价上涨"],
                },
            },
        )

        handler._orchestrator.execute_recommendation_workflow.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_handle_unknown_message_type(self, handler):
        websocket = AsyncMock()
        await handler.connect(websocket, "customer-123")

        await handler.handle_message(
            "customer-123",
            {"type": "unknown_type"},
        )

        call_args = websocket.send_json.call_args
        error_msg = call_args[0][0]
        assert error_msg["type"] == "error"
        assert "Unknown message type" in error_msg["message"]
