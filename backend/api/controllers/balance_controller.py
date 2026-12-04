from decimal import Decimal
from fastapi import HTTPException

from Backend.exceptions.wallet_exceptions import WalletError
from Backend.api.controllers.taproot_controller import (
    is_taproot,
    taproot_balance,
)
from Backend.blockchain.bitcoin.send_manager import BitcoinSendManager
from Backend.security.wallet_creator import (
    ElectrumWalletCreator,
    check_requested_network,
)


def get_wallet_balance_controller(
    wallet_name: str,
    password: str,
    network: str = "testnet",
    seed_type: str | None = None
):
    """Get the Bitcoin wallet balance."""
    creator = None

    try:
        network = check_requested_network(network)

        # Taproot address type: BDK wallet, not Electrum
        if is_taproot(seed_type):
            return taproot_balance(wallet_name, password, network)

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

        confirmed, unconfirmed, unmatured = wallet.get_balance()

        satoshi = Decimal("100000000")

        confirmed_btc = Decimal(confirmed) / satoshi
        unconfirmed_btc = Decimal(unconfirmed) / satoshi
        unmatured_btc = Decimal(unmatured) / satoshi

        total_btc = (
            confirmed_btc
            + unconfirmed_btc
            + unmatured_btc
        )

        return {
            "success": True,
            "network": network,
            "currency": "BTC",
            "confirmed_balance": str(confirmed_btc),
            "unconfirmed_balance": str(unconfirmed_btc),
            "unmatured_balance": str(unmatured_btc),
            "total_balance": str(total_btc)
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