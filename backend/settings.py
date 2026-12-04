"""Backend settings shared by the gateway and the network workers.

Everything can be overridden with environment variables or the project's
.env file (see .env.example). Paths are absolute, so the server works no
matter which folder it is started from.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# .env next to the project root. Real environment variables win.
load_dotenv(PROJECT_ROOT / ".env", override=False)

ALL_NETWORKS = ("mainnet", "testnet")

# Requests that do not say which network they want use this one. It must
# stay "testnet": the API models default to testnet, and a missing value
# must never move real (mainnet) coins.
DEFAULT_NETWORK = "testnet"


def _int_env(name, default):
    value = os.getenv(name)
    if value is None or not value.strip():
        return default
    try:
        return int(value)
    except ValueError as exc:
        raise ValueError(f"{name} must be a whole number") from exc


def _bool_env(name, default):
    value = os.getenv(name)
    if value is None or not value.strip():
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


def normalize_network(value):
    """'Mainnet ' -> 'mainnet'. Raises ValueError for anything else."""
    if not isinstance(value, str):
        raise ValueError("Invalid Bitcoin network")
    network = value.strip().lower()
    if network not in ALL_NETWORKS:
        raise ValueError(
            "Invalid Bitcoin network. Use 'mainnet' or 'testnet'."
        )
    return network


def wallet_root():
    """Folder holding wallets/mainnet and wallets/testnet."""
    override = os.getenv("COINSTEP_WALLET_ROOT")
    return (
        Path(override).resolve()
        if override
        else PROJECT_ROOT / "wallets"
    )


def network_wallet_directory(network):
    """Wallet folder of one network. Mainnet and testnet never share one."""
    network = normalize_network(network)
    override = os.getenv(f"COINSTEP_{network.upper()}_WALLET_DIR")
    return (
        Path(override).resolve()
        if override
        else wallet_root() / network
    )


# ------------------------------------------------------------------
# Network workers (internal processes, one per network)
# ------------------------------------------------------------------
WORKER_HOST = "127.0.0.1"  # never exposed outside this machine


def worker_port(network):
    network = normalize_network(network)
    defaults = {"mainnet": 8101, "testnet": 8102}
    return _int_env(
        f"COINSTEP_{network.upper()}_WORKER_PORT", defaults[network]
    )


def worker_url(network):
    return f"http://{WORKER_HOST}:{worker_port(network)}"


def manage_workers():
    """False = the workers are started by something else (systemd, ...)."""
    return _bool_env("COINSTEP_MANAGE_WORKERS", True)


def enabled_networks():
    """COINSTEP_ENABLED_NETWORKS=testnet turns mainnet off completely."""
    raw = os.getenv("COINSTEP_ENABLED_NETWORKS") or ",".join(ALL_NETWORKS)
    networks = []
    for item in raw.split(","):
        if item.strip():
            network = normalize_network(item)
            if network not in networks:
                networks.append(network)
    if not networks:
        raise ValueError("COINSTEP_ENABLED_NETWORKS cannot be empty")
    return tuple(networks)


# Request/response limits of the gateway -> worker proxy
PROXY_TIMEOUT_SECONDS = _int_env("COINSTEP_PROXY_TIMEOUT_SECONDS", 180)
MAX_REQUEST_BODY_BYTES = 1_000_000

# ------------------------------------------------------------------
# Security
# ------------------------------------------------------------------
# Wrong-passcode lockout (per wallet file)
PASSWORD_MAX_FAILURES = _int_env("COINSTEP_PASSWORD_MAX_FAILURES", 5)
PASSWORD_LOCKOUT_SECONDS = _int_env("COINSTEP_PASSWORD_LOCKOUT_SECONDS", 60)
PASSWORD_MAX_LOCKOUT_SECONDS = _int_env(
    "COINSTEP_PASSWORD_MAX_LOCKOUT_SECONDS", 3600
)

# Mainnet send safety: hard upper limit for the network fee of one
# transaction (satoshi). 1,000,000 sat = 0.01 BTC.
MAINNET_MAX_FEE_SATOSHI = _int_env(
    "COINSTEP_MAINNET_MAX_FEE_SATOSHI", 1_000_000
)

# true = a mainnet /wallet/send must carry max_fee_satoshi (the fee the
# user confirmed). Off by default so older app builds keep working.
MAINNET_REQUIRE_FEE_CONFIRMATION = _bool_env(
    "COINSTEP_MAINNET_REQUIRE_FEE_CONFIRMATION", False
)

# CORS for browser clients (the mobile app does not need it).
# Comma separated origins, e.g. "https://admin.example.com". Empty = off.
CORS_ORIGINS = [
    origin.strip()
    for origin in (os.getenv("COINSTEP_CORS_ORIGINS") or "").split(",")
    if origin.strip()
]
