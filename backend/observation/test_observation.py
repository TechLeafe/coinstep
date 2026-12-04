"""Run: python -m unittest Backend.observation.test_observation

Offline: the explorer HTTP APIs are replaced by httpx.MockTransport, so
the provider parsing, the mapping and the routes are all tested."""

import os
import unittest
from unittest.mock import patch

os.environ.setdefault("COINSTEP_NETWORK", "testnet")

import httpx
from electrum import segwit_addr
from fastapi import FastAPI
from fastapi.testclient import TestClient

from Backend.observation import service
from Backend.observation.routes import router


def _addr(hrp, byte):
    return segwit_addr.encode_segwit_address(hrp, 0, bytes([byte]) * 20)


ME_TEST = _addr("tb", 1)
OTHER_TEST = _addr("tb", 2)
THIRD_TEST = _addr("tb", 3)
ME_MAIN = _addr("bc", 1)
OTHER_MAIN = _addr("bc", 2)

TESTNET = "https://blockstream.info/testnet/api"
MAINNET = "https://blockchain.info"
MAINNET_BACKUP = "https://blockstream.info/api"


def esplora_tx(txid, vin, vout, fee=141, height=None, time=None):
    return {
        "txid": txid,
        "vin": [
            {"prevout": {"scriptpubkey_address": a, "value": v}}
            for a, v in vin
        ],
        "vout": [{"scriptpubkey_address": a, "value": v} for a, v in vout],
        "fee": fee,
        "status": (
            {"confirmed": True, "block_height": height, "block_time": time}
            if height is not None
            else {"confirmed": False}
        ),
    }


class Explorer:
    """Fake explorer: url -> (status, json or text). Records requests."""

    def __init__(self, routes):
        self.routes = routes
        self.requested = []

    def handler(self, request):
        url = str(request.url)
        self.requested.append(url)
        if url not in self.routes:
            return httpx.Response(404, text=f"no mock for {url}")
        status, body = self.routes[url]
        if isinstance(body, str):
            return httpx.Response(status, text=body)
        return httpx.Response(status, json=body)

    def client(self):
        return httpx.AsyncClient(transport=httpx.MockTransport(self.handler))


class ObservationRoutesTest(unittest.TestCase):

    def setUp(self):
        app = FastAPI()
        app.include_router(router)
        self.client = TestClient(app)
        self.network = "testnet"

    def call(self, path, routes, address, network=None):
        network = network or self.network
        explorer = Explorer(routes)
        with patch.object(service, "_make_client", explorer.client), \
                patch.dict(os.environ, {"COINSTEP_NETWORK": network}):
            response = self.client.post(
                f"/explorer{path}",
                json={"address": address, "network": network},
            )
        return response, explorer

    # ---------------------------------------------------- /address
    def test_testnet_balance_uses_blockstream_testnet(self):
        # The reported bug: 0.0001 tBTC, 1 confirmed tx
        routes = {f"{TESTNET}/address/{ME_TEST}": (200, {
            "chain_stats": {"funded_txo_sum": 10000, "spent_txo_sum": 0,
                            "tx_count": 1},
            "mempool_stats": {"funded_txo_sum": 0, "spent_txo_sum": 0,
                              "tx_count": 0},
        })}
        response, explorer = self.call("/address", routes, ME_TEST)

        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["balance_satoshi"], 10000)
        self.assertEqual(body["total_received_satoshi"], 10000)
        self.assertEqual(body["total_sent_satoshi"], 0)
        self.assertEqual(body["transaction_count"], 1)
        self.assertEqual(body["network"], "testnet")
        self.assertEqual(body["provider"], "Blockstream")
        self.assertIsInstance(body["balance_satoshi"], int)
        self.assertEqual(explorer.requested, [f"{TESTNET}/address/{ME_TEST}"])

    def test_balance_includes_mempool(self):
        routes = {f"{TESTNET}/address/{ME_TEST}": (200, {
            "chain_stats": {"funded_txo_sum": 10000, "spent_txo_sum": 0,
                            "tx_count": 1},
            "mempool_stats": {"funded_txo_sum": 5000, "spent_txo_sum": 3000,
                              "tx_count": 1},
        })}
        body = self.call("/address", routes, ME_TEST)[0].json()
        self.assertEqual(body["balance_satoshi"], 12000)
        self.assertEqual(body["total_sent_satoshi"], 3000)
        self.assertEqual(body["transaction_count"], 2)

    def test_mainnet_balance_uses_blockchain_com(self):
        routes = {f"{MAINNET}/rawaddr/{ME_MAIN}?limit=0": (200, {
            "total_received": 250000, "total_sent": 50000, "n_tx": 3,
            "final_balance": 200000, "txs": [],
        })}
        response, explorer = self.call(
            "/address", routes, ME_MAIN, "mainnet"
        )
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["balance_satoshi"], 200000)
        self.assertEqual(body["provider"], "Blockchain.com")
        self.assertTrue(explorer.requested[0].startswith(MAINNET))

    def test_mainnet_falls_back_to_blockstream(self):
        routes = {
            f"{MAINNET}/rawaddr/{ME_MAIN}?limit=0": (429, "rate limited"),
            f"{MAINNET_BACKUP}/address/{ME_MAIN}": (200, {
                "chain_stats": {"funded_txo_sum": 250000,
                                "spent_txo_sum": 50000, "tx_count": 3},
                "mempool_stats": {"funded_txo_sum": 0, "spent_txo_sum": 0,
                                  "tx_count": 0},
            }),
        }
        response, explorer = self.call(
            "/address", routes, ME_MAIN, "mainnet"
        )
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["balance_satoshi"], 200000)
        self.assertEqual(body["provider"], "Blockstream")
        self.assertEqual(explorer.requested, [
            f"{MAINNET}/rawaddr/{ME_MAIN}?limit=0",
            f"{MAINNET_BACKUP}/address/{ME_MAIN}",
        ])

    def test_mainnet_unexpected_data_falls_back(self):
        routes = {
            f"{MAINNET}/rawaddr/{ME_MAIN}?limit=50": (200, {"oops": 1}),
            f"{MAINNET}/q/getblockcount": (200, "909"),
            f"{MAINNET_BACKUP}/address/{ME_MAIN}/txs": (200, [
                esplora_tx("ee", [(OTHER_MAIN, 9000)], [(ME_MAIN, 8000)],
                           height=900, time=7),
            ]),
            f"{MAINNET_BACKUP}/blocks/tip/height": (200, "909"),
        }
        response, _ = self.call("/address/txs", routes, ME_MAIN, "mainnet")
        self.assertEqual(response.status_code, 200, response.text)
        tx = response.json()["transactions"][0]
        self.assertEqual(tx["txid"], "ee")
        self.assertEqual(tx["confirmations"], 10)

    def test_mainnet_both_providers_down_is_502(self):
        routes = {
            f"{MAINNET}/unspent?active={ME_MAIN}&limit=1000": (500, "x"),
            f"{MAINNET}/q/getblockcount": (503, "down"),
            f"{MAINNET_BACKUP}/blocks/tip/height": (503, "down"),
        }
        response, _ = self.call("/address/utxos", routes, ME_MAIN, "mainnet")
        self.assertEqual(response.status_code, 502)
        detail = response.json()["detail"]
        self.assertIn("Blockchain.com", detail)
        self.assertIn("Blockstream", detail)

    def test_testnet_has_no_fallback(self):
        routes = {f"{TESTNET}/address/{ME_TEST}": (503, "down")}
        response, explorer = self.call("/address", routes, ME_TEST)
        self.assertEqual(response.status_code, 502)
        self.assertEqual(len(explorer.requested), 1)

    def test_uppercase_bech32_is_accepted(self):
        routes = {f"{TESTNET}/address/{ME_TEST}": (200, {
            "chain_stats": {"funded_txo_sum": 1, "spent_txo_sum": 0,
                            "tx_count": 1},
            "mempool_stats": {"funded_txo_sum": 0, "spent_txo_sum": 0,
                              "tx_count": 0},
        })}
        response, _ = self.call("/address", routes, ME_TEST.upper())
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["address"], ME_TEST)

    # ---------------------------------------------------- validation
    def test_mainnet_address_on_testnet_is_400(self):
        response, explorer = self.call("/address", {}, ME_MAIN)
        self.assertEqual(response.status_code, 400)
        self.assertIn("mainnet address", response.json()["detail"])
        self.assertEqual(explorer.requested, [])

    def test_testnet_address_on_mainnet_is_400(self):
        response, _ = self.call("/address/txs", {}, ME_TEST, "mainnet")
        self.assertEqual(response.status_code, 400)
        self.assertIn("testnet address", response.json()["detail"])

    def test_invalid_address_is_400(self):
        response, explorer = self.call("/address/utxos", {}, "tb1qnotreal")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(explorer.requested, [])

    def test_wrong_worker_is_400(self):
        explorer = Explorer({})
        with patch.object(service, "_make_client", explorer.client), \
                patch.dict(os.environ, {"COINSTEP_NETWORK": "testnet"}):
            response = self.client.post(
                "/explorer/address",
                json={"address": ME_MAIN, "network": "mainnet"},
            )
        self.assertEqual(response.status_code, 400)
        self.assertIn("Network mismatch", response.json()["detail"])

    def test_provider_failure_is_502(self):
        routes = {f"{TESTNET}/address/{ME_TEST}": (503, "down")}
        response, _ = self.call("/address", routes, ME_TEST)
        self.assertEqual(response.status_code, 502)
        self.assertIn("Blockstream", response.json()["detail"])

    def test_unexpected_provider_data_is_502(self):
        routes = {f"{TESTNET}/address/{ME_TEST}": (200, {"oops": 1})}
        response, _ = self.call("/address", routes, ME_TEST)
        self.assertEqual(response.status_code, 502)

    # ---------------------------------------------------- /address/txs
    def test_testnet_history(self):
        txs = [
            # pending send: 10000 in, 6000 to OTHER, 3859 change, fee 141
            esplora_tx("bb", [(ME_TEST, 10000)],
                       [(OTHER_TEST, 6000), (ME_TEST, 3859)]),
            # confirmed receive, 3 confirmations
            esplora_tx("aa", [(THIRD_TEST, 20000)],
                       [(ME_TEST, 10000), (THIRD_TEST, 9859)],
                       height=98, time=1764200000),
        ]
        routes = {
            f"{TESTNET}/address/{ME_TEST}/txs": (200, txs),
            f"{TESTNET}/blocks/tip/height": (200, "100"),
        }
        response, _ = self.call("/address/txs", routes, ME_TEST)
        self.assertEqual(response.status_code, 200, response.text)
        pending, received = response.json()["transactions"]

        self.assertEqual(pending, {
            "txid": "bb",
            "amount_satoshi": -6141,
            "incoming": False,
            "counterparty": OTHER_TEST,
            "timestamp": None,
            "confirmations": 0,
            "fee_satoshi": 141,
        })
        self.assertEqual(received, {
            "txid": "aa",
            "amount_satoshi": 10000,
            "incoming": True,
            "counterparty": THIRD_TEST,
            "timestamp": 1764200000,
            "confirmations": 3,
            "fee_satoshi": 141,
        })

    def test_pending_first_then_newest(self):
        txs = [
            esplora_tx("old", [(OTHER_TEST, 2)], [(ME_TEST, 1)],
                       height=10, time=1),
            esplora_tx("new", [(OTHER_TEST, 2)], [(ME_TEST, 1)],
                       height=90, time=2),
            esplora_tx("pending", [(OTHER_TEST, 2)], [(ME_TEST, 1)]),
        ]
        routes = {
            f"{TESTNET}/address/{ME_TEST}/txs": (200, txs),
            f"{TESTNET}/blocks/tip/height": (200, "100"),
        }
        body = self.call("/address/txs", routes, ME_TEST)[0].json()
        self.assertEqual(
            [tx["txid"] for tx in body["transactions"]],
            ["pending", "new", "old"],
        )

    def test_testnet_history_pages_up_to_50(self):
        def page(start, count):
            return [
                esplora_tx(f"{i:064x}", [(OTHER_TEST, 2)], [(ME_TEST, 1)],
                           height=1000 - i, time=i)
                for i in range(start, start + count)
            ]

        routes = {
            f"{TESTNET}/address/{ME_TEST}/txs": (200, page(0, 25)),
            f"{TESTNET}/address/{ME_TEST}/txs/chain/{24:064x}":
                (200, page(25, 25)),
            f"{TESTNET}/address/{ME_TEST}/txs/chain/{49:064x}":
                (200, page(50, 25)),
            f"{TESTNET}/blocks/tip/height": (200, "1000"),
        }
        response, explorer = self.call("/address/txs", routes, ME_TEST)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(len(response.json()["transactions"]), 50)
        # The third page is not needed
        self.assertNotIn(
            f"{TESTNET}/address/{ME_TEST}/txs/chain/{49:064x}",
            explorer.requested,
        )

    def test_mainnet_history(self):
        rawaddr = {"txs": [
            {
                "hash": "cc", "fee": 300, "block_height": None,
                "time": 1764300000,
                "inputs": [{"prev_out": {"addr": ME_MAIN, "value": 50000}}],
                "out": [{"addr": OTHER_MAIN, "value": 20000},
                        {"addr": ME_MAIN, "value": 29700}],
            },
            {
                "hash": "dd", "fee": 200, "block_height": 900,
                "time": 1764200000,
                "inputs": [{"prev_out": {"addr": OTHER_MAIN, "value": 60000}}],
                "out": [{"addr": ME_MAIN, "value": 50000},
                        # OP_RETURN output: no address
                        {"value": 0}],
            },
        ]}
        routes = {
            f"{MAINNET}/rawaddr/{ME_MAIN}?limit=50": (200, rawaddr),
            f"{MAINNET}/q/getblockcount": (200, "909"),
        }
        response, _ = self.call("/address/txs", routes, ME_MAIN, "mainnet")
        self.assertEqual(response.status_code, 200, response.text)
        sent, received = response.json()["transactions"]

        self.assertEqual(sent["amount_satoshi"], -20300)
        self.assertFalse(sent["incoming"])
        self.assertEqual(sent["counterparty"], OTHER_MAIN)
        self.assertIsNone(sent["timestamp"])
        self.assertEqual(sent["confirmations"], 0)

        self.assertEqual(received["amount_satoshi"], 50000)
        self.assertEqual(received["counterparty"], OTHER_MAIN)
        self.assertEqual(received["timestamp"], 1764200000)
        self.assertEqual(received["confirmations"], 10)
        self.assertEqual(received["fee_satoshi"], 200)

    def test_coinbase_counterparty_is_empty(self):
        txs = [{
            "txid": "cb", "fee": 0,
            "vin": [{"prevout": None, "is_coinbase": True}],
            "vout": [{"scriptpubkey_address": ME_TEST, "value": 5000}],
            "status": {"confirmed": True, "block_height": 100,
                       "block_time": 5},
        }]
        routes = {
            f"{TESTNET}/address/{ME_TEST}/txs": (200, txs),
            f"{TESTNET}/blocks/tip/height": (200, "100"),
        }
        tx = self.call("/address/txs", routes, ME_TEST)[0].json()[
            "transactions"][0]
        self.assertEqual(tx["counterparty"], "")
        self.assertEqual(tx["amount_satoshi"], 5000)

    # ---------------------------------------------------- /address/utxos
    def test_testnet_utxos(self):
        utxos = [
            {"txid": "aa", "vout": 0, "value": 10000,
             "status": {"confirmed": True, "block_height": 98}},
            {"txid": "bb", "vout": 1, "value": 3859,
             "status": {"confirmed": False}},
        ]
        routes = {
            f"{TESTNET}/address/{ME_TEST}/utxo": (200, utxos),
            f"{TESTNET}/blocks/tip/height": (200, "100"),
        }
        response, _ = self.call("/address/utxos", routes, ME_TEST)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json(), {"success": True, "utxos": [
            {"txid": "bb", "vout": 1, "value_satoshi": 3859,
             "confirmations": 0, "block_height": None},
            {"txid": "aa", "vout": 0, "value_satoshi": 10000,
             "confirmations": 3, "block_height": 98},
        ]})

    def test_mainnet_utxos(self):
        routes = {
            f"{MAINNET}/unspent?active={ME_MAIN}&limit=1000": (200, {
                "unspent_outputs": [{
                    "tx_hash_big_endian": "dd", "tx_output_n": 0,
                    "value": 50000, "confirmations": 10,
                }],
            }),
            f"{MAINNET}/q/getblockcount": (200, "909"),
        }
        response, _ = self.call("/address/utxos", routes, ME_MAIN, "mainnet")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["utxos"], [
            {"txid": "dd", "vout": 0, "value_satoshi": 50000,
             "confirmations": 10, "block_height": 900},
        ])


if __name__ == "__main__":
    unittest.main()
