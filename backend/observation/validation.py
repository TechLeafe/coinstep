"""Request model and address / network checks for the observation routes."""

from electrum import bitcoin, constants
from fastapi import HTTPException
from pydantic import BaseModel, Field

from Backend.api.network_params import NetworkField
from Backend.security.wallet_creator import check_requested_network

_NETS = {
    "mainnet": constants.BitcoinMainnet,
    "testnet": constants.BitcoinTestnet,
}


class ObservationRequest(BaseModel):
    address: str = Field(min_length=1, max_length=120)
    network: str = NetworkField()


def resolve_network(network: str) -> str:
    """Normalise the network and make sure this is the right worker."""
    try:
        return check_requested_network(network)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def validate_address(address: str, network: str) -> str:
    """Return the address in the form the explorers use, or raise 400.

    An address of the other network gets its own message, so the app can
    tell the user to switch network instead of "invalid address".
    """
    address = address.strip()

    # Bech32 may be written in upper case (QR codes); explorers and the
    # transaction data use lower case.
    if address.lower().startswith(("bc1", "tb1")):
        address = address.lower()

    if bitcoin.is_address(address, net=_NETS[network]):
        return address

    other = "testnet" if network == "mainnet" else "mainnet"
    if bitcoin.is_address(address, net=_NETS[other]):
        raise HTTPException(
            status_code=400,
            detail=(
                f"This is a {other} address, but the request is for "
                f"{network}"
            ),
        )

    raise HTTPException(
        status_code=400,
        detail=f"Invalid Bitcoin {network} address",
    )
