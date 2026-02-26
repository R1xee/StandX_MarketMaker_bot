"""
Скрипт отмены всех открытых ордеров по символу.
Использует .env (API_TOKEN, ED25519_PRIVATE_KEY, SYMBOL).
Вызывается из GUI при нажатии «Остановить» или запускается вручную.
"""
import asyncio
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

from standx_auth import StandXAuth
from standx_api import StandXAPI

APP_DIR = Path(__file__).resolve().parent
env_path = APP_DIR / ".env"
if env_path.exists():
    load_dotenv(env_path, override=True)


async def main():
    api_token = os.getenv("API_TOKEN")
    ed25519_key = os.getenv("ED25519_PRIVATE_KEY")
    symbol = os.getenv("SYMBOL", "XAU-USD").strip()
    if not api_token or not ed25519_key:
        print("ERROR: Set API_TOKEN and ED25519_PRIVATE_KEY in .env", file=sys.stderr)
        sys.exit(1)
    auth = StandXAuth(api_token=api_token, ed25519_private_key=ed25519_key)
    api = StandXAPI(auth)
    try:
        data = await api.query_open_orders(symbol)
        orders = data.get("result", []) or []
        if not orders:
            print("No open orders")
            return
        for o in orders:
            oid = o.get("id")
            if oid:
                res = await api.cancel_order(order_id=oid)
                if res.get("code") == 0:
                    print(f"Cancelled order {oid}")
                else:
                    print(f"Cancel failed {oid}: {res}", file=sys.stderr)
                await asyncio.sleep(0.05)
        print("All orders cancelled")
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
