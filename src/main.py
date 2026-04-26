import logging
import os
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from src.config import settings
from src.opencode_client import OpenCodeClient
from src.ws_handler import ws_handler
from src.db import db

logging.basicConfig(
    level=getattr(logging, settings.log_level),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    os.makedirs("./data", exist_ok=True)

    # Apply outbound proxy settings for any direct HTTP clients used by this service.
    if settings.http_proxy:
        os.environ["HTTP_PROXY"] = settings.http_proxy
    if settings.https_proxy:
        os.environ["HTTPS_PROXY"] = settings.https_proxy
    if settings.all_proxy:
        os.environ["ALL_PROXY"] = settings.all_proxy

    await db.create_tables()
    logger.info("Database tables created")

    opencode_client = OpenCodeClient(
        base_url=settings.opencode_server_url,
        username=settings.opencode_username,
        password=settings.opencode_password,
    )

    healthy = await opencode_client.wait_for_session_startup(timeout=10.0)
    if healthy:
        logger.info(f"Connected to OpenCode server at {settings.opencode_server_url}")
    else:
        logger.warning(
            f"OpenCode server not available at {settings.opencode_server_url}. "
            "Please start opencode serve first."
        )

    ws_handler.set_clients(opencode_client)

    yield

    await opencode_client.close()
    await db.close()
    logger.info("Shutdown complete")


app = FastAPI(
    title="OpenCode Multi-Agent Recommendation Service",
    description="A multi-agent system using OpenCode Server for user recommendations",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health_check():
    return {"status": "healthy", "version": "0.1.0"}


@app.websocket("/ws/{customer_id}")
async def websocket_endpoint(websocket: WebSocket, customer_id: str):
    await ws_handler.connect(websocket, customer_id)
    try:
        while True:
            data = await websocket.receive_json()
            await ws_handler.handle_message(customer_id, data)
    except WebSocketDisconnect:
        await ws_handler.disconnect(customer_id)
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        await ws_handler.disconnect(customer_id)


def main():
    uvicorn.run(
        "src.main:app",
        host="0.0.0.0",
        port=8000,
        reload=False,
        log_level=settings.log_level.lower(),
    )


if __name__ == "__main__":
    main()
