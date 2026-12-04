"""Bitcoin message signing and verification.

Legacy and SegWit addresses: "Bitcoin Signed Message" format,
recoverable ECDSA signature (65 bytes, base64), as Electrum does.
Taproot addresses: BIP322 simple signature ("smp" + base64), see bip322.py.
Verify also accepts BIP322 signatures for Native SegWit (other wallets).

Not possible here: 2FA and other multisig / script addresses (no single
public key).

SECURITY: never log the password, message or keys.
"""

import base64
import binascii

from electrum import bitcoin
from electrum.util import InvalidPassword

from Backend.security import bip322
from Backend.exceptions.wallet_exceptions import (
    AddressNotInWalletError,
    AddressTypeNotSupportedError,
    InvalidAddressError,
    InvalidMessageError,
    InvalidPasswordError,
    WatchOnlyWalletError,
)


MAX_MESSAGE_LENGTH = 10_000
SIGNATURE_BYTES = 65


def require_signing_wallet(wallet):
    """Guard: only a wallet that holds private keys may sign.

    Fails closed: a wallet without any private key is refused.
    """
    if (
        wallet is None
        or wallet.is_watching_only()
        or not wallet.get_keystores()
        or all(k.is_watching_only() for k in wallet.get_keystores())
    ):
        raise WatchOnlyWalletError()


def check_message(message):
    """The message is signed exactly as given (never trimmed)."""
    if not isinstance(message, str) or not message.strip():
        raise InvalidMessageError("Message cannot be empty")
    if len(message) > MAX_MESSAGE_LENGTH:
        raise InvalidMessageError(
            f"Message is too long (max {MAX_MESSAGE_LENGTH} characters)"
        )
    try:
        message.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise InvalidMessageError("Message is not valid text") from exc


def check_address(address, network):
    """Normalised address of the active network, of a type that can sign."""
    address = address.strip()
    if address.startswith(("BC1", "TB1")) and address.isupper():
        address = address.lower()  # bech32 from a QR code

    if not bitcoin.is_address(address):
        raise InvalidAddressError(f"Invalid Bitcoin address for {network}")

    # Native SegWit and Taproot only; P2WSH (script / multisig) has no
    # single key. (A "3..." address may be nested SegWit or multisig: not
    # known from the address.)
    if bitcoin.is_segwit_address(address):
        script = bitcoin.address_to_script(address)
        if not (
            bip322.is_p2wpkh_script(script)
            or bip322.is_taproot_script(script)
        ):
            raise AddressTypeNotSupportedError()
    return address


def is_taproot_address(address):
    """`address`: already through check_address()."""
    return bip322.is_taproot_script(bitcoin.address_to_script(address))


def sign_message(wallet, address, message, password):
    """Base64 signature. `address`: already through check_address()."""
    require_signing_wallet(wallet)
    check_message(message)

    if not wallet.is_mine(address):
        raise AddressNotInWalletError()
    if wallet.get_txin_type(address) not in bitcoin.PUBKEYHASH_SCRIPT_TYPES:
        raise AddressTypeNotSupportedError()

    try:
        signature = wallet.sign_message(
            address=address,
            message=message,
            password=password,
            strip_inputs=False,
        )
    except InvalidPassword as exc:
        raise InvalidPasswordError() from exc

    return base64.b64encode(signature).decode("ascii")


def sign_taproot_message(taproot_wallet, address, message):
    """BIP322 signature for one of the Coinstep Taproot wallet's addresses.

    `taproot_wallet`: TaprootWallet from creator.taproot_session (password
    already checked). `address`: already through check_address().
    """
    check_message(message)
    private_key = taproot_wallet.private_key_of(address)
    if private_key is None:
        raise AddressNotInWalletError()
    return bip322.sign_taproot(private_key, address, message)


def verify_message(address, message, signature):
    """True / False. Needs no wallet, so it works for every wallet type.

    A signature that is not even well-formed is simply not valid (False),
    the same answer as a signature that does not match.
    """
    check_message(message)

    script = bitcoin.address_to_script(address)
    if bip322.is_taproot_script(script):
        return bip322.verify_simple(address, message, signature)
    # Native SegWit: BIP322 from other wallets, or Electrum's 65-byte format
    if bip322.is_p2wpkh_script(script) and not _looks_like_legacy(signature):
        return bip322.verify_simple(address, message, signature)

    try:
        raw = base64.b64decode(signature.strip(), validate=True)
    except (binascii.Error, ValueError):
        return False
    if len(raw) != SIGNATURE_BYTES:
        return False

    return bitcoin.verify_usermessage_with_address(
        address, raw, message.encode("utf-8")
    )


def _looks_like_legacy(signature):
    """65 bytes in base64 = the legacy format. A BIP322 P2WPKH witness is
    over 100 bytes, so the two cannot be mixed up."""
    try:
        raw = base64.b64decode(signature.strip(), validate=True)
    except (binascii.Error, ValueError):
        return False
    return len(raw) == SIGNATURE_BYTES
