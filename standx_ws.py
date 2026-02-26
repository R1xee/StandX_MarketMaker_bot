"""
StandX Perps WebSocket Client
Стабильная версия с правильным ping/pong.
"""
import asyncio
import json
import logging
import time
from typing import Callable, Awaitable

import websockets

logger = logging.getLogger(__name__)

WS_STREAM_URL = "wss://perps.standx.com/ws-stream/v1"


class StandXWebSocket:
    def __init__(self, jwt: str, symbol: str, price_source: str = "mid_price"):
        self.jwt = jwt
        self.symbol = symbol
        self._price_source = "mid_price"
        self._ws = None
        self._running = False
        self._last_price: float | None = None
        self._last_update_time: float = 0.0
        self._on_price: Callable[[float], Awaitable[None]] | None = None
        self._on_order: Callable[[dict], Awaitable[None]] | None = None
        self._on_position: Callable[[dict], Awaitable[None]] | None = None
        self._on_balance: Callable[[dict], Awaitable[None]] | None = None

    @property
    def last_price(self) -> float | None:
        return self._last_price

    @property
    def last_update_time(self) -> float:
        return self._last_update_time

    def on_price(self, cb: Callable[[float], Awaitable[None]]):
        self._on_price = cb

    def on_order(self, cb: Callable[[dict], Awaitable[None]]):
        self._on_order = cb

    def on_position(self, cb: Callable[[dict], Awaitable[None]]):
        self._on_position = cb

    def on_balance(self, cb: Callable[[dict], Awaitable[None]]):
        self._on_balance = cb

    async def connect(self):
        """Connect and subscribe to channels."""
        self._running = True
        # Правильный ping/pong для StandX
        self._ws = await websockets.connect(
            WS_STREAM_URL,
            ping_interval=None,  # Сервер сам шлёт ping — не шлём свои
            ping_timeout=None,
            close_timeout=5,
            max_size=10 * 1024 * 1024,
        )

        # Auth
        await self._ws.send(json.dumps({
            "auth": {"token": self.jwt, "streams": []}
        }))
        auth_resp = await self._ws.recv()
        auth_data = json.loads(auth_resp)
        code = auth_data.get("data", {}).get("code")
        if code not in (0, 200):
            raise RuntimeError(f"Auth failed: {auth_data}")

        # Subscribe to price
        await self._ws.send(json.dumps({
            "subscribe": {"channel": "price", "symbol": self.symbol}
        }))

        # Subscribe to user channels
        for ch in ["order", "position", "balance"]:
            await self._ws.send(json.dumps({"subscribe": {"channel": ch}}))

        logger.info("WebSocket connected")

    def _extract_price(self, payload: dict) -> float | None:
        """Быстрое извлечение цены из payload."""
        price_str = payload.get("mid_price")
        if price_str:
            try:
                return float(price_str)
            except (TypeError, ValueError):
                pass

        spread = payload.get("spread")
        if isinstance(spread, (list, tuple)) and len(spread) >= 2:
            try:
                return (float(spread[0]) + float(spread[1])) / 2
            except (TypeError, ValueError):
                pass

        for key in ("mark_price", "last_price", "index_price"):
            val = payload.get(key)
            if val:
                try:
                    return float(val)
                except (TypeError, ValueError):
                    pass
        return None

    async def _handle_message(self, msg: str):
        try:
            data = json.loads(msg)
            channel = data.get("channel")
            payload = data.get("data")

            if channel == "price" and payload:
                price = self._extract_price(payload)
                if price:
                    self._last_price = price
                    self._last_update_time = time.monotonic()
                    if self._on_price:
                        await self._on_price(price)

            elif channel == "order" and payload and self._on_order:
                await self._on_order(payload)

            elif channel == "position" and payload and self._on_position:
                await self._on_position(payload)

            elif channel == "balance" and payload and self._on_balance:
                await self._on_balance(payload)

        except Exception as e:
            logger.exception("Error handling message: %s", e)

    async def run(self):
        """Run message loop."""
        if not self._ws:
            await self.connect()

        try:
            async for msg in self._ws:
                if not self._running:
                    break
                await self._handle_message(msg)
        except websockets.ConnectionClosed as e:
            logger.warning(f"WebSocket disconnected: {e}")
        finally:
            self._running = False

    async def stop(self):
        self._running = False
        if self._ws:
            await self._ws.close()
            self._ws = None
