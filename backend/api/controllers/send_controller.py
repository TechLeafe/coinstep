from contextlib import contextmanager
from decimal import Decimal
from threading import Lock

from fastapi import HTTPException

from Backend import settings

from Backend.exceptions.wallet_exceptions import WalletError
from Backend.api.controllers.taproot_controller import (
    is_taproot,
    taproot_preview,
    taproot_send,
)
from Backend.explorers.blockstream import BlockstreamClient
from Backend.security.wallet_creator import (
    ElectrumWalletCreator,
    check_requested_network,
)
from Backend.blockchain.bitcoin.send_manager import (
    BitcoinSendManager,
    FeeChangedError,
    SendInProgressError,
    satoshi_to_btc_str,
)


# SECURITY: never log or return the password in any message below.


# One payment at a time per wallet file. Two parallel sends could pick the
# same coins; with RBF the second would silently replace the first.
_send_locks_guard = Lock()
_send_locks = {}


@contextmanager
def _wallet_send_lock(wallet):
    key = str(wallet.storage.path).lower()
    with _send_locks_guard:
        lock = _send_locks.setdefault(key, Lock())
    if not lock.acquire(blocking=False):
        raise SendInProgressError()
    try:
        yield
    finally:
        lock.release()


def _open_synced_wallet(
    creator, send_manager, wallet_name, password, network, seed_type=None
):
    wallet = creator.open_wallet_of_type(
        wallet_name=wallet_name,
        password=password,
        network=network,
        seed_type=seed_type
    )
    send_manager.check_password(wallet, password)
    send_manager.wait_until_synced(wallet)
    return wallet


def _to_http_error(exc):
    """WalletError keeps its own handler (message + error_code)."""
    if isinstance(exc, (WalletError, HTTPException)):
        return exc
    if isinstance(exc, FileNotFoundError):
        return HTTPException(status_code=404, detail="Wallet not found")
    return HTTPException(status_code=400, detail=str(exc))


# --------------------------------------------------
# Preview (unsigned): fee + inputs/outputs for Confirm Payment
# --------------------------------------------------
def preview_send_controller(
    wallet_name: str,
    receiver_address: str,
    amount: Decimal | None,
    password: str,
    network: str = "testnet",
    fee_rate_sat_vb: Decimal | None = None,
    rbf: bool = True,
    send_max: bool = False,
    seed_type: str | None = None
):
    creator = None

    try:
        network = check_requested_network(network)

        # Taproot address type: BDK wallet, not Electrum
        if is_taproot(seed_type):
            return taproot_preview(
                wallet_name, receiver_address, amount, password, network,
                fee_rate_sat_vb=fee_rate_sat_vb, rbf=rbf, send_max=send_max
            )

        creator = ElectrumWalletCreator()
        send_manager = BitcoinSendManager(network=network)

        wallet = _open_synced_wallet(
            creator, send_manager, wallet_name, password, network, seed_type
        )

        transaction = send_manager.create_transaction(
            wallet=wallet,
            receiver_address=receiver_address,
            amount=amount,
            fee_rate_sat_vb=fee_rate_sat_vb,
            rbf=rbf,
            send_max=send_max
        )

        # Same safety checks as the real send, so the user sees a problem
        # on Confirm Payment, not after entering the passcode.
        # With MAX, the amount is "balance - fee", decided by Electrum
        checked = send_manager.verify_transaction(
            wallet, transaction, receiver_address,
            amount=amount, send_max=send_max
        )
        estimated_fee = checked["fee_satoshi"]
        amount_satoshi = checked["receiver_satoshi"]
        total_satoshi = amount_satoshi + estimated_fee
        rate = send_manager.validate_fee_rate(fee_rate_sat_vb)
        details = send_manager.describe_transaction(wallet, transaction)

        return {
            "success": True,
            "message": "Fee estimated successfully",
            "wallet_name": wallet_name,
            "network": network,
            "receiver_address": receiver_address.strip(),
            "amount_btc": satoshi_to_btc_str(amount_satoshi),
            "amount_satoshi": amount_satoshi,
            "send_max": send_max,
            "fee_rate_sat_vb": str(rate),
            "rbf": rbf,
            "estimated_fee_satoshi": estimated_fee,
            "estimated_fee_btc": satoshi_to_btc_str(estimated_fee),
            "total_satoshi": total_satoshi,
            "total_btc": satoshi_to_btc_str(total_satoshi),
            "inputs": details["inputs"],
            "outputs": details["outputs"],
        }

    except Exception as exc:
        raise _to_http_error(exc) from exc

    finally:
        if creator is not None:
            creator.close()


# --------------------------------------------------
# Send: build, sign and broadcast
# --------------------------------------------------
def send_bitcoin_controller(
    wallet_name: str,
    receiver_address: str,
    amount: Decimal | None,
    password: str,
    network: str = "testnet",
    fee_rate_sat_vb: Decimal | None = None,
    rbf: bool = True,
    max_fee_satoshi: int | None = None,
    send_max: bool = False,
    seed_type: str | None = None
):
    """Validate, create, sign and broadcast a Bitcoin transaction."""
    creator = None

    try:
        network = check_requested_network(network)

        if (
            network == "mainnet"
            and settings.MAINNET_REQUIRE_FEE_CONFIRMATION
            and max_fee_satoshi is None
        ):
            raise HTTPException(
                status_code=400,
                detail="max_fee_satoshi (the fee shown on Confirm Payment) "
                "is required for mainnet payments"
            )

        # Taproot address type: BDK wallet, not Electrum
        if is_taproot(seed_type):
            return taproot_send(
                wallet_name, receiver_address, amount, password, network,
                fee_rate_sat_vb=fee_rate_sat_vb, rbf=rbf,
                max_fee_satoshi=max_fee_satoshi, send_max=send_max
            )

        creator = ElectrumWalletCreator()
        send_manager = BitcoinSendManager(network=network)

        wallet = _open_synced_wallet(
            creator, send_manager, wallet_name, password, network, seed_type
        )

        with _wallet_send_lock(wallet):

            transaction = send_manager.create_transaction(
                wallet=wallet,
                receiver_address=receiver_address,
                amount=amount,
                fee_rate_sat_vb=fee_rate_sat_vb,
                rbf=rbf,
                send_max=send_max
            )

            checked = send_manager.verify_transaction(
                wallet, transaction, receiver_address,
                amount=amount, send_max=send_max
            )
            fee_satoshi = checked["fee_satoshi"]
            amount_satoshi = checked["receiver_satoshi"]

            # Never pay more than the fee the user saw on Confirm Payment.
            if (
                max_fee_satoshi is not None
                and fee_satoshi > max_fee_satoshi
            ):
                raise FeeChangedError()

            txid = send_manager.sign_and_broadcast(
                wallet=wallet,
                transaction=transaction,
                password=password,
                electrum_loop=creator.loop
            )

        return {
            "success": True,
            "message": "Bitcoin transaction broadcast successful",
            "network": network,
            "transaction_id": txid,
            "amount_btc": satoshi_to_btc_str(amount_satoshi),
            "amount_satoshi": amount_satoshi,
            "fee_satoshi": fee_satoshi,
            "fee_btc": (
                satoshi_to_btc_str(fee_satoshi)
                if fee_satoshi is not None
                else None
            ),
            "rbf": rbf,
        }

    except Exception as exc:
        raise _to_http_error(exc) from exc

    finally:
        if creator is not None:
            creator.close()


# --------------------------------------------------
# Live fee rates for the Slow / Avg / Fast cards
# --------------------------------------------------
# Confirmation targets in blocks (1 block is about 10 minutes)
FEE_TARGETS = {
    "fast": ("2", "1", "3"),
    "avg": ("6", "5", "4"),
    "slow": ("144", "72", "48", "25"),
}
MIN_DISPLAY_RATE = 1.0  # most nodes do not relay below 1 sat/vB


def pick_fee_rates(estimates):
    """Turns Blockstream's {"<blocks>": sat/vB} into fast / avg / slow."""
    if not isinstance(estimates, dict) or not estimates:
        raise ValueError("No fee estimates available")

    result = {}
    for speed, targets in FEE_TARGETS.items():
        for target in targets:
            if target in estimates:
                rate = max(float(estimates[target]), MIN_DISPLAY_RATE)
                result[speed] = {
                    "sat_vb": round(rate, 1),
                    "target_blocks": int(target),
                    "minutes": int(target) * 10,
                }
                break

    if len(result) != len(FEE_TARGETS):
        raise ValueError("Incomplete fee estimates")

    # Faster must never be cheaper than slower.
    result["avg"]["sat_vb"] = max(result["avg"]["sat_vb"], result["slow"]["sat_vb"])
    result["fast"]["sat_vb"] = max(result["fast"]["sat_vb"], result["avg"]["sat_vb"])
    return result


def get_fee_rates_controller(network: str = "testnet"):
    # Normalises the network and makes sure this is the right network worker
    try:
        network = check_requested_network(network)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    client = BlockstreamClient(network=network)
    try:
        rates = pick_fee_rates(client.get_fee_estimates())
        return {"success": True, "network": network, "unit": "sat/vB", **rates}
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail="Unable to get fee rates right now"
        ) from exc
    finally:
        client.close()
