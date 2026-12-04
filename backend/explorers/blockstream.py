import requests


class BlockstreamClient:

    MAINNET_URL = "https://blockstream.info/api"
    TESTNET_URL = "https://blockstream.info/testnet/api"

    # Same Esplora API as Blockstream. Blockstream's testnet address
    # endpoints return HTTP 502 and its testnet tip lags far behind, so
    # testnet tries mempool.space first and falls back to Blockstream.
    MEMPOOL_TESTNET_URL = "https://mempool.space/testnet/api"

    def __init__(self, network="mainnet"):

        if network not in ("mainnet", "testnet"):
            raise ValueError(
                "Network must be mainnet or testnet"
            )

        self.network = network

        # Tried in this order; the next one only when the one before fails
        self.BASE_URLS = (
            [self.MEMPOOL_TESTNET_URL, self.TESTNET_URL]
            if network == "testnet"
            else [self.MAINNET_URL]
        )

        # First choice; kept for callers that build URLs themselves
        self.BASE_URL = self.BASE_URLS[0]

        self.session = requests.Session()

        self.session.headers.update({
            "Accept": "application/json"
        })

    def _get(self, endpoint):

        last_error = None

        for base_url in self.BASE_URLS:
            try:
                return self._get_from(base_url, endpoint)
            except RuntimeError as error:
                last_error = error
                print(f"Explorer failed ({base_url}): {error}")

        raise last_error

    def _get_from(self, base_url, endpoint):

        url = f"{base_url}/{endpoint.lstrip('/')}"

        try:
            response = self.session.get(
                url,
                timeout=(10, 20)
            )

            response.raise_for_status()

            content_type = response.headers.get(
                "Content-Type", ""
            )

            if "application/json" in content_type:
                return response.json()

            return response.text

        except requests.exceptions.Timeout as error:
            raise RuntimeError(  
                "Blockstream API connection timed out"
            ) from error

        except requests.exceptions.RequestException as error:
            raise RuntimeError(
                f"Blockstream API request failed: {error}"
            ) from error

    # ---------------------------------
    # GET ADDRESS INFORMATION
    # ---------------------------------

    def get_address_info(
        self,
        address,
        transaction_limit=10,
        utxo_limit=10
    ):

        if not address:
            raise ValueError(
                "Bitcoin address is required"
            )

        if transaction_limit < 0 or utxo_limit < 0:
            raise ValueError(
                "Transaction and UTXO limits cannot be negative"
            )

        address_data = self._get(
            f"address/{address}"
        )

        chain_stats = address_data.get(
            "chain_stats", {}
        )

        mempool_stats = address_data.get(
            "mempool_stats", {}
        )

        confirmed = (
            chain_stats.get("funded_txo_sum", 0)
            - chain_stats.get("spent_txo_sum", 0)
        )

        unconfirmed = (
            mempool_stats.get("funded_txo_sum", 0)
            - mempool_stats.get("spent_txo_sum", 0)
        )

        transactions = self._get(
            f"address/{address}/txs"
        )

        utxos = self._get(
            f"address/{address}/utxo"
        )

        return {
            "provider": "Blockstream",
            "network": "Bitcoin",
            "network_type": self.network,
            "address": address,
            "balance_satoshi": confirmed + unconfirmed,
            "balance_btc": (
                confirmed + unconfirmed
            ) / 100_000_000,
            "confirmed_balance_satoshi": confirmed,
            "unconfirmed_balance_satoshi": unconfirmed,
            "transaction_count": (
                chain_stats.get("tx_count", 0)
                + mempool_stats.get("tx_count", 0)
            ),
            "transactions": transactions[:transaction_limit],
            "utxo": utxos[:utxo_limit]
        }

    # ---------------------------------
    # GET TRANSACTION INFORMATION
    # ---------------------------------

    def get_transaction(self, tx_hash):

        if not tx_hash:
            raise ValueError(
                "Transaction hash is required"
            )

        return self._get(
            f"tx/{tx_hash}"
        )

    # ---------------------------------
    # GET BITCOIN NETWORK STATISTICS
    # ---------------------------------

    def get_bitcoin_stats(self):

        block_height = self._get(
            "blocks/tip/height"
        )

        return {
            "provider": "Blockstream",
            "network": "Bitcoin",
            "network_type": self.network,
            "best_block_height": int(block_height)
        }

    # ---------------------------------
    # GET FEE ESTIMATES
    # ---------------------------------

    def get_fee_estimates(self):

        return self._get(
            "fee-estimates"
        )

    # ---------------------------------
    # CLOSE SESSION
    # ---------------------------------

    def close(self):
        self.session.close()