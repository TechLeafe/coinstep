"""Send from coins picked on the UTXO Management page (coin control).

The coins belong to an address the app watches (observation wallet). The
keys are in one of the user's Coinstep wallets on this server (same app
install, same passcode), so that wallet is looked up and signs.

Only the picked coins can be spent. One payment may go to several
receivers ("split"); with send_max the one receiver without an amount
gets the rest (picked coins - other amounts - fee).

SECURITY: never log or return the password. The ownership signature is
verified on the server before anything is signed.
"""

import logging
from decimal import Decimal, InvalidOperation

from electrum import bitcoin
from electrum.transaction import PartialTxOutput
from electrum.util import NotEnoughFunds

from Backend import settings
from Backend.blockchain.bitcoin.send_manager import (
    DUST_LIMIT_SATOSHI,
    SATOSHI_PER_BTC,
    BitcoinSendManager,
    FeeChangedError,
    FeeTooHighError,
    InvalidAmountError,
    satoshi_to_btc_str,
)
from Backend.exceptions.wallet_exceptions import (
    InsufficientBalanceError,
    InvalidAddressError,
    InvalidPasswordError,
    TransactionFailedError,
    WalletError,
    WalletNotFoundError,
)
from Backend.security import message_signer
from Backend.security.password_guard import TooManyPasswordAttemptsError

log = logging.getLogger("coinstep.utxo_send")

MAX_RECIPIENTS = 20


class AddressNotOwnedError(WalletError):
    def __init__(self):
        super().__init__(
            "The sending address (the watched address) does not belong to "
            "any Coinstep wallet on this phone, so there is no key to sign "
            "with. You can only send coins from an address you own.",
            "ADDRESS_NOT_IN_WALLET",
        )


class InvalidOwnershipSignatureError(WalletError):
    def __init__(self, message="The signature does not match the sending address"):
        super().__init__(message, "INVALID_SIGNATURE")


# --------------------------------------------------
# Which Coinstep wallet owns the address?
# --------------------------------------------------
def find_owner_wallet(creator, wallet_names, password, network, address):
    """(wallet_name, Electrum wallet) that owns `address`: the main wallet
    or one of its hidden address-type wallets. The password is checked on
    every wallet that is opened (all wallets share the app passcode)."""
    if not bitcoin.is_address(address):
        raise InvalidAddressError(f"Invalid Bitcoin address for {network}")
    if message_signer.is_taproot_address(address):
        raise WalletError(
            "Sending selected coins is not available for Taproot addresses yet",
            "INVALID_ADDRESS_TYPE",
        )

    for name in dict.fromkeys(wallet_names):  # unique, keep order
        try:
            owner = _owner_in_wallet(creator, name, password, network, address)
        except (InvalidPasswordError, TooManyPasswordAttemptsError):
            raise  # wrong passcode: the same for every wallet, stop here
        except (WalletNotFoundError, ValueError):
            continue  # not on this network / bad name: try the next one
        except Exception as exc:
            # One wallet that cannot be opened must not block the others
            log.warning(
                "Skipped wallet while looking for the owner of a coin: %s",
                type(exc).__name__,
            )
            continue
        if owner is not None:
            return name, owner

    raise AddressNotOwnedError()


def _owner_in_wallet(creator, name, password, network, address):
    """The wallet (main or hidden address type) of `name` that owns
    `address`, or None."""
    main_wallet = creator.open_wallet(
        wallet_name=name, password=password, network=network
    )
    if main_wallet.is_mine(address):
        return main_wallet
    companions = creator.ensure_companion_wallets(name, password, main_wallet)
    for wallet in companions.values():
        if wallet.is_mine(address):
            return wallet
    return None


# --------------------------------------------------
# Input checks
# --------------------------------------------------
def _to_satoshi(amount):
    try:
        value = Decimal(str(amount))
    except (InvalidOperation, ValueError) as exc:
        raise InvalidAmountError("Invalid BTC amount") from exc
    if not value.is_finite() or value <= 0:
        raise InvalidAmountError("Amount must be greater than zero")
    if value.as_tuple().exponent < -8:
        raise InvalidAmountError("BTC supports maximum 8 decimal places")
    return int(value * SATOSHI_PER_BTC)


def check_recipients(send_manager, recipients, send_max):
    """[(address, satoshi or None)]. With send_max exactly one receiver
    has no amount (it gets the rest); otherwise every one has one."""
    if not recipients:
        raise InvalidAddressError("Add at least one receiving address")
    if len(recipients) > MAX_RECIPIENTS:
        raise InvalidAddressError(
            f"At most {MAX_RECIPIENTS} receiving addresses per payment"
        )

    result, seen = [], set()
    for item in recipients:
        address = (item.get("address") or "").strip()
        send_manager.validate_address(address)
        if address in seen:
            raise InvalidAddressError(
                "The same receiving address is used twice. Combine the amounts."
            )
        seen.add(address)

        amount = item.get("amount")
        satoshi = None if amount is None else _to_satoshi(amount)
        if satoshi is not None and satoshi < DUST_LIMIT_SATOSHI:
            raise InvalidAmountError(
                f"Each amount must be at least {DUST_LIMIT_SATOSHI} sat"
            )
        result.append((address, satoshi))

    without_amount = [r for r in result if r[1] is None]
    if send_max and len(without_amount) != 1:
        raise InvalidAmountError(
            "With MAX, exactly one receiver gets the rest (leave its amount empty)"
        )
    if not send_max and without_amount:
        raise InvalidAmountError("Enter an amount for every receiving address")
    return result


def pick_coins(wallet, outpoints, from_address):
    """The wallet's spendable coins with these "txid:index" ids. Every one
    must exist and sit on `from_address`."""
    if not outpoints:
        raise InvalidAmountError("Select at least one coin")

    spendable = {
        coin.prevout.to_str(): coin
        for coin in wallet.get_spendable_coins(None)
    }
    chosen = []
    for outpoint in dict.fromkeys(o.strip() for o in outpoints):
        coin = spendable.get(outpoint)
        if coin is None:
            raise TransactionFailedError(
                f"Coin {outpoint[:12]}... is no longer available "
                "(already spent or frozen). Refresh the coin list."
            )
        if getattr(coin, "address", None) != from_address:
            raise TransactionFailedError(
                "A selected coin does not belong to the sending address"
            )
        chosen.append(coin)
    return chosen


# --------------------------------------------------
# Build + verify (shared by preview and send)
# --------------------------------------------------
def build_payment(
    wallet, send_manager, network, from_address, outpoints, recipients,
    send_max, fee_rate_sat_vb, rbf
):
    rate = send_manager.validate_fee_rate(fee_rate_sat_vb)
    checked = check_recipients(send_manager, recipients, send_max)
    coins = pick_coins(wallet, outpoints, from_address)

    outputs = [
        PartialTxOutput.from_address_and_value(
            address, "!" if satoshi is None else satoshi
        )
        for address, satoshi in checked
    ]

    try:
        tx = wallet.make_unsigned_transaction(
            coins=coins,
            outputs=outputs,
            fee_policy=send_manager.fee_policy_for(rate),
        )
    except NotEnoughFunds as exc:
        raise InsufficientBalanceError(
            "The selected coins are not enough for these amounts plus the "
            "network fee. Select more coins or send less."
        ) from exc

    if not rbf and hasattr(tx, "set_rbf"):
        tx.set_rbf(False)

    paid = _verify_payment(wallet, tx, coins, checked, network)
    return tx, rate, checked, paid


def _verify_payment(wallet, tx, coins, checked, network):
    """The tx spends only the picked coins and pays exactly the receivers
    (the rest goes back to the wallet as change). Returns
    {address: satoshi} actually paid to each receiver."""
    fee = tx.get_fee()
    if fee is None or fee < 0:
        raise TransactionFailedError("Unable to determine the network fee")

    picked = {coin.prevout.to_str() for coin in coins}
    for txin in tx.inputs():
        if txin.prevout.to_str() not in picked:
            raise TransactionFailedError(
                "Built transaction spends a coin that was not selected"
            )

    receivers = {address for address, _ in checked}
    paid = {address: 0 for address in receivers}
    for txout in tx.outputs():
        if txout.address in receivers:
            paid[txout.address] += int(txout.value)
        elif not txout.address or not wallet.is_mine(txout.address):
            raise TransactionFailedError(
                "Built transaction has an unexpected output"
            )

    for address, satoshi in checked:
        if satoshi is not None and paid[address] != satoshi:
            raise TransactionFailedError(
                "Built transaction does not match the requested amounts"
            )
        if paid[address] < DUST_LIMIT_SATOSHI:
            raise InvalidAmountError(
                "After the network fee, too little is left to send. "
                "Choose a lower fee or select more coins."
            )

    total_paid = sum(paid.values())
    if network == "mainnet":
        if fee > settings.MAINNET_MAX_FEE_SATOSHI:
            raise FeeTooHighError(
                f"Network fee {satoshi_to_btc_str(fee)} BTC is above the "
                f"safety limit of "
                f"{satoshi_to_btc_str(settings.MAINNET_MAX_FEE_SATOSHI)} BTC. "
                "Choose a lower fee rate."
            )
        if fee > total_paid:
            raise FeeTooHighError(
                "The network fee would be higher than the amount sent. "
                "Send a larger amount or choose a lower fee rate."
            )
    return paid


def check_fee_not_raised(tx, max_fee_satoshi):
    if max_fee_satoshi is not None and tx.get_fee() > max_fee_satoshi:
        raise FeeChangedError()


def verify_ownership(from_address, message, signature):
    """The user proved they control `from_address` by signing `message`.
    The message must name the address, so a signature made for something
    else cannot be reused."""
    message = message or ""
    signature = (signature or "").strip()
    if not signature:
        raise InvalidOwnershipSignatureError("Signature is required")
    if from_address not in message:
        raise InvalidOwnershipSignatureError(
            "The signed message must contain the sending address"
        )
    try:
        valid = message_signer.verify_message(from_address, message, signature)
    except WalletError:
        raise
    except Exception:
        valid = False
    if not valid:
        raise InvalidOwnershipSignatureError()


def describe(wallet, tx, owner_name, from_address, rate, checked, paid, network):
    fee = tx.get_fee()
    total_paid = sum(paid.values())
    details = BitcoinSendManager.describe_transaction(wallet, tx)
    return {
        "success": True,
        "network": network,
        "wallet_name": owner_name,  # Coinstep wallet that will sign
        "from_address": from_address,
        "recipients": [
            {
                "address": address,
                "amount_satoshi": paid[address],
                "amount_btc": satoshi_to_btc_str(paid[address]),
                "is_max": satoshi is None,
            }
            for address, satoshi in checked
        ],
        "fee_rate_sat_vb": str(rate),
        "estimated_fee_satoshi": fee,
        "estimated_fee_btc": satoshi_to_btc_str(fee),
        "amount_satoshi": total_paid,
        "amount_btc": satoshi_to_btc_str(total_paid),
        "total_satoshi": total_paid + fee,
        "total_btc": satoshi_to_btc_str(total_paid + fee),
        "inputs": details["inputs"],
        "outputs": details["outputs"],
    }
