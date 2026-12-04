from fastapi import HTTPException
from fastapi.responses import JSONResponse

from electrum import keystore
from electrum.mnemonic import normalize_text, calc_seed_type

from Backend import settings
from Backend.exceptions.wallet_exceptions import WalletError
from Backend.security.seed_manager import SeedManager
from Backend.security.wallet_creator import (
    ElectrumWalletCreator,
    check_requested_network,
    detect_seed_type,
    is_bip39_wallet,
)


# Seeds a user may create / restore a Coinstep wallet from. Other Electrum
# seed types only exist as hidden companion wallets.
USER_SEED_TYPES = ("segwit", "bip39")


def _check_user_seed(seed):
    """Seed type of a user-entered seed, or an error message."""
    seed_type = detect_seed_type(seed)
    if not seed_type:
        return None, "Invalid seed"
    if seed_type not in USER_SEED_TYPES:
        return None, "Only Electrum SegWit or BIP39 seeds are supported"
    return seed_type, None


def generate_wallet_seed_controller(network: str | None = None):
    """Generate an Electrum SegWit seed phrase.

    Electrum seeds are the same for mainnet and testnet (the network only
    changes the derived addresses), so one generator serves both.
    """
    if network is not None:
        try:
            network = settings.normalize_network(network)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    try:
        seed_manager = SeedManager()
        # Random 12-word BIP39 seed. All four address types come from it.
        result = seed_manager.generate_seed()

        # Same checks create/restore apply later
        seed_type, seed_error = _check_user_seed(result["seed"])
        if (
            not result["valid"]
            or seed_error
            or seed_type != result["seed_type"]
        ):
            raise RuntimeError("Generated seed validation failed")

        response = {
            "success": True,
            "seed": result["seed"],
            "seed_type": result["seed_type"],
            "word_count": result["word_count"]
        }
        if network is not None:
            response["network"] = network
        return response

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Unable to generate wallet seed"
        ) from exc


def validate_seed_controller(seed: str):
    """Check a seed BEFORE create/restore, with the same rules create uses.

    Never echoes the seed back.
    """
    normalized = normalize_text(seed or "")

    seed_type, message = _check_user_seed(normalized)

    if seed_type is not None:
        return {
            "success": True,
            "valid": True,
            "seed_type": seed_type,
            "word_count": len(normalized.split()),
            "message": "Seed is valid"
        }

    return JSONResponse(
        status_code=400,
        content={
            "success": False,
            "valid": False,
            "message": message,
            "detail": message,
            "error_code": "INVALID_SEED"
        }
    )


def wallet_status_controller(
    wallet_names: list[str],
    network: str | None = None
):
    """Which of these wallets exist on THIS instance, and which are open."""
    try:
        network = check_requested_network(network)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        "success": True,
        "network": network,
        "wallets": ElectrumWalletCreator.wallet_status(wallet_names)
    }


def create_wallet_controller(
    seed: str,
    password: str,
    wallet_name: str,
    network: str = "testnet",
    seed_extension: str | None = None
):
    """Create a new encrypted Electrum wallet."""
    creator = None

    try:
        network = check_requested_network(network)

        _seed_type, seed_error = _check_user_seed(normalize_text(seed or ""))
        if seed_error:
            return JSONResponse(
                status_code=400,
                content={
                    "success": False,
                    "message": seed_error,
                    "detail": seed_error,
                    "error_code": "INVALID_SEED"
                }
            )

        creator = ElectrumWalletCreator()

        wallet, seed = creator.create_wallet(
            seed=seed,
            password=password,
            wallet_name=wallet_name,
            network=network,
            seed_extension=seed_extension
        )

        address = wallet.get_receiving_address()

        # Hidden standard / 2fa / 2fa_segwit wallets, derived from the seed
        creator.ensure_companion_wallets(wallet_name, password, wallet)

        return {
            "success": True,
            "message": "Wallet created successfully",
            "wallet_name": wallet_name,
            "network": network,
            "address": address
        }

    except FileExistsError:
        message = "Wallet already exists"
        return JSONResponse(
            status_code=409,
            content={
                "success": False,
                "message": message,
                "detail": message,
                "error_code": "WALLET_ALREADY_EXISTS"
            }
        )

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


def restore_wallet_controller(
    seed: str,
    password: str,
    wallet_name: str,
    network: str = "testnet",
    seed_extension: str | None = None
):
    """Restore a wallet from an existing Electrum seed."""
    return create_wallet_controller(
        seed=seed,
        password=password,
        wallet_name=wallet_name,
        network=network,
        seed_extension=seed_extension
    )


def open_wallet_controller(
    wallet_name: str,
    password: str,
    network: str = "testnet"
):
    """Open an existing encrypted wallet."""
    creator = None

    try:
        network = check_requested_network(network)
        creator = ElectrumWalletCreator()

        wallet = creator.open_wallet(
            wallet_name=wallet_name,
            password=password,
            network=network
        )

        address = wallet.get_receiving_address()

        return {
            "success": True,
            "message": "Wallet opened successfully",
            "wallet_name": wallet_name,
            "network": network,
            "address": address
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

# Readable names for the Wallet Details page
_SCRIPT_TYPES = {
    "p2wpkh": "Native SegWit (p2wpkh)",
    "p2wpkh-p2sh": "Nested SegWit (p2wpkh-p2sh)",
    "p2pkh": "Legacy (p2pkh)",
    "p2sh": "Legacy multisig (p2sh)",
    "p2wsh": "SegWit multisig (p2wsh)",
    "p2tr": "Taproot (p2tr)",
}
_SEED_TYPES = {
    "segwit": "Electrum SegWit",
    "standard": "Electrum Standard",
    "2fa": "Electrum 2FA",
    "2fa_segwit": "Electrum 2FA SegWit",
    "bip39": "BIP39",
    "bip44": "BIP39",
    "bip49": "BIP39",
    "bip84": "BIP39",
}


def wallet_details_controller(
    wallet_name: str,
    password: str,
    network: str = "testnet",
    seed_type: str | None = None
):
    """Read-only wallet information (like Electrum's Wallet -> Information).

    SECURITY: never returns the seed, the custom words or private keys.
    The password is only used to open the wallet.
    """
    creator = None

    try:
        network = check_requested_network(network)
        creator = ElectrumWalletCreator()

        # Taproot is a BDK wallet, not Electrum: its own BIP86 account
        if str(seed_type or "").strip().lower() == "taproot":
            account = creator.taproot_account(
                wallet_name, password, network
            )
            return {
                "success": True,
                "wallet_name": wallet_name,
                "network": network,
                "wallet_type": "standard",
                "script_type": "p2tr",
                "script_type_label": _SCRIPT_TYPES["p2tr"],
                "seed_type": "taproot",
                "seed_type_label": "BIP39",
                "has_seed": True,
                "has_seed_extension": account["has_seed_extension"],
                "derivation_path": account["derivation_path"],
                "address": account["address"],
                "address_derivation_path": account["address_derivation_path"],
                "master_public_key": account["master_public_key"],
            }

        # Also checks the password (and the wrong-password lockout).
        # seed_type picks the address type (hidden companion wallet).
        wallet = creator.open_wallet_of_type(
            wallet_name=wallet_name,
            password=password,
            network=network,
            seed_type=seed_type
        )
        keystore_ = wallet.keystore

        script_type = getattr(wallet, "txin_type", None)
        # Companion keystores have no seed of their own: report the type
        # that was asked for
        seed_type = (
            keystore_.get_seed_type()
            if hasattr(keystore_, "get_seed_type")
            else None
        ) or seed_type or "segwit"
        if is_bip39_wallet(wallet):
            seed_type = "bip39"

        # The receiving address the app shows now, and its own full path
        # (wallet path + "/0/<index>")
        wallet_path = keystore_.get_derivation_prefix()
        address = wallet.get_unused_address() or wallet.get_receiving_address()
        address_suffix = wallet.get_address_path_str(address)
        address_path = (
            f"{wallet_path.rstrip('/')}{address_suffix[1:]}"
            if wallet_path and address_suffix
            else None
        )

        # Only whether custom words exist; the words never leave the server
        has_seed_extension = False
        if wallet.has_seed() and hasattr(keystore_, "get_passphrase"):
            has_seed_extension = bool(keystore_.get_passphrase(password))

        return {
            "success": True,
            "wallet_name": wallet_name,
            "network": network,
            "wallet_type": wallet.wallet_type,
            "script_type": script_type,
            "script_type_label": _SCRIPT_TYPES.get(script_type, script_type),
            "seed_type": seed_type,
            "seed_type_label": _SEED_TYPES.get(seed_type, seed_type),
            "has_seed": wallet.has_seed(),
            "has_seed_extension": has_seed_extension,
            "derivation_path": wallet_path,
            "address": address,
            "address_derivation_path": address_path,
            "master_public_key": keystore_.get_master_public_key(),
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


def _run_wallet_action(action):
    """Shared error handling for the Wallet Details actions."""
    creator = None
    try:
        creator = ElectrumWalletCreator()
        return action(creator)
    except WalletError:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        if creator is not None:
            creator.close()


def reveal_seed_controller(
    wallet_name: str,
    password: str,
    network: str = "testnet"
):
    """Seed words (+ custom words) for the Show seed page.

    SECURITY: returned only after the password is checked. Never logged.
    """
    def action(creator):
        network_ = check_requested_network(network)
        seed, seed_extension = creator.reveal_seed(
            wallet_name=wallet_name,
            password=password,
            network=network_
        )
        return {
            "success": True,
            "wallet_name": wallet_name,
            "network": network_,
            "seed": seed,
            "seed_extension": seed_extension or None,
        }

    return _run_wallet_action(action)


def change_wallet_password_controller(
    wallet_name: str,
    old_password: str,
    new_password: str,
    network: str = "testnet"
):
    """Re-encrypt one wallet (on one network) with a new password."""
    def action(creator):
        network_ = check_requested_network(network)
        creator.change_password(
            wallet_name=wallet_name,
            old_password=old_password,
            new_password=new_password,
            network=network_
        )
        return {
            "success": True,
            "message": "Wallet password changed",
            "wallet_name": wallet_name,
            "network": network_,
        }

    return _run_wallet_action(action)


def delete_wallet_controller(
    wallet_name: str,
    password: str,
    network: str = "testnet"
):
    """Delete one wallet's file on one network, after the password check."""
    def action(creator):
        network_ = check_requested_network(network)
        deleted = creator.delete_wallet(
            wallet_name=wallet_name,
            password=password,
            network=network_
        )
        return {
            "success": True,
            "message": "Wallet deleted" if deleted else "Wallet was not there",
            "wallet_name": wallet_name,
            "network": network_,
            "deleted": deleted,
        }

    return _run_wallet_action(action)


def rename_wallet_controller(
    wallet_name: str,
    new_name: str,
    password: str,
    network: str = "testnet"
):
    """Rename one wallet (on one network), after the password check."""
    def action(creator):
        network_ = check_requested_network(network)
        renamed = creator.rename_wallet(
            wallet_name=wallet_name,
            new_name=new_name,
            password=password,
            network=network_
        )
        return {
            "success": True,
            "message": "Wallet renamed" if renamed else "Nothing to change",
            "wallet_name": new_name.strip(),
            "network": network_,
            "renamed": renamed,
        }

    return _run_wallet_action(action)


def wallet_addresses_controller(
    wallet_name: str,
    password: str,
    network: str = "testnet"
):
    """Receiving address of each of the four address types.

    SECURITY: addresses only; the hidden companion seeds and all private
    keys stay on the server.
    """
    def action(creator):
        network_ = check_requested_network(network)
        addresses = creator.get_all_addresses(
            wallet_name=wallet_name,
            password=password,
            network=network_
        )
        return {
            "success": True,
            "wallet_name": wallet_name,
            "network": network_,
            "addresses": addresses,
        }

    return _run_wallet_action(action)


def address_public_key_controller(
    wallet_name: str,
    password: str,
    address: str,
    network: str = "testnet"
):
    """Public key of an address of this wallet (null when not its own)."""
    def action(creator):
        network_ = check_requested_network(network)
        public_key = creator.address_public_key(
            wallet_name=wallet_name,
            password=password,
            address=address.strip(),
            network=network_
        )
        return {
            "success": True,
            "wallet_name": wallet_name,
            "network": network_,
            "address": address.strip(),
            "public_key": public_key,
        }

    return _run_wallet_action(action)


def reveal_private_key_controller(
    wallet_name: str,
    password: str,
    network: str = "testnet",
    seed_type: str | None = None
):
    """Master private key for the Wallet Details page.

    SECURITY: returned only after the password is checked. Never logged.
    """
    def action(creator):
        network_ = check_requested_network(network)
        private_key = creator.reveal_master_private_key_of_type(
            wallet_name=wallet_name,
            password=password,
            network=network_,
            seed_type=seed_type
        )
        return {
            "success": True,
            "wallet_name": wallet_name,
            "network": network_,
            "master_private_key": private_key,
        }

    return _run_wallet_action(action)