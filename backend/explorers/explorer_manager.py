
from Backend.explorers.blockchain_com import (
    BlockchainComClient
)

from Backend.explorers.blockstream import (
    BlockstreamClient
)


class ExplorerManager:

    def __init__(
        self,
        network="mainnet",
        blockchain_api_key=None
    ):

        if network not in ("mainnet", "testnet"):
            raise ValueError(
                "Network must be mainnet or testnet"
            )

        self.network = network

        # Primary provider: Blockchain.com.
        self.blockchain = BlockchainComClient(
            api_key=blockchain_api_key
        )

        # Fallback provider: Blockstream.
        self.blockstream = BlockstreamClient(
            network=network
        )

    # ---------------------------------
    # PROVIDER SELECTION
    # ---------------------------------

    def _execute(self, method_name, *args, **kwargs):

        # Blockchain.com Testnet support is not established.
        # Use Blockstream directly for Testnet.
        if self.network == "testnet":

            print(
                "Explorer Provider: Blockstream (Testnet)"
            )

            return getattr(
                self.blockstream,
                method_name
            )(*args, **kwargs)

        # Mainnet: Try Blockchain.com first.
        # (Python clears the "except ... as" name after the block, so keep
        # the error in a variable of our own for the message below.)
        blockchain_failure = None
        try:

            method = getattr(
                self.blockchain,
                method_name
            )

            result = method(*args, **kwargs)

            print(
                "Explorer Provider: Blockchain.com"
            )

            return result

        except RuntimeError as blockchain_error:

            blockchain_failure = blockchain_error

            print(
                "Blockchain.com failed:",
                blockchain_error
            )

            print(
                "Switching to Blockstream fallback..."
            )

        # Mainnet fallback: Blockstream.
        try:

            method = getattr(
                self.blockstream,
                method_name
            )

            result = method(*args, **kwargs)

            print(
                "Explorer Provider: Blockstream"
            )

            return result

        except Exception as blockstream_error:

            raise RuntimeError(
                "Both blockchain explorer providers failed. "
                f"Blockchain.com error: {blockchain_failure}. "
                f"Blockstream error: {blockstream_error}"
            ) from blockstream_error

    # ---------------------------------
    # ADDRESS INFORMATION
    # ---------------------------------

    def get_address_info(
        self,
        address,
        transaction_limit=10,
        utxo_limit=10
    ):

        return self._execute(
            "get_address_info",
            address,
            transaction_limit=transaction_limit,
            utxo_limit=utxo_limit
        )

    # ---------------------------------
    # TRANSACTION INFORMATION
    # ---------------------------------

    def get_transaction(self, tx_hash):

        return self._execute(
            "get_transaction",
            tx_hash
        )

    # ---------------------------------
    # NETWORK STATISTICS
    # ---------------------------------

    def get_bitcoin_stats(self):

        return self.blockstream.get_bitcoin_stats()

    # ---------------------------------
    # FEE ESTIMATES
    # ---------------------------------

    def get_fee_estimates(self):

        return self.blockstream.get_fee_estimates()

    # ---------------------------------
    # CLOSE CLIENTS
    # ---------------------------------

    def close(self):

        self.blockchain.close()
        self.blockstream.close()
