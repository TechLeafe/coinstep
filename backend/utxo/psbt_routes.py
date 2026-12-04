"""Watch-only send with a PSBT (UTXO Management -> Send BTC).

    POST /wallet/psbt/create     unsigned PSBT from the picked coins
    POST /wallet/psbt/sign       optional: a Coinstep wallet on this phone
                                 that holds the key signs it (passcode)
    POST /wallet/psbt/decode     read-only: show what is inside a PSBT
                                 (scan -> confirm screen before /sign)
    POST /wallet/psbt/verify     check the signed transaction
    POST /wallet/psbt/broadcast  check again, then publish it

Under /wallet/ so the gateway sends each request to the worker of its
network (Electrum's address rules are per network).
"""

import logging
from decimal import Decimal
from typing import Literal, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from Backend.exceptions.wallet_exceptions import WalletError
from Backend.security.wallet_creator import (
    ElectrumWalletCreator,
    check_requested_network,
)
from Backend.utxo import coin_send, psbt_service

router = APIRouter(prefix="/wallet/psbt", tags=["UTXO Management"])

log = logging.getLogger("coinstep.utxo_send")

# A PSBT with many coins (each carries its previous transaction) is big
MAX_PSBT_CHARS = 400_000


class Recipient(BaseModel):
    address: str = Field(min_length=1, max_length=100)
    # Empty on the one receiver that gets the rest when send_max is true
    amount: Optional[Decimal] = Field(default=None, gt=0)


class PsbtCreateRequest(BaseModel):
    network: Literal["testnet", "mainnet"] = "testnet"
    # The watched address the picked coins sit on
    from_address: str = Field(min_length=1, max_length=100)
    # "txid:index" of the coins picked on UTXO Management
    coins: list[str] = Field(min_length=1, max_length=200)
    recipients: list[Recipient] = Field(
        min_length=1, max_length=coin_send.MAX_RECIPIENTS
    )
    send_max: bool = False
    fee_rate_sat_vb: Optional[Decimal] = Field(default=None, gt=0)
    rbf: bool = True


class PsbtSignRequest(BaseModel):
    network: Literal["testnet", "mainnet"] = "testnet"
    # The Coinstep wallets on this phone; the one holding the key signs
    wallet_names: list[str] = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1)
    psbt: str = Field(min_length=1, max_length=MAX_PSBT_CHARS)


class PsbtCheckRequest(BaseModel):
    network: Literal["testnet", "mainnet"] = "testnet"
    # The unsigned PSBT from /wallet/psbt/create
    unsigned_psbt: str = Field(min_length=1, max_length=MAX_PSBT_CHARS)
    # Signed PSBT (base64 / hex) or raw signed transaction (hex)
    signed: str = Field(min_length=1, max_length=MAX_PSBT_CHARS)


def _run(action, needs_wallet=False):
    creator = None
    try:
        if needs_wallet:
            creator = ElectrumWalletCreator()
        return action(creator)
    except (HTTPException, WalletError):
        raise
    except ValueError as exc:
        # check_requested_network raises ValueError("Network mismatch: ...")
        message = str(exc)
        code = (
            "NETWORK_MISMATCH" if message.startswith("Network mismatch")
            else "INVALID_REQUEST"
        )
        raise WalletError(message, code) from exc
    except Exception as exc:
        # Traceback in the server log (no password in it); type to the app
        log.exception("PSBT request failed")
        raise WalletError(
            f"Could not process the transaction ({type(exc).__name__})",
            "INTERNAL_ERROR",
        ) from exc
    finally:
        if creator is not None:
            creator.close()


# Plain "def": explorer / Electrum calls block, FastAPI runs these in a thread
@router.post("/create")
def create_psbt(request: PsbtCreateRequest):
    def action(_creator):
        network = check_requested_network(request.network)
        result = psbt_service.create_psbt(
            network,
            request.from_address,
            request.coins,
            [r.model_dump() for r in request.recipients],
            request.send_max,
            request.fee_rate_sat_vb,
            request.rbf,
        )
        result["message"] = "Unsigned transaction created"
        return result

    return _run(action)


@router.post("/sign")
def sign_psbt(request: PsbtSignRequest):
    def action(creator):
        network = check_requested_network(request.network)
        result = psbt_service.sign_with_wallet(
            creator, request.wallet_names, request.password, network,
            request.psbt,
        )
        return {
            "success": True,
            "network": network,
            **result,  # signed, finalized, raw_tx, txid
            "message": "Transaction signed",
        }

    return _run(action, needs_wallet=True)


@router.post("/verify")
def verify_psbt(request: PsbtCheckRequest):
    def action(_creator):
        network = check_requested_network(request.network)
        return psbt_service.verify_signed(
            network, request.unsigned_psbt, request.signed
        )

    return _run(action)


class PsbtDecodeRequest(BaseModel):
    network: Literal["testnet", "mainnet"] = "testnet"
    # Unsigned / signed PSBT (base64 or hex) or raw transaction (hex)
    psbt: str = Field(min_length=1, max_length=MAX_PSBT_CHARS)


@router.post("/decode")
def decode_psbt(request: PsbtDecodeRequest):
    """Read-only: what is inside a PSBT or raw transaction."""
    def action(_creator):
        network = check_requested_network(request.network)
        return psbt_service.decode(network, request.psbt)

    return _run(action)


@router.post("/broadcast")
def broadcast_psbt(request: PsbtCheckRequest):
    def action(_creator):
        network = check_requested_network(request.network)
        return psbt_service.broadcast(
            network, request.unsigned_psbt, request.signed
        )

    return _run(action)
