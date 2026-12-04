"""Watch-only send with a PSBT (Partially Signed Bitcoin Transaction).

    1. create_psbt     unsigned transaction from the picked coins of a
                       watched address (no keys needed)
    2. (outside)       the user signs it in the wallet that holds the key
                       (or Coinstep signs it, see sign_with_wallet)
    3. verify_signed   the signed transaction is exactly the one we built,
                       and every input carries a valid signature from the
                       key of the watched address
    4. broadcast       verify again, then send it to the Bitcoin network

Supported sending address types: Native SegWit (bc1q.. / P2WPKH), Nested
SegWit (3.. / P2SH-P2WPKH), Legacy (1.. / P2PKH), Taproot (bc1p.. / P2TR
key path). Multisig / script addresses are refused.
"""

import base64
import math

import requests
from electrum import bitcoin
from electrum.bitcoin import bip340_tagged_hash
from electrum.descriptor import get_singlesig_descriptor_from_legacy_leaf
from electrum.transaction import (
    PartialTransaction,
    PartialTxInput,
    PartialTxOutput,
    Sighash,
    Transaction,
    TxOutpoint,
    construct_witness,
    script_GetOp,
    tx_from_any,
)
from electrum_ecc import ECPubkey

from Backend import settings
from Backend.blockchain.bitcoin.send_manager import (
    DUST_LIMIT_SATOSHI,
    BitcoinSendManager,
    FeeTooHighError,
    InvalidAmountError,
    satoshi_to_btc_str,
)
from Backend.exceptions.wallet_exceptions import (
    InsufficientBalanceError,
    TransactionFailedError,
    WalletError,
)
from Backend.explorers.blockstream import BlockstreamClient
from Backend.utxo import coin_send

RBF_SEQUENCE = 0xFFFFFFFD
FINAL_SEQUENCE = 0xFFFFFFFE  # no RBF, locktime still active

# vbytes per input / output, by script type
INPUT_VBYTES = {"p2wpkh": 68, "p2sh": 91, "p2pkh": 148, "p2tr": 57.5}
OUTPUT_VBYTES = {"p2wpkh": 31, "p2sh": 32, "p2pkh": 34, "p2tr": 43, "p2wsh": 43}
SEGWIT_OVERHEAD, LEGACY_OVERHEAD = 10.5, 10


class InvalidSignedTransactionError(WalletError):
    def __init__(self, message):
        super().__init__(message, "INVALID_SIGNATURE")


class InvalidPsbtError(WalletError):
    def __init__(self, message):
        super().__init__(message, "INVALID_PSBT")


class AlreadySignedError(WalletError):
    def __init__(self):
        super().__init__(
            "This transaction is already signed. Verify or broadcast it "
            "instead of signing again.",
            "ALREADY_SIGNED",
        )


# --------------------------------------------------
# Script types
# --------------------------------------------------
def script_type(script):
    """'p2wpkh' | 'p2wsh' | 'p2tr' | 'p2pkh' | 'p2sh' | None"""
    if len(script) == 22 and script[:2] == b"\x00\x14":
        return "p2wpkh"
    if len(script) == 34 and script[:2] == b"\x00\x20":
        return "p2wsh"
    if len(script) == 34 and script[:2] == b"\x51\x20":
        return "p2tr"
    if len(script) == 25 and script[:3] == b"\x76\xa9\x14" and script[-2:] == b"\x88\xac":
        return "p2pkh"
    if len(script) == 23 and script[:2] == b"\xa9\x14" and script[-1:] == b"\x87":
        return "p2sh"
    return None


def _address_type(address):
    return script_type(bitcoin.address_to_script(address))


# --------------------------------------------------
# 1. Unsigned PSBT
# --------------------------------------------------
def _load_coins(client, outpoints, from_address):
    """PartialTxInputs (with the full previous transaction attached, as
    signers need it) for "txid:index" ids. Each coin must be unspent and
    sit on from_address."""
    inputs, total = [], 0
    for outpoint in dict.fromkeys(o.strip() for o in outpoints):
        try:
            prevout = TxOutpoint.from_str(outpoint)
        except Exception as exc:
            raise TransactionFailedError(f"Invalid coin id {outpoint[:20]}") from exc
        txid, index = prevout.txid.hex(), prevout.out_idx

        prev_tx = Transaction(client._get(f"tx/{txid}/hex").strip())
        outputs = prev_tx.outputs()
        if index >= len(outputs) or outputs[index].address != from_address:
            raise TransactionFailedError(
                "A selected coin does not belong to the sending address"
            )
        spent = client._get(f"tx/{txid}/outspend/{index}")
        if isinstance(spent, dict) and spent.get("spent"):
            raise TransactionFailedError(
                f"Coin {txid[:12]}... is already spent. Refresh the coin list."
            )

        txin = PartialTxInput(prevout=prevout)
        txin.utxo = prev_tx
        txin.witness_utxo = outputs[index]
        inputs.append(txin)
        total += int(outputs[index].value)
    return inputs, total


def _vsize(input_type, n_inputs, output_types):
    overhead = LEGACY_OVERHEAD if input_type == "p2pkh" else SEGWIT_OVERHEAD
    size = overhead + n_inputs * INPUT_VBYTES[input_type]
    size += sum(OUTPUT_VBYTES.get(t, 43) for t in output_types)
    return math.ceil(size)


def create_psbt(
    network, from_address, outpoints, recipients, send_max,
    fee_rate_sat_vb, rbf
):
    send_manager = BitcoinSendManager(network=network)
    rate = send_manager.validate_fee_rate(fee_rate_sat_vb)

    from_address = (from_address or "").strip()
    send_manager.validate_address(from_address)
    input_type = _address_type(from_address)
    if input_type not in INPUT_VBYTES:
        raise WalletError(
            "Sending from this address type (multisig / script) is not supported",
            "INVALID_ADDRESS_TYPE",
        )

    checked = coin_send.check_recipients(send_manager, recipients, send_max)
    if not outpoints:
        raise InvalidAmountError("Select at least one coin")

    client = BlockstreamClient(network=network)
    try:
        inputs, total_in = _load_coins(client, outpoints, from_address)
    finally:
        client.close()

    receiver_types = [_address_type(a) for a, _ in checked]
    fixed = sum(s for _, s in checked if s is not None)

    def fee_for(output_types):
        return math.ceil(_vsize(input_type, len(inputs), output_types) * rate)

    if send_max:
        fee = fee_for(receiver_types)
        rest = total_in - fixed - fee
        if rest < DUST_LIMIT_SATOSHI:
            raise InsufficientBalanceError(
                "After the other amounts and the network fee, too little is "
                "left for the MAX receiver. Select more coins or send less."
            )
        paid = [(a, rest if s is None else s) for a, s in checked]
        change = 0
    else:
        paid = list(checked)
        fee = fee_for(receiver_types + [input_type])  # with change
        change = total_in - fixed - fee
        if change < DUST_LIMIT_SATOSHI:
            # No change output: the small rest goes to the fee
            fee = total_in - fixed
            if fee < fee_for(receiver_types):
                raise InsufficientBalanceError(
                    "The selected coins are not enough for these amounts plus "
                    "the network fee. Select more coins or send less."
                )
            change = 0

    total_paid = sum(s for _, s in paid)
    if network == "mainnet":
        if fee > settings.MAINNET_MAX_FEE_SATOSHI:
            raise FeeTooHighError(
                f"Network fee {satoshi_to_btc_str(fee)} BTC is above the "
                f"safety limit of "
                f"{satoshi_to_btc_str(settings.MAINNET_MAX_FEE_SATOSHI)} BTC."
            )
        if fee > total_paid:
            raise FeeTooHighError(
                "The network fee would be higher than the amount sent. "
                "Send a larger amount or choose a lower fee rate."
            )

    outputs = [PartialTxOutput.from_address_and_value(a, s) for a, s in paid]
    if change:
        # Change goes back to the watched address
        outputs.append(PartialTxOutput.from_address_and_value(from_address, change))

    for txin in inputs:
        txin.nsequence = RBF_SEQUENCE if rbf else FINAL_SEQUENCE
    tx = PartialTransaction.from_io(
        inputs, outputs, locktime=0, version=2, BIP69_sort=False
    )

    return {
        "success": True,
        "network": network,
        "from_address": from_address,
        "psbt": _psbt_base64(tx),
        "txid": tx.txid(),
        "recipients": [
            {
                "address": a,
                "amount_satoshi": s,
                "amount_btc": satoshi_to_btc_str(s),
                "is_max": dict(checked).get(a) is None,
            }
            for a, s in paid
        ],
        "change_satoshi": change,
        "change_btc": satoshi_to_btc_str(change),
        "fee_rate_sat_vb": str(rate),
        "fee_satoshi": fee,
        "fee_btc": satoshi_to_btc_str(fee),
        "amount_satoshi": total_paid,
        "amount_btc": satoshi_to_btc_str(total_paid),
        "total_satoshi": total_paid + fee,
        "total_btc": satoshi_to_btc_str(total_paid + fee),
        "coin_count": len(inputs),
        "rbf": rbf,
    }


def _psbt_base64(tx):
    return base64.b64encode(tx.serialize_as_bytes(force_psbt=True)).decode("ascii")


def _parse_unsigned(unsigned_psbt):
    try:
        tx = tx_from_any((unsigned_psbt or "").strip())
    except Exception as exc:
        raise InvalidPsbtError("The prepared transaction is damaged") from exc
    if not isinstance(tx, PartialTransaction):
        raise InvalidPsbtError(
            "This is not a PSBT (a raw transaction cannot be signed here)"
        )
    if not tx.inputs():
        raise InvalidPsbtError("The prepared transaction has no coins")
    for txin in tx.inputs():
        if txin.scriptpubkey is None or txin.value_sats() is None:
            raise InvalidPsbtError(
                "The prepared transaction is missing coin details"
            )
    return tx


# --------------------------------------------------
# 2b. Sign with a Coinstep wallet on this phone (optional)
# --------------------------------------------------
def sign_with_wallet(creator, wallet_names, password, network, unsigned_psbt):
    """Signed PSBT plus the finalized network transaction:
    {"signed", "finalized", "raw_tx", "txid"}."""
    unsigned = _parse_unsigned(unsigned_psbt)
    if unsigned.is_complete() or all(_input_signed(i) for i in unsigned.inputs()):
        raise AlreadySignedError()
    from_address = unsigned.inputs()[0].address
    _name, wallet = coin_send.find_owner_wallet(
        creator, wallet_names, password, network, from_address
    )
    BitcoinSendManager.check_password(wallet, password)

    tx = _parse_unsigned(unsigned_psbt)
    tx.add_info_from_wallet(wallet)
    wallet.sign_transaction(tx, password)
    if not tx.is_complete():
        raise TransactionFailedError("This wallet could not sign every coin")
    signed = _psbt_base64(tx)
    final, raw = _final_transaction(signed)
    return {
        "signed": signed,
        "finalized": True,
        "raw_tx": raw,
        "txid": final.txid(),
    }


# --------------------------------------------------
# 3. Verify the signed transaction
# --------------------------------------------------
def _final_transaction(signed_text):
    """Complete network transaction from a signed PSBT (base64 / hex) or
    raw transaction hex."""
    text = (signed_text or "").strip()
    if not text:
        raise InvalidSignedTransactionError("Paste or scan the signed transaction")
    try:
        tx = tx_from_any(text)
    except Exception as exc:
        raise InvalidSignedTransactionError(
            "This is not a valid signed transaction (PSBT or raw hex)"
        ) from exc

    if isinstance(tx, PartialTransaction):
        # Taproot key-path signature not finalized by the signer: its
        # final witness is just that one signature
        for txin in tx.inputs():
            if txin.tap_key_sig and not txin.has_witness():
                txin.witness = construct_witness([txin.tap_key_sig])
                txin.script_sig = b""
        tx.finalize_psbt()
        if not tx.is_complete():
            have, need = tx.signature_count()
            raise InvalidSignedTransactionError(
                f"The transaction is not fully signed yet ({have} of {need} "
                "signatures). Sign it in the wallet that holds the key."
            )
        raw = Transaction.serialize(tx)
    else:
        raw = tx.serialize()

    final = Transaction(raw)
    final.inputs()  # parse now: errors surface here
    return final, raw


def _same_transaction(unsigned, final):
    if (
        unsigned.version != final.version
        or unsigned.locktime != final.locktime
        or len(unsigned.inputs()) != len(final.inputs())
        or len(unsigned.outputs()) != len(final.outputs())
    ):
        return False
    for a, b in zip(unsigned.inputs(), final.inputs()):
        if a.prevout != b.prevout or a.nsequence != b.nsequence:
            return False
    for a, b in zip(unsigned.outputs(), final.outputs()):
        if a.scriptpubkey != b.scriptpubkey or int(a.value) != int(b.value):
            return False
    return True


def _pushes(script):
    """Data pushes of a scriptSig."""
    return [item[1] for item in script_GetOp(script or b"") if item[1] is not None]


def _check_input(check, index, final_in):
    """True when final_in carries a valid signature from the key behind
    the coin's address. `check` is the unsigned tx (it has every coin's
    amount and script, needed to rebuild what was signed)."""
    txin = check.inputs()[index]
    spk = txin.scriptpubkey
    kind = script_type(spk)
    witness = final_in.witness_elements() if final_in.has_witness() else []
    script_sig = final_in.script_sig or b""

    if kind == "p2tr":
        if len(witness) != 1 or len(witness[0]) not in (64, 65) or script_sig:
            return False
        sig = witness[0]
        sighash = sig[64] if len(sig) == 65 else Sighash.DEFAULT
        if len(sig) == 65 and sighash == Sighash.DEFAULT:
            return False  # 65-byte sig must not use SIGHASH_DEFAULT
        pre = check.serialize_preimage(index, sighash=sighash)
        msg = bip340_tagged_hash(b"TapSighash", pre)
        output_key = ECPubkey(b"\x02" + spk[2:])
        return output_key.schnorr_verify(sig[:64], msg)

    if kind == "p2wpkh":
        if len(witness) != 2 or script_sig:
            return False
        sig, pubkey, desc_type = witness[0], witness[1], "p2wpkh"
    elif kind == "p2sh":
        if len(witness) != 2:
            return False
        sig, pubkey, desc_type = witness[0], witness[1], "p2wpkh-p2sh"
    elif kind == "p2pkh":
        pushes = _pushes(script_sig)
        if len(pushes) != 2 or witness:
            return False
        sig, pubkey, desc_type = pushes[0], pushes[1], "p2pkh"
    else:
        return False

    try:
        desc = get_singlesig_descriptor_from_legacy_leaf(
            pubkey=pubkey.hex(), script_type=desc_type
        )
        expanded = desc.expand()
    except Exception:
        return False
    # The public key must be the one behind the coin's address
    if expanded.output_script != spk:
        return False
    if kind == "p2sh" and _pushes(script_sig) != [expanded.redeem_script]:
        return False

    txin.script_descriptor = desc
    try:
        return check.verify_sig_for_txin(
            txin_index=index, pubkey_bytes=pubkey, sig=sig
        )
    except Exception:
        return False


def verify_signed(network, unsigned_psbt, signed_text):
    unsigned = _parse_unsigned(unsigned_psbt)
    final, raw = _final_transaction(signed_text)

    if not _same_transaction(unsigned, final):
        raise InvalidSignedTransactionError(
            "The signed transaction is different from the one prepared here "
            "(other coins, receivers, amounts or fee). Sign the transaction "
            "shown on this page."
        )

    check = _parse_unsigned(unsigned_psbt)
    for index, final_in in enumerate(final.inputs()):
        if not _check_input(check, index, final_in):
            raise InvalidSignedTransactionError(
                f"Signature {index + 1} is not valid for the sending address"
            )

    total_in = sum(int(txin.value_sats()) for txin in unsigned.inputs())
    total_out = sum(int(o.value) for o in final.outputs())
    return {
        "success": True,
        "valid": True,
        "message": "Signature verified",
        "network": network,
        "txid": final.txid(),
        "raw_tx": raw,
        "fee_satoshi": total_in - total_out,
        "fee_btc": satoshi_to_btc_str(total_in - total_out),
        "signatures": len(final.inputs()),
    }


# --------------------------------------------------
# Decode: what is inside a PSBT / raw transaction (read-only)
# --------------------------------------------------
def _input_signed(txin):
    return bool(
        getattr(txin, "sigs_ecdsa", None)
        or getattr(txin, "tap_key_sig", None)
        or txin.script_sig
        or txin.has_witness()
    )


def decode(network, text):
    """Readable contents of an unsigned / signed PSBT (base64 or hex) or a
    raw transaction (hex). Checks nothing and signs nothing."""
    text = (text or "").strip()
    if not text:
        raise InvalidPsbtError("Paste a PSBT or raw transaction")
    try:
        tx = tx_from_any(text)
    except Exception as exc:
        raise InvalidPsbtError(
            "This is not a valid PSBT or raw transaction"
        ) from exc

    is_psbt = isinstance(tx, PartialTransaction)

    inputs, total_in, all_values = [], 0, True
    for index, txin in enumerate(tx.inputs()):
        value = txin.value_sats() if is_psbt else None
        if value is None:
            all_values = False
        else:
            total_in += int(value)
        spk = getattr(txin, "scriptpubkey", None)
        inputs.append({
            "index": index,
            "txid": txin.prevout.txid.hex(),
            "vout": txin.prevout.out_idx,
            "address": getattr(txin, "address", None) or "",
            "script_type": script_type(spk) if spk else None,
            "amount_satoshi": None if value is None else int(value),
            "amount_btc": None if value is None else satoshi_to_btc_str(value),
            "signed": _input_signed(txin),
            "sequence": txin.nsequence,
        })

    # Change: an output paying back to one of the sending addresses
    input_addresses = {i["address"] for i in inputs if i["address"]}
    outputs, total_out, change = [], 0, 0
    for index, txout in enumerate(tx.outputs()):
        value = int(txout.value)
        total_out += value
        is_change = bool(txout.address) and txout.address in input_addresses
        if is_change:
            change += value
        outputs.append({
            "index": index,
            "address": txout.address or "",
            "script_type": script_type(txout.scriptpubkey),
            "amount_satoshi": value,
            "amount_btc": satoshi_to_btc_str(value),
            "is_change": is_change,
        })
    sent = total_out - change

    fee = total_in - total_out if all_values and inputs else None
    if fee is not None and fee < 0:
        raise TransactionFailedError(
            "This transaction spends more than its coins hold "
            "(outputs are larger than inputs)"
        )

    # Estimated size; None when an input type is unknown (multisig / script)
    input_types = [i["script_type"] for i in inputs]
    vsize = None
    if inputs and all(t in INPUT_VBYTES for t in input_types):
        overhead = (
            LEGACY_OVERHEAD if all(t == "p2pkh" for t in input_types)
            else SEGWIT_OVERHEAD
        )
        size = overhead + sum(INPUT_VBYTES[t] for t in input_types)
        size += sum(OUTPUT_VBYTES.get(o["script_type"], 43) for o in outputs)
        vsize = math.ceil(size)
    fee_rate = (
        str(round(fee / vsize, 2)) if fee is not None and vsize else None
    )

    signed_count = sum(1 for i in inputs if i["signed"])
    fully_signed = bool(inputs) and signed_count == len(inputs)

    # Why Coinstep could not sign it (empty = it can try)
    sign_blockers = []
    if not is_psbt:
        sign_blockers.append("Raw transactions cannot be signed; scan a PSBT")
    elif fully_signed:
        sign_blockers.append("This transaction is already signed")
    if is_psbt and not all_values:
        sign_blockers.append(
            "The PSBT is missing coin details (amount / address) for some "
            "inputs. Export it again with full UTXO information."
        )
    if "p2tr" in input_types:
        sign_blockers.append("Signing Taproot coins in Coinstep is not supported yet")
    if any(t is not None and t not in INPUT_VBYTES for t in input_types):
        sign_blockers.append("Multisig / script coins cannot be signed in Coinstep")

    warnings = []
    if network == "mainnet" and fee is not None:
        if fee > settings.MAINNET_MAX_FEE_SATOSHI:
            warnings.append({
                "code": "FEE_ABOVE_LIMIT",
                "message": (
                    f"Network fee {satoshi_to_btc_str(fee)} BTC is above the "
                    f"safety limit of "
                    f"{satoshi_to_btc_str(settings.MAINNET_MAX_FEE_SATOSHI)} BTC"
                ),
            })
        if sent > 0 and fee > sent:
            warnings.append({
                "code": "FEE_ABOVE_AMOUNT",
                "message": "The network fee is higher than the amount sent",
            })
    if len(input_addresses) > 1:
        warnings.append({
            "code": "MULTIPLE_ADDRESSES",
            "message": (
                "Coins come from several addresses; all must belong to the "
                "same Coinstep wallet to sign here"
            ),
        })
    if outputs and sent == 0:
        warnings.append({
            "code": "NO_RECEIVER",
            "message": "Every output pays back to the sending address",
        })

    return {
        "success": True,
        "network": network,
        "format": "psbt" if is_psbt else "raw_transaction",
        "txid": tx.txid(),
        "version": tx.version,
        "locktime": tx.locktime,
        "rbf": any(i["sequence"] < FINAL_SEQUENCE for i in inputs),
        "inputs": inputs,
        "outputs": outputs,
        "input_total_satoshi": total_in if all_values else None,
        "output_total_satoshi": total_out,
        # Sent to receivers (outputs that are not change)
        "amount_satoshi": sent,
        "amount_btc": satoshi_to_btc_str(sent),
        "change_satoshi": change,
        "change_btc": satoshi_to_btc_str(change),
        "fee_satoshi": fee,
        "fee_btc": None if fee is None else satoshi_to_btc_str(fee),
        "fee_rate_sat_vb": fee_rate,
        "estimated_vsize": vsize,
        "total_satoshi": None if fee is None else sent + fee,
        "total_btc": None if fee is None else satoshi_to_btc_str(sent + fee),
        "coin_count": len(inputs),
        "signed_inputs": signed_count,
        "fully_signed": fully_signed,
        "can_sign_in_coinstep": not sign_blockers,
        "sign_blockers": sign_blockers,
        "warnings": warnings,
    }


# --------------------------------------------------
# 4. Broadcast
# --------------------------------------------------
def broadcast(network, unsigned_psbt, signed_text):
    """Verify again (never trust the app's earlier check), then publish."""
    checked = verify_signed(network, unsigned_psbt, signed_text)

    # testnet: mempool.space first, then Blockstream. Only move on when the
    # explorer is unreachable or broken (5xx); a 4xx is the network
    # rejecting the transaction, and another explorer would say the same.
    # Sending the same signed tx twice is harmless (same txid).
    response = None
    for base in BlockstreamClient(network=network).BASE_URLS:
        try:
            response = requests.post(
                f"{base}/tx", data=checked["raw_tx"], timeout=(10, 30)
            )
        except requests.RequestException:
            response = None
            continue
        if response.status_code < 500:
            break

    if response is None:
        raise TransactionFailedError(
            "Could not reach the Bitcoin network. Check the transaction in a "
            "block explorer before trying again."
        )

    if response.status_code != 200:
        reason = (response.text or "").strip()[:200]
        raise TransactionFailedError(f"Broadcast failed: {reason}")

    txid = response.text.strip() or checked["txid"]
    return {
        "success": True,
        "message": "Bitcoin transaction broadcast successful",
        "network": network,
        "transaction_id": txid,
        "fee_satoshi": checked["fee_satoshi"],
        "fee_btc": checked["fee_btc"],
    }
