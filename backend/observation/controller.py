"""Observation wallet controllers: check the request, look the address up,
return the response. Same role as Backend/api/controllers/*_controller.py.

    routes.py -> controller.py -> service.py -> providers.py
                                             -> mapping.py
"""

import logging

from fastapi import HTTPException

from Backend.observation import service
from Backend.observation.validation import resolve_network, validate_address

log = logging.getLogger("coinstep.observation")


async def _handle(address: str, network: str, lookup):
    try:
        network = resolve_network(network)
        address = validate_address(address, network)
        return await lookup(address, network)

    # 400 (bad address / network) and 502 (explorers down) as they are
    except HTTPException:
        raise

    except Exception as exc:
        log.exception("Observation lookup failed for %s", network)
        raise HTTPException(
            status_code=500,
            detail=str(exc)
        ) from exc


async def get_observation_address_controller(
    address: str,
    network: str = "testnet"
):
    """Balance (confirmed + mempool) and totals of one address."""
    return await _handle(address, network, service.get_address)


async def get_observation_transactions_controller(
    address: str,
    network: str = "testnet"
):
    """Latest 50 transactions of one address."""
    return await _handle(address, network, service.get_transactions)


async def get_observation_utxos_controller(
    address: str,
    network: str = "testnet"
):
    """Unspent outputs of one address."""
    return await _handle(address, network, service.get_utxos)
