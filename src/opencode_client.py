import httpx
from typing import Optional
from pydantic import BaseModel


class MessagePart(BaseModel):
    type: str = "text"
    text: str


class PromptRequest(BaseModel):
    message_id: Optional[str] = None
    agent: Optional[str] = None
    model: Optional[dict] = None
    noReply: Optional[bool] = False
    system: Optional[str] = None
    parts: list[MessagePart]


class SessionResponse(BaseModel):
    id: str
    title: Optional[str] = None


class MessageResponse(BaseModel):
    info: dict
    parts: list[dict]


class OpenCodeClient:
    def __init__(
        self,
        base_url: str = "http://127.0.0.1:4096",
        username: Optional[str] = None,
        password: Optional[str] = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.client = httpx.AsyncClient(timeout=300.0)
        if username and password:
            self.client.auth = (username, password)

    async def close(self):
        await self.client.aclose()

    async def health(self) -> dict:
        resp = await self.client.get(f"{self.base_url}/global/health")
        resp.raise_for_status()
        return resp.json()

    async def create_session(self, title: Optional[str] = None) -> SessionResponse:
        body = {}
        if title:
            body["title"] = title
        resp = await self.client.post(f"{self.base_url}/session", json=body)
        resp.raise_for_status()
        return SessionResponse(**resp.json())

    async def get_session(self, session_id: str) -> SessionResponse:
        resp = await self.client.get(f"{self.base_url}/session/{session_id}")
        resp.raise_for_status()
        return SessionResponse(**resp.json())

    async def delete_session(self, session_id: str) -> bool:
        resp = await self.client.delete(f"{self.base_url}/session/{session_id}")
        resp.raise_for_status()
        return resp.json()

    async def send_message(
        self,
        session_id: str,
        parts: list[dict],
        agent: Optional[str] = None,
        system: Optional[str] = None,
        no_reply: bool = False,
    ) -> MessageResponse:
        body = {
            "parts": parts,
            "noReply": no_reply,
        }
        if agent:
            body["agent"] = agent
        if system:
            body["system"] = system

        resp = await self.client.post(
            f"{self.base_url}/session/{session_id}/message",
            json=body,
        )
        resp.raise_for_status()
        return MessageResponse(**resp.json())

    async def abort_session(self, session_id: str) -> bool:
        resp = await self.client.post(f"{self.base_url}/session/{session_id}/abort")
        resp.raise_for_status()
        return resp.json()

    async def list_agents(self) -> list[dict]:
        resp = await self.client.get(f"{self.base_url}/agent")
        resp.raise_for_status()
        return resp.json()

    async def get_config(self) -> dict:
        resp = await self.client.get(f"{self.base_url}/config")
        resp.raise_for_status()
        return resp.json()

    async def wait_for_session_startup(self, timeout: float = 5.0) -> bool:
        import asyncio

        start = asyncio.get_event_loop().time()
        while asyncio.get_event_loop().time() - start < timeout:
            try:
                health = await self.health()
                if health.get("healthy"):
                    return True
            except Exception:
                pass
            await asyncio.sleep(0.5)
        return False
