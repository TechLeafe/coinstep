from typing import List

from fastapi import APIRouter
from pydantic import BaseModel, Field

from Backend.api.controllers.wallet_controller import wallet_status_controller

router = APIRouter(
    prefix="/wallet",
    tags=["Wallet Management"]
)


class WalletStatusRequest(BaseModel):
    # Only the wallets saved on the phone (the server never lists every wallet)
    wallet_names: List[str] = Field(min_length=1, max_length=50)
    network: str = "testnet"


# Exists + loaded ("Active" / "Not loaded") for the Wallets screen.
# Plain `def`: FastAPI runs it in a thread (Electrum calls can block).
@router.post("/status")
def wallet_status(request: WalletStatusRequest):
    return wallet_status_controller(
        wallet_names=request.wallet_names,
        network=request.network
    )
