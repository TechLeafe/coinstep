from decimal import Decimal
from typing import Literal, Optional

from fastapi import APIRouter
from pydantic import BaseModel, Field, model_validator

from Backend.api.controllers.send_controller import preview_send_controller


router = APIRouter(prefix="/wallet", tags=["Bitcoin Fee Estimation"])


class FeeEstimateRequest(BaseModel):
    wallet_name: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1)
    receiver_address: str = Field(min_length=1)
    # Required unless send_max is true
    amount: Optional[Decimal] = Field(default=None, gt=0)
    network: Literal["testnet", "mainnet"] = "testnet"
    # Fee chosen on the Send page (sat/vB). Empty = backend default.
    fee_rate_sat_vb: Optional[Decimal] = Field(default=None, gt=0)
    rbf: bool = True
    # MAX button: send the whole balance minus the fee ("amount" is ignored)
    send_max: bool = False
    # Address type chosen in the app: segwit (default), standard, 2fa, taproot
    seed_type: Optional[str] = None

    @model_validator(mode="after")
    def amount_or_max(self):
        if not self.send_max and self.amount is None:
            raise ValueError("amount is required unless send_max is true")
        return self


# Builds the transaction WITHOUT signing it: returns the fee and the
# inputs / outputs shown on the Confirm Payment page. Nothing is sent.
@router.post("/send/estimate-fee")
def estimate_send_fee(request: FeeEstimateRequest):

    return preview_send_controller(
        wallet_name=request.wallet_name,
        receiver_address=request.receiver_address,
        amount=request.amount,
        password=request.password,
        network=request.network,
        fee_rate_sat_vb=request.fee_rate_sat_vb,
        rbf=request.rbf,
        send_max=request.send_max,
        seed_type=request.seed_type
    )
