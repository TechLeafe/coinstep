"""Send from selected coins (UTXO Management -> Send BTC).

    POST /wallet/utxo-send/preview  build the payment, nothing is signed
    POST /wallet/utxo-send          verify the ownership signature, then
                                    sign with the owning wallet + broadcast
"""

import logging
from decimal import Decimal
from typing import Literal, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from Backend.api.controllers.send_controller import _wallet_send_lock
from Backend.blockchain.bitcoin.send_manager import (
    BitcoinSendManager,
    satoshi_to_btc_str,
)
from Backend.exceptions.wallet_exceptions import WalletError
from Backend.security.wallet_creator import (
    ElectrumWalletCreator,
    check_requested_network,
)
from Backend.utxo import coin_send

router = APIRouter(prefix="/wallet", tags=["UTXO Management"])

log = logging.getLogger("coinstep.utxo_send")


class Recipient(BaseModel):
    address: str = Field(min_length=1, max_length=100)
    # Empty on the one receiver that gets the rest when send_max is true
    amount: Optional[Decimal] = Field(default=None, gt=0)


class UtxoSendPreviewRequest(BaseModel):
    # The Coinstep wallets on this phone; the one owning from_address signs
    wallet_names: list[str] = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1)
    network: Literal["testnet", "mainnet"] = "testnet"
    from_address: str = Field(min_length=1, max_length=100)
    # "txid:index" of the coins picked on UTXO Management
    coins: list[str] = Field(min_length=1, max_length=500)
    recipients: list[Recipient] = Field(
        min_length=1, max_length=coin_send.MAX_RECIPIENTS
    )
    send_max: bool = False
    fee_rate_sat_vb: Optional[Decimal] = Field(default=None, gt=0)
    rbf: bool = True


class OwnershipProof(BaseModel):
    # Must contain from_address; signed by from_address
    message: str = Field(min_length=1, max_length=2000)
    signature: str = Field(min_length=1, max_length=200)


class UtxoSendRequest(UtxoSendPreviewRequest):
    proof: OwnershipProof
    # Fee shown before the passcode. Refused if the new fee is higher.
    max_fee_satoshi: Optional[int] = Field(default=None, ge=0)


def _run(action):
    creator = None
    try:
        creator = ElectrumWalletCreator()
        return action(creator)
    except (HTTPException, WalletError):
        raise
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        # Full traceback in the server log (no password / seed in it);
        # only the error type goes to the app
        log.exception("UTXO send failed")
        raise HTTPException(
            status_code=500,
            detail=f"Could not prepare the payment ({type(exc).__name__})",
        ) from exc
    finally:
        if creator is not None:
            creator.close()


def _owner(creator, request, network):
    from_address = request.from_address.strip()
    name, wallet = coin_send.find_owner_wallet(
        creator, request.wallet_names, request.password, network, from_address
    )
    BitcoinSendManager.check_password(wallet, request.password)
    BitcoinSendManager.wait_until_synced(wallet)
    return from_address, name, wallet


def _build(wallet, request, network, from_address):
    send_manager = BitcoinSendManager(network=network)
    return coin_send.build_payment(
        wallet, send_manager, network, from_address, request.coins,
        [r.model_dump() for r in request.recipients],
        request.send_max, request.fee_rate_sat_vb, request.rbf,
    )


@router.post("/utxo-send/preview")
def preview_utxo_send(request: UtxoSendPreviewRequest):

    def action(creator):
        network = check_requested_network(request.network)
        from_address, name, wallet = _owner(creator, request, network)
        tx, rate, checked, paid = _build(wallet, request, network, from_address)
        result = coin_send.describe(
            wallet, tx, name, from_address, rate, checked, paid, network
        )
        result["message"] = "Payment prepared"
        return result

    return _run(action)


# Plain "def": FastAPI runs it in a worker thread (Electrum calls block).
@router.post("/utxo-send")
def utxo_send(request: UtxoSendRequest):

    def action(creator):
        network = check_requested_network(request.network)
        from_address = request.from_address.strip()

        # Signature first: nothing is opened or signed without it
        coin_send.verify_ownership(
            from_address, request.proof.message, request.proof.signature
        )

        from_address, name, wallet = _owner(creator, request, network)
        send_manager = BitcoinSendManager(network=network)

        with _wallet_send_lock(wallet):
            tx, _rate, _checked, paid = _build(
                wallet, request, network, from_address
            )
            coin_send.check_fee_not_raised(tx, request.max_fee_satoshi)
            fee = tx.get_fee()
            txid = send_manager.sign_and_broadcast(
                wallet=wallet,
                transaction=tx,
                password=request.password,
                electrum_loop=creator.loop,
            )

        total = sum(paid.values())
        return {
            "success": True,
            "message": "Bitcoin transaction broadcast successful",
            "network": network,
            "wallet_name": name,
            "transaction_id": txid,
            "amount_satoshi": total,
            "amount_btc": satoshi_to_btc_str(total),
            "fee_satoshi": fee,
            "fee_btc": satoshi_to_btc_str(fee),
            "rbf": request.rbf,
        }

    return _run(action)
