"""
Order Manager - maintains limit order at N basis points from current price.
Cancels and replaces when price drifts outside tolerance.
"""
import asyncio
import logging
import uuid
from typing import Any

from standx_api import StandXAPI

logger = logging.getLogger(__name__)

# ALO = Add Liquidity Only - may be rejected if would cross market
# GTC = Good Til Canceled - limit order sits in book
TIME_IN_FORCE_ALO = "alo"
TIME_IN_FORCE_GTC = "gtc"


def basis_points_to_price(current_price: float, basis_points: int, side: str) -> float:
    """Calculate order price at N basis points from current price."""
    # 1 bp = 0.01% = 0.0001
    offset = current_price * (basis_points / 10000)
    if side.lower() == "buy":
        return current_price - offset
    else:
        return current_price + offset


def price_diff_basis_points(order_price: float, current_price: float, side: str) -> float:
    """Difference in basis points between order and current price."""
    diff = abs(order_price - current_price)
    return (diff / current_price) * 10000


def round_price(price: float, tick_decimals: int) -> str:
    """Round price to tick size."""
    if tick_decimals >= 0:
        return f"{round(price, tick_decimals):.{tick_decimals}f}"
    return str(price)


def round_qty(qty: float, qty_decimals: int) -> str:
    """Round quantity to lot size."""
    if qty_decimals >= 0:
        return f"{round(qty, qty_decimals):.{qty_decimals}f}"
    return str(qty)


class OrderManager:
    def __init__(
        self,
        api: StandXAPI,
        symbol: str,
        side: str,
        basis_points: int,
        min_bps: int,
        max_bps: int,
        leverage: int,
        use_max_balance: bool,
        tick_decimals: int = 2,
        qty_decimals: int = 3,
        min_order_qty: float = 0.001,
        margin_buffer: float = 0.8,
        balance_share: float = 1.0,
        fixed_qty_xau: float | None = None,
    ):
        self.api = api
        self.symbol = symbol
        self.side = side
        self.basis_points = basis_points
        self.min_bps = min_bps
        self.max_bps = max_bps
        self.leverage = leverage
        self.use_max_balance = use_max_balance
        self.tick_decimals = tick_decimals
        self.qty_decimals = qty_decimals
        self.min_order_qty = min_order_qty
        self._balance_share = max(0.01, min(1.0, balance_share))
        self.fixed_qty_xau = fixed_qty_xau  # если задано — лот в XAU для обеих сторон (long/short)

        self._current_order_id: int | None = None
        self._current_cl_ord_id: str | None = None
        self._current_order_price: float | None = None
        self._balance: dict | None = None
        self._lock = asyncio.Lock()
        self._use_gtc = True  # GTC works reliably; ALO often rejected
        self._margin_buffer = max(0.1, min(1.0, margin_buffer))

    def set_margin_buffer(self, factor: float):
        """Set margin buffer 0-1 (e.g. 0.8 = use 80% of available)."""
        self._margin_buffer = max(0.1, min(1.0, factor))

    def reduce_margin_buffer(self, factor: float = 0.9):
        """Reduce margin buffer (e.g. after balance not enough)."""
        self.set_margin_buffer(self._margin_buffer * factor)

    def clear_order_state(self):
        """Clear tracked order (e.g. after rejection)."""
        self._current_order_id = None
        self._current_cl_ord_id = None
        self._current_order_price = None

    def update_balance(self, balance: dict):
        self._balance = balance

    def _get_available_margin(self) -> float:
        if not self._balance:
            return 0.0
        avail = float(self._balance.get("cross_available", 0) or 0)
        if avail <= 0:
            avail = float(self._balance.get("balance", 0) or 0)
        return max(0, avail) * self._balance_share

    def _calc_order_qty(self, price: float) -> str:
        """Calculate order quantity: fixed XAU if set, else from balance and leverage."""
        if self.fixed_qty_xau is not None and self.fixed_qty_xau > 0:
            qty = max(self.fixed_qty_xau, self.min_order_qty)
            return round_qty(qty, self.qty_decimals)
        if not self.use_max_balance:
            return round_qty(self.min_order_qty, self.qty_decimals)

        margin = self._get_available_margin()
        if margin <= 0:
            return round_qty(self.min_order_qty, self.qty_decimals)

        margin = margin * self._margin_buffer
        position_value = margin * self.leverage
        qty = position_value / price
        qty = max(qty, self.min_order_qty)
        return round_qty(qty, self.qty_decimals)

    async def ensure_leverage(self):
        """Set leverage."""
        try:
            cfg = await self.api.query_position_config(self.symbol)
            if int(cfg.get("leverage", 0)) != self.leverage:
                await self.api.change_leverage(self.symbol, self.leverage)
                logger.info(f"Leverage set to {self.leverage}x")
        except Exception as e:
            logger.warning(f"Leverage: {e}")

    async def place_order(self, current_price: float) -> bool:
        """Place limit order."""
        async with self._lock:
            price = basis_points_to_price(current_price, self.basis_points, self.side)
            price_str = round_price(price, self.tick_decimals)
            qty_str = self._calc_order_qty(price)
            cl_ord_id = str(uuid.uuid4()).replace("-", "")[:26]

            tif = TIME_IN_FORCE_GTC if self._use_gtc else TIME_IN_FORCE_ALO
            try:
                res = await self.api.new_order(
                    symbol=self.symbol,
                    side=self.side,
                    order_type="limit",
                    qty=qty_str,
                    price=price_str,
                    time_in_force=tif,
                    reduce_only=False,
                    leverage=self.leverage,
                    cl_ord_id=cl_ord_id,
                )
                if res.get("code") == 0:
                    logger.info(f"✓ Order placed: {self.side} {self.symbol} @ {price_str} qty={qty_str} ({tif})")
                    self._current_order_price = price
                    self._current_cl_ord_id = cl_ord_id
                    return True
                else:
                    logger.error(f"Order failed: code={res.get('code')} message={res.get('message')}")
                    return False
            except Exception as e:
                logger.exception(f"Order error: {e}")
                return False

    def set_use_gtc(self, use: bool = True):
        """Use GTC instead of ALO."""
        self._use_gtc = use

    async def cancel_current_order(self) -> bool:
        """Cancel current order."""
        async with self._lock:
            if self._current_order_id is None and not self._current_cl_ord_id:
                return True

            try:
                if self._current_order_id:
                    res = await self.api.cancel_order(order_id=self._current_order_id)
                else:
                    res = await self.api.cancel_order(cl_ord_id=self._current_cl_ord_id)

                if res.get("code") == 0:
                    logger.info(f"✓ Order cancelled: {self._current_order_id or self._current_cl_ord_id}")
                    self._current_order_id = None
                    self._current_cl_ord_id = None
                    self._current_order_price = None
                    return True
                else:
                    logger.warning(f"Cancel failed: {res}")
                    return False
            except Exception as e:
                logger.exception(f"Cancel error: {e}")
                return False

    async def cancel_all_open_orders(self) -> bool:
        """Cancel all orders for symbol."""
        try:
            data = await self.api.query_open_orders(self.symbol)
            orders = data.get("result", []) or []
            for o in orders:
                oid = o.get("id")
                if oid:
                    await self.api.cancel_order(order_id=oid)
                    await asyncio.sleep(0.05)
            self._current_order_id = None
            self._current_cl_ord_id = None
            self._current_order_price = None
            return True
        except Exception as e:
            logger.exception(f"Cancel all error: {e}")
            return False

    def update_order(self, order: dict):
        """Update tracked order from WebSocket. Обрабатываем только сообщения о нашем текущем ордере."""
        if order.get("symbol") != self.symbol:
            return
        status = order.get("status", "")
        oid = order.get("id")
        cl_ord_id = order.get("cl_ord_id")
        price = order.get("price")

        if status in ("open", "new"):
            self._current_order_id = oid
            self._current_cl_ord_id = cl_ord_id
            if price:
                self._current_order_price = float(price)
            return
        if status in ("filled", "canceled"):
            # Сбрасывать только если это наш текущий ордер (не запоздалое подтверждение старой отмены)
            is_ours = (oid is not None and oid == self._current_order_id) or (
                cl_ord_id and cl_ord_id == self._current_cl_ord_id
            )
            if is_ours:
                self._current_order_id = None
                self._current_cl_ord_id = None
                self._current_order_price = None

    def should_replace_order(self, current_price: float) -> bool:
        """True если ордер вне диапазона [min_bps, max_bps]: отменить и выставить заново."""
        if self._current_order_price is None:
            return True
        bp_diff = price_diff_basis_points(self._current_order_price, current_price, self.side)
        # Отменять и переставлять если < min_bps (близко) или > max_bps (далеко)
        if bp_diff < self.min_bps:
            logger.info("Replace: %s bp_diff=%.2f < %s", self.side, bp_diff, self.min_bps)
            return True
        if bp_diff > self.max_bps:
            logger.info("Replace: %s bp_diff=%.2f > %s", self.side, bp_diff, self.max_bps)
            return True
        return False

    def has_active_order(self) -> bool:
        return self._current_order_id is not None or self._current_cl_ord_id is not None
