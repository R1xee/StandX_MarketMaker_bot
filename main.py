"""
StandX Basis Points Order Manager
Stable version with clear English logging.
"""
import asyncio
import logging
import os
import time
from pathlib import Path

from dotenv import load_dotenv

from standx_auth import StandXAuth
from standx_api import StandXAPI
from standx_ws import StandXWebSocket
from standx_ws_api import StandXOrderResponseStream
from order_manager import OrderManager

# Suppress HTTP request logging
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

# Load .env
env_path = Path(__file__).parent / ".env"
if env_path.exists():
    load_dotenv(env_path, override=True)


async def close_position_immediately(api: StandXAPI, symbol: str, position: dict):
    """Close position with market order."""
    try:
        pos_qty = float(position.get("qty", 0))
    except (TypeError, ValueError):
        return
    if pos_qty == 0:
        return
    qty = str(abs(pos_qty))
    close_side = "sell" if pos_qty > 0 else "buy"

    try:
        res = await api.new_order(
            symbol=symbol,
            side=close_side,
            order_type="market",
            qty=qty,
            time_in_force="ioc",
            reduce_only=True,
        )
        if res.get("code") == 0:
            logger.warning(f"✓ Position closed: {symbol} {close_side} qty={qty}")
        else:
            logger.error(f"Failed to close position: {res}")
    except Exception as e:
        logger.exception(f"Close position error: {e}")


async def main():
    api_token = os.getenv("API_TOKEN")
    ed25519_key = os.getenv("ED25519_PRIVATE_KEY")
    wallet_key = os.getenv("WALLET_PRIVATE_KEY")

    if api_token and ed25519_key:
        auth = StandXAuth(api_token=api_token, ed25519_private_key=ed25519_key)
        logger.info("Authenticated via API keys")
    elif wallet_key:
        chain = os.getenv("CHAIN", "bsc")
        auth = StandXAuth(chain=chain)
        await auth.login(wallet_key)
        logger.info("Authenticated via wallet")
    else:
        raise SystemExit("Set API_TOKEN + ED25519_PRIVATE_KEY, or WALLET_PRIVATE_KEY in .env")

    symbol = os.getenv("SYMBOL", "XAU-USD")
    basis_points = int(os.getenv("BASIS_POINTS", "20"))
    min_bps = int(os.getenv("MIN_BPS", "10"))
    max_bps = int(os.getenv("MAX_BPS", "30"))
    leverage = int(os.getenv("LEVERAGE", "40"))
    use_max_balance = os.getenv("USE_MAX_BALANCE", "true").lower() in ("true", "1", "yes")
    margin_buffer = float(os.getenv("MARGIN_BUFFER", "0.8"))
    dual_side = os.getenv("DUAL_SIDE", "true").lower() in ("true", "1", "yes")

    api = StandXAPI(auth)
    session_id = api.session_id

    # Fetch symbol info
    try:
        info_list = await api.query_symbol_info(symbol)
        info = info_list[0] if info_list else {}
        tick_decimals = int(info.get("price_tick_decimals", 2))
        qty_decimals = int(info.get("qty_tick_decimals", 3))
        min_order_qty = float(info.get("min_order_qty", 0.001))
    except Exception as e:
        logger.warning(f"Symbol info: {e}")
        tick_decimals = 2
        qty_decimals = 3
        min_order_qty = 0.001

    fixed_qty_raw = os.getenv("FIXED_ORDER_QTY", "").strip() or os.getenv("FIXED_QTY_XAU", "").strip()
    fixed_qty_xau = float(fixed_qty_raw) if fixed_qty_raw else None
    if fixed_qty_xau is not None:
        logger.info(f"Fixed order qty: {fixed_qty_xau}")

    order_side = os.getenv("ORDER_SIDE", "buy")

    # Logic for side selection
    if dual_side:
        if fixed_qty_xau is not None:
            def make_manager(side: str):
                return OrderManager(
                    api=api, symbol=symbol, side=side,
                    basis_points=basis_points, min_bps=min_bps, max_bps=max_bps,
                    leverage=leverage, use_max_balance=use_max_balance, margin_buffer=margin_buffer,
                    balance_share=1.0, tick_decimals=tick_decimals, qty_decimals=qty_decimals,
                    min_order_qty=min_order_qty, fixed_qty_xau=fixed_qty_xau,
                )
            manager_long = make_manager("buy")
            manager_short = make_manager("sell")
            logger.info("Dual side: Long + Short (fixed qty)")
        else:
            def make_manager(side: str, share: float):
                return OrderManager(
                    api=api, symbol=symbol, side=side,
                    basis_points=basis_points, min_bps=min_bps, max_bps=max_bps,
                    leverage=leverage, use_max_balance=use_max_balance, margin_buffer=margin_buffer,
                    balance_share=share, tick_decimals=tick_decimals, qty_decimals=qty_decimals,
                    min_order_qty=min_order_qty, fixed_qty_xau=None,
                )
            manager_long = make_manager("buy", 0.5)
            manager_short = make_manager("sell", 0.5)
            logger.info("Dual side: Long + Short (50/50 balance)")
        managers = [manager_long, manager_short]
    else:
        def make_manager(side: str):
            return OrderManager(
                api=api, symbol=symbol, side=side,
                basis_points=basis_points, min_bps=min_bps, max_bps=max_bps,
                leverage=leverage, use_max_balance=use_max_balance, margin_buffer=margin_buffer,
                balance_share=1.0, tick_decimals=tick_decimals, qty_decimals=qty_decimals,
                min_order_qty=min_order_qty, fixed_qty_xau=fixed_qty_xau,
            )
        manager_long = make_manager(order_side)
        manager_short = manager_long
        managers = [manager_long]
        logger.info(f"Single side: {order_side}")

    await manager_long.ensure_leverage()

    # Initial balance
    try:
        bal = await api.query_balance()
        for m in managers:
            m.update_balance(bal)
        bal_display = bal.get("cross_available", bal.get("balance", "?"))
        if dual_side:
            logger.info(f"Balance: {bal_display} (dual side)")
        else:
            logger.info(f"Balance: {bal_display} ({order_side})")
    except Exception as e:
        logger.warning(f"Balance: {e}")

    # WebSocket
    ws = StandXWebSocket(auth.jwt, symbol, price_source="mid_price")

    # Settings
    replace_cooldown_sec = 1.0
    place_after_cancel_sec = 3.0
    cancel_poll_interval = 0.2
    cancel_timeout_sec = 5.0

    last_replace_at = 0.0
    last_place_done_at = 0.0
    replace_in_progress = False

    async def cancel_all_orders_then_place():
        """Cancel all → wait → balance → price → place orders."""
        nonlocal last_replace_at, last_place_done_at, replace_in_progress

        replace_in_progress = True
        replace_started_at = time.monotonic()

        try:
            # 1. Cancel all orders
            logger.info("⟳ Cancelling orders...")
            try:
                data = await api.query_open_orders(symbol)
                orders = data.get("result", []) or []
                if orders:
                    for o in orders:
                        oid = o.get("id")
                        if oid:
                            await api.cancel_order(order_id=oid)
                            await asyncio.sleep(0.05)
            except Exception as e:
                logger.warning(f"Cancel error: {e}")

            # 2. Wait for cancellation confirmation
            cancel_start = time.monotonic()
            while (time.monotonic() - cancel_start) < cancel_timeout_sec:
                await asyncio.sleep(cancel_poll_interval)
                try:
                    data = await api.query_open_orders(symbol)
                    still = data.get("result", []) or []
                    if not still:
                        break
                except Exception:
                    pass

            # 3. Pause after cancel
            await asyncio.sleep(place_after_cancel_sec)

            # 4. Update balance
            try:
                bal = await api.query_balance()
                for m in managers:
                    m.update_balance(bal)
            except Exception as e:
                logger.warning(f"Balance: {e}")

            # 5. Get price
            place_price = ws.last_price
            if place_price is None:
                try:
                    price_data = await api.query_symbol_price(symbol)
                    place_price = float(price_data.get("mid_price") or price_data.get("mark_price") or price_data.get("last_price") or 0)
                except Exception as e:
                    logger.warning(f"Price: {e}")
                    return

            # 6. Place orders
            if place_price and place_price > 0:
                for manager in managers:
                    await manager.place_order(place_price)
                    await asyncio.sleep(0.1)

                last_place_done_at = time.monotonic()
                elapsed = time.monotonic() - replace_started_at
                logger.info(f"✓ Orders placed @ {place_price} (cycle: {elapsed:.1f}s)")
        finally:
            replace_in_progress = False
            last_replace_at = time.monotonic()

    async def on_price(price: float):
        """Handle price updates — no logging every price."""
        nonlocal last_replace_at, last_place_done_at

        now = time.monotonic()

        if replace_in_progress:
            return

        if last_place_done_at > 0 and (now - last_place_done_at) < place_after_cancel_sec:
            return

        if (now - last_replace_at) < replace_cooldown_sec:
            return

        need_replace = False
        for m in managers:
            if m.should_replace_order(price):
                need_replace = True
                break

        if not need_replace:
            return

        bp_diffs = [f"{(abs(m._current_order_price - price) / price) * 10000:.1f}"
                    for m in managers if m._current_order_price]
        logger.warning(f"⚡ Rebalance: bp={', '.join(bp_diffs) if bp_diffs else 'N/A'} (range: {min_bps}-{max_bps})")

        last_replace_at = now
        asyncio.create_task(cancel_all_orders_then_place())

    async def on_order(order: dict):
        """Handle order events."""
        side = order.get("side", "")
        manager = manager_long if str(side).lower() == "buy" else manager_short
        manager.update_order(order)
        status = order.get("status", "")

        if status == "filled":
            logger.warning("🚨 Order filled — closing position!")
            positions = await api.query_positions(symbol)
            for pos in positions:
                if pos.get("status") == "open":
                    await close_position_immediately(api, symbol, pos)
                    if not replace_in_progress:
                        asyncio.create_task(cancel_all_orders_then_place())

    async def on_position(position: dict):
        """Handle position events."""
        if position.get("symbol") == symbol and position.get("status") == "open":
            logger.warning("🚨 Position detected — closing")
            await close_position_immediately(api, symbol, position)

    async def on_balance(balance: dict):
        """Handle balance events."""
        for m in managers:
            m.update_balance(balance)

    ws.on_price(on_price)
    ws.on_order(on_order)
    ws.on_position(on_position)
    ws.on_balance(on_balance)

    # Cancel existing orders
    logger.info("↻ Cancelling existing orders...")
    for m in managers:
        await m.cancel_all_open_orders()
    await asyncio.sleep(0.5)

    # Order Response Stream
    order_stream = StandXOrderResponseStream(auth, api.session_id)

    async def on_order_response(resp: dict):
        msg = str(resp.get("message", "")).lower()
        if resp.get("code") == 400:
            if "alo" in msg:
                logger.warning("ALO rejected — switching to GTC")
                for m in managers:
                    m.set_use_gtc(True)
            elif "balance" in msg:
                logger.warning("Balance not enough — reducing buffer")
                for m in managers:
                    m.reduce_margin_buffer(0.9)
                    m.clear_order_state()

    order_stream.on_order_response(on_order_response)
    order_stream_task = asyncio.create_task(order_stream.run())
    await asyncio.sleep(0.5)

    # WebSocket
    ws_task = asyncio.create_task(ws.run())

    # Wait for first price
    initial_price = None
    price_from_ws = False
    for _ in range(50):
        await asyncio.sleep(0.05)
        if ws.last_price is not None:
            initial_price = ws.last_price
            price_from_ws = True
            logger.info(f"Price from WebSocket: {initial_price}")
            break

    if initial_price is None:
        logger.warning("No WebSocket price — using REST API")
        try:
            price_data = await api.query_symbol_price(symbol)
            for key in ("last_price", "mark_price", "index_price", "mid_price"):
                val = price_data.get(key)
                if val is not None:
                    initial_price = float(val)
                    ws._last_price = initial_price
                    logger.info(f"Price from REST: {initial_price} ({key})")
                    break
        except Exception as e:
            logger.exception(f"REST error: {e}")

    if initial_price is None:
        raise SystemExit("No price data — check symbol and connection")

    # Place orders
    if not price_from_ws:
        for m in managers:
            await m.place_order(initial_price)

    # Reconnect loop
    try:
        while True:
            await asyncio.sleep(15)
            if ws_task.done():
                logger.warning("WebSocket disconnected — reconnecting...")
                await ws.stop()
                await asyncio.sleep(2)
                ws_task = asyncio.create_task(ws.run())
            if order_stream_task.done():
                logger.warning("Order Stream disconnected — reconnecting...")
                await order_stream.stop()
                await asyncio.sleep(2)
                order_stream_task = asyncio.create_task(order_stream.run())
    except asyncio.CancelledError:
        pass
    finally:
        await order_stream.stop()
        await ws.stop()
        for m in managers:
            await m.cancel_all_open_orders()
        logger.info("✓ Stopped")


def price_diff_basis_points(order_price: float, current_price: float, side: str) -> float:
    """Difference in basis points."""
    diff = abs(order_price - current_price)
    return (diff / current_price) * 10000


if __name__ == "__main__":
    asyncio.run(main())
