"""
StandX Perps HTTP API Client
"""
import json
import uuid
from typing import Any

import httpx

from standx_auth import StandXAuth


class StandXAPI:
    def __init__(self, auth: StandXAuth, session_id: str | None = None):
        self.auth = auth
        self.base_url = "https://perps.standx.com"
        self.session_id = session_id or str(uuid.uuid4())

    def _headers(self, payload: str | None = None, signed: bool = False) -> dict[str, str]:
        h = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.auth.jwt}",
            "x-session-id": self.session_id,
        }
        if signed and payload:
            sig_headers = self.auth.sign_request(payload)
            h.update(sig_headers)
            h["x-request-sign-version"] = sig_headers["x-request-sign-version"]
        return h

    async def new_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        qty: str,
        time_in_force: str,
        reduce_only: bool = False,
        price: str | None = None,
        leverage: int | None = None,
        cl_ord_id: str | None = None,
    ) -> dict:
        """Create new order."""
        params: dict[str, Any] = {
            "symbol": symbol,
            "side": side,
            "order_type": order_type,
            "qty": qty,
            "time_in_force": time_in_force,
            "reduce_only": reduce_only,
        }
        if price is not None:
            params["price"] = price
        if leverage is not None:
            params["leverage"] = leverage
        if cl_ord_id:
            params["cl_ord_id"] = cl_ord_id

        payload = json.dumps(params)
        async with httpx.AsyncClient() as client:
            r = await client.post(
                f"{self.base_url}/api/new_order",
                content=payload,
                headers=self._headers(payload, signed=True),
            )
            data = r.json()
            if r.status_code != 200:
                data["_http_status"] = r.status_code
            return data

    async def cancel_order(self, order_id: int | None = None, cl_ord_id: str | None = None) -> dict:
        """Cancel order."""
        params: dict[str, Any] = {}
        if order_id is not None:
            params["order_id"] = order_id
        elif cl_ord_id:
            params["cl_ord_id"] = cl_ord_id
        else:
            raise ValueError("Need order_id or cl_ord_id")

        payload = json.dumps(params)
        async with httpx.AsyncClient() as client:
            r = await client.post(
                f"{self.base_url}/api/cancel_order",
                content=payload,
                headers=self._headers(payload, signed=True),
            )
            return r.json()

    async def change_leverage(self, symbol: str, leverage: int) -> dict:
        """Change leverage for symbol."""
        payload = json.dumps({"symbol": symbol, "leverage": leverage})
        async with httpx.AsyncClient() as client:
            r = await client.post(
                f"{self.base_url}/api/change_leverage",
                content=payload,
                headers=self._headers(payload, signed=True),
            )
            return r.json()

    async def query_balance(self) -> dict:
        """Query user balance."""
        async with httpx.AsyncClient() as client:
            r = await client.get(
                f"{self.base_url}/api/query_balance",
                headers=self._headers(),
            )
            return r.json()

    async def query_open_orders(self, symbol: str) -> dict:
        """Query open orders."""
        async with httpx.AsyncClient() as client:
            r = await client.get(
                f"{self.base_url}/api/query_open_orders",
                params={"symbol": symbol},
                headers=self._headers(),
            )
            return r.json()

    async def query_positions(self, symbol: str | None = None) -> list[dict]:
        """Query positions."""
        params = {}
        if symbol:
            params["symbol"] = symbol
        async with httpx.AsyncClient() as client:
            r = await client.get(
                f"{self.base_url}/api/query_positions",
                params=params or None,
                headers=self._headers(),
            )
            data = r.json()
            return data if isinstance(data, list) else []

    async def query_symbol_info(self, symbol: str) -> list[dict]:
        """Query symbol info (min/max qty, tick size, etc)."""
        async with httpx.AsyncClient() as client:
            r = await client.get(
                f"{self.base_url}/api/query_symbol_info",
                params={"symbol": symbol},
            )
            data = r.json()
            return data if isinstance(data, list) else [data]

    async def query_position_config(self, symbol: str) -> dict:
        """Query position config (leverage, margin mode)."""
        async with httpx.AsyncClient() as client:
            r = await client.get(
                f"{self.base_url}/api/query_position_config",
                params={"symbol": symbol},
                headers=self._headers(),
            )
            return r.json()

    async def query_symbol_price(self, symbol: str) -> dict:
        """Query current price via REST (fallback when WebSocket has no data)."""
        async with httpx.AsyncClient() as client:
            r = await client.get(
                f"{self.base_url}/api/query_symbol_price",
                params={"symbol": symbol},
            )
            return r.json()
