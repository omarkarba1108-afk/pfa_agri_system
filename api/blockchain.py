import json
import logging
import os
import time
from datetime import datetime
from hashlib import sha256
from typing import Any, Dict, Optional

from dotenv import load_dotenv
from web3 import Web3
from web3.types import TxParams

load_dotenv()

WEB3_RPC_URL = os.getenv("WEB3_RPC_URL") or os.getenv("WEB3_PROVIDER_URI", "")
CONTRACT_ADDRESS = os.getenv("CONTRACT_ADDRESS", "")
PRIVATE_KEY = os.getenv("PRIVATE_KEY") or os.getenv("WALLET_PRIVATE_KEY", "")
WALLET_ADDRESS = os.getenv("WALLET_ADDRESS", "")

LOGGER = logging.getLogger("blockchain")

ABI = [
    {
        "inputs": [
            {"internalType": "bytes32", "name": "payloadHash", "type": "bytes32"},
            {"internalType": "string", "name": "plotId", "type": "string"},
            {"internalType": "uint64", "name": "timestamp", "type": "uint64"},
            {"internalType": "uint16", "name": "riskBps", "type": "uint16"},
        ],
        "name": "recordEvent",
        "outputs": [],
        "stateMutability": "nonpayable",
        "type": "function",
    }
]


def get_client() -> Optional[Web3]:
    if not WEB3_RPC_URL:
        return None
    return Web3(Web3.HTTPProvider(WEB3_RPC_URL))


def _canonical_hash(plot_id: str, timestamp: str, risk_score: float) -> str:
    payload = json.dumps(
        {"plot_id": plot_id, "timestamp": timestamp, "risk_score": risk_score},
        sort_keys=True,
        separators=(",", ":"),
    )
    return "0x" + sha256(payload.encode("utf-8")).hexdigest()


def _iso_to_unix(ts: str) -> int:
    sanitized = ts.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(sanitized)
        return int(dt.timestamp())
    except ValueError:
        return int(time.time())


def _risk_to_bps(risk: float) -> int:
    return max(0, min(10000, int(round(risk * 10000))))


def _submit_record_event(payload_hash: str, plot_id: str, unix_ts: int, risk_bps: int) -> Optional[str]:
    if not (WEB3_RPC_URL and PRIVATE_KEY and CONTRACT_ADDRESS):
        LOGGER.info(
            "event=record_event.skip reason=missing_config hash=%s plot_id=%s",
            payload_hash,
            plot_id,
        )
        return None

    client = get_client()
    if client is None:
        LOGGER.warning("event=record_event.skip reason=client_unavailable hash=%s", payload_hash)
        return None

    account = client.eth.account.from_key(PRIVATE_KEY)
    contract = client.eth.contract(address=Web3.to_checksum_address(CONTRACT_ADDRESS), abi=ABI)

    try:
        txn: TxParams = contract.functions.recordEvent(
            payload_hash, plot_id, unix_ts, risk_bps
        ).build_transaction(
            {
                "from": account.address,
                "chainId": client.eth.chain_id or 80002,
                "nonce": client.eth.get_transaction_count(account.address),
                "gas": 200000,
                "gasPrice": client.eth.gas_price,
            }
        )
        signed = client.eth.account.sign_transaction(txn, private_key=PRIVATE_KEY)
        tx_hash = client.to_hex(client.eth.send_raw_transaction(signed.rawTransaction))
        LOGGER.info("event=record_event.sent hash=%s tx_hash=%s", payload_hash, tx_hash)
        receipt = client.eth.wait_for_transaction_receipt(tx_hash)
        LOGGER.info(
            "event=record_event.confirmed block=%s tx_hash=%s",
            receipt.get("blockNumber"),
            tx_hash,
        )
        return tx_hash
    except Exception as exc:  # pragma: no cover - network side effects
        LOGGER.error("event=record_event.error hash=%s error=%s", payload_hash, exc)
        return None


def record_event(plot_id: str, timestamp: str, risk_score: float) -> Dict[str, Any]:
    payload_hash = _canonical_hash(plot_id, timestamp, risk_score)
    unix_ts = _iso_to_unix(timestamp)
    risk_bps = _risk_to_bps(risk_score)
    tx_hash = _submit_record_event(payload_hash, plot_id, unix_ts, risk_bps)
    return {"hash": payload_hash, "tx_hash": tx_hash}


def record_event_digest(plot_id: str, timestamp: str, risk_score: float, digest_hex: str) -> Optional[str]:
    """
    Submit an already-computed digest to Polygon when env is configured.
    Returns tx hash (str) or None.
    """
    try:
        payload_hash = digest_hex if digest_hex.startswith("0x") else f"0x{digest_hex}"
        unix_ts = _iso_to_unix(timestamp)
        risk_bps = _risk_to_bps(risk_score)
        return _submit_record_event(payload_hash, plot_id, unix_ts, risk_bps)
    except Exception as exc:  # pragma: no cover - defensive
        LOGGER.error("event=record_event_digest.error hash=%s error=%s", digest_hex, exc)
        return None
