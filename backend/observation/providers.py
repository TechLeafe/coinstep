"""Public address data from the block explorers.

    testnet -> Mempool.space  (https://mempool.space/testnet/api), and when
               that fails, Blockstream (https://blockstream.info/testnet/api)
    mainnet -> Blockchain.com (https://blockchain.info), and when that
               fails, Blockstream (https://blockstream.info/api)

Each provider returns the same plain data, so mapping.py does not care
which explorer answered. All amounts are integer satoshis.

    summary:     {"received", "sent", "tx_count"}
    transaction: {"txid", "inputs", "outputs", "fee",
                  "block_height", "block_time"}
                 inputs/outputs: [{"address": str | None, "value": int}]
                 block_height / block_time are None while unconfirmed
    utxo:        {"txid", "vout", "value", "block_height"}
"""

import httpx

TIMEOUT = httpx.Timeout(20, connect=10)


class ProviderError(Exception):
    """The explorer could not be reached or answered with an error."""

    def __init__(self, provider, message):
        self.provider = provider
        super().__init__(f"{provider}: {message}")


class _Provider:

    name = ""
    base_url = ""

    def __init__(self, client: httpx.AsyncClient):
        self.client = client

    async def _get(self, path, params=None):
        try:
            response = await self.client.get(
                f"{self.base_url}/{path}", params=params
            )
        except httpx.HTTPError as exc:
            raise ProviderError(
                self.name, str(exc) or type(exc).__name__
            ) from exc

        if response.status_code != 200:
            raise ProviderError(
                self.name,
                f"HTTP {response.status_code}: {response.text[:200]}",
            )
        return response

    async def _get_json(self, path, params=None):
        response = await self._get(path, params)
        try:
            return response.json()
        except ValueError as exc:
            raise ProviderError(self.name, "invalid JSON response") from exc


# ------------------------------------------------------------------
# Blockstream (Esplora): testnet, and the mainnet fallback
# ------------------------------------------------------------------
class _Blockstream(_Provider):

    name = "Blockstream"

    # Esplora returns confirmed history in pages of 25
    CHAIN_PAGE_SIZE = 25

    async def get_summary(self, address):
        data = await self._get_json(f"address/{address}")
        chain = data["chain_stats"]
        mempool = data["mempool_stats"]
        return {
            "received": chain["funded_txo_sum"] + mempool["funded_txo_sum"],
            "sent": chain["spent_txo_sum"] + mempool["spent_txo_sum"],
            "tx_count": chain["tx_count"] + mempool["tx_count"],
        }

    async def get_tip_height(self):
        response = await self._get("blocks/tip/height")
        return int(response.text.strip())

    async def get_transactions(self, address, limit):
        # First page: every mempool tx + the newest 25 confirmed ones
        page = await self._get_json(f"address/{address}/txs")
        txs = list(page)
        confirmed = [tx for tx in page if tx["status"]["confirmed"]]

        while (
            len(txs) < limit
            and len(confirmed) == self.CHAIN_PAGE_SIZE
        ):
            last_txid = confirmed[-1]["txid"]
            confirmed = await self._get_json(
                f"address/{address}/txs/chain/{last_txid}"
            )
            txs.extend(confirmed)

        return [self._transaction(tx) for tx in txs[:limit]]

    async def get_utxos(self, address, tip_height):
        # Esplora gives the block height directly; tip_height is unused
        utxos = await self._get_json(f"address/{address}/utxo")
        return [
            {
                "txid": utxo["txid"],
                "vout": utxo["vout"],
                "value": utxo["value"],
                "block_height": (
                    utxo["status"].get("block_height")
                    if utxo["status"]["confirmed"]
                    else None
                ),
            }
            for utxo in utxos
        ]

    @staticmethod
    def _transaction(tx):
        status = tx["status"]
        confirmed = status["confirmed"]
        return {
            "txid": tx["txid"],
            "inputs": [
                {
                    # prevout is null for a coinbase input
                    "address": (vin.get("prevout") or {}).get(
                        "scriptpubkey_address"
                    ),
                    "value": (vin.get("prevout") or {}).get("value", 0),
                }
                for vin in tx["vin"]
            ],
            "outputs": [
                {
                    "address": vout.get("scriptpubkey_address"),
                    "value": vout["value"],
                }
                for vout in tx["vout"]
            ],
            "fee": tx.get("fee", 0),
            "block_height": status.get("block_height") if confirmed else None,
            "block_time": status.get("block_time") if confirmed else None,
        }


class BlockstreamTestnet(_Blockstream):
    base_url = "https://blockstream.info/testnet/api"


class BlockstreamMainnet(_Blockstream):
    base_url = "https://blockstream.info/api"


# mempool.space runs the same Esplora API, so the Blockstream parsing works
# unchanged. Blockstream's testnet address endpoints return HTTP 502 and its
# testnet tip lags far behind, so mempool.space is tried first on testnet.
class MempoolTestnet(_Blockstream):
    name = "Mempool.space"
    base_url = "https://mempool.space/testnet/api"


# ------------------------------------------------------------------
# Mainnet: Blockchain.com
# ------------------------------------------------------------------
class BlockchainComMainnet(_Provider):

    name = "Blockchain.com"
    base_url = "https://blockchain.info"

    async def get_summary(self, address):
        data = await self._get_json(f"rawaddr/{address}", {"limit": 0})
        return {
            "received": data["total_received"],
            "sent": data["total_sent"],
            "tx_count": data["n_tx"],
        }

    async def get_tip_height(self):
        response = await self._get("q/getblockcount")
        return int(response.text.strip())

    async def get_transactions(self, address, limit):
        data = await self._get_json(f"rawaddr/{address}", {"limit": limit})
        return [self._transaction(tx) for tx in data["txs"][:limit]]

    async def get_utxos(self, address, tip_height):
        data = await self._get_json(
            "unspent", {"active": address, "limit": 1000}
        )
        utxos = []
        for utxo in data["unspent_outputs"]:
            confirmations = utxo.get("confirmations", 0)
            utxos.append({
                "txid": utxo["tx_hash_big_endian"],
                "vout": utxo["tx_output_n"],
                "value": utxo["value"],
                # Blockchain.com gives confirmations, not the height
                "block_height": (
                    tip_height - confirmations + 1
                    if confirmations > 0
                    else None
                ),
            })
        return utxos

    @staticmethod
    def _transaction(tx):
        height = tx.get("block_height")
        return {
            "txid": tx["hash"],
            "inputs": [
                {
                    "address": (vin.get("prev_out") or {}).get("addr"),
                    "value": (vin.get("prev_out") or {}).get("value", 0),
                }
                for vin in tx["inputs"]
            ],
            "outputs": [
                {"address": out.get("addr"), "value": out["value"]}
                for out in tx["out"]
            ],
            "fee": tx.get("fee", 0),
            "block_height": height,
            # For an unconfirmed tx "time" is when it was first seen
            "block_time": tx.get("time") if height is not None else None,
        }


# Tried in this order; the next one is used only when the one before fails
PROVIDERS = {
    "testnet": (MempoolTestnet, BlockstreamTestnet),
    "mainnet": (BlockchainComMainnet, BlockstreamMainnet),
}
