import httpx
from typing import Optional


class PolymarketOAuth:
    def __init__(
        self,
        client_id: str,
        client_secret: str,
        token_url: str = "https://clob.polymarket.com/oauth",
    ):
        self.client_id = client_id
        self.client_secret = client_secret
        self.token_url = token_url
        self._access_token: Optional[str] = None

    async def get_access_token(self) -> str:
        if self._access_token:
            return self._access_token

        async with httpx.AsyncClient() as client:
            resp = await client.post(
                self.token_url,
                data={
                    "grant_type": "client_credentials",
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            self._access_token = data["access_token"]
            return self._access_token

    async def close(self):
        self._access_token = None


_oauth_instance: Optional[PolymarketOAuth] = None


def get_polymarket_oauth() -> PolymarketOAuth:
    global _oauth_instance
    if _oauth_instance is None:
        from src.config import settings

        _oauth_instance = PolymarketOAuth(
            client_id=settings.polymarket_oauth_client_id,
            client_secret=settings.polymarket_oauth_client_secret,
        )
    return _oauth_instance
