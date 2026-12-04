from fastapi import APIRouter, HTTPException

from Backend.security.wallet_creator import check_requested_network
from Backend.utxo.schemas import UtxoListRequest, UtxoListResponse
from Backend.utxo.utxo_service import (
    InvalidUtxoAddressError,
    list_address_utxos,
)

# Under /explorer/ so the gateway forwards it to the worker of the
# requested network (see Backend.api.network_gateway).
router = APIRouter(prefix="/explorer", tags=["UTXO Management"])


# Plain "def": the explorer call blocks, so FastAPI runs it in a thread.
@router.post("/utxos", response_model=UtxoListResponse)
def get_address_utxos(request: UtxoListRequest):

    try:
        network = check_requested_network(request.network)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    try:
        return list_address_utxos(request.address, network)
    except InvalidUtxoAddressError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Explorer provider error: {exc}",
        ) from exc
