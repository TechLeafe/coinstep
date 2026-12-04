from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from Backend.api.network_params import NetworkField

from Backend.exceptions.wallet_exceptions import WalletError
from Backend.api.controllers.wallet_controller import (
    generate_wallet_seed_controller,
    validate_seed_controller,
    create_wallet_controller,
)

router = APIRouter(
    prefix="/wallet",
    tags=["Wallet Management"]
)


# Request body for wallet creation
class WalletCreateRequest(BaseModel):
    wallet_name: str = Field(min_length=1, max_length=50)
    seed: str = Field(min_length=1)
    password: str = Field(min_length=6)  # 6-digit app passcode
    network: str = NetworkField()
    seed_extension: str | None = None  # optional Electrum seed passphrase


# Step 1: Generate Electrum seed (the same seed works on mainnet and
# testnet; `network` is optional and only echoed back)
@router.post("/seed/generate")
def generate_wallet_seed(
    network: str | None = Query(
        default=None,
        description="Optional: testnet or mainnet",
        json_schema_extra={"enum": ["testnet", "mainnet"]},
    )
):

    try:
        return generate_wallet_seed_controller(network=network)

    except HTTPException:
        raise

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Unable to generate wallet seed"
        ) from exc


class SeedValidateRequest(BaseModel):
    seed: str = Field(min_length=1)
    # Optional. Seed rules are the same on both networks.
    network: str | None = NetworkField(default=None)


# Check a seed (create or restore) without creating anything
@router.post("/seed/validate")
def validate_wallet_seed(request: SeedValidateRequest):
    return validate_seed_controller(request.seed)


# Step 2: Create wallet using the verified seed
@router.post("/create")
def create_wallet(request: WalletCreateRequest):

    try:
        result = create_wallet_controller(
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
        raise HTTPException(
            status_code=400,
            detail="Unable to create wallet"
        ) from exc