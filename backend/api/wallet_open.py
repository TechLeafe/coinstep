from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from Backend.api.network_params import NetworkField

from Backend.exceptions.wallet_exceptions import WalletError
from Backend.api.controllers.wallet_controller import (
    address_public_key_controller,
    change_wallet_password_controller,
    delete_wallet_controller,
    open_wallet_controller,
    rename_wallet_controller,
    reveal_private_key_controller,
    reveal_seed_controller,
    wallet_details_controller,
    wallet_status_controller,
)

router = APIRouter(
    prefix="/wallet",
    tags=["Wallet Management"]
)


class WalletStatusRequest(BaseModel):
    wallet_names: list[str] = Field(max_length=100)
    network: str | None = None  # omitted = this instance's network


# Read-only: never opens a wallet, so no password is needed
@router.post("/status")
def wallet_status(request: WalletStatusRequest):
    return wallet_status_controller(
        wallet_names=request.wallet_names,
        network=request.network
    )


class WalletOpenRequest(BaseModel):
    wallet_name: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1)
    network: str = NetworkField()


@router.post("/open")
def open_wallet(request: WalletOpenRequest):

    try:
        result = open_wallet_controller(
            wallet_name=request.wallet_name,
            password=request.password,
            network=request.network
        )

        return result

    except (HTTPException, WalletError):
        raise

    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )


class WalletDetailsRequest(BaseModel):
    wallet_name: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1)
    network: str = NetworkField()
    # Address type chosen in the app: segwit (default), standard, 2fa, taproot
    seed_type: str | None = None


# Wallet Details page: read-only information, never the seed or keys
@router.post("/details")
def wallet_details(request: WalletDetailsRequest):

    try:
        return wallet_details_controller(
            wallet_name=request.wallet_name,
            password=request.password,
            network=request.network,
            seed_type=request.seed_type
        )

    except (HTTPException, WalletError):
        raise

    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )


class WalletPasswordRequest(BaseModel):
    wallet_name: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1)
    network: str = NetworkField()


# Wallet Details -> Show seed (after the passcode is confirmed in the app).
# SECURITY: the answer carries the seed: HTTPS only, never logged.
@router.post("/seed/reveal")
def reveal_seed(request: WalletPasswordRequest):
    return reveal_seed_controller(
        wallet_name=request.wallet_name,
        password=request.password,
        network=request.network
    )


class WalletPasswordChangeRequest(BaseModel):
    wallet_name: str = Field(min_length=1, max_length=50)
    old_password: str = Field(min_length=1)
    new_password: str = Field(min_length=6, max_length=256)
    network: str = NetworkField()


# Wallet Details -> Change password. The app calls it for every wallet and
# network; WALLET_NOT_FOUND (404) means there is no copy on that network.
@router.post("/password/change")
def change_wallet_password(request: WalletPasswordChangeRequest):
    return change_wallet_password_controller(
        wallet_name=request.wallet_name,
        old_password=request.old_password,
        new_password=request.new_password,
        network=request.network
    )


# Wallet Details -> Delete wallet. The app calls it once per network.
@router.post("/delete")
def delete_wallet(request: WalletPasswordRequest):
    return delete_wallet_controller(
        wallet_name=request.wallet_name,
        password=request.password,
        network=request.network
    )


class WalletRenameRequest(WalletPasswordRequest):
    new_name: str = Field(min_length=1, max_length=50)


# Wallet Details -> rename. The app calls it once per network;
# WALLET_NOT_FOUND (404) means there is no copy on that network.
@router.post("/rename")
def rename_wallet(request: WalletRenameRequest):
    return rename_wallet_controller(
        wallet_name=request.wallet_name,
        new_name=request.new_name,
        password=request.password,
        network=request.network
    )


class WalletAddressKeyRequest(WalletPasswordRequest):
    address: str = Field(min_length=1, max_length=100)


# Watch-only Wallet Details: public key of an address that belongs to one of
# this phone's wallets (null when it does not). Public data only.
@router.post("/address/public-key")
def address_public_key(request: WalletAddressKeyRequest):
    return address_public_key_controller(
        wallet_name=request.wallet_name,
        password=request.password,
        address=request.address,
        network=request.network
    )


# Wallet Details -> Show private key (after the passcode is confirmed in
# the app). SECURITY: the answer can spend every coin: HTTPS only, never logged.
class PrivateKeyRevealRequest(WalletPasswordRequest):
    # Address type chosen in the app: segwit (default), standard, 2fa
    seed_type: str | None = None


@router.post("/private-key/reveal")
def reveal_private_key(request: PrivateKeyRevealRequest):
    return reveal_private_key_controller(
        wallet_name=request.wallet_name,
        password=request.password,
        network=request.network,
        seed_type=request.seed_type
    )