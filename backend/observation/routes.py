"""Observation wallet routes. /explorer/address keeps the URL and response
of the old Backend/api/explorer_address.py, which the app already calls."""

from fastapi import APIRouter

from Backend.observation.controller import (
    get_observation_address_controller,
    get_observation_transactions_controller,
    get_observation_utxos_controller,
)
from Backend.observation.validation import ObservationRequest

router = APIRouter(
    prefix="/explorer",
    tags=["Bitcoin Explorer"]
)


@router.post("/address")
async def observation_address(request: ObservationRequest):
    """Balance (confirmed + mempool) and totals, in satoshis."""
    return await get_observation_address_controller(
        address=request.address,
        network=request.network,
    )


@router.post("/address/txs")
async def observation_transactions(request: ObservationRequest):
    """Latest 50 transactions: pending first, then newest first."""
    return await get_observation_transactions_controller(
        address=request.address,
        network=request.network,
    )


@router.post("/address/utxos")
async def observation_utxos(request: ObservationRequest):
    """Unspent outputs: pending first, then newest first."""
    return await get_observation_utxos_controller(
        address=request.address,
        network=request.network,
    )
