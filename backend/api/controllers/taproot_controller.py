"""Balance, receive, history, fee preview and send for the Taproot address
type (seed_type="taproot"), backed by BDK (see taproot_wallet.py).

Every response uses the same keys as the Electrum endpoints, so the app
handles both the same way. The password is checked on the main wallet
first, exactly like the other address types.

SECURITY: never log or return the password, seed or keys.
"""

from contextlib import contextmanager
from decimal import Decimal
from threading import Lock

from Backend import settings
from Backend.blockchain.bitcoin.send_manager import (
    SATOSHI_PER_BTC,
    BitcoinSendManager,
    FeeChangedError,
    FeeTooHighError,
    InvalidAmountError,
    SendInProgressError,
    WalletSyncingError,
    satoshi_to_btc_str,
)
from Backend.exceptions.wallet_exceptions import (
    InsufficientBalanceError,
    InvalidAddressError,
    TransactionFailedError,
    WalletError,
)
from Backend.security.wallet_creator import ElectrumWalletCreator


TAPROOT = "taproot"


def is_taproot(seed_type):
    return str(seed_type or "").strip().lower() == TAPROOT


# One payment at a time per Taproot wallet (two parallel sends could pick
# the same coins).
_send_locks_guard = Lock()
_send_locks = {}


@contextmanager
def _send_lock(db_path):
    key = str(db_path).lower()
    with _send_locks_guard:
        lock = _send_locks.setdefault(key, Lock())
    if not lock.acquire(blocking=False):
        raise SendInProgressError()
    try:
        yield
    finally:
        lock.release()


@contextmanager
def _synced_taproot(wallet_name, password, network):
    """Open (password check) and sync the Taproot wallet."""
    creator = ElectrumWalletCreator()
    try:
        with creator.taproot_session(
            wallet_name, password, network
        ) as taproot:
            try:
                taproot.sync()
            except Exception as exc:
                raise WalletSyncingError() from exc
            yield creator, taproot
    finally:
        creator.close()


def _btc(satoshi):
    return Decimal(int(satoshi)) / SATOSHI_PER_BTC


def _bdk_error(exc):
    """BDK exceptions -> the app's WalletError codes."""
    if isinstance(exc, WalletError):
        return exc
    text = f"{type(exc).__name__} {exc}"
    if "InsufficientFunds" in text or "Insufficient funds" in text:
        return InsufficientBalanceError("Insufficient Bitcoin balance")
    if "Dust" in text:
        return InvalidAmountError(
            "Amount is too small to send (below the dust limit)"
        )
    if isinstance(exc, ValueError):
        return TransactionFailedError(str(exc))
    return TransactionFailedError("Taproot transaction failed")


# --------------------------------------------------
# Balance / receive / history
# --------------------------------------------------
def taproot_balance(wallet_name, password, network):
    with _synced_taproot(wallet_name, password, network) as (_, taproot):
        balance = taproot.balance()

    confirmed = _btc(balance["confirmed_sat"])
    unconfirmed = _btc(balance["unconfirmed_sat"])
    unmatured = Decimal(0)

    return {
        "success": True,
        "network": network,
        "currency": "BTC",
        "confirmed_balance": str(confirmed),
        "unconfirmed_balance": str(unconfirmed),
        "unmatured_balance": str(unmatured),
        "total_balance": str(confirmed + unconfirmed + unmatured),
    }


def taproot_receive_address(wallet_name, password, network):
    # Synced first, so a used address is never handed out again
    with _synced_taproot(wallet_name, password, network) as (_, taproot):
        address = taproot.address()

    return {
        "success": True,
        "message": "Receive address retrieved successfully",
        "wallet_name": wallet_name,
        "network": network,
        "address": address,
    }


def taproot_history(wallet_name, password, network):
    with _synced_taproot(wallet_name, password, network) as (_, taproot):
        items = taproot.history()

    transactions = {}
    for item in items:
        # Electrum-style names next to the explicit ones
        item["bc_value"] = item["value_satoshi"]
        item["fee_sat"] = item["fee_satoshi"]
        transactions[item["txid"]] = item

    return {
        "success": True,
        "network": network,
        "transactions": transactions,
    }


# --------------------------------------------------
# Fee preview and send
# --------------------------------------------------
def _build_checked_payment(
    taproot, send_manager, network, receiver_address, amount, fee_rate,
    send_max
):
    """Build the payment and run the same safety checks as Electrum's
    verify_transaction. Returns (psbt, details, fee_sat, receiver_sat)."""
    if not isinstance(receiver_address, str) or not receiver_address.strip():
        raise InvalidAddressError("Receiver address cannot be empty")
    try:
        receiver = taproot.parse_address(receiver_address)
    except ValueError as exc:
        raise InvalidAddressError(str(exc)) from exc

    amount_sat = None
    if not send_max:
        balance_btc = _btc(taproot.balance()["total_sat"])
        try:
            checked_amount = send_manager.validate_amount(amount, balance_btc)
        except WalletError:
            raise
        except ValueError as exc:
            raise InvalidAmountError(str(exc)) from exc
        amount_sat = int(checked_amount * SATOSHI_PER_BTC)

    try:
        psbt = taproot.build_payment(
            receiver_address, amount_sat, fee_rate, send_max=send_max
        )
    except Exception as exc:
        raise _bdk_error(exc) from exc

    fee_sat = int(psbt.fee())
    details = taproot.describe_payment(psbt)

    receiver_sat = 0
    for output in details["outputs"]:
        if output["address"] == str(receiver):
            receiver_sat += output["amount_satoshi"]
        elif not output["is_mine"]:
            raise TransactionFailedError(
                "Built transaction has an unexpected output"
            )
    # Own-address payments: the receiver output is also "mine"
    if receiver_sat == 0:
        raise TransactionFailedError(
            "Built transaction does not pay the receiver"
        )

    for txin in details["inputs"]:
        if not txin["is_mine"]:
            raise TransactionFailedError(
                "Built transaction spends a coin of another wallet"
            )

    if amount_sat is not None and receiver_sat != amount_sat:
        raise TransactionFailedError(
            "Built transaction does not match the requested amount"
        )

    if network == "mainnet":
        if fee_sat > settings.MAINNET_MAX_FEE_SATOSHI:
            raise FeeTooHighError(
                f"Network fee {satoshi_to_btc_str(fee_sat)} BTC is above "
                f"the safety limit of "
                f"{satoshi_to_btc_str(settings.MAINNET_MAX_FEE_SATOSHI)} "
                "BTC. Choose a lower fee rate."
            )
        if fee_sat > receiver_sat:
            raise FeeTooHighError(
                "The network fee would be higher than the amount sent. "
                "Send a larger amount or choose a lower fee rate."
            )

    return psbt, details, fee_sat, receiver_sat


def _money_details(details):
    for entry in details["inputs"] + details["outputs"]:
        entry["amount_btc"] = satoshi_to_btc_str(entry["amount_satoshi"])
    return {"inputs": details["inputs"], "outputs": details["outputs"]}


def taproot_preview(
    wallet_name, receiver_address, amount, password, network,
    fee_rate_sat_vb=None, rbf=True, send_max=False
):
    send_manager = BitcoinSendManager(network=network)
    rate = send_manager.validate_fee_rate(fee_rate_sat_vb)

    with _synced_taproot(wallet_name, password, network) as (_, taproot):
        _psbt, details, fee_sat, receiver_sat = _build_checked_payment(
            taproot, send_manager, network, receiver_address, amount, rate,
            send_max
        )

    total_sat = receiver_sat + fee_sat
    return {
        "success": True,
        "message": "Fee estimated successfully",
        "wallet_name": wallet_name,
        "network": network,
        "receiver_address": receiver_address.strip(),
        "amount_btc": satoshi_to_btc_str(receiver_sat),
        "amount_satoshi": receiver_sat,
        "send_max": send_max,
        "fee_rate_sat_vb": str(rate),
        # BDK always signals RBF
        "rbf": True,
        "estimated_fee_satoshi": fee_sat,
        "estimated_fee_btc": satoshi_to_btc_str(fee_sat),
        "total_satoshi": total_sat,
        "total_btc": satoshi_to_btc_str(total_sat),
        **_money_details(details),
    }


def taproot_send(
    wallet_name, receiver_address, amount, password, network,
    fee_rate_sat_vb=None, rbf=True, max_fee_satoshi=None, send_max=False
):
    send_manager = BitcoinSendManager(network=network)
    rate = send_manager.validate_fee_rate(fee_rate_sat_vb)

    with _synced_taproot(wallet_name, password, network) as (_, taproot):
        with _send_lock(taproot.db_path):
            psbt, _details, fee_sat, receiver_sat = _build_checked_payment(
                taproot, send_manager, network, receiver_address, amount,
                rate, send_max
            )

            # Never pay more than the fee the user saw on Confirm Payment
            if max_fee_satoshi is not None and fee_sat > max_fee_satoshi:
                raise FeeChangedError()

            try:
                txid = taproot.sign_and_broadcast(psbt)
            except Exception as exc:
                raise _bdk_error(exc) from exc

    return {
        "success": True,
        "message": "Bitcoin transaction broadcast successful",
        "network": network,
        "transaction_id": txid,
        "amount_btc": satoshi_to_btc_str(receiver_sat),
        "amount_satoshi": receiver_sat,
        "fee_satoshi": fee_sat,
        "fee_btc": satoshi_to_btc_str(fee_sat),
        "rbf": True,
    }
