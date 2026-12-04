
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from Backend.api.controllers.taproot_controller import (
    is_taproot,
    taproot_receive_address,
)
from Backend.api.controllers.wallet_controller import (
    wallet_addresses_controller,
)
from Backend.api.network_params import NetworkField
from Backend.exceptions.wallet_exceptions import WalletError
from Backend.security.wallet_creator import (
    ElectrumWalletCreator,
    check_requested_network,
)

router = APIRouter(prefix="/wallet", tags=["Bitcoin Receive"])


class ReceiveAddressRequest(BaseModel):
    wallet_name: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1)
    network: str = NetworkField()
    # Address type chosen in the app: segwit (default), standard, 2fa, taproot.
    # Ignored by /wallet/addresses (it returns every type).
    seed_type: str | None = None


# Plain "def": the Electrum calls block, so FastAPI must run this in a
# worker thread instead of on the event loop.
@router.post("/receive/address")
def get_receive_address(request: ReceiveAddressRequest):

    creator = None

    try:
        network = check_requested_network(request.network)

        # Taproot address type: BDK wallet, not Electrum
        if is_taproot(request.seed_type):
            return taproot_receive_address(
                request.wallet_name, request.password, network
            )

        creator = ElectrumWalletCreator()

        wallet = creator.open_wallet_of_type(
            wallet_name=request.wallet_name,
            password=request.password,
            network=network,
            seed_type=request.seed_type
        )

        address = wallet.get_unused_address()

        if not address:
            raise HTTPException(
                status_code=400,
                detail="No unused receiving address available"
            )

        return {
            "success": True,
            "message": "Receive address retrieved successfully",
            "wallet_name": request.wallet_name,
            "network": network,
            "address": address
        }

    except (HTTPException, WalletError):
        raise

    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    finally:
        if creator is not None:
            creator.close()


# Wallet -> Addresses: one receiving address per address type
# (Native SegWit, Legacy, 2FA Legacy, 2FA SegWit). Addresses only.
@router.post("/addresses")
def get_wallet_addresses(request: ReceiveAddressRequest):
    return wallet_addresses_controller(
        wallet_name=request.wallet_name,
        password=request.password,
        network=request.network
    )
