"""BIP322 "simple" message signatures (generic signed message format).

https://github.com/bitcoin/bips/blob/master/bip-0322.mediawiki

Used for Taproot (P2TR key path, BIP86), which the legacy "Bitcoin
Signed Message" format cannot cover. Verification also accepts BIP322
signatures for Native SegWit (P2WPKH) made by other wallets.

A BIP322 signature is the witness of a virtual transaction (to_sign)
spending a virtual output (to_spend) that commits to the message. The
crypto (BIP340 Schnorr, ECDSA, Taproot tweak) is Electrum's; this file
only builds those two transactions and their signature hashes.

SECURITY: private keys are only held in memory while signing. Never log.
"""

import base64
import binascii
import hashlib

from electrum import bitcoin
from electrum.crypto import hash_160, sha256d
from electrum_ecc import ECPrivkey, ECPubkey
from electrum_ecc.ecdsa_sigformat import ecdsa_sig64_from_der_sig
from electrum_ecc.util import bip340_tagged_hash


MESSAGE_TAG = b"BIP0322-signed-message"
SIMPLE_PREFIX = "smp"
OTHER_PREFIXES = ("ful", "pof")  # full / proof of funds: not supported

SIGHASH_DEFAULT = 0x00  # Taproot only
SIGHASH_ALL = 0x01

_OP_RETURN_SCRIPT = b"\x6a"


# --------------------------------------------------------------- helpers
def _sha256(data):
    return hashlib.sha256(data).digest()


def _u32(value):
    return value.to_bytes(4, "little")


def _u64(value):
    return value.to_bytes(8, "little")


def _script(script):
    return bitcoin.var_int(len(script)) + script


def message_hash(message):
    """BIP340 tagged hash of the message bytes (UTF-8, as-is)."""
    return bip340_tagged_hash(MESSAGE_TAG, message.encode("utf-8"))


def _to_spend_serialized(message, script_pubkey):
    script_sig = b"\x00\x20" + message_hash(message)  # OP_0 PUSH32[hash]
    return (
        _u32(0)                                  # nVersion
        + b"\x01"                                # one input
        + b"\x00" * 32 + b"\xff\xff\xff\xff"     # prevout 000..000:FFFFFFFF
        + _script(script_sig)
        + _u32(0)                                # nSequence
        + b"\x01"                                # one output
        + _u64(0) + _script(script_pubkey)       # value 0, challenge
        + _u32(0)                                # nLockTime
    )


def to_spend_txid(message, script_pubkey):
    """txid in internal byte order (reverse it to display)."""
    return sha256d(_to_spend_serialized(message, script_pubkey))


def _to_sign_parts(message, script_pubkey):
    """Pieces of to_sign (version 0, locktime 0, sequence 0, one
    OP_RETURN output of value 0) that the signature hashes need."""
    prevout = to_spend_txid(message, script_pubkey) + _u32(0)
    sequence = _u32(0)
    outputs = _u64(0) + _script(_OP_RETURN_SCRIPT)
    return prevout, sequence, outputs


def to_sign_txid(message, script_pubkey):
    prevout, sequence, outputs = _to_sign_parts(message, script_pubkey)
    return sha256d(
        _u32(0) + b"\x01" + prevout + _script(b"") + sequence
        + b"\x01" + outputs + _u32(0)
    )


def _taproot_sighash(message, script_pubkey, hash_type):
    """BIP341 key-path signature hash of to_sign's only input."""
    prevout, sequence, outputs = _to_sign_parts(message, script_pubkey)
    sig_msg = (
        bytes([hash_type])
        + _u32(0) + _u32(0)                      # nVersion, nLockTime
        + _sha256(prevout)                       # sha_prevouts
        + _sha256(_u64(0))                       # sha_amounts
        + _sha256(_script(script_pubkey))        # sha_scriptpubkeys
        + _sha256(sequence)                      # sha_sequences
        + _sha256(outputs)                       # sha_outputs
        + b"\x00"                                # spend_type: key path
        + _u32(0)                                # input index
    )
    return bip340_tagged_hash(b"TapSighash", b"\x00" + sig_msg)


def _p2wpkh_sighash(message, script_pubkey, pubkey_hash):
    """BIP143 SIGHASH_ALL signature hash of to_sign's only input."""
    prevout, sequence, outputs = _to_sign_parts(message, script_pubkey)
    script_code = b"\x76\xa9\x14" + pubkey_hash + b"\x88\xac"
    return sha256d(
        _u32(0)                                  # nVersion
        + sha256d(prevout) + sha256d(sequence)
        + prevout + _script(script_code) + _u64(0) + sequence
        + sha256d(outputs)
        + _u32(0)                                # nLockTime
        + _u32(SIGHASH_ALL)
    )


def _encode_witness(items):
    return bitcoin.var_int(len(items)) + b"".join(
        bitcoin.witness_push(item) for item in items
    )


def _read_var_int(data, pos):
    first = data[pos]
    if first < 0xfd:
        return first, pos + 1
    size = {0xfd: 2, 0xfe: 4, 0xff: 8}[first]
    end = pos + 1 + size
    if end > len(data):
        raise ValueError("truncated")
    return int.from_bytes(data[pos + 1:end], "little"), end


def _decode_witness(data):
    count, pos = _read_var_int(data, 0)
    items = []
    for _ in range(count):
        length, pos = _read_var_int(data, pos)
        if pos + length > len(data):
            raise ValueError("truncated")
        items.append(data[pos:pos + length])
        pos += length
    if pos != len(data):
        raise ValueError("trailing bytes")
    return items


def decode_simple_signature(signature):
    """Witness items of a simple signature, or None if it is not one.

    Accepts the "smp" prefix and, for signatures made before the prefix
    was added to the BIP, no prefix at all.
    """
    text = signature.strip()
    if text.startswith(OTHER_PREFIXES):
        return None
    if text.startswith(SIMPLE_PREFIX):
        text = text[len(SIMPLE_PREFIX):]
    text += "=" * (-len(text) % 4)  # some signers drop the padding
    try:
        raw = base64.b64decode(text, validate=True)
        items = _decode_witness(raw)
    except (binascii.Error, ValueError, IndexError, KeyError):
        return None
    return items or None


def unprefixed(signature):
    """The same simple signature without the "smp" prefix, for tools made
    before the prefix was added to the BIP (they base64-decode it as is)."""
    if signature.startswith(SIMPLE_PREFIX):
        return signature[len(SIMPLE_PREFIX):]
    return signature


# ------------------------------------------------------------ Taproot
def is_taproot_script(script_pubkey):
    return (
        len(script_pubkey) == 34
        and script_pubkey[0] == 0x51 and script_pubkey[1] == 0x20
    )


def is_p2wpkh_script(script_pubkey):
    return (
        len(script_pubkey) == 22
        and script_pubkey[0] == 0x00 and script_pubkey[1] == 0x14
    )


def taproot_output_privkey(internal_privkey):
    """BIP86 key-path private key: internal key tweaked with no scripts."""
    return bitcoin.taproot_tweak_seckey(internal_privkey, b"")


def sign_taproot(internal_privkey, address, message):
    """BIP322 simple signature ("smp" + base64) for a BIP86 address.

    internal_privkey: the address's 32-byte BIP32 private key (before
    the Taproot tweak). Refuses to sign if it does not match the address.
    """
    script_pubkey = bitcoin.address_to_script(address)
    if not is_taproot_script(script_pubkey):
        raise ValueError("Not a Taproot address")

    key = ECPrivkey(taproot_output_privkey(internal_privkey))
    if key.get_public_key_bytes(compressed=True)[1:] != script_pubkey[2:]:
        raise ValueError("Private key does not match the address")

    sighash = _taproot_sighash(message, script_pubkey, SIGHASH_DEFAULT)
    sig64 = key.schnorr_sign(sighash)
    witness = _encode_witness([sig64])
    return SIMPLE_PREFIX + base64.b64encode(witness).decode("ascii")


def _verify_taproot(items, message, script_pubkey):
    if len(items) != 1:
        return False
    sig = items[0]
    if len(sig) == 64:
        hash_type = SIGHASH_DEFAULT
    elif len(sig) == 65 and sig[64] == SIGHASH_ALL:
        hash_type = SIGHASH_ALL
    else:
        return False
    try:
        output_key = ECPubkey(b"\x02" + script_pubkey[2:])
    except Exception:
        return False
    sighash = _taproot_sighash(message, script_pubkey, hash_type)
    return output_key.schnorr_verify(sig[:64], sighash)


def _verify_p2wpkh(items, message, script_pubkey):
    if len(items) != 2:
        return False
    der_sig, pubkey_bytes = items
    if not der_sig or der_sig[-1] != SIGHASH_ALL or len(pubkey_bytes) != 33:
        return False
    if hash_160(pubkey_bytes) != script_pubkey[2:]:
        return False
    try:
        pubkey = ECPubkey(pubkey_bytes)
        sig64 = ecdsa_sig64_from_der_sig(der_sig[:-1])
    except Exception:
        return False
    sighash = _p2wpkh_sighash(message, script_pubkey, script_pubkey[2:])
    return pubkey.ecdsa_verify(sig64, sighash, enforce_low_s=True)


def verify_simple(address, message, signature):
    """True only for a valid BIP322 simple signature of a P2TR (key path)
    or P2WPKH address. Anything else (other scripts, full / proof of funds
    signatures, garbage) is False."""
    try:
        script_pubkey = bitcoin.address_to_script(address)
    except Exception:
        return False
    items = decode_simple_signature(signature)
    if items is None:
        return False
    if is_taproot_script(script_pubkey):
        return _verify_taproot(items, message, script_pubkey)
    if is_p2wpkh_script(script_pubkey):
        return _verify_p2wpkh(items, message, script_pubkey)
    return False
