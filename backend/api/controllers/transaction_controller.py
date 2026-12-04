import os
from datetime import date, datetime
from decimal import Decimal

from fastapi import HTTPException

from electrum.util import Satoshis

from Backend import settings  # noqa: F401  (loads .env)
from Backend.exceptions.wallet_exceptions import WalletError
from Backend.api.controllers.taproot_controller import (
    is_taproot,
    taproot_history,
)
from Backend.blockchain.bitcoin.send_manager import BitcoinSendManager
from Backend.security.wallet_creator import (
    ElectrumWalletCreator,
    check_requested_network,
)
from Backend.explorers.explorer_manager import ExplorerManager


def _json_safe(value):
    """Electrum history items hold Satoshis objects, which JSON cannot
    encode (the history API used to fail with a 500 as soon as a wallet had
    a transaction). Satoshis -> int satoshi; everything else unchanged."""
    if isinstance(value, Satoshis):
        return int(value.value)
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else str(value)
    if isinstance(value, bytes):
        return value.hex()
    return value


def get_transaction_history_controller(
    wallet_name: str,
    password: str,
    network: str = "testnet",
    seed_type: str | None = None
):
    """Get transaction history from the Electrum wallet."""
    creator = None

    try:
        network = check_requested_network(network)

        # Taproot address type: BDK wallet, not Electrum
        if is_taproot(seed_type):
            return taproot_history(wallet_name, password, network)

        creator = ElectrumWalletCreator()

        wallet = creator.open_wallet_of_type(
            wallet_name=wallet_name,
            password=password,
            network=network,
            seed_type=seed_type
        )

        # A wallet that was just loaded (server restart, first request) shows
        # 0 balance / no history until Electrum has synced it: wait for that
        # instead of returning empty data (WALLET_SYNCING after 30 s).
        BitcoinSendManager.wait_until_synced(wallet)

        history = _json_safe(dict(wallet.get_full_history()))

        return {
            "success": True,
            "network": network,
            "transactions": history
        }

    except WalletError:
        raise

    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        ) from exc

    finally:
        if creator is not None:
            creator.close()


def get_transaction_details_controller(
    tx_hash: str,
    network: str = "mainnet",
    wallet_name: str | None = None,
    password: str | None = None
):
    """Get transaction details from the selected explorer.

    With wallet_name + password the wallet passcode is verified first.
    """
    explorer = None
    creator = None

    try:
        network = check_requested_network(network)

        if wallet_name is not None:
            creator = ElectrumWalletCreator()
            creator.open_wallet(
                wallet_name=wallet_name,
                password=password,
                network=network
            )

        explorer = ExplorerManager(
            network=network,
            blockchain_api_key=os.getenv("BLOCKCHAIN_COM_API_KEY")
        )

        transaction = explorer.get_transaction(tx_hash)

        return {
            "success": True,
            "network": network,
            "transaction": transaction
        }

    except WalletError:
        raise

    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        ) from exc

    finally:
        if explorer is not None:
            explorer.close()
        if creator is not None:
            creator.close()
