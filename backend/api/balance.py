
from fastapi import APIRouter, Query

from Backend.api.network_params import NetworkQuery

from Backend.api.controllers.balance_controller import (
    get_wallet_balance_controller
)

router = APIRouter(
    prefix="/wallet",
    tags=["Bitcoin Balance"]
)


@router.get("/balance/{wallet_name}")
def get_wallet_balance(
    wallet_name: str,
    password: str,
    network: str = NetworkQuery(),
    # Address type chosen in the app: segwit (default), standard, 2fa, taproot
    seed_type: str | None = Query(default=None)
):
    return get_wallet_balance_controller(
        wallet_name=wallet_name,
        password=password,
        network=network,
        seed_type=seed_type
    )
