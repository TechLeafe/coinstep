"""Bitcoin message signing and verification (mainnet and testnet).

    BIP137  1... / 3... / bc1q...  (m,n / 2 / tb1q on testnet): 65-byte
            compact signature, base64.
    BIP322  bc1p... / tb1p... (Taproot), and any other address type on
            request: "simple" (witness stack) or "full" (transaction).

BIP137 is btclib.bms. btclib has no BIP322 module, so it is built here on
btclib's transactions, signature hashes and script engine.

SECURITY: never log or return the private key.
"""

import base64

from btclib import b32, b58, bms
from btclib.b58 import prv_key_data_from_wif
from btclib.hashes import hash160, sha256
from btclib.network import NETWORKS
from btclib.script import sig_hash, taproot
from btclib.script.engine import verify_input
from btclib.script.engine.flags import ScriptFlag
from btclib.script.script import serialize as serialize_script
from btclib.script.script_pub_key import ScriptPubKey
from btclib.script.witness import Witness
from btclib.tx.out_point import OutPoint
from btclib.tx.tx import Tx
from btclib.tx.tx_in import TxIn
from btclib.tx.tx_out import TxOut
from ecc import dsa, ssa


BIP322_TAG = b"BIP0322-signed-message"

# Prefixes of the final BIP322. "pof" (proof of funds) needs the UTXO set,
# so it is not supported and never verifies.
SIMPLE_PREFIX = "smp"
FULL_PREFIX = "ful"
PROOF_OF_FUNDS_PREFIX = "pof"

BIP137_SIGNATURE_SIZE = 65
SIGHASH_DEFAULT = 0
SIGHASH_ALL = 1
OP_CODESEPARATOR = 0xAB
OP_RETURN_SCRIPT = b"\x6a"
TAPROOT_ANNEX = b"\x50"

# Every rule BIP322 asks for ("required" and "upgradeable" rules)
BIP322_FLAGS = ScriptFlag(0)
for _flag in ScriptFlag:
    BIP322_FLAGS |= _flag


# --------------------------------------------------
# Addresses and keys
# --------------------------------------------------
def _network(network):
    if network not in ("mainnet", "testnet"):
        raise ValueError("Network must be mainnet or testnet")
    return NETWORKS[network]


def _script_pub_key(address, network):
    """ScriptPubKey of an address; ValueError if it is invalid or belongs
    to the other network."""
    if not isinstance(address, str):
        raise ValueError("Address must be a string")
    return ScriptPubKey.from_address(address.strip(), _network(network))


def _message_bytes(message):
    # btclib reads a str as hex, so a message must always go in as bytes
    if not isinstance(message, str):
        raise ValueError("Message must be a string")
    return message.encode("utf-8")


def addresses_from_wif(private_key_wif, network="testnet"):
    """The four single-key addresses of a compressed private key."""
    _network(network)
    key = prv_key_data_from_wif(private_key_wif, network, compressed=True)
    output_key, _parity = taproot.output_pubkey(key.pub)
    return {
        "p2pkh": b58.p2pkh(key.pub),
        "p2sh-p2wpkh": b58.p2wpkh_p2sh(key.pub),
        "p2wpkh": b32.p2wpkh(key.pub),
        "p2tr": b32.p2tr(output_key, network),
    }


# --------------------------------------------------
# BIP322
# --------------------------------------------------
def bip322_message_hash(message):
    tag = sha256(BIP322_TAG)
    return sha256(tag + tag + _message_bytes(message))


def bip322_to_spend(message, script_pub_key):
    return Tx(
        version=0,
        lock_time=0,
        vin=[TxIn(
            OutPoint(b"\x00" * 32, 0xFFFFFFFF),
            b"\x00\x20" + bip322_message_hash(message),
            0,
        )],
        vout=[TxOut(0, script_pub_key)],
        check_validity=False,
    )


def bip322_to_sign(to_spend, witness=None, script_sig=b""):
    return Tx(
        version=0,
        lock_time=0,
        vin=[TxIn(OutPoint(to_spend.id, 0), script_sig, 0, witness)],
        vout=[TxOut(0, OP_RETURN_SCRIPT)],
        check_validity=False,
    )


def sign_bip322(
    private_key_wif, address, message, network="testnet",
    signature_format="simple"
):
    """BIP322 signature. "simple" works for bc1q / bc1p addresses; "full"
    for all four address types.

    Taproot: the key-path key without scripts (BIP86), like the app's
    Taproot addresses.
    """
    if signature_format not in ("simple", "full"):
        raise ValueError("Signature format must be simple or full")

    script_pub_key = _script_pub_key(address, network)
    key = prv_key_data_from_wif(private_key_wif, network)
    public_key = key.pub.sec
    address_type = script_pub_key.type

    to_spend = bip322_to_spend(message, script_pub_key)
    to_sign = bip322_to_sign(to_spend)
    p2pkh_script = b"\x76\xa9\x14" + hash160(public_key) + b"\x88\xac"
    p2wpkh_script = b"\x00\x14" + hash160(public_key)

    script_sig, stack = b"", []

    if address_type == "p2tr":
        output_key, _parity = taproot.output_pubkey(key.pub)
        if b"\x51\x20" + output_key == script_pub_key.script:
            digest = sig_hash.taproot(
                to_sign, 0, to_spend.vout, SIGHASH_DEFAULT, 0, b"", b""
            )
            signature = ssa.sign_(digest, taproot.output_prvkey(key.q))
            stack = [signature.serialize()]

    elif address_type == "p2pkh":
        if p2pkh_script == script_pub_key.script:
            digest = sig_hash.legacy(p2pkh_script, to_sign, 0, SIGHASH_ALL)
            script_sig = serialize_script(
                [_ecdsa_signature(digest, key.q), public_key]
            )

    elif address_type in ("p2wpkh", "p2sh") and key.compressed:
        expected = (
            p2wpkh_script if address_type == "p2wpkh"
            else b"\xa9\x14" + hash160(p2wpkh_script) + b"\x87"
        )
        if expected == script_pub_key.script:
            # Script code of a P2WPKH program: the P2PKH script of its key
            digest = sig_hash.segwit_v0(
                p2pkh_script, to_sign, 0, SIGHASH_ALL, 0
            )
            stack = [_ecdsa_signature(digest, key.q), public_key]
            if address_type == "p2sh":
                script_sig = serialize_script([p2wpkh_script])

    if not stack and not script_sig:
        raise ValueError("The private key does not belong to this address")

    witness = Witness(stack)
    if signature_format == "full":
        signed = bip322_to_sign(to_spend, witness, script_sig)
        return FULL_PREFIX + _b64encode(
            signed.serialize(bool(stack), check_validity=False)
        )

    if address_type not in ("p2wpkh", "p2tr"):
        raise ValueError(
            "BIP322 simple is only for native SegWit and Taproot "
            "addresses. Use the full format."
        )
    return SIMPLE_PREFIX + _b64encode(witness.serialize())


def verify_bip322(address, message, signature, network="testnet"):
    """True if a BIP322 simple / full signature is valid.

    A full signature may carry a time lock (as BIP322 allows); True then
    means "valid once that time is reached".
    """
    try:
        _assert_bip322(address, message, signature, network)
        return True
    except Exception:
        # Untrusted input: whatever cannot be read or checked is not valid
        return False


def _assert_bip322(address, message, signature, network):
    script_pub_key = _script_pub_key(address, network)
    to_spend = bip322_to_spend(message, script_pub_key)

    signature = signature.strip()
    prefix = signature[:3]

    if prefix == PROOF_OF_FUNDS_PREFIX:
        raise ValueError("BIP322 proof of funds is not supported")

    if prefix == FULL_PREFIX:
        data = _b64decode(signature[3:])
        to_sign = Tx.parse(data, check_validity=False)
        if to_sign.serialize(
            to_sign.is_segwit, check_validity=False
        ) != data:
            raise ValueError("Trailing data after the transaction")
        _assert_to_sign_fields(to_sign, to_spend)
    else:
        # No prefix: simple, as written before BIP322 was final
        if prefix == SIMPLE_PREFIX:
            signature = signature[3:]
        if script_pub_key.type not in ("p2wpkh", "p2wsh", "p2tr"):
            raise ValueError("BIP322 simple needs a native SegWit address")
        data = _b64decode(signature)
        witness = Witness.parse(data)
        if witness.serialize() != data:
            raise ValueError("Trailing data after the witness")
        to_sign = bip322_to_sign(to_spend, witness)

    is_taproot = script_pub_key.type == "p2tr"
    stack = to_sign.vin[0].script_witness.stack
    if is_taproot and len(stack) > 1 and stack[-1][:1] == TAPROOT_ANNEX:
        raise ValueError("The Taproot annex is not allowed")

    def refuse_codeseparator(_index, op_code, _executing, _stack, _altstack):
        if op_code == OP_CODESEPARATOR:
            raise ValueError("OP_CODESEPARATOR is not allowed")

    hash_types = []
    verify_input(
        to_spend.vout, to_sign, 0,
        flags=BIP322_FLAGS,
        hash_types=hash_types,
        step=refuse_codeseparator,
    )

    allowed = (
        (SIGHASH_DEFAULT, SIGHASH_ALL) if is_taproot else (SIGHASH_ALL,)
    )
    if any(hash_type not in allowed for hash_type in hash_types):
        raise ValueError("Signatures must use SIGHASH_ALL")


def _assert_to_sign_fields(to_sign, to_spend):
    if to_sign.version not in (0, 2):
        raise ValueError("Transaction version must be 0 or 2")
    if len(to_sign.vin) != 1 or len(to_sign.vout) != 1:
        raise ValueError("Exactly one input and one output are required")
    prev_out = to_sign.vin[0].prev_out
    if prev_out.tx_id != to_spend.id or prev_out.vout != 0:
        raise ValueError("Signature is for another message or address")
    output = to_sign.vout[0]
    if output.value != 0 or output.script_pub_key.script != OP_RETURN_SCRIPT:
        raise ValueError("Unexpected output")


def _ecdsa_signature(digest, private_key):
    return dsa.sign_(digest, private_key).serialize() + bytes([SIGHASH_ALL])


def _b64encode(data):
    return base64.b64encode(data).decode("ascii")


def _b64decode(text):
    data = base64.b64decode(text, validate=True)
    if _b64encode(data) != text:
        raise ValueError("Invalid base64")
    return data


# --------------------------------------------------
# Auto-detect
# --------------------------------------------------
def sign_bitcoin_message(
    private_key_wif, address, message, network="testnet"
):
    """BIP322 (simple) for Taproot, BIP137 for the other address types."""
    script_pub_key = _script_pub_key(address, network)

    if script_pub_key.type == "p2tr":
        return sign_bip322(private_key_wif, address, message, network)

    # btclib compares the address text: pass its canonical spelling
    key = prv_key_data_from_wif(private_key_wif, network)
    signature = bms.sign(
        _message_bytes(message), key, script_pub_key.address
    )
    return signature.b64encode()


def verify_bitcoin_message(address, message, signature, network="testnet"):
    """True / False. Detects BIP137 (65 bytes) or BIP322 by itself."""
    try:
        signature = signature.strip()
        # bms does not check the network of the address: done here
        script_pub_key = _script_pub_key(address, network)

        if (
            not signature.startswith(
                (SIMPLE_PREFIX, FULL_PREFIX, PROOF_OF_FUNDS_PREFIX)
            )
            and len(_b64decode(signature)) == BIP137_SIGNATURE_SIZE
        ):
            return bms.verify(
                _message_bytes(message), script_pub_key.address, signature
            )
    except Exception:
        return False

    return verify_bip322(address, message, signature, network)
