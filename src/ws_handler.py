import asyncio
import logging
from typing import Optional
from uuid import uuid4

from fastapi import WebSocket

from src.orchestrator import Orchestrator, normalize_profile_input
from src.opencode_client import OpenCodeClient

logger = logging.getLogger(__name__)


class ConnectionState:
    def __init__(self, websocket: WebSocket, customer_id: str):
        self.websocket = websocket
        self.customer_id = customer_id
        self.request_id: Optional[str] = None


class WebSocketHandler:
    def __init__(self):
        self._connections: dict[str, ConnectionState] = {}
        self._lock = asyncio.Lock()
        self._opencode_client: Optional[OpenCodeClient] = None
        self._orchestrator: Optional[Orchestrator] = None

    def set_clients(self, opencode_client: OpenCodeClient):
        self._opencode_client = opencode_client
        self._orchestrator = Orchestrator(
            opencode_client=opencode_client,
            ws_handler=self._send_to_connection,
        )

    async def _send_to_connection(self, message: dict):
        customer_id = self._find_customer_by_request(message.get("request_id"))
        if not customer_id:
            for state in self._connections.values():
                if state.request_id == message.get("request_id"):
                    customer_id = state.customer_id
                    break

        if customer_id and customer_id in self._connections:
            state = self._connections[customer_id]
            try:
                await state.websocket.send_json(message)
            except Exception as e:
                logger.error(f"Failed to send to {customer_id}: {e}")

    def _find_customer_by_request(self, request_id: Optional[str]) -> Optional[str]:
        if not request_id:
            return None
        for customer_id, state in self._connections.items():
            if state.request_id == request_id:
                return customer_id
        return None

    async def connect(self, websocket: WebSocket, customer_id: str):
        await websocket.accept()
        async with self._lock:
            self._connections[customer_id] = ConnectionState(websocket, customer_id)
        logger.info(f"WebSocket connected: customer_id={customer_id}")

    async def disconnect(self, customer_id: str):
        async with self._lock:
            if customer_id in self._connections:
                del self._connections[customer_id]
        logger.info(f"WebSocket disconnected: customer_id={customer_id}")

    async def handle_message(self, customer_id: str, message: dict):
        msg_type = message.get("type")

        if msg_type == "ping":
            await self._send_pong(customer_id)
            return

        if msg_type == "recommend":
            request_id = message.get("request_id", str(uuid4()))
            profile_payload = message.get("profile")
            user_profile = message.get("user_profile", "")

            if not profile_payload and not user_profile:
                await self._send_error(
                    customer_id,
                    request_id,
                    "profile or user_profile is required",
                )
                return

            profile = normalize_profile_input(
                payload=profile_payload,
                user_profile=user_profile,
            )

            state = self._connections.get(customer_id)
            if state:
                state.request_id = request_id

            try:
                await self._orchestrator.execute_recommendation_workflow(
                    customer_id=customer_id,
                    external_id=customer_id,
                    user_profile=profile.get("freeform_summary", user_profile),
                    request_id=request_id,
                    profile=profile,
                )
                logger.info(f"Recommendation completed: {request_id}")
            except Exception as e:
                logger.error(f"Workflow error: {e}")
                await self._send_error(customer_id, request_id, str(e))

        else:
            await self._send_error(customer_id, None, f"Unknown message type: {msg_type}")

    async def _send_pong(self, customer_id: str):
        if customer_id in self._connections:
            await self._connections[customer_id].websocket.send_json({"type": "pong"})

    async def _send_error(self, customer_id: str, request_id: Optional[str], error: str):
        if customer_id in self._connections:
            await self._connections[customer_id].websocket.send_json({
                "type": "error",
                "request_id": request_id,
                "message": error,
            })


ws_handler = WebSocketHandler()
