import json
import logging
from typing import Any, Optional

import httpx
from pydantic import BaseModel

from mcp.server import Server
from mcp.types import Tool, TextContent
from mcp.server.stdio import stdio_server


GAMMA_API_BASE = "https://gamma-api.polymarket.com"
logger = logging.getLogger(__name__)


class Market(BaseModel):
    id: str
    question: str
    description: str
    volume: float
    liquidity: float
    price: Any
    outcomes: list[str]
    end_date: Optional[str] = None


class MarketSearchResult(BaseModel):
    markets: list[dict]
    total: int
    error: Optional[dict[str, str]] = None


server = Server("polymarket")


@server.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="search_markets",
            description="Search for prediction markets on Polymarket. Use this to find markets by keyword or topic.",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Search query for markets (keywords, topic, or question)",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Maximum number of results",
                        "default": 10,
                    },
                },
                "required": ["query"],
            },
        ),
        Tool(
            name="get_market",
            description="Get detailed information about a specific market by ID",
            inputSchema={
                "type": "object",
                "properties": {
                    "market_id": {
                        "type": "string",
                        "description": "Market ID (starts with '...')",
                    },
                },
                "required": ["market_id"],
            },
        ),
        Tool(
            name="get_market_price",
            description="Get current price/probability for a market",
            inputSchema={
                "type": "object",
                "properties": {
                    "market_id": {
                        "type": "string",
                        "description": "Market ID",
                    },
                },
                "required": ["market_id"],
            },
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: Any) -> list[TextContent]:
    if name == "search_markets":
        return await search_markets(
            query=arguments["query"],
            limit=arguments.get("limit", 10),
        )
    elif name == "get_market":
        return await get_market(market_id=arguments["market_id"])
    elif name == "get_market_price":
        return await get_market_price(market_id=arguments["market_id"])
    else:
        raise ValueError(f"Unknown tool: {name}")


async def search_markets(query: str, limit: int = 10) -> list[TextContent]:
    logger.info("polymarket search start query=%s limit=%s", query, limit)

    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{GAMMA_API_BASE}/public-search",
                params={
                    "q": query,
                    "limit_per_type": limit,
                },
                timeout=30.0,
            )
            resp.raise_for_status()
            data = resp.json()
    except httpx.ReadTimeout as exc:
        logger.warning("polymarket search timeout query=%s error=%s", query, exc)
        result = MarketSearchResult(
            markets=[],
            total=0,
            error={"type": "timeout", "message": str(exc)},
        )
        return [TextContent(type="text", text=result.model_dump_json(indent=2))]
    except httpx.ConnectError as exc:
        logger.warning("polymarket search connect error query=%s error=%s", query, exc)
        result = MarketSearchResult(
            markets=[],
            total=0,
            error={"type": "connect_error", "message": str(exc)},
        )
        return [TextContent(type="text", text=result.model_dump_json(indent=2))]
    except httpx.HTTPError as exc:
        logger.warning("polymarket search http error query=%s error=%s", query, exc)
        result = MarketSearchResult(
            markets=[],
            total=0,
            error={"type": "http_error", "message": str(exc)},
        )
        return [TextContent(type="text", text=result.model_dump_json(indent=2))]

    markets = []
    for event in data.get("events", []):
        for market in event.get("markets", []):
            if not is_viable_market(market):
                continue
            markets.append(_normalize_market(market))
            if len(markets) >= limit:
                break
        if len(markets) >= limit:
            break

    result = MarketSearchResult(markets=markets, total=len(markets))
    logger.info("polymarket search success query=%s results=%s", query, len(markets))
    return [TextContent(type="text", text=result.model_dump_json(indent=2))]


async def get_market(market_id: str) -> list[TextContent]:
    logger.info("polymarket get_market start market_id=%s", market_id)
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{GAMMA_API_BASE}/markets/{market_id}",
            timeout=30.0,
        )
        resp.raise_for_status()
        data = resp.json()

    market_data = _normalize_market(data)
    logger.info("polymarket get_market success market_id=%s", market_id)

    return [TextContent(type="text", text=json.dumps(market_data, ensure_ascii=False))]


async def get_market_price(market_id: str) -> list[TextContent]:
    market = await get_market(market_id)
    market_data = json.loads(market[0].text)

    price_info = []
    outcomes = market_data.get("outcomes", [])
    price = market_data.get("price", 0)

    if isinstance(outcomes, list) and len(outcomes) > 0:
        for i, outcome in enumerate(outcomes):
            if isinstance(price, dict):
                price_info.append(f"{outcome}: {price.get(outcome, 0)}")
            else:
                price_info.append(f"{outcome}: {price}")

    return [
        TextContent(
            type="text",
            text=f"Market: {market_data['question']}\nPrices: {', '.join(price_info) if price_info else price}",
        )
    ]


def _extract_price(market: dict) -> Any:
    try:
        outcomes = _parse_maybe_json_list(market.get("outcomes", []))
        outcome_prices = _parse_maybe_json_list(market.get("outcomePrices", []))

        if isinstance(outcome_prices, list) and len(outcome_prices) > 0:
            return {
                outcomes[i]: float(outcome_prices[i]) if i < len(outcome_prices) else 0
                for i in range(len(outcomes))
            }
        return 0.5
    except (ValueError, TypeError):
        return 0.5


def _parse_maybe_json_list(value: Any) -> list[Any]:
    if isinstance(value, list):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            if isinstance(parsed, list):
                return parsed
        except json.JSONDecodeError:
            return [value]
    return []


def _to_float(value: Any) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def is_viable_market(market: dict) -> bool:
    if market.get("closed"):
        return False
    if _to_float(market.get("liquidity", 0)) <= 0:
        return False
    if _to_float(market.get("volume24hr", 0)) <= 0:
        return False
    return True


def _normalize_market(market: dict) -> dict[str, Any]:
    return {
        "id": market.get("id", ""),
        "question": market.get("question", ""),
        "description": market.get("description", ""),
        "volume": _to_float(market.get("volume24hr", 0)),
        "liquidity": _to_float(market.get("liquidity", 0)),
        "price": _extract_price(market),
        "outcomes": _parse_maybe_json_list(market.get("outcomes", [])),
        "end_date": market.get("endDate", None),
    }


async def run_server():
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options(),
        )


if __name__ == "__main__":
    import asyncio
    asyncio.run(run_server())
