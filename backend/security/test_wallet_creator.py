import io
import os
import sys
import time
from contextlib import redirect_stdout
from datetime import datetime

from btclib import bms
from dotenv import load_dotenv
from electrum import bitcoin
from electrum.mnemonic import normalize_text
from electrum.wallet import Multisig_Wallet

from Backend.blockchain.bitcoin.send_manager import BitcoinSendManager
from Backend.blockchain.bitcoin.message_signer import (
    addresses_from_wif,
    sign_bip322,
    sign_bitcoin_message,
    verify_bitcoin_message,
)
from Backend.explorers.explorer_manager import ExplorerManager
from Backend.market_data.price_manager import PriceManager
from Backend.security.seed_manager import SeedManager
from Backend.security.wallet_creator import (
    ElectrumWalletCreator,
    activate_network,
    detect_seed_type,
)


load_dotenv()

SATOSHIS_PER_BTC = 100_000_000

SEED_TYPE_LABELS = {
    "standard": "Standard (Legacy P2PKH, address starts with 1 / m,n)",
    "segwit": "SegWit (Native P2WPKH, address starts with bc1q / tb1q)",
    "2fa": "2FA Legacy (TrustedCoin 2-of-3 multisig P2SH)",
    "2fa_segwit": "2FA SegWit (TrustedCoin 2-of-3 multisig P2WSH)",
    "bip39": "BIP39 (Native SegWit BIP84, address starts with bc1q / tb1q)",
}

# Seeds a user may create / restore from (same as the API), and their length
USER_SEED_TYPES = ("segwit", "bip39")
SEED_WORD_COUNT = 12


def display_explorer_information(explorer_manager, address):
    """Display blockchain explorer information."""

    print("\n================================")
    print("       BLOCKCHAIN EXPLORER")
    print("================================")

    try:
        # Capture internal explorer messages to avoid duplicate provider output.
        with redirect_stdout(io.StringIO()):
            explorer_data = explorer_manager.get_address_info(
                address,
                transaction_limit=5,
                utxo_limit=5,
            )

        print("Explorer Provider:", explorer_data.get("provider", "Unknown"))

        confirmed = explorer_data.get("confirmed_balance_satoshi")
        unconfirmed = explorer_data.get("unconfirmed_balance_satoshi")
        balance_btc = explorer_data.get("balance_btc", 0)

        transactions = explorer_data.get("transactions", [])
        utxos = explorer_data.get("utxo", [])

        print("Network:", explorer_data.get("network_type", "Unknown").capitalize())
        print("Bitcoin Address:", address)

        print("\nExplorer Balance:")
        print(f"Total: {balance_btc:.8f} BTC")

        if confirmed is not None:
            print(f"Confirmed: {confirmed / SATOSHIS_PER_BTC:.8f} BTC")

        if unconfirmed is not None:
            print(f"Unconfirmed: {unconfirmed / SATOSHIS_PER_BTC:.8f} BTC")

        print("\nTransaction Information:")
        print("Total Transactions:", explorer_data.get("transaction_count", 0))
        print("Transactions Retrieved:", len(transactions))

        for index, transaction in enumerate(transactions, start=1):
            print(f"\nTransaction {index}:")
            print(transaction)

        print("\nUTXO Information:")
        print("UTXO Count:", explorer_data.get("utxo_count", len(utxos)))
        print("UTXOs Retrieved:", len(utxos))

        for index, utxo in enumerate(utxos, start=1):
            print(f"\nUTXO {index}:")
            print(utxo)

    except Exception as error:
        print("\nExplorer lookup failed:", error)
        print("Electrum wallet information is still available.")


def select_seed():
    """Create or restore an Electrum SegWit seed.

    Returns None after a message option (3 / 4): those need no wallet.
    """

    print("\n================================")
    print("       COINSTEP WALLET")
    print("================================")
    print("1. Create a new wallet")
    print("2. Restore an existing wallet")
    print("3. Sign a message (with a private key)")
    print("4. Verify a message")

    choice = input("\nChoose an option (1-4): ").strip()

    if choice == "3":
        sign_message_with_key(select_network())
        return None

    if choice == "4":
        verify_message(select_network())
        return None

    if choice == "1":

        # Random 12-word Electrum SegWit or BIP39 seed (same as the
        # /wallet/seed/generate API)
        seed_data = SeedManager().generate_seed()

        seed = (
            seed_data["seed"]
            if isinstance(seed_data, dict)
            else seed_data
        )

        seed = normalize_text(seed)

        print("\nYour new 12-word seed phrase:")
        print(seed)

        print(
            "\nIMPORTANT: Write it down and store it securely. "
            "Never share it."
        )

        confirmation = normalize_text(
            input("\nConfirm your seed phrase: ").strip()
        )

        if confirmation != seed:
            expected_words = seed.split()
            typed_words = confirmation.split()

            if len(typed_words) != len(expected_words):
                raise ValueError(
                    "Seed confirmation does not match: expected "
                    f"{len(expected_words)} words, got {len(typed_words)}."
                )

            for position, (expected, typed) in enumerate(
                zip(expected_words, typed_words), start=1
            ):
                if expected != typed:
                    raise ValueError(
                        "Seed confirmation does not match: word "
                        f"{position} should be '{expected}', "
                        f"you typed '{typed}'."
                    )

    elif choice == "2":

        seed = normalize_text(
            input(
                "\nEnter your 12-word seed (Electrum SegWit or BIP39): "
            ).strip()
        )

    else:
        raise ValueError("Invalid wallet option.")

    word_count = len(seed.split())

    if word_count != SEED_WORD_COUNT:
        raise ValueError(
            f"Seed must have {SEED_WORD_COUNT} words, got {word_count}."
        )

    seed_type = detect_seed_type(seed)

    if not seed_type:
        raise ValueError("Invalid seed.")

    if seed_type not in USER_SEED_TYPES:
        raise ValueError(
            "Only Electrum SegWit or BIP39 seeds are supported."
        )

    print("\nSeed Type:", SEED_TYPE_LABELS.get(seed_type, seed_type))

    return seed


def display_address_keys(wallet, address, password):
    """Show the public and private key(s) behind a receiving address.

    Single-key wallets (standard / segwit) have one key pair per address.
    2FA wallets are 2-of-3 multisig: three public keys per address; this
    wallet holds the private keys of the first two, the third belongs to
    TrustedCoin.
    """

    if not isinstance(wallet, Multisig_Wallet):
        print("Public Key:", wallet.get_public_key(address))
        print("Private Key:", wallet.export_private_key(address, password))

    else:
        # 2FA wallet: show only the wallet's own primary key (x1) as one
        # key pair. The multisig address itself is built from 3 keys.
        der_suffix = [int(i) for i in wallet.get_address_index(address)]
        primary_key = wallet.get_keystores()[0]

        private_key, compressed = primary_key.get_private_key(
            der_suffix, password
        )

        print(
            "Public Key:",
            primary_key.derive_pubkey(*der_suffix).hex(),
        )
        print(
            "Private Key:",
            bitcoin.serialize_privkey(
                private_key, compressed, "p2pkh", internal_use=True
            ),
        )

    print(
        "WARNING: Never share your private key. "
        "Anyone with it can spend the coins at this address."
    )


def select_network():
    """Select Bitcoin Mainnet or Testnet."""

    print("\nSelect Bitcoin Network:")
    print("1. Testnet")
    print("2. Mainnet")

    choice = input("\nChoose network (1 or 2): ").strip()

    if choice == "1":
        network = "testnet"

    elif choice == "2":
        network = "mainnet"

        print("\nWARNING: Mainnet uses REAL Bitcoin.")

        confirmation = input(
            "Continue with Mainnet? (yes/no): "
        ).strip().lower()

        if confirmation != "yes":
            raise ValueError("Mainnet selection cancelled.")

    else:
        raise ValueError("Invalid network selection.")

    print(f"\nSelected Network: {network.capitalize()}")

    return network


def wait_for_wallet_sync(creator, wallet, timeout_seconds=300):
    # 300s: the first mainnet run downloads block headers and can take
    # longer than 2 minutes.
    """Wait for Electrum network connection and wallet synchronization."""

    print("\nWaiting for network connection and wallet synchronization...")

    start_time = time.time()

    while time.time() - start_time < timeout_seconds:

        network = creator.daemon.network

        network_connected = (
            network is not None and network.is_connected()
        )

        wallet_synced = wallet.is_up_to_date()

        print(
            f"\rNetwork: {network_connected} | Wallet Sync: {wallet_synced}",
            end="",
            flush=True,
        )

        if network_connected and wallet_synced:
            print("\nWallet synchronization completed!")
            return

        time.sleep(2)

    raise TimeoutError("Wallet synchronization timed out.")


def display_wallet_balance(wallet, send_manager):
    """Display total Electrum wallet balance."""

    confirmed, unconfirmed, unmatured = wallet.get_balance()

    total_satoshi = confirmed + unconfirmed + unmatured

    total_btc = send_manager.convert_satoshi_to_btc(total_satoshi)

    print("\nElectrum Wallet Balance:")
    print(f"Wallet balance: {total_btc:.8f} BTC")

    return total_btc


def display_market_value(price_manager, total_btc):
    """Display live BTC market price and estimated wallet value."""

    price_data = price_manager.get_btc_price("INR")

    live_price = float(price_data["price"])

    wallet_value = float(total_btc) * live_price

    print("Market price: BTC/INR")
    print(f"Live price: ₹{live_price:,.2f}")
    print(f"Wallet value: ₹{wallet_value:,.2f}")
    print("Price provider:", price_data.get("provider", "Unknown"))

    return price_data


def send_bitcoin(wallet, creator, send_manager, password, network):
    """Validate, create, confirm, sign and broadcast Bitcoin transaction."""

    print("\n================================")
    print("          SEND BITCOIN")
    print("================================")

    receiver_address = input(
        "\nEnter receiver Bitcoin address: "
    ).strip()

    amount = input("Enter BTC amount: ").strip()

    validation = send_manager.validate_transaction(
        wallet,
        receiver_address,
        amount,
    )

    print("\nTransaction Validation Successful!")
    print("Receiver:", validation["receiver_address"])
    print("Amount:", validation["amount"], "BTC")
    print("Available Balance:", validation["balance"], "BTC")

    transaction = send_manager.create_transaction(
        wallet,
        receiver_address,
        amount,
    )

    fee_satoshi = transaction.get_fee()

    if fee_satoshi is None:
        raise ValueError("Transaction fee estimation failed.")

    fee_btc = send_manager.convert_satoshi_to_btc(fee_satoshi)

    print("\nTransaction Created Successfully!")
    print("Receiver:", receiver_address)
    print("Amount:", amount, "BTC")
    print("Estimated Fee:", fee_btc, "BTC")

    confirmation = input(
        "\nConfirm Bitcoin send? (yes/no): "
    ).strip().lower()

    if confirmation != "yes":
        print("\nTransaction cancelled.")
        return

    # sign_and_broadcast now runs the broadcast on the Electrum loop itself
    txid = send_manager.sign_and_broadcast(
        wallet,
        transaction,
        password,
        creator.loop,
    )

    print("\nBitcoin broadcast successful!")
    print("Transaction ID:", txid)

    if network == "testnet":
        print(
            "Verify transaction: "
            "https://mempool.space/testnet/tx/" + txid
        )
    else:
        print(
            "Verify transaction: "
            "https://mempool.space/tx/" + txid
        )

    print(
        "\nThe wallet balance may update after the next synchronization."
    )


# --------------------------------------------------
# Sign / verify message
# --------------------------------------------------
ADDRESS_TYPE_CHOICES = {
    "1": ("p2pkh", "Legacy (P2PKH)"),
    "2": ("p2sh-p2wpkh", "Nested SegWit (P2SH-P2WPKH)"),
    "3": ("p2wpkh", "Native SegWit (P2WPKH)"),
    "4": ("p2tr", "Taproot (P2TR)"),
}


def _sign_and_show(private_key, address, network):
    # Not stripped: every character of a message counts
    message = input("\nEnter message to sign: ")

    if not message:
        raise ValueError("Message cannot be empty.")

    signature = sign_bitcoin_message(private_key, address, message, network)

    print("\nMessage signed successfully!")
    print("Address:", address)
    print("Message:", message)
    print("Signature:", signature)
    print(
        "Verified:",
        verify_bitcoin_message(address, message, signature, network),
    )


def sign_message_with_key(network):
    """Sign with a pasted private key, for any of its four addresses."""

    print("\n================================")
    print("          SIGN MESSAGE")
    print("================================")

    # Electrum shows keys as "p2wpkh:<WIF>": only the WIF is needed
    private_key = input(
        "\nEnter private key (WIF): "
    ).strip().split(":")[-1]

    addresses = addresses_from_wif(private_key, network)

    print("\nSelect address type:")
    for number, (address_type, label) in ADDRESS_TYPE_CHOICES.items():
        print(f"{number}. {label}: {addresses[address_type]}")

    choice = input("\nChoose address type (1-4): ").strip()

    if choice not in ADDRESS_TYPE_CHOICES:
        raise ValueError("Invalid address type.")

    _sign_and_show(
        private_key, addresses[ADDRESS_TYPE_CHOICES[choice][0]], network
    )


def sign_message_with_wallet(wallet, address, password, network):
    """Sign with the wallet's current receiving address."""

    print("\n================================")
    print("          SIGN MESSAGE")
    print("================================")
    print("Signing Address:", address)

    private_key = wallet.export_private_key(address, password)

    _sign_and_show(private_key.split(":")[-1], address, network)


def verify_message(network):
    """Verify a message signature (format is detected)."""

    print("\n================================")
    print("         VERIFY MESSAGE")
    print("================================")

    address = input("\nEnter Bitcoin address: ").strip()
    message = input("Enter message: ")
    signature = input("Enter signature: ").strip()

    if verify_bitcoin_message(address, message, signature, network):
        print("\nVALID: the signature matches this address and message.")
    else:
        print("\nINVALID: the signature does not match.")


def wallet_menu(wallet, creator, send_manager, password, network, address):
    """Actions on the open wallet, until Exit."""

    while True:
        print("\n================================")
        print("          WALLET MENU")
        print("================================")
        print("1. Send Bitcoin")
        print("2. Sign message")
        print("3. Verify message")
        print("4. Exit")

        choice = input("\nChoose an option (1-4): ").strip()

        try:
            if choice == "1":
                send_bitcoin(
                    wallet=wallet,
                    creator=creator,
                    send_manager=send_manager,
                    password=password,
                    network=network,
                )
            elif choice == "2":
                sign_message_with_wallet(wallet, address, password, network)
            elif choice == "3":
                verify_message(network)
            elif choice == "4":
                return
            else:
                print("Invalid option.")

        except Exception as error:
            print("\nOperation failed:", error)


def create_or_restore_wallet(price_manager):

    creator = None
    explorer_manager = None

    try:

        seed = select_seed()

        if seed is None:
            return

        price_manager.start_auto_refresh(currency="INR")

        password = input("\nEnter wallet password: ")

        if not password:
            raise ValueError("Wallet password cannot be empty.")

        network = select_network()

        # The wallet creator serves the network in COINSTEP_NETWORK
        # (default: testnet). Electrum supports one network per process,
        # so set it here, before the Electrum daemon is started.
        os.environ["COINSTEP_NETWORK"] = network
        activate_network()

        wallet_name = "coinstep_" + datetime.now().strftime(
            "%Y%m%d_%H%M%S_%f"
        )

        creator = ElectrumWalletCreator("wallets")

        wallet, _ = creator.create_wallet(
            seed=seed,
            password=password,
            wallet_name=wallet_name,
            network=network,
        )

        wait_for_wallet_sync(creator, wallet)

        address = wallet.get_receiving_address()

        print("\n================================")
        print("       COINSTEP WALLET")
        print("================================")

        print("Wallet created/restored successfully!")
        print(
            "Wallet Type:",
            SEED_TYPE_LABELS.get(detect_seed_type(seed), "Unknown"),
        )
        print("Current Receiving Address:", address)

        display_address_keys(wallet, address, password)

        send_manager = BitcoinSendManager(network=network)

        # 1. Electrum wallet balance
        total_btc = display_wallet_balance(
            wallet,
            send_manager,
        )

        # 2. Market price
        display_market_value(
            price_manager,
            total_btc,
        )

        # 3. Blockchain explorer
        explorer_manager = ExplorerManager(
            network=network,
            blockchain_api_key=os.getenv("BLOCKCHAIN_COM_API_KEY"),
        )

        display_explorer_information(
            explorer_manager,
            address,
        )

        # 4. Last price refresh
        print(
            "Last BTC price refresh:",
            getattr(
                price_manager,
                "last_refresh_time",
                "Not available",
            ),
        )

        # 5. Send Bitcoin / sign message / verify message
        wallet_menu(
            wallet=wallet,
            creator=creator,
            send_manager=send_manager,
            password=password,
            network=network,
            address=address,
        )

    except Exception as error:
        print("\nWallet operation failed:", error)

    finally:

        if explorer_manager is not None:
            explorer_manager.close()

        if creator is not None:
            creator.close()

        # Stop the Electrum daemon and its event loop before the script
        # exits; otherwise pending network tasks crash at interpreter
        # shutdown ("cannot schedule new futures after interpreter shutdown").
        ElectrumWalletCreator.shutdown()


def main():

    price_manager = PriceManager(
        coinmarketcap_key=os.getenv("COINMARKETCAP_API_KEY"),
    )

    try:

        create_or_restore_wallet(price_manager)

    except KeyboardInterrupt:
        print("\nApplication interrupted.")

    except Exception as error:
        print("\nApplication error:", error)

    finally:
        price_manager.stop_auto_refresh()



# --------------------------------------------------
# Message signing tests (dummy keys, no wallet, no network):
#   python -m Backend.security.test_wallet_creator --test-messages
# --------------------------------------------------
ADDRESS_PREFIXES = {
    "testnet": {
        "p2pkh": ("m", "n"),
        "p2sh-p2wpkh": ("2",),
        "p2wpkh": ("tb1q",),
        "p2tr": ("tb1p",),
    },
    "mainnet": {
        "p2pkh": ("1",),
        "p2sh-p2wpkh": ("3",),
        "p2wpkh": ("bc1q",),
        "p2tr": ("bc1p",),
    },
}

# From the official BIP322 test vectors (mainnet)
BIP322_VECTORS = (
    (
        "bc1q9vza2e8x573nczrlzms0wvx3gsqjx7vavgkx0l",
        "Hello World",
        "smpAkcwRAIgZRfIY3p7/DoVTty6YZbWS71bc5Vct9p9Fia83eRmw2QCICK/ENGf"
        "wLtptFluMGs2KsqoNSk89pO7F29zJLUx9a/sASECx/EgAxlkQpQ9hYjgGu6EBCPM"
        "VPwVIVJqO4XCsMvViHI=",
    ),
    (
        "bc1pcquvhrqv0q68t4m0hfq6tpn006qrskyc7yrqnp2uyrf2emg3wynsdjyk38",
        "PURVOQ544B6HUATVBJZN5EZJUU",
        "smpAUB6B2Rbupzua8LTQIF06516wzl+cwKy1be8RgoiW0riyXdKwe6GTz/5Hnb3"
        "7m67pJwIKCh+D5jDueG6KpvYpmu8",
    ),
    # Made before BIP322 was final: no "smp" prefix
    (
        "bc1pss0zhytly75awhm6x2hhvd5lnzv3vssgrf9axfheq8ldyzn88ges79fler",
        "No prefix fallback",
        "AUCJYOwOjxYAvatTAGYaVlNXBVyFuc4MwNQkOuK2tl8xhfKDONd0NjfYyNSYcRqe"
        "Cp8hsAnCEPHAVEkO9h6vbQ/R",
    ),
)


def _tamper(signature):
    """The same signature with one character in the middle changed."""
    middle = len(signature) // 2
    other = "A" if signature[middle] != "A" else "B"
    return signature[:middle] + other + signature[middle + 1:]


def _expect_error(function, *args):
    try:
        function(*args)
    except ValueError:
        return
    raise AssertionError(f"{function.__name__} should have been refused")


def _check_message_signature(
    address, other_address, message, signature, network
):
    """A valid signature verifies; every changed input fails."""

    def verify(address=address, message=message, signature=signature,
               network=network):
        return verify_bitcoin_message(address, message, signature, network)

    assert verify() is True, "valid signature was refused"
    assert verify(message=message + "!") is False, "tampered message"
    assert verify(address=other_address) is False, "wrong address"
    assert verify(signature=_tamper(signature)) is False, "tampered signature"
    assert verify(
        network="mainnet" if network == "testnet" else "testnet"
    ) is False, "wrong network"


def check_message_signing(network):
    message = "Coinstep test message: வணக்கம் ₿"

    wif, _ = bms.gen_keys(network)
    other_wif, _ = bms.gen_keys(network)
    addresses = addresses_from_wif(wif, network)
    other_addresses = addresses_from_wif(other_wif, network)

    for address_type, address in addresses.items():
        other_address = other_addresses[address_type]
        assert address.startswith(ADDRESS_PREFIXES[network][address_type])

        # Auto-detect: BIP322 for Taproot, BIP137 for the others
        signature = sign_bitcoin_message(wif, address, message, network)
        is_bip322 = signature.startswith("smp")
        assert is_bip322 == (address_type == "p2tr")
        assert is_bip322 or len(signature) == 88  # 65 bytes

        signatures = {
            "BIP322 simple" if is_bip322 else "BIP137": signature,
            "BIP322 full": sign_bip322(
                wif, address, message, network, "full"
            ),
        }
        if address_type == "p2wpkh":
            signatures["BIP322 simple"] = sign_bip322(
                wif, address, message, network
            )

        for name, value in signatures.items():
            _check_message_signature(
                address, other_address, message, value, network
            )
            print(f"PASS  {network}  {address_type:<12} {name}")

        # Another key cannot sign for this address
        _expect_error(
            sign_bitcoin_message, other_wif, address, message, network
        )

        # Junk is "not valid", never an exception
        for junk in ("", "smp", "ful", "pofAAAA", "not base64!", "QUJD", None):
            assert verify_bitcoin_message(
                address, message, junk, network
            ) is False

    # A signature of one address type is not valid for another one
    assert not verify_bitcoin_message(
        addresses["p2pkh"],
        message,
        sign_bitcoin_message(wif, addresses["p2wpkh"], message, network),
        network,
    )

    print(f"PASS  {network}  wrong keys and invalid signatures refused")


def check_bip322_vectors():
    for address, message, signature in BIP322_VECTORS:
        assert verify_bitcoin_message(address, message, signature, "mainnet")
        assert not verify_bitcoin_message(
            address, message + "!", signature, "mainnet"
        )
    print(f"PASS  official BIP322 vectors ({len(BIP322_VECTORS)})")


def run_message_tests():
    """Returns the exit code: 0 = everything passed."""
    failed = 0
    for test, args in (
        (check_message_signing, ("testnet",)),
        (check_message_signing, ("mainnet",)),
        (check_bip322_vectors, ()),
    ):
        try:
            test(*args)
        except Exception as error:
            failed += 1
            print(
                f"FAIL  {test.__name__}{args}: "
                f"{type(error).__name__}: {error}"
            )

    print("\nALL MESSAGE TESTS PASSED" if not failed else f"\n{failed} FAILED")
    return 1 if failed else 0


if __name__ == "__main__":
    if "--test-messages" in sys.argv[1:]:
        sys.exit(run_message_tests())
    main()
