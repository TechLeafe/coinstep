import asyncio
import time
from concurrent.futures import TimeoutError as FutureTimeoutError
from decimal import Decimal, InvalidOperation

from electrum.fee_policy import FeePolicy
from electrum import constants
from electrum.bitcoin import is_address
from electrum.transaction import PartialTxOutput
from electrum.util import InvalidPassword, NotEnoughFunds

from Backend import settings
from Backend.exceptions.wallet_exceptions import (
    InsufficientBalanceError,
    InvalidAddressError,
    InvalidPasswordError,
    TransactionFailedError,
    WalletError,
)


SATOSHI_PER_BTC = Decimal("100000000")

# Outputs below this are rejected by Bitcoin nodes (P2PKH dust limit,
# the strictest one, so it is safe for every address type)
DUST_LIMIT_SATOSHI = 546

# Fee rate limits accepted from the app (sat/vB)
MIN_FEE_RATE_SAT_VB = Decimal("0.1")
MAX_FEE_RATE_SAT_VB = Decimal("1000")
DEFAULT_FEE_RATE_SAT_VB = Decimal("5")

# How long to wait for the wallet to sync / the broadcast to finish
SYNC_TIMEOUT_SECONDS = 30
BROADCAST_TIMEOUT_SECONDS = 30


class WalletSyncingError(WalletError):
    def __init__(
        self,
        message="Wallet is still syncing with the Bitcoin network. "
        "Please try again in a moment."
    ):
        super().__init__(message, "WALLET_SYNCING")


class InvalidFeeRateError(WalletError):
    def __init__(self, message="Invalid fee rate"):
        super().__init__(message, "INVALID_FEE_RATE")


class FeeChangedError(WalletError):
    def __init__(
        self,
        message="The network fee changed since you confirmed it. "
        "Please review the payment again."
    ):
        super().__init__(message, "FEE_CHANGED")


class FeeTooHighError(WalletError):
    def __init__(self, message="Network fee is too high"):
        super().__init__(message, "FEE_TOO_HIGH")


class InvalidAmountError(WalletError):
    def __init__(self, message="Invalid amount"):
        super().__init__(message, "INVALID_AMOUNT")


class SendInProgressError(WalletError):
    def __init__(
        self,
        message="Another payment from this wallet is being processed. "
        "Please wait for it to finish."
    ):
        super().__init__(message, "SEND_IN_PROGRESS")


def satoshi_to_btc_str(satoshi):
    """1500 -> '0.00001500' (string, so no float rounding)."""
    return f"{(Decimal(int(satoshi)) / SATOSHI_PER_BTC):.8f}"


class BitcoinSendManager:

    def __init__(self, network="testnet"):

        if network not in ("testnet", "mainnet"):
            raise ValueError("Invalid Bitcoin network")

        self.network = network

        self.net = (
            constants.BitcoinTestnet
            if network == "testnet"
            else constants.BitcoinMainnet
        )

    # --------------------------------------------------
    # Wallet checks
    # --------------------------------------------------
    @staticmethod
    def check_password(wallet, password):
        """Electrum's daemon can return an already-loaded wallet without
        checking the password, so always check it explicitly."""
        try:
            wallet.check_password(password)
        except InvalidPassword as exc:
            raise InvalidPasswordError() from exc

    @staticmethod
    def wait_until_synced(wallet, timeout=SYNC_TIMEOUT_SECONDS):
        """A freshly opened wallet shows 0 balance until it has synced."""
        if wallet.network is None:
            raise TransactionFailedError(
                "Not connected to the Bitcoin network"
            )

        deadline = time.monotonic() + timeout

        while not wallet.is_up_to_date():
            if time.monotonic() > deadline:
                raise WalletSyncingError()
            time.sleep(0.5)

    # --------------------------------------------------
    # Validation
    # --------------------------------------------------
    def validate_address(self, address):

        if not isinstance(address, str):
            raise InvalidAddressError("Receiver address must be a string")

        address = address.strip()

        if not address:
            raise InvalidAddressError("Receiver address cannot be empty")

        if not is_address(address, net=self.net):
            raise InvalidAddressError(
                f"Invalid Bitcoin address for {self.network}"
            )

        return True

    def convert_satoshi_to_btc(self, satoshi):

        return Decimal(satoshi) / SATOSHI_PER_BTC

    def validate_amount(self, amount, balance):

        try:
            amount = Decimal(str(amount))
            balance = Decimal(str(balance))

        except (InvalidOperation, ValueError):
            raise ValueError("Invalid BTC amount")

        if not amount.is_finite() or not balance.is_finite():
            raise ValueError("Invalid BTC amount")

        if amount <= 0:
            raise ValueError("Amount must be greater than zero")

        if amount.as_tuple().exponent < -8:
            raise ValueError("BTC supports maximum 8 decimal places")

        if amount > balance:
            raise InsufficientBalanceError("Insufficient Bitcoin balance")

        return amount

    @staticmethod
    def validate_fee_rate(fee_rate_sat_vb):
        """None -> default rate. Returns the rate in sat/vB as Decimal."""
        if fee_rate_sat_vb is None:
            return DEFAULT_FEE_RATE_SAT_VB

        try:
            rate = Decimal(str(fee_rate_sat_vb))
        except (InvalidOperation, ValueError) as exc:
            raise InvalidFeeRateError() from exc

        if not rate.is_finite() or rate < MIN_FEE_RATE_SAT_VB:
            raise InvalidFeeRateError(
                f"Fee rate must be at least {MIN_FEE_RATE_SAT_VB} sat/vB"
            )

        if rate > MAX_FEE_RATE_SAT_VB:
            raise InvalidFeeRateError(
                f"Fee rate must be at most {MAX_FEE_RATE_SAT_VB} sat/vB"
            )

        return rate

    @staticmethod
    def fee_policy_for(rate_sat_vb):
        """Electrum fee rates are in sat per kilo-vbyte (1 sat/vB = 1000)."""
        sat_per_kvb = int((rate_sat_vb * 1000).to_integral_value())
        return FeePolicy(f"feerate:{sat_per_kvb}")

    def validate_transaction(
        self,
        wallet,
        receiver_address,
        amount
    ):

        self.validate_address(receiver_address)

        confirmed, unconfirmed, unmatured = wallet.get_balance()

        balance_satoshi = confirmed + unconfirmed

        balance_btc = self.convert_satoshi_to_btc(
            balance_satoshi
        )

        validated_amount = self.validate_amount(
            amount,
            balance_btc
        )

        return {
            "receiver_address": receiver_address.strip(),
            "amount": validated_amount,
            "balance": balance_btc
        }

    # --------------------------------------------------
    # Build unsigned transaction
    # --------------------------------------------------
    def create_transaction(
        self,
        wallet,
        receiver_address,
        amount,
        fee_rate_sat_vb=None,
        rbf=True,
        send_max=False
    ):

        rate = self.validate_fee_rate(fee_rate_sat_vb)

        if send_max:
            # "MAX": send the whole spendable balance minus the fee.
            # Electrum uses "!" as the amount for this.
            self.validate_address(receiver_address)
            confirmed, unconfirmed, _unmatured = wallet.get_balance()
            if confirmed + unconfirmed <= 0:
                raise InsufficientBalanceError("Insufficient Bitcoin balance")
            receiver = receiver_address.strip()
            output_value = "!"
        else:
            validated = self.validate_transaction(
                wallet,
                receiver_address,
                amount
            )
            receiver = validated["receiver_address"]
            output_value = int(validated["amount"] * SATOSHI_PER_BTC)

        outputs = [
            PartialTxOutput.from_address_and_value(
                receiver,
                output_value
            )
        ]

        coins = wallet.get_spendable_coins(None)

        try:
            transaction = wallet.make_unsigned_transaction(
                coins=coins,
                outputs=outputs,
                fee_policy=self.fee_policy_for(rate)
            )
        except NotEnoughFunds as exc:
            raise InsufficientBalanceError(
                "Not enough balance to pay the amount plus the network fee"
            ) from exc

        # Electrum signals RBF by default. Turn it off only when asked.
        if not rbf and hasattr(transaction, "set_rbf"):
            transaction.set_rbf(False)

        return transaction

    # --------------------------------------------------
    # Safety checks on the built transaction (before signing)
    # --------------------------------------------------
    def verify_transaction(
        self,
        wallet,
        transaction,
        receiver_address,
        amount=None,
        send_max=False
    ):
        """Checks the transaction that is about to be signed really is the
        payment the user asked for. Extra strict on mainnet (real BTC).

        Raises a WalletError explaining what is wrong.
        """
        receiver = receiver_address.strip()
        fee_satoshi = transaction.get_fee()

        if fee_satoshi is None or fee_satoshi < 0:
            raise TransactionFailedError("Unable to determine the network fee")

        receiver_satoshi = self.receiver_amount_satoshi(transaction, receiver)

        if receiver_satoshi < DUST_LIMIT_SATOSHI:
            raise InvalidAmountError(
                f"Amount is too small to send. The minimum is "
                f"{satoshi_to_btc_str(DUST_LIMIT_SATOSHI)} BTC "
                f"({DUST_LIMIT_SATOSHI} sat)"
            )

        if not send_max and amount is not None:
            expected = int(Decimal(str(amount)) * SATOSHI_PER_BTC)
            if receiver_satoshi != expected:
                raise TransactionFailedError(
                    "Built transaction does not match the requested amount"
                )

        # Every output that is not the receiver must be our own change.
        for txout in transaction.outputs():
            if txout.address == receiver:
                continue
            if not txout.address or not wallet.is_mine(txout.address):
                raise TransactionFailedError(
                    "Built transaction has an unexpected output"
                )

        # Every input must be our own coin.
        for txin in transaction.inputs():
            address = getattr(txin, "address", None)
            if not address or not wallet.is_mine(address):
                raise TransactionFailedError(
                    "Built transaction spends a coin of another wallet"
                )

        if self.network == "mainnet":
            if fee_satoshi > settings.MAINNET_MAX_FEE_SATOSHI:
                raise FeeTooHighError(
                    f"Network fee {satoshi_to_btc_str(fee_satoshi)} BTC is "
                    f"above the safety limit of "
                    f"{satoshi_to_btc_str(settings.MAINNET_MAX_FEE_SATOSHI)} "
                    "BTC. Choose a lower fee rate."
                )
            if fee_satoshi > receiver_satoshi:
                raise FeeTooHighError(
                    "The network fee would be higher than the amount sent. "
                    "Send a larger amount or choose a lower fee rate."
                )

        return {
            "fee_satoshi": fee_satoshi,
            "receiver_satoshi": receiver_satoshi,
        }

    @staticmethod
    def receiver_amount_satoshi(transaction, receiver_address):
        """Amount that really goes to the receiver (needed for MAX)."""
        receiver = receiver_address.strip()
        return sum(
            int(txout.value)
            for txout in transaction.outputs()
            if txout.address == receiver
        )

    # --------------------------------------------------
    # Inputs / outputs for the Confirm Payment page
    # --------------------------------------------------
    @staticmethod
    def describe_transaction(wallet, transaction):

        unsigned_txid = None
        try:
            unsigned_txid = transaction.txid()
        except Exception:
            unsigned_txid = None

        inputs = []
        for txin in transaction.inputs():
            address = getattr(txin, "address", None) or ""
            value = txin.value_sats()
            inputs.append({
                "txid": txin.prevout.txid.hex(),
                "index": txin.prevout.out_idx,
                "amount_satoshi": int(value or 0),
                "amount_btc": satoshi_to_btc_str(value or 0),
                "address": address,
                "is_mine": bool(address) and wallet.is_mine(address),
            })

        outputs = []
        for index, txout in enumerate(transaction.outputs()):
            address = txout.address or ""
            outputs.append({
                "txid": unsigned_txid or "",
                "index": index,
                "amount_satoshi": int(txout.value),
                "amount_btc": satoshi_to_btc_str(txout.value),
                "address": address,
                "is_mine": bool(address) and wallet.is_mine(address),
            })

        return {"inputs": inputs, "outputs": outputs}

    # --------------------------------------------------
    # Sign and broadcast
    # --------------------------------------------------
    def sign_and_broadcast(
        self,
        wallet,
        transaction,
        password,
        electrum_loop
    ):
        """Must be called from a worker thread (not the Electrum loop)."""

        try:
            wallet.sign_transaction(
                transaction,
                password
            )
        except InvalidPassword as exc:
            raise InvalidPasswordError() from exc

        if not transaction.is_complete():
            raise TransactionFailedError("Transaction signing failed")

        txid = transaction.txid()

        if wallet.network is None:
            raise TransactionFailedError(
                "Not connected to the Bitcoin network"
            )

        # The Electrum network runs on its own event loop (another thread).
        # Its coroutines must run on that loop, not on FastAPI's loop.
        future = asyncio.run_coroutine_threadsafe(
            wallet.network.broadcast_transaction(transaction),
            electrum_loop
        )

        try:
            future.result(timeout=BROADCAST_TIMEOUT_SECONDS)
        except FutureTimeoutError as exc:
            future.cancel()
            raise TransactionFailedError(
                "Broadcast timed out. Check the transaction in a block "
                "explorer before trying again."
            ) from exc
        except Exception as exc:
            message = (
                exc.get_message_for_gui()
                if hasattr(exc, "get_message_for_gui")
                else str(exc)
            )
            raise TransactionFailedError(
                f"Broadcast failed: {message}"
            ) from exc

        # Record it in the wallet right away (like Electrum's own apps do),
        # so the next payment cannot pick the same coins before the server
        # reports the transaction back.
        try:
            wallet.adb.add_transaction(transaction)
            wallet.save_db()
        except Exception:
            pass  # already broadcast; the wallet learns it on the next sync

        return txid
