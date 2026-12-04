"""Unspent coins (UTXOs) of one address, from Blockstream Esplora.

Read-only: only public chain data, no wallet or password involved, so it
works for observation (watch-only) wallets.
"""

from electrum import bitcoin, constants

from Backend.blockchain.bitcoin.send_manager import satoshi_to_btc_str
from Backend.explorers.blockstream import BlockstreamClient


class InvalidUtxoAddressError(ValueError):
    pass


def _validate_address(address, network):
    address = (address or "").strip()
    net = (
        constants.BitcoinTestnet
        if network == "testnet"
        else constants.BitcoinMainnet
    )
    if not address or not bitcoin.is_address(address, net=net):
        raise InvalidUtxoAddressError(f"Invalid Bitcoin {network} address")
    return address


def _to_utxo(item):
    status = item.get("status") or {}
    value = int(item.get("value") or 0)
    txid = str(item["txid"])
    vout = int(item["vout"])
    return {
        "txid": txid,
        "vout": vout,
        "outpoint": f"{txid}:{vout}",
        "value_satoshi": value,
        "value_btc": satoshi_to_btc_str(value),
        "confirmed": bool(status.get("confirmed")),
        "block_height": status.get("block_height"),
        "block_time": status.get("block_time"),
    }


def list_address_utxos(address, network):
    """Every unspent output of `address`, biggest first (pending ones too).

    Raises InvalidUtxoAddressError for a bad address and RuntimeError when
    the explorer cannot be reached.
    """
    address = _validate_address(address, network)

    client = BlockstreamClient(network=network)
    try:
        raw = client._get(f"address/{address}/utxo")
    finally:
        client.close()

    if not isinstance(raw, list):
        raise RuntimeError("Unexpected answer from the block explorer")

    utxos = sorted(
        (_to_utxo(item) for item in raw),
        key=lambda utxo: (-utxo["value_satoshi"], utxo["outpoint"]),
    )
    total = sum(utxo["value_satoshi"] for utxo in utxos)

    return {
        "success": True,
        "address": address,
        "network": network,
        "utxo_count": len(utxos),
        "total_satoshi": total,
        "total_btc": satoshi_to_btc_str(total),
        "utxos": utxos,
    }
