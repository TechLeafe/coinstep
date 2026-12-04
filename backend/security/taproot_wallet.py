"""Taproot (BIP86, bc1p... / tb1p...) wallet on top of BDK (bdkpython).

Electrum has no Taproot wallets, so this one address type is handled by
BDK: address, sync (Esplora / Blockstream), balance, Schnorr signing and
broadcast. The other address types stay on Electrum.

Keys are never stored here: the caller builds a TaprootWallet from the
main wallet's seed on every request. The sqlite file only keeps BDK's sync
data (addresses, transactions).
"""

import hashlib
import hmac
from decimal import Decimal
from pathlib import Path
from threading import Lock, RLock

from electrum.bip32 import BIP32Node
from electrum.keystore import bip39_to_seed

from bdkpython import (
    Address,
    Amount,
    Descriptor,
    DescriptorSecretKey,
    EsploraClient,
    FeeRate,
    KeychainKind,
    Mnemonic,
    Network,
    NetworkKind,
    Persister,
    TxBuilder,
    Wallet,
)


# NEVER change: the Taproot address of every Electrum-seed user depends on
# it (coins sent to the old address would no longer show in the app).
TAPROOT_SEED_TAG = b"coinstep/taproot-bip39/v1"

ESPLORA_URLS = {
    "mainnet": "https://blockstream.info/api",
    "testnet": "https://blockstream.info/testnet/api",
}

# Full scan settings: unused addresses to check past the last used one,
# and parallel Esplora requests.
STOP_GAP = 20
PARALLEL_REQUESTS = 4

# 1 sat/vB = 250 sat per 1000 weight units
_SAT_KWU_PER_SAT_VB = 250


# One BDK wallet object at a time per sqlite file (create, sync, persist).
_db_locks_guard = Lock()
_db_locks = {}


def db_lock(db_path):
    """Re-entrant lock for one Taproot sqlite file."""
    key = str(Path(db_path).resolve()).lower()
    with _db_locks_guard:
        return _db_locks.setdefault(key, RLock())


def taproot_mnemonic(main_seed, main_seed_type, seed_extension=""):
    """(BIP39 words, passphrase) for the Taproot wallet.

    BIP39 user -> their own words: standard BIP86, so the same Taproot
    address also shows in Sparrow / BlueWallet with those words.
    Electrum SegWit user -> hidden BIP39 words derived from their seed
    (recoverable in Coinstep from the same Electrum seed).
    """
    if main_seed_type == "bip39":
        return main_seed, seed_extension or ""

    message = f"taproot\n{main_seed}\n{seed_extension or ''}".encode("utf-8")
    entropy = hmac.new(
        TAPROOT_SEED_TAG, message, hashlib.sha512
    ).digest()[:16]  # 128 bits -> 12 words
    return str(Mnemonic.from_entropy(entropy)), ""


def taproot_account_path(network):
    """BIP86 account path, the one Descriptor.new_bip86 uses."""
    return "m/86h/0h/0h" if network == "mainnet" else "m/86h/1h/0h"


def taproot_account_keys(mnemonic, passphrase, network):
    """(account xpub, account xprv) of the Taproot wallet.

    BIP86 has no own key prefix: xpub / xprv (tpub / tprv on testnet).
    SECURITY: the xprv can spend every Taproot coin. Never log it.
    """
    from electrum import constants

    net = (
        constants.BitcoinMainnet if network == "mainnet"
        else constants.BitcoinTestnet
    )
    node = _taproot_account_node(mnemonic, passphrase, network)
    return node.to_xpub(net=net), node.to_xprv(net=net)


def _taproot_account_node(mnemonic, passphrase, network):
    """Private BIP32 node of the BIP86 account (same keys as BDK's)."""
    seed = bip39_to_seed(mnemonic, passphrase=passphrase or "")
    return BIP32Node.from_rootseed(
        seed, xtype="standard"
    ).subkey_at_private_derivation(taproot_account_path(network))


class TaprootWallet:

    def __init__(self, mnemonic, passphrase, network, db_path):
        if network not in ESPLORA_URLS:
            raise ValueError("Invalid Bitcoin network")

        # Only for private_key_of() (message signing). Never log.
        self._mnemonic = mnemonic
        self._passphrase = passphrase or ""
        self.network = network
        self.bdk_network = (
            Network.BITCOIN if network == "mainnet" else Network.TESTNET
        )
        network_kind = (
            NetworkKind.MAIN if network == "mainnet" else NetworkKind.TEST
        )

        secret_key = DescriptorSecretKey(
            network_kind,
            Mnemonic.from_string(mnemonic),
            passphrase or None,
        )
        external = Descriptor.new_bip86(
            secret_key, KeychainKind.EXTERNAL, network_kind
        )
        internal = Descriptor.new_bip86(
            secret_key, KeychainKind.INTERNAL, network_kind
        )

        db_path = Path(db_path)
        self.db_path = db_path
        db_path.parent.mkdir(parents=True, exist_ok=True)
        is_new = not db_path.exists()
        self.persister = Persister.new_sqlite(str(db_path))

        if is_new:
            self.wallet = Wallet(
                external, internal, self.bdk_network, self.persister
            )
        else:
            self.wallet = Wallet.load(external, internal, self.persister)

        self.client = EsploraClient(ESPLORA_URLS[network])

    def address(self):
        """First receiving address that has not been used yet."""
        return self.address_and_index()[0]

    def address_and_index(self):
        info = self.wallet.next_unused_address(KeychainKind.EXTERNAL)
        self.wallet.persist(self.persister)
        return str(info.address), info.index

    def sync(self):
        """Fetch this wallet's transactions from Esplora (network call).

        First time: full scan (finds every used address). Later: quick sync
        of the addresses already handed out, which is much faster.
        """
        if self.wallet.latest_checkpoint().height == 0:
            request = self.wallet.start_full_scan().build()
            update = self.client.full_scan(
                request, STOP_GAP, PARALLEL_REQUESTS
            )
        else:
            request = self.wallet.start_sync_with_revealed_spks().build()
            update = self.client.sync(request, PARALLEL_REQUESTS)
        self.wallet.apply_update(update)
        self.wallet.persist(self.persister)

    def tip_height(self):
        return self.wallet.latest_checkpoint().height

    def address_of(self, script):
        """Address string of an output script ("" if it has none)."""
        try:
            return str(Address.from_script(script, self.bdk_network))
        except Exception:
            return ""

    def is_mine(self, script):
        return self.wallet.is_mine(script)

    def private_key_of(self, address):
        """32-byte BIP32 private key (before the Taproot tweak) of one of
        this wallet's addresses, or None if the address is not this
        wallet's. Only addresses the wallet has handed out are found.

        SECURITY: can spend that address's coins. Never log or return it.
        """
        try:
            script = self.parse_address(address).script_pubkey()
        except ValueError:
            return None
        found = self.wallet.derivation_of_spk(script)
        if found is None:
            return None
        change = 0 if found.keychain == KeychainKind.EXTERNAL else 1
        node = _taproot_account_node(
            self._mnemonic, self._passphrase, self.network
        ).subkey_at_private_derivation([change, found.index])
        return node.eckey.get_secret_bytes()

    def parse_address(self, address):
        """Address object, or ValueError if invalid / other network."""
        try:
            parsed = Address(address.strip(), self.bdk_network)
        except Exception as exc:
            raise ValueError(f"Invalid Bitcoin address for {self.network}") from exc
        if not parsed.is_valid_for_network(self.bdk_network):
            raise ValueError(f"Invalid Bitcoin address for {self.network}")
        return parsed

    def build_payment(
        self, to_address, amount_sat, fee_rate_sat_vb, send_max=False
    ):
        """Unsigned payment (PSBT). Call sync() first.

        send_max=True sends the whole balance minus the fee (amount_sat is
        ignored). BDK marks every input as replaceable (RBF).
        """
        recipient = self.parse_address(to_address)
        fee_rate = FeeRate.from_sat_per_kwu(
            max(1, int(Decimal(str(fee_rate_sat_vb)) * _SAT_KWU_PER_SAT_VB))
        )

        builder = TxBuilder().fee_rate(fee_rate)
        if send_max:
            builder = builder.drain_wallet().drain_to(
                recipient.script_pubkey()
            )
        else:
            builder = builder.add_recipient(
                recipient.script_pubkey(), Amount.from_sat(int(amount_sat))
            )

        return builder.finish(self.wallet)

    def describe_payment(self, psbt):
        """Inputs / outputs of a PSBT in the same shape as the Electrum
        Confirm Payment page (amounts in satoshi)."""
        tx = psbt.extract_tx_unchecked_fee_rate()
        txid = str(tx.compute_txid())
        psbt_inputs = psbt.input()

        inputs = []
        for index, txin in enumerate(tx.input()):
            utxo = (
                psbt_inputs[index].witness_utxo
                if index < len(psbt_inputs) else None
            )
            script = utxo.script_pubkey if utxo is not None else None
            inputs.append({
                "txid": str(txin.previous_output.txid),
                "index": txin.previous_output.vout,
                "amount_satoshi": utxo.value.to_sat() if utxo else 0,
                "address": self.address_of(script) if script else "",
                "is_mine": bool(script) and self.is_mine(script),
            })

        outputs = []
        for index, txout in enumerate(tx.output()):
            outputs.append({
                "txid": txid,
                "index": index,
                "amount_satoshi": txout.value.to_sat(),
                "address": self.address_of(txout.script_pubkey),
                "is_mine": self.is_mine(txout.script_pubkey),
            })

        return {"inputs": inputs, "outputs": outputs, "txid": txid}

    def sign_and_broadcast(self, psbt):
        """Sign (Schnorr) and broadcast. Returns the txid."""
        if not self.wallet.sign(psbt):
            raise ValueError("Taproot transaction could not be fully signed")

        transaction = psbt.extract_tx()
        self.client.broadcast(transaction)
        self.wallet.persist(self.persister)
        return str(transaction.compute_txid())

    def history(self):
        """Transactions, newest first, in satoshi."""
        tip = self.tip_height()
        items = []

        for canonical in self.wallet.transactions():
            tx = canonical.transaction
            sent_received = self.wallet.sent_and_received(tx)
            received = sent_received.received.to_sat()
            sent = sent_received.sent.to_sat()

            try:
                fee = self.wallet.calculate_fee(tx).to_sat()
            except Exception:
                fee = None  # incoming tx: fee of coins we did not own

            position = canonical.chain_position
            if position.is_confirmed():
                block_time = position.confirmation_block_time
                height = block_time.block_id.height
                timestamp = block_time.confirmation_time
                confirmations = max(tip - height + 1, 1)
            else:
                height = 0
                timestamp = getattr(position, "timestamp", None)
                confirmations = 0

            items.append({
                "txid": str(tx.compute_txid()),
                "height": height,
                "confirmations": confirmations,
                "timestamp": timestamp,
                "incoming": received > sent,
                "value_satoshi": received - sent,
                "fee_satoshi": fee,
            })

        items.sort(
            key=lambda item: (item["confirmations"] != 0, -(item["height"] or 0))
        )
        return items

    def balance(self):
        """Balance in satoshis. Call sync() first."""
        balance = self.wallet.balance()
        return {
            "confirmed_sat": balance.confirmed.to_sat(),
            "unconfirmed_sat": (
                balance.trusted_pending.to_sat()
                + balance.untrusted_pending.to_sat()
            ),
            "total_sat": balance.total.to_sat(),
        }

