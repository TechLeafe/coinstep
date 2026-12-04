
import requests


class BlockchainComClient:

    BASE_URL = (
        "https://api.blockchain.info/explorer-gateway-kt"
    )

    def __init__(self, api_key=None):

        self.api_key = api_key

        self.session = requests.Session()

        self.session.headers.update({
            "Accept": "application/json",
            "Content-Type": "application/json"
        })

        if self.api_key:
            self.session.headers.update({
                "X-Explorer-Auth-Key": self.api_key
            })

    def _post(self, endpoint, payload):

        url = f"{self.BASE_URL}/{endpoint.lstrip('/')}"

        try:
            response = self.session.post(
                url,
                json=payload,
                timeout=(10, 20)
            )

            response.raise_for_status()

            data = response.json()

            if not isinstance(data, dict):
                raise RuntimeError(
                    "Invalid JSON response from Blockchain.com"
                )

            return data

        except requests.exceptions.Timeout as error:
            raise RuntimeError(
                "Blockchain.com API connection timed out"
            ) from error

        except requests.exceptions.RequestException as error:
            raise RuntimeError(
                f"Blockchain.com API request failed: {error}"
            ) from error

        except ValueError as error:
            raise RuntimeError(
                "Blockchain.com returned invalid JSON"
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

        if not 1 <= transaction_limit <= 50:
            raise ValueError(
                "Transaction limit must be between 1 and 50"
            )

        if utxo_limit < 0:
            raise ValueError(
                "UTXO limit cannot be negative"
            )

        # Get address balance.
        address_data = self._post(
            "btc/address",
            {
                "address": address
            }
        )

        # Get address transactions.
        transaction_data = self._post(
            "btc/address/transactions",
            {
                "address": address,
                "limit": transaction_limit,
                "offset": 0
            }
        )

        required_fields = (
            "confirmed",
            "unconfirmed"
        )

        if not all(
            field in address_data
            for field in required_fields
        ):
            raise RuntimeError(
                "Blockchain.com returned incomplete address balance data"
            )

        confirmed = int(address_data["confirmed"])
        unconfirmed = int(address_data["unconfirmed"])

        total = confirmed + unconfirmed

        transactions = transaction_data.get(
            "transactions", []
        )

        if not isinstance(transactions, list):
            raise RuntimeError(
                "Invalid transaction list from Blockchain.com"
            )

        return {
            "provider": "Blockchain.com",
            "network": "Bitcoin",
            "network_type": "mainnet",
            "address": address,
            "balance_satoshi": total,
            "balance_btc": total / 100_000_000,
            "confirmed_balance_satoshi": confirmed,
            "unconfirmed_balance_satoshi": unconfirmed,
            "transaction_count": address_data.get(
                "txCount", 0
            ),
            "utxo_count": address_data.get(
                "utxo", 0
            ),
            "transactions": transactions[:transaction_limit],

            # Blockchain.com's documented address endpoint
            # provides a UTXO count, not the individual UTXOs.
            "utxo": []
        }

    # ---------------------------------
    # GET TRANSACTION INFORMATION
    # ---------------------------------

    def get_transaction(self, tx_hash):

        if not tx_hash:
            raise ValueError(
                "Transaction hash is required"
            )

        return self._post(
            "btc/transaction",
            {
                "txId": tx_hash
            }
        )

    # ---------------------------------
    # CLOSE SESSION
    # ---------------------------------

    def close(self):

        self.session.close()
