
from fastapi import APIRouter, HTTPException, Path, Query

from Backend.api.network_params import NetworkQuery
from Backend.exceptions.wallet_exceptions import WalletError

from Backend.api.controllers.transaction_controller import (
    get_transaction_history_controller,
    get_transaction_details_controller
)

router = APIRouter(
    prefix="/wallet",
    tags=["Bitcoin Transactions"]
)


# =========================================================
# Transaction History API
# =========================================================

@router.get("/transactions/{wallet_name}")
def get_transaction_history(
    wallet_name: str,
    password: str,
    network: str = NetworkQuery(),
    # Address type chosen in the app: segwit (default), standard, 2fa, taproot
    seed_type: str | None = Query(default=None)
):
    try:
        return get_transaction_history_controller(
            wallet_name=wallet_name,
            password=password,
            network=network,
            seed_type=seed_type
        )

    except (HTTPException, WalletError):
        raise

    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )


# =========================================================
# Transaction Details API
# =========================================================

@router.get("/transaction/{wallet_name}/{txid}")
def get_transaction_details(
    wallet_name: str,
    password: str,
    txid: str = Path(pattern="^[0-9a-fA-F]{64}$"),
    network: str = NetworkQuery()
):
    try:
        result = get_transaction_details_controller(
            tx_hash=txid.lower(),
            network=network,
            # The passcode is checked: wallet data needs the wallet passcode
            wallet_name=wallet_name,
            password=password
        )

        return {
            **result,
            "wallet_name": wallet_name,
            "txid": txid.lower()
        }

    except (HTTPException, WalletError):
        raise

    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )
