"""Turns provider data into the JSON the mobile app reads."""

SATOSHI_PER_BTC = 100_000_000


def address_response(address, network, provider_name, summary):
    received = int(summary["received"])
    sent = int(summary["sent"])
    balance = received - sent  # confirmed + mempool

    return {
        "success": True,
        "address": address,
        "network": network,
        "balance_satoshi": balance,
        "total_received_satoshi": received,
        "total_sent_satoshi": sent,
        "transaction_count": int(summary["tx_count"]),
        # Kept from the earlier /explorer/address response for older app
        # builds. New code should read the *_satoshi fields.
        "balance_btc": balance / SATOSHI_PER_BTC,
        "total_received_btc": received / SATOSHI_PER_BTC,
        "total_sent_btc": sent / SATOSHI_PER_BTC,
        "provider": provider_name,
    }


def confirmations(block_height, tip_height):
    """0 in the mempool; a mined tx is never below 1 even if the tip
    the explorer reported is a block behind."""
    if block_height is None:
        return 0
    return max(int(tip_height) - int(block_height) + 1, 1)


def _first_other_address(parts, address):
    for part in parts:
        if part["address"] and part["address"] != address:
            return part["address"]
    return ""


def map_transaction(tx, address, tip_height):
    received = sum(
        int(out["value"]) for out in tx["outputs"]
        if out["address"] == address
    )
    spent = sum(
        int(vin["value"]) for vin in tx["inputs"]
        if vin["address"] == address
    )
    amount = received - spent  # negative for a send, fee included
    incoming = amount >= 0

    return {
        "txid": tx["txid"],
        "amount_satoshi": amount,
        "incoming": incoming,
        "counterparty": _first_other_address(
            tx["inputs"] if incoming else tx["outputs"], address
        ),
        "timestamp": (
            int(tx["block_time"])
            if tx["block_height"] is not None and tx["block_time"]
            else None
        ),
        "confirmations": confirmations(tx["block_height"], tip_height),
        "fee_satoshi": int(tx.get("fee") or 0),
    }


def _newest_first(items):
    # Pending (0 confirmations) first, then fewest confirmations. The sort
    # is stable, so the explorer's own order is kept for equal values.
    return sorted(items, key=lambda item: item["confirmations"])


def transactions_response(txs, address, tip_height, limit):
    mapped = [map_transaction(tx, address, tip_height) for tx in txs]
    return {
        "success": True,
        "transactions": _newest_first(mapped)[:limit],
    }


def utxos_response(utxos, tip_height):
    mapped = [
        {
            "txid": utxo["txid"],
            "vout": int(utxo["vout"]),
            "value_satoshi": int(utxo["value"]),
            "confirmations": confirmations(utxo["block_height"], tip_height),
            "block_height": utxo["block_height"],
        }
        for utxo in utxos
    ]
    return {
        "success": True,
        "utxos": _newest_first(mapped),
    }
