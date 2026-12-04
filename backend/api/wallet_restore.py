
from fastapi import APIRouter, HTTPException
from typing import Optional

from pydantic import BaseModel, Field

from Backend.api.network_params import NetworkField

from Backend.api.controllers.wallet_controller import restore_wallet_controller
from Backend.exceptions.wallet_exceptions import WalletError

router = APIRouter(
    prefix="/wallet",
    tags=["Wallet Management"]
)


class WalletRestoreRequest(BaseModel):
    wallet_name: str = Field(min_length=1, max_length=50)
    seed: str = Field(min_length=1)
    password: str = Field(min_length=6)  # 6-digit app passcode
    network: str = NetworkField()
    seed_extension: str | None = None  # optional Electrum seed passphrase


@router.post("/restore")
def restore_wallet(request: WalletRestoreRequest):

    try:
        result = restore_wallet_controller(
            seed=request.seed,
            password=request.password,
            wallet_name=request.wallet_name,
            network=request.network,
            seed_extension=request.seed_extension
        )

        return result

    except (HTTPException, WalletError):
        raise

    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
