"""Open an existing wallet from a private key.

    POST /wallet/key/validate   what the key is + its network (no wallet
                                is created; the key is never echoed)
    POST /wallet/restore-key    create the wallet from the key, on the
                                key's own network
"""

import logging
from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from Backend.exceptions.wallet_exceptions import WalletError
from Backend.key_import import detect
from Backend.security.wallet_creator import (
    ElectrumWalletCreator,
    check_requested_network,
)

router = APIRouter(prefix="/wallet", tags=["Wallet Management"])

log = logging.getLogger("coinstep.key_import")

# 50 WIF keys with a type prefix, or one master key
MAX_KEY_CHARS = 5000


class KeyValidateRequest(BaseModel):
    private_key: str = Field(min_length=1, max_length=MAX_KEY_CHARS)


class KeyRestoreRequest(BaseModel):
    wallet_name: str = Field(min_length=1, max_length=50)
    private_key: str = Field(min_length=1, max_length=MAX_KEY_CHARS)
    password: str = Field(min_length=6)  # 6-digit app passcode
    network: Literal["testnet", "mainnet"] = "testnet"


def _preferred_address(wallet):
    """Native SegWit (bc1q / tb1q) first: a single key is imported as all
    three address types, and this is the one the app shows."""
    addresses = wallet.get_addresses()
    for address in addresses:
        if address.lower().startswith(("bc1q", "tb1q")):
            return address
    return wallet.get_receiving_address()


@router.post("/key/validate")
def validate_private_key(request: KeyValidateRequest):
    """Never creates anything and never returns the key."""
    result = detect.detect(request.private_key)
    return {"success": True, "valid": True, **detect.public_info(result)}


@router.post("/restore-key")
def restore_wallet_from_key(request: KeyRestoreRequest):
    creator = None
    try:
        network = check_requested_network(request.network)
        result = detect.detect(request.private_key)
        if result["network"] != network:
            raise detect.InvalidPrivateKeyError(
                f"This key is for {result['network']}, not {network}."
            )

        creator = ElectrumWalletCreator()
        wallet = creator.restore_from_private_key(
            restore_text=result["restore_text"],
            password=request.password,
            wallet_name=request.wallet_name,
            network=network,
        )

        return {
            "success": True,
            "message": "Wallet opened from private key",
            "wallet_name": request.wallet_name,
            "network": network,
            "address": _preferred_address(wallet),
            **detect.public_info(result),
        }

    except FileExistsError:
        message = "Wallet already exists"
        return JSONResponse(
            status_code=409,
            content={
                "success": False,
                "message": message,
                "detail": message,
                "error_code": "WALLET_ALREADY_EXISTS",
            },
        )
    except (HTTPException, WalletError):
        raise
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        # Type only: the message could contain request data
        log.error("Restore from key failed: %s", type(exc).__name__)
        raise HTTPException(
            status_code=400,
            detail="Could not open the wallet from this key",
        ) from exc
    finally:
        if creator is not None:
            creator.close()
