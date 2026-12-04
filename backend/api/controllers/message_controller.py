"""Sign / verify message. SECURITY: never log the password or message."""

import logging

from fastapi import HTTPException

from Backend.exceptions.wallet_exceptions import (
    AddressNotInWalletError,
    AddressTypeNotSupportedError,
    WalletError,
)
from Backend.security import bip322, message_signer
from Backend.security.wallet_creator import (
    ElectrumWalletCreator,
    activate_network,
    check_requested_network,
)

log = logging.getLogger(__name__)


def _run(action):
    try:
        return action()
    except (HTTPException, WalletError):
        raise
    except ValueError as exc:  # wrong network / wallet name
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        # Type only: the text could contain request data
        log.error("Message request failed: %s", type(exc).__name__)
        raise HTTPException(
            status_code=500, detail="Could not process the message"
        ) from exc


def _find_signing_wallet(
    creator, wallet_name, password, network, seed_type, address
):
    """Electrum wallet (main or companion) that owns the address."""
    main_wallet = creator.open_wallet(
        wallet_name=wallet_name, password=password, network=network
    )
    # Before any companion is touched: those are derived from the seed
    message_signer.require_signing_wallet(main_wallet)

    if seed_type and seed_type.strip():
        return creator.open_wallet_of_type(
            wallet_name=wallet_name,
            password=password,
            network=network,
            seed_type=seed_type,
        )

    if main_wallet.is_mine(address):
        return main_wallet
    companions = creator.ensure_companion_wallets(
        wallet_name, password, main_wallet
    )
    for wallet in companions.values():
        if wallet.is_mine(address):
            return wallet
    raise AddressNotInWalletError()


def _sign_taproot(creator, wallet_name, password, network, address, message):
    """BIP322 signature with the wallet's Taproot (BDK) address type."""
    main_wallet = creator.open_wallet(
        wallet_name=wallet_name, password=password, network=network
    )
    # Before the Taproot keys are derived from the seed
    message_signer.require_signing_wallet(main_wallet)

    with creator.taproot_session(wallet_name, password, network) as taproot:
        return message_signer.sign_taproot_message(taproot, address, message)


def sign_message_controller(
    wallet_name, password, address, message,
    network="testnet", seed_type=None
):
    def action():
        network_ = check_requested_network(network)
        activate_network()
        message_signer.check_message(message)
        address_ = message_signer.check_address(address, network_)
        taproot = message_signer.is_taproot_address(address_)
        if str(seed_type or "").strip().lower() == "taproot" and not taproot:
            raise AddressNotInWalletError()

        creator = ElectrumWalletCreator()
        signature_legacy = None  # only BIP322 (Taproot) has two forms
        try:
            if taproot:
                signature = _sign_taproot(
                    creator, wallet_name, password, network_, address_,
                    message,
                )
                signature_legacy = bip322.unprefixed(signature)
            else:
                wallet = _find_signing_wallet(
                    creator, wallet_name, password, network_, seed_type,
                    address_,
                )
                signature = message_signer.sign_message(
                    wallet, address_, message, password
                )
        finally:
            creator.close()

        return {
            "success": True,
            "wallet_name": wallet_name,
            "network": network_,
            "address": address_,
            "message": message,
            "signature": signature,
            # Taproot: same signature without "smp", for older BIP322
            # tools. None for the other address types (one form only).
            "signature_legacy": signature_legacy,
        }

    return _run(action)


def verify_message_controller(address, message, signature, network="testnet"):
    def action():
        network_ = check_requested_network(network)
        activate_network()
        address_ = message_signer.check_address(address, network_)
        valid = message_signer.verify_message(address_, message, signature)
        return {
            "success": True,
            "network": network_,
            "valid": valid,
            "message": (
                "Signature verified" if valid
                else "Signature verification failed"
            ),
        }

    return _run(action)
