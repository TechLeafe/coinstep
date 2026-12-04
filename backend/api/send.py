from decimal import Decimal
from typing import Literal, Optional

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field, model_validator

from Backend.api.controllers.send_controller import (
    get_fee_rates_controller,
    send_bitcoin_controller,
)

router = APIRouter(
    prefix="/wallet",
    tags=["Bitcoin Send"]
)


class SendRequest(BaseModel):
    wallet_name: str = Field(min_length=1, max_length=50)
    receiver_address: str = Field(min_length=1)
    # Required unless send_max is true
    amount: Optional[Decimal] = Field(default=None, gt=0)
    password: str = Field(min_length=1)
    network: Literal["testnet", "mainnet"] = "testnet"
    # Fee chosen on the Send page (sat/vB). Empty = backend default.
    fee_rate_sat_vb: Optional[Decimal] = Field(default=None, gt=0)
    rbf: bool = True
    # MAX button: send the whole balance minus the fee ("amount" is ignored)
    send_max: bool = False
    # Fee shown on Confirm Payment. The send is refused if the new fee is higher.
    max_fee_satoshi: Optional[int] = Field(default=None, ge=0)
    # Address type chosen in the app (pays from that wallet):
    # segwit (default), standard, 2fa, taproot
    seed_type: Optional[str] = None

    @model_validator(mode="after")
    def amount_or_max(self):
        if not self.send_max and self.amount is None:
            raise ValueError("amount is required unless send_max is true")
        return self


# Plain "def": FastAPI runs it in a worker thread, so the blocking
# Electrum calls do not freeze the server.
@router.post("/send")
def send_bitcoin(request: SendRequest):

    return send_bitcoin_controller(
        wallet_name=request.wallet_name,
        receiver_address=request.receiver_address,
        amount=request.amount,
        password=request.password,
        network=request.network,
        fee_rate_sat_vb=request.fee_rate_sat_vb,
        rbf=request.rbf,
        max_fee_satoshi=request.max_fee_satoshi,
        send_max=request.send_max,
        seed_type=request.seed_type
    )


@router.get("/send/fee-rates")
def get_fee_rates(
    network: Literal["testnet", "mainnet"] = Query(default="testnet")
):

    return get_fee_rates_controller(network=network)
