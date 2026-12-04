"""Looks up an address on the explorer of its network."""

import asyncio
import logging

import httpx
from fastapi import HTTPException

from Backend.observation import mapping
from Backend.observation.providers import PROVIDERS, TIMEOUT, ProviderError

log = logging.getLogger("coinstep.observation")

MAX_TRANSACTIONS = 50


def _make_client():
    return httpx.AsyncClient(
        timeout=TIMEOUT,
        headers={"Accept": "application/json"},
    )


async def _run(network, work):
    """Run work(provider) on the network's providers in order (mainnet:
    Blockchain.com, then Blockstream). The whole lookup is repeated on the
    next provider, so one response never mixes data of two explorers.
    HTTP 502 when every provider failed."""
    errors = []

    async with _make_client() as client:
        for provider_class in PROVIDERS[network]:
            try:
                return await work(provider_class(client))

            except ProviderError as exc:
                errors.append(str(exc))

            except (KeyError, TypeError, ValueError):
                errors.append(
                    f"{provider_class.name}: returned unexpected data"
                )

            log.warning(
                "%s explorer failed (%s): %s",
                network, provider_class.name, errors[-1],
            )

    raise HTTPException(
        status_code=502,
        detail="Explorer provider error: " + "; ".join(errors),
    )


async def get_address(address, network):
    async def work(provider):
        summary = await provider.get_summary(address)
        return mapping.address_response(
            address, network, provider.name, summary
        )

    return await _run(network, work)


async def get_transactions(address, network):
    async def work(provider):
        txs, tip = await asyncio.gather(
            provider.get_transactions(address, MAX_TRANSACTIONS),
            provider.get_tip_height(),
        )
        return mapping.transactions_response(
            txs, address, tip, MAX_TRANSACTIONS
        )

    return await _run(network, work)


async def get_utxos(address, network):
    async def work(provider):
        # The tip is needed first: Blockchain.com reports confirmations
        # and the block height is derived from them
        tip = await provider.get_tip_height()
        utxos = await provider.get_utxos(address, tip)
        return mapping.utxos_response(utxos, tip)

    return await _run(network, work)
