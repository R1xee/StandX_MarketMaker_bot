"""
StandX Perps API Authentication
Supports: 1) API keys (JWT + Ed25519), 2) Wallet signature for JWT
"""
import base64
import json
import time
import uuid

import base58
import httpx
from nacl.signing import SigningKey


def get_ed25519_keypair():
    """Generate Ed25519 keypair for request signing."""
    sk = SigningKey.generate()
    pk = sk.verify_key
    private_bytes = bytes(sk)
    public_bytes = bytes(pk)
    request_id = base58.b58encode(public_bytes).decode()
    return private_bytes, public_bytes, request_id


def ed25519_private_from_base58(key_b58: str) -> bytes:
    """Decode base58 Ed25519 private key to 32-byte seed."""
    raw = base58.b58decode(key_b58)
    if len(raw) == 64:
        return raw[:32]
    return raw


def parse_jwt_payload(token: str) -> dict:
    """Parse JWT payload without verification (server validates)."""
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("Invalid JWT")
    payload_b64 = parts[1].replace("-", "+").replace("_", "/")
    payload = json.loads(base64.b64decode(payload_b64 + "==").decode())
    return payload


class StandXAuth:
    def __init__(self, chain: str = "bsc", api_token: str | None = None, ed25519_private_key: str | None = None):
        self.chain = chain
        self.base_url = "https://api.standx.com"
        self.perps_url = "https://perps.standx.com"
        self._jwt: str | None = api_token
        self.request_id: str | None = None

        if ed25519_private_key:
            self._ed25519_private = ed25519_private_from_base58(ed25519_private_key)
        else:
            self._ed25519_private, _, self.request_id = get_ed25519_keypair()

    async def login(self, wallet_private_key: str, expires_seconds: int = 604800) -> str:
        """Authenticate and get JWT token via wallet signature."""
        from eth_account import Account
        from eth_account.messages import encode_defunct

        if not self.request_id:
            raise RuntimeError("Wallet login requires generated Ed25519 keypair (do not pass ed25519_private_key)")

        async with httpx.AsyncClient() as client:
            r = await client.post(
                f"{self.base_url}/v1/offchain/prepare-signin?chain={self.chain}",
                json={"address": self._get_address(wallet_private_key), "requestId": self.request_id},
                headers={"Content-Type": "application/json"},
            )
            data = r.json()
            if not data.get("success"):
                raise RuntimeError(f"Prepare sign-in failed: {data}")

            signed_data = data["signedData"]
            payload = parse_jwt_payload(signed_data)
            message = payload.get("message", "")

            # Sign with wallet
            account = Account.from_key(wallet_private_key)
            message_encoded = encode_defunct(text=message)
            signature = account.sign_message(message_encoded)
            sig_hex = signature.signature.hex()
            if not sig_hex.startswith("0x"):
                sig_hex = "0x" + sig_hex

            # Login
            r2 = await client.post(
                f"{self.base_url}/v1/offchain/login?chain={self.chain}",
                json={"signature": sig_hex, "signedData": signed_data, "expiresSeconds": expires_seconds},
                headers={"Content-Type": "application/json"},
            )
            login_data = r2.json()
            if "token" not in login_data:
                raise RuntimeError(f"Login failed: {login_data}")

            self._jwt = login_data["token"]
            return self._jwt

    def _get_address(self, private_key: str) -> str:
        account = Account.from_key(private_key)
        return account.address

    def sign_request(self, payload: str) -> dict[str, str]:
        """Generate signature headers for signed requests."""
        version = "v1"
        x_request_id = str(uuid.uuid4())
        x_request_timestamp = str(int(time.time() * 1000))
        sign_msg = f"{version},{x_request_id},{x_request_timestamp},{payload}"
        signing_key = SigningKey(self._ed25519_private)
        signed = signing_key.sign(sign_msg.encode())
        signature = base64.b64encode(signed.signature).decode()
        return {
            "x-request-sign-version": version,
            "x-request-id": x_request_id,
            "x-request-timestamp": x_request_timestamp,
            "x-request-signature": signature,
        }

    @property
    def jwt(self) -> str:
        if not self._jwt:
            raise RuntimeError("Not authenticated. Call login() first.")
        return self._jwt
