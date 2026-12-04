"""Observation (watch-only) wallet -> Wallet Details -> Public Key.

A watch-only wallet only knows its address, so its public key is read from
public blockchain data:

* Taproot (p2tr): the address itself holds the (x-only) output key.
* p2pkh / p2wpkh / p2wpkh-p2sh: the key is revealed in the input of the
  first transaction that SPENDS from the address (scriptSig / witness).
  Every key found is checked: it must turn back into the same address.
* An address that never sent coins has no public key on the blockchain yet.
* p2wsh / p2sh multisig scripts have several keys, not one: not shown.

Read-only: no wallet, no password, no private data.
"""

import asyncio
import json
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

from electrum import bitcoin, constants, segwit_addr
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from Backend.api.network_params import NetworkField
from Backend.security.wallet_creator import check_requested_network

router = APIRouter(
    prefix="/explorer",
    tags=["Bitcoin Explorer"]
)

# Blockstream lists 25 confirmed transactions per page
MAX_PAGES = 8

NOT_SPENT_YET = (
    "The public key appears on the blockchain after this address sends "
    "coins for the first time."
)
SCRIPT_ADDRESS = (
    "This is a script address (multisig or other script): it has no "
    "single public key."
)


class ExplorerPublicKeyRequest(BaseModel):
    address: str = Field(min_length=1, max_length=100)
    network: str = NetworkField()


def _get_json(url: str):
    with urlopen(url, timeout=15) as response:
        return json.loads(response.read())


def _key_from_input(vin: dict):
    """(txin_type, pubkey hex) from one spent input, or None."""
    prevout = vin.get("prevout") or {}
    script_type = prevout.get("scriptpubkey_type")
    witness = vin.get("witness") or []

    if script_type == "v0_p2wpkh" and len(witness) == 2:
        return "p2wpkh", witness[1]
    if script_type == "p2sh" and len(witness) == 2:
        # p2wpkh nested in p2sh (p2sh multisig fails the address check)
        return "p2wpkh-p2sh", witness[1]
    if script_type == "p2pkh":
        parts = (vin.get("scriptsig_asm") or "").split()
        if parts:
            return "p2pkh", parts[-1]
    return None


def _matches(txin_type: str, pubkey: str, address: str, net) -> bool:
    if len(pubkey) not in (66, 130):
        return False
    try:
        bytes.fromhex(pubkey)
        return bitcoin.pubkey_to_address(txin_type, pubkey, net=net) == address
    except Exception:
        return False


def _find_public_key(base_url: str, address: str, net):
    """Public key from the address's spending inputs, or None."""
    url = f"{base_url}/address/{address}/txs"
    last_txid = None
    for _ in range(MAX_PAGES):
        txs = _get_json(url)
        if not txs:
            return None
        for tx in txs:
            for vin in tx.get("vin") or []:
                prevout = vin.get("prevout") or {}
                if prevout.get("scriptpubkey_address") != address:
                    continue
                found = _key_from_input(vin)
                if found and _matches(found[0], found[1], address, net):
                    return found[1]
        confirmed = [tx for tx in txs if (tx.get("status") or {}).get("confirmed")]
        if len(confirmed) < 25:
            return None
        last_txid = confirmed[-1]["txid"]
        url = f"{base_url}/address/{address}/txs/chain/{last_txid}"
    return None


@router.post("/address/public-key")
async def get_address_public_key(request: ExplorerPublicKeyRequest):

    try:
        network = check_requested_network(request.network)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    address = request.address.strip()
    net = (
        constants.BitcoinTestnet
        if network == "testnet"
        else constants.BitcoinMainnet
    )
    if not bitcoin.is_address(address, net=net):
        raise HTTPException(
            status_code=400,
            detail=f"Invalid Bitcoin {network} address"
        )

    def answer(public_key, key_type, message=None):
        return {
            "success": True,
            "address": address,
            "network": network,
            "public_key": public_key,
            "key_type": key_type,
            "message": message,
        }

    # Segwit addresses: the version tells the type
    witver, program = segwit_addr.decode_segwit_address(net.SEGWIT_HRP, address)
    if witver == 1 and program and len(program) == 32:
        return answer(bytes(program).hex(), "taproot")
    if witver == 0 and program and len(program) == 32:
        return answer(None, "script", SCRIPT_ADDRESS)

    base_url = (
        "https://blockstream.info/testnet/api"
        if network == "testnet"
        else "https://blockstream.info/api"
    )
    try:
        public_key = await asyncio.to_thread(
            _find_public_key, base_url, address, net
        )
    except (HTTPError, URLError) as exc:
        raise HTTPException(
            status_code=502,
            detail="Explorer provider error"
        ) from exc

    if public_key:
        return answer(public_key, "single")
    # p2sh that is not p2wpkh-p2sh (e.g. multisig) never matches
    if address[0] in "23" and not witver:
        return answer(None, "unknown", NOT_SPENT_YET)
    return answer(None, "single", NOT_SPENT_YET)
