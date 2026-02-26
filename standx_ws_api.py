"""
StandX Order Response Stream (ws-api)
Receives async order responses - including ALO rejections
"""
import asyncio
import json
import logging
import uuid
from typing import Callable, Awaitable

import websockets

from standx_auth import StandXAuth

logger = logging.getLogger(__name__)

WS_API_URL = "wss://perps.standx.com/ws-api/v1"


class StandXOrderResponseStream:
    """Connect to ws-api to receive order creation/cancel responses."""

    def __init__(self, auth: StandXAuth, session_id: str):
        self.auth = auth
        self.session_id = session_id
        self._ws = None
        self._running = False
        self._on_order_response: Callable[[dict], Awaitable[None]] | None = None

    def on_order_response(self, cb: Callable[[dict], Awaitable[None]]):
        self._on_order_response = cb

    async def connect(self):
        self._running = True
        # Не слать ping — избегаем ложного "keepalive ping timeout"
        self._ws = await websockets.connect(
            WS_API_URL,
            ping_interval=None,
            ping_timeout=None,
            close_timeout=5,
        )
        # Auth
        req = {
            "session_id": self.session_id,
            "request_id": str(uuid.uuid4()),
            "method": "auth:login",
            "params": json.dumps({"token": self.auth.jwt}),
        }
        await self._ws.send(json.dumps(req))
        resp = await self._ws.recv()
        data = json.loads(resp)
        code = data.get("code", data.get("data", {}).get("code", -1))
        if code not in (0, 200, None):
            raise RuntimeError(f"ws-api auth failed: {data}")
        logger.info("Order Response Stream connected (session_id=%s)", self.session_id[:8] + "...")

    async def run(self):
        if not self._ws:
            await self.connect()
        try:
            async for msg in self._ws:
                if not self._running:
                    break
                try:
                    data = json.loads(msg)
                    code = data.get("code")
                    if code == 400 or code != 0:
                        logger.warning("Order response: %s", data)
                        if self._on_order_response:
                            await self._on_order_response(data)
                    elif self._on_order_response:
                        await self._on_order_response(data)
                except Exception as e:
                    logger.exception("Order response parse: %s", e)
        except websockets.ConnectionClosed as e:
            logger.warning("Order Response Stream closed: %s", e)
        finally:
            self._running = False

    async def stop(self):
        self._running = False
        if self._ws:
            await self._ws.close()
            self._ws = None
