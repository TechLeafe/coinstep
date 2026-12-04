
from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from Backend.security.wallet_creator import (
    ElectrumWalletCreator,
    check_requested_network,
    get_user_wallet_directory,
)

router = APIRouter(
    prefix="/wallet",
    tags=["Wallet Management"]
)


@router.get("/check-name/{wallet_name}")
def check_wallet_name(
    wallet_name: str,
    network: Optional[str] = Query(default=None)
):
    # Same folder and name rules as /wallet/create, so "available" here
    # means create will not answer 409. Each network AND each app install
    # (X-Device-Id) has its own folder.
    try:
        check_requested_network(network)
        clean_name = ElectrumWalletCreator._validate_wallet_name(wallet_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    available = not (get_user_wallet_directory() / clean_name).exists()

    return {
        "success": True,
        "wallet_name": wallet_name,
        "available": available,
        "message": (
            "Wallet name is available"
            if available
            else "Wallet name already exists"
        )
    }
