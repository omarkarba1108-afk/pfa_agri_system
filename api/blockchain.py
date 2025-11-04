import os
from dotenv import load_dotenv
from web3 import Web3

load_dotenv()
WEB3_PROVIDER_URI = os.getenv("WEB3_PROVIDER_URI", "")
CONTRACT_ADDRESS = os.getenv("CONTRACT_ADDRESS", "")
WALLET_PRIVATE_KEY = os.getenv("WALLET_PRIVATE_KEY", "")
WALLET_ADDRESS = os.getenv("WALLET_ADDRESS", "")

ABI = [
    {
        "inputs": [
            {"internalType": "string", "name": "plotId", "type": "string"},
            {"internalType": "string", "name": "timestamp", "type": "string"},
            {"internalType": "uint256", "name": "riskScaled", "type": "uint256"}
        ],
        "name": "recordEvent",
        "outputs": [],
        "stateMutability": "nonpayable",
        "type": "function"
    }
]

def get_client():
    if not WEB3_PROVIDER_URI:
        return None
    return Web3(Web3.HTTPProvider(WEB3_PROVIDER_URI))

def record_event(plot_id: str, timestamp: str, risk_score: float):
    # Disabled until .env is configured (safe no-op)
    return None