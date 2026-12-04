
from importlib import import_module

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from Backend.api.network_params import NetworkField

from Backend.explorers.blockstream import BlockstreamClient
from Backend.security.wallet_creator import check_requested_network

httpx = import_module("httpx")

router = APIRouter(
    prefix="/explorer",
    tags=["Bitcoin Explorer"]
)


class ExplorerTransactionRequest(BaseModel):
    txid: str = Field(pattern="^[0-9a-fA-F]{64}$")
    network: str = NetworkField()


async def _fetch_transaction(client, base_url, txid, network):
    """Transaction details from one explorer. HTTPException 404 when the
    transaction does not exist; httpx.HTTPError when the explorer fails."""

    # Transaction details
    tx_response = await client.get(f"{base_url}/tx/{txid}")

    if tx_response.status_code == 404:
        raise HTTPException(
            status_code=404,
            detail="Transaction not found"
        )

    tx_response.raise_for_status()
    tx = tx_response.json()

    # Transaction status
    status_response = await client.get(f"{base_url}/tx/{txid}/status")
    status_response.raise_for_status()
    status = status_response.json()

    confirmations = 0

    if status.get("confirmed"):
        tip_response = await client.get(f"{base_url}/blocks/tip/height")
        tip_response.raise_for_status()

        tip_height = int(tip_response.text)
        block_height = status.get("block_height")

        if block_height is not None:
            confirmations = tip_height - block_height + 1

    return {
        "success": True,
        "txid": tx["txid"],
        "network": network,
        "version": tx["version"],
        "locktime": tx["locktime"],
        "fee_satoshi": tx["fee"],
        "confirmed": status["confirmed"],
        "block_height": status.get("block_height"),
        "confirmations": confirmations,
        "inputs": tx["vin"],
        "outputs": tx["vout"]
    }


@router.post("/transaction")
async def explorer_transaction(request: ExplorerTransactionRequest):

    # Normalises the network and makes sure this is the right network worker
    try:
        request.network = check_requested_network(request.network)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    # testnet: mempool.space first, then Blockstream (same Esplora API)
    base_urls = BlockstreamClient(network=request.network).BASE_URLS

    try:
        async with httpx.AsyncClient(timeout=20) as client:
            last_error = None

            for base_url in base_urls:
                try:
                    return await _fetch_transaction(
                        client, base_url, request.txid, request.network
                    )
                except httpx.HTTPError as exc:
                    # Explorer down / 5xx: try the next one
                    last_error = exc

            raise last_error

    except HTTPException:
        raise

    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Explorer API error: {str(exc)}"
        )

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=str(exc)
        )
