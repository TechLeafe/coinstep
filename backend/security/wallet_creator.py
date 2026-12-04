import os
from contextlib import contextmanager
from pathlib import Path
from threading import Lock, RLock


from electrum import bitcoin, constants, crypto, keystore
from electrum.daemon import Daemon
from electrum.plugin import Plugins
from electrum.json_db import JsonDB
from electrum.storage import WalletStorage
from electrum.bip32 import xpub_type
from electrum.keystore import (
    bip39_is_checksum_valid,
    bip39_to_seed,
    from_bip43_rootseed,
)
from electrum.mnemonic import (
    calc_seed_type,
    is_any_2fa_seed_type,
    normalize_text,
)
from electrum.simple_config import SimpleConfig
from electrum.storage import StorageEncryptionVersion
from electrum.wallet_db import WalletDB
from electrum.util import InvalidPassword, create_and_start_event_loop
from electrum.wallet import restore_wallet_from_text


from Backend import settings
from Backend.exceptions.wallet_exceptions import (
    InvalidPasswordError,
    WalletAlreadyExistsError,
    WalletError,
    WalletNotFoundError,
)
from Backend.security import password_guard
from Backend.security.device_context import get_device_id




ALL_NETWORKS = settings.ALL_NETWORKS




# Electrum keeps the network in process-wide globals (constants.net, the
# Network singleton, the header chain). So every Electrum process serves
# exactly ONE network: the gateway (Backend.api.main) starts one worker
# process per network and sends each request to the right one.
def get_backend_network():
    """The single network this worker process serves (COINSTEP_NETWORK)."""
    # Empty / missing falls back to testnet: never to real coins.
    raw = os.getenv("COINSTEP_NETWORK") or settings.DEFAULT_NETWORK


    try:
        return settings.normalize_network(raw)
    except ValueError as exc:
        raise ValueError(
            "COINSTEP_NETWORK must be testnet or mainnet"
        ) from exc




def check_requested_network(requested_network=None):
    """Reject a request that reached the wrong network worker.


    The gateway already routes by network; this second check makes sure a
    mainnet request can never touch a testnet wallet (or the reverse),
    even if a worker is called directly.
    """
    backend_network = get_backend_network()


    if requested_network is None:
        return backend_network


    requested_network = settings.normalize_network(requested_network)


    if requested_network != backend_network:
        raise ValueError(
            f"Network mismatch: this worker serves {backend_network}, "
            f"the request asked for {requested_network}."
        )


    return requested_network




def activate_network():
    """Point Electrum's globals at this worker's network. Call at startup,
    before any address is parsed or any wallet is opened."""
    _set_network(get_backend_network())




def wallet_not_found_message(network):
    """Same WALLET_NOT_FOUND text on every endpoint. Wallets live on the
    server's disk, so a wallet made on one server (live / local) or one app
    install does not exist on another. Never names a path or device id."""
    return (
        f"Wallet not found on {network} on this server. "
        f"Create or restore it here first."
    )




def get_wallet_directory():
    """Folder holding this worker's wallet files (wallets/<network>)."""
    override = os.getenv("COINSTEP_WALLET_DIR")
    if override:
        return Path(override).resolve()
    return settings.network_wallet_directory(get_backend_network())




def get_peer_wallet_directory():
    """Wallet folder of the OTHER network (only ever read).


    COINSTEP_PEER_WALLET_DIR overrides it; otherwise wallets/testnet <->
    wallets/mainnet.
    """
    override = os.getenv("COINSTEP_PEER_WALLET_DIR")
    if override:
        return Path(override).resolve()


    peer = "mainnet" if get_backend_network() == "testnet" else "testnet"
    return settings.network_wallet_directory(peer)




# Per-install wallet folders live in <wallet dir>/devices/<device id>.
DEVICES_FOLDER = "devices"




def _device_subfolder(directory):
    """<directory>/devices/<id> for the current request's install, or the
    directory itself when the request has no device id (older app)."""
    device_id = get_device_id()
    if directory is None or device_id is None:
        return directory
    return directory / DEVICES_FOLDER / device_id




def get_user_wallet_directory():
    """Folder holding the wallets of the app install making this request.


    New wallets are always created here. Electrum's own data (config,
    headers) stays in get_wallet_directory().
    """
    return _device_subfolder(get_wallet_directory())




def get_user_peer_wallet_directory():
    """Same install's folder on the OTHER network (only ever read)."""
    return _device_subfolder(get_peer_wallet_directory())




def find_wallet_file(wallet_name):
    """Path of an existing wallet for this install, or None.


    Looks in the install's own folder first, then in the shared folder used
    before per-install folders existed, so wallets created by an older app
    version can still be opened.
    """
    own = get_user_wallet_directory() / wallet_name
    if own.is_file():
        return own


    legacy = get_wallet_directory() / wallet_name
    if legacy != own and legacy.is_file():
        return legacy


    return None




def _read_seed_from_wallet_file(wallet_path, password):
    """Return (seed, seed_extension) of an Electrum wallet file.


    Reads the raw JSON on purpose: Electrum refuses to load a wallet of the
    other network, and switching its global network would break requests
    running at the same time. Nothing is written to the file.
    A wrong password raises InvalidPassword.
    """
    storage = WalletStorage(str(wallet_path))


    if storage.is_encrypted():
        storage.decrypt(password)


    data = JsonDB(storage.read()).data

    # BIP39 wallet: words kept by Coinstep (the file was decrypted above)
    bip39 = data.get(BIP39_DB_KEY)
    if bip39:
        return bip39["mnemonic"], bip39.get("passphrase") or None

    keystore_data = data.get("keystore") or {}


    if not keystore_data.get("seed"):
        raise ValueError("This wallet has no seed to copy")


    version = keystore_data.get("pw_hash_version", 1)
    seed = crypto.pw_decode(keystore_data["seed"], password, version=version)


    passphrase = keystore_data.get("passphrase")
    seed_extension = (
        crypto.pw_decode(passphrase, password, version=version)
        if passphrase
        else None
    )


    return seed, seed_extension




# Electrum keeps its own data (config, headers, ...) in the wallet folder,
# so these names cannot be used for wallets. Lowercase: Windows ignores case.
RESERVED_WALLET_NAMES = frozenset({
    "config", "cache", "certs", "forks", "blockchain_headers",
    "recent_servers", "daemon", "logs", "testnet", "wallets",
    "devices",  # per-install wallet folders (DEVICES_FOLDER)
    "companions",  # hidden companion wallets (COMPANIONS_FOLDER)
})


# Hidden companion wallets live in <wallet folder>/companions/<wallet>/<type>
COMPANIONS_FOLDER = "companions"

# Readable names for the four address types (shown in the app)
ADDRESS_TYPE_LABELS = {
    "segwit": "Native SegWit",
    "standard": "Legacy",
    "2fa": "2FA Legacy",
    "2fa_segwit": "2FA SegWit",
    "bip44": "Legacy",
    "bip49": "SegWit",
    "bip84": "Native SegWit",
    "taproot": "Taproot",
}

# Address types on the standard BIP paths, next to Taproot (BIP86).
# BIP39 wallet: the user's own words, so other BIP39 wallets show the same
# addresses (its main wallet already is BIP84). Electrum SegWit wallet: the
# same hidden BIP39 words as its Taproot address (see taproot_mnemonic).
# seed_type -> (BIP purpose, Electrum script type)
BIP39_COMPANIONS = {
    "bip44": (44, "standard"),
    "bip49": (49, "p2wpkh-p2sh"),
    "bip84": (84, "p2wpkh"),
}

# Address types with two possible addresses: (before the BIP paths, BIP path).
# The app lists only one of them, see get_all_addresses.
ADDRESS_PAIRS = (("standard", "bip44"), ("segwit", "bip84"))

# Labels of an address that is not in the main list but still holds coins
EXTRA_ADDRESS_LABELS = {
    "segwit": "Native SegWit (old)",
    "standard": "Legacy (old)",
    "2fa": "2FA Legacy (old)",
    "bip44": "Legacy (new)",
    "bip84": "Native SegWit (new)",
}

# Order in the app's Address list
ADDRESS_ORDER = (
    "standard", "bip44", "bip49", "segwit", "bip84", "taproot", "2fa"
)

# Taproot (BDK) sync database, next to the Electrum companion files.
# SQLite may add "-wal" / "-shm" files next to it.
TAPROOT_DB_NAME = "taproot.sqlite"




def _set_network(network):
    if network not in ("testnet", "mainnet"):
        raise ValueError("Invalid Bitcoin network")


    # Electrum keeps the network in ONE global setting: set it on every call,
    # or a mainnet request makes testnet wallets read keys as mainnet.
    constants.net = (
        constants.BitcoinTestnet
        if network == "testnet"
        else constants.BitcoinMainnet
    )




# Seed types a wallet can be created/restored from: the Electrum ones and
# BIP39 (12/24 words from other wallets, imported as Native SegWit / BIP84).
SUPPORTED_SEED_TYPES = ("standard", "segwit", "2fa", "2fa_segwit", "bip39")


BIP39_DB_KEY = "coinstep_bip39"

# "scheme" inside BIP39_DB_KEY. 2 = made after BIP39_COMPANIONS: never had
# the older hidden standard / 2fa companions. BIP39 wallets made before have
# no scheme and keep them, so coins on those addresses stay visible.
BIP39_SCHEME = 2


def detect_seed_type(seed):
    """Electrum seed type ("segwit", "standard", ...), "bip39", or ""."""
    seed = normalize_text(seed or "")

    electrum_type = calc_seed_type(seed)
    if electrum_type:
        # Electrum first: its seeds are never generated BIP39-valid
        return electrum_type

    is_checksum_ok, is_wordlist_ok = bip39_is_checksum_valid(seed)
    if is_checksum_ok and is_wordlist_ok:
        return "bip39"

    return ""


def _bip39_derivation(network, purpose=84):
    """Account path (BIP84 = Native SegWit); coin type 1 on testnet."""
    coin = 1 if network == "testnet" else 0
    return f"m/{purpose}h/{coin}h/0h"


def _write_bip39_wallet_file(
    seed, path, password, network, passphrase="",
    purpose=84, xtype="p2wpkh", keep_mnemonic=True
):
    """Write a wallet file from a BIP39 mnemonic (default: Native SegWit,
    BIP84).

    Same addresses as other BIP84 wallets (Trust Wallet, BlueWallet, ...).
    The mnemonic is stored inside the encrypted file (BIP39_DB_KEY); a
    password change re-encrypts the whole file, so it stays protected.
    """
    root_seed = bip39_to_seed(seed, passphrase=passphrase or "")
    k = from_bip43_rootseed(
        root_seed,
        derivation=_bip39_derivation(network, purpose),
        xtype=xtype,
    )
    k.update_password(None, password)

    storage = WalletStorage(str(path))
    storage.set_password(password, StorageEncryptionVersion.USER_PASSWORD)

    db = WalletDB("", storage=storage, upgrade=True)
    db.set_keystore_encryption(True)
    db.put("wallet_type", "standard")
    db.put("keystore", k.dump())
    if keep_mnemonic:
        db.put(BIP39_DB_KEY, {
            "mnemonic": seed,
            "passphrase": passphrase or "",
            "scheme": BIP39_SCHEME,
        })
    db.write()


def get_wallet_mnemonic(wallet, password):
    """(seed, seed_extension) of an OPEN wallet: its BIP39 words or its
    Electrum seed. (None, None) when it has neither."""
    bip39 = wallet.db.get(BIP39_DB_KEY)
    if bip39:
        return bip39["mnemonic"], bip39.get("passphrase") or ""

    if not wallet.has_seed():
        return None, None

    try:
        return (
            wallet.keystore.get_seed(password),
            wallet.keystore.get_passphrase(password) or "",
        )
    except InvalidPassword as exc:
        raise InvalidPasswordError() from exc


def is_bip39_wallet(wallet):
    return bool(wallet.db.get(BIP39_DB_KEY))


def has_old_companions(wallet):
    """False for wallets that only ever had BIP paths (BIP39_SCHEME)."""
    bip39 = wallet.db.get(BIP39_DB_KEY)
    return not (bip39 and bip39.get("scheme") == BIP39_SCHEME)


def bip_companion_types(wallet):
    """BIP39_COMPANIONS this main wallet has next to itself."""
    return tuple(
        seed_type for seed_type in BIP39_COMPANIONS
        # The main wallet of a BIP39 user is already BIP84
        if not (seed_type == "bip84" and is_bip39_wallet(wallet))
    )


def _write_2fa_wallet_file(seed, path, password, seed_extension=""):
    """Write a TrustedCoin 2FA (2-of-3 multisig) wallet file from its seed.

    Same as Electrum's "restore 2FA wallet -> disable 2FA" path: x1 and x2
    keep their private keys (both are derived from the seed), x3 is
    TrustedCoin's public key, derived deterministically from x1/x2. With two
    of the three private keys the wallet signs on its own, without the
    TrustedCoin server.
    """
    from electrum.plugins.trustedcoin.trustedcoin import (
        TrustedCoinPlugin,
        get_signing_xpub as get_trustedcoin_signing_xpub,
        get_user_id as get_trustedcoin_user_id,
        make_xpub as make_trustedcoin_xpub,
    )

    xprv1, xpub1, xprv2, xpub2 = TrustedCoinPlugin.xkeys_from_seed(
        seed, seed_extension
    )
    long_user_id, _short_id = get_trustedcoin_user_id(
        {"x1": {"xpub": xpub1}, "x2": {"xpub": xpub2}}
    )
    xpub3 = make_trustedcoin_xpub(
        get_trustedcoin_signing_xpub(xpub_type(xpub1)), long_user_id
    )

    k1 = keystore.from_xprv(xprv1)
    k2 = keystore.from_xprv(xprv2)
    k3 = keystore.from_xpub(xpub3)
    k1.update_password(None, password)
    k2.update_password(None, password)

    storage = WalletStorage(str(path))
    storage.set_password(password, StorageEncryptionVersion.USER_PASSWORD)

    db = WalletDB("", storage=storage, upgrade=True)
    db.set_keystore_encryption(True)
    db.put("wallet_type", "2fa")
    db.put("x1", k1.dump())
    db.put("x2", k2.dump())
    db.put("x3", k3.dump())
    db.put("use_trustedcoin", True)
    db.load_plugins()
    db.write()




class ElectrumWalletCreator:


    # One Electrum event loop and daemon per backend process.
    _loop = None
    _stopping_fut = None
    _loop_thread = None
    _daemon = None
    _lock = Lock()
    # Re-entrant: the peer-network copy calls create_wallet while holding it.
    _file_lock = RLock()


    def __init__(self, wallet_directory=None):


        self.network = get_backend_network()


        # base_directory: Electrum's own data (config, headers).
        # wallet_directory: where this app install's wallets are created.
        if wallet_directory:
            self.base_directory = Path(wallet_directory).resolve()
            self.wallet_directory = self.base_directory
            self._custom_directory = True
        else:
            self.base_directory = get_wallet_directory()
            self.wallet_directory = get_user_wallet_directory()
            self._custom_directory = False


        self.wallet_directory.mkdir(
            parents=True,
            exist_ok=True
        )


        self.loop = None
        self.stopping_fut = None
        self.loop_thread = None
        self.daemon = None
        self.wallet = None


    def _validate_network(self, requested_network=None):
        return check_requested_network(requested_network)


    @staticmethod
    def _validate_wallet_name(wallet_name):


        if not isinstance(wallet_name, str):
            raise ValueError("Invalid wallet name")


        wallet_name = wallet_name.strip()


        if not wallet_name or wallet_name in (".", ".."):
            raise ValueError("Wallet name cannot be empty")


        if (
            Path(wallet_name).name != wallet_name
            or any(char in wallet_name for char in '<>:"/\\|?*')
        ):
            raise ValueError("Invalid wallet name")


        if wallet_name.lower() in RESERVED_WALLET_NAMES:
            raise ValueError(
                "This wallet name is reserved. Choose another name."
            )


        return wallet_name


    @classmethod
    def wallet_status(cls, wallet_names):
        """exists = wallet file is on disk; loaded = open in this process.


        Read-only: never starts Electrum or opens a wallet.
        """
        daemon = cls._daemon
        result = []


        for name in wallet_names:
            try:
                clean_name = cls._validate_wallet_name(name)
            except ValueError:
                result.append(
                    {"wallet_name": name, "exists": False, "loaded": False}
                )
                continue


            wallet_path = find_wallet_file(clean_name)
            exists = wallet_path is not None
            loaded = bool(
                exists
                and daemon is not None
                and daemon.get_wallet(str(wallet_path)) is not None
            )
            result.append(
                {"wallet_name": name, "exists": exists, "loaded": loaded}
            )


        return result


    def _initialize_loop(self):


        with ElectrumWalletCreator._lock:


            if ElectrumWalletCreator._loop is None:


                (
                    ElectrumWalletCreator._loop,
                    ElectrumWalletCreator._stopping_fut,
                    ElectrumWalletCreator._loop_thread
                ) = create_and_start_event_loop()


        self.loop = ElectrumWalletCreator._loop
        self.stopping_fut = ElectrumWalletCreator._stopping_fut
        self.loop_thread = ElectrumWalletCreator._loop_thread


    def _get_daemon(self, network=None):


        network = self._validate_network(network)


        with ElectrumWalletCreator._lock:


            if ElectrumWalletCreator._daemon is None:


                (
                    ElectrumWalletCreator._loop,
                    ElectrumWalletCreator._stopping_fut,
                    ElectrumWalletCreator._loop_thread
                ) = (
                    create_and_start_event_loop()
                    if ElectrumWalletCreator._loop is None
                    else (
                        ElectrumWalletCreator._loop,
                        ElectrumWalletCreator._stopping_fut,
                        ElectrumWalletCreator._loop_thread
                    )
                )


                constants.net = (
                    constants.BitcoinTestnet
                    if network == "testnet"
                    else constants.BitcoinMainnet
                )


                config = SimpleConfig({
                    "electrum_path": str(self.base_directory),
                    "testnet": network == "testnet"
                })


                config.get_selected_chain().set_as_network()


                daemon = Daemon(
                    config,
                    listen_jsonrpc=False
                )


                # Daemon() only loads plugins in run_daemon(), which we never
                # call. The trustedcoin plugin registers the "2fa" wallet
                # type, so 2FA seeds need it. daemon.stop() stops plugins.
                if daemon._plugins is None:
                    daemon._plugins = Plugins(config, "cmdline")


                ElectrumWalletCreator._daemon = daemon


        self.loop = ElectrumWalletCreator._loop
        self.stopping_fut = ElectrumWalletCreator._stopping_fut
        self.loop_thread = ElectrumWalletCreator._loop_thread
        self.daemon = ElectrumWalletCreator._daemon


        return self.daemon


    def create_wallet(
        self,
        seed,
        password,
        wallet_name,
        network=None,
        seed_extension=None
    ):


        self._validate_network(network)
        wallet_name = self._validate_wallet_name(wallet_name)


        if not isinstance(password, str) or not password:
            raise ValueError("Password cannot be empty")


        if seed_extension is not None and not isinstance(seed_extension, str):
            raise ValueError("Invalid seed extension")


        seed = normalize_text(seed)


        seed_type = detect_seed_type(seed)


        if not seed_type:
            raise ValueError("Invalid seed")


        if seed_type not in SUPPORTED_SEED_TYPES:
            raise ValueError(
                "Unsupported seed type. Supported: "
                + ", ".join(SUPPORTED_SEED_TYPES)
            )


        wallet_path = self.wallet_directory / wallet_name
        daemon = self._get_daemon(self.network)


        # Locked so two requests can never write the same wallet file.
        with ElectrumWalletCreator._file_lock:


            if wallet_path.exists():
                raise FileExistsError("Wallet already exists")


            if seed_type == "bip39":
                _write_bip39_wallet_file(
                    seed=seed,
                    path=wallet_path,
                    password=password,
                    network=self.network,
                    passphrase=seed_extension or "",
                )
            elif is_any_2fa_seed_type(seed_type):
                _write_2fa_wallet_file(
                    seed=seed,
                    path=wallet_path,
                    password=password,
                    seed_extension=seed_extension or "",
                )
            else:
                restore_wallet_from_text(
                    text=seed,
                    path=str(wallet_path),
                    config=daemon.config,
                    # Seed extension changes every derived address, so a
                    # restore without the original extension shows an
                    # empty wallet.
                    passphrase=seed_extension or None,
                    password=password,
                    encrypt_file=True
                )


        self.wallet = daemon.load_wallet(
            path=str(wallet_path),
            password=password
        )

        if self.wallet is None:
            raise RuntimeError("Electrum could not open the new wallet")

        return self.wallet, seed


    def restore_from_private_key(
        self,
        restore_text,
        password,
        wallet_name,
        network=None
    ):
        """Wallet from private key(s) or a master private key.

        `restore_text` comes from Backend.key_import.detect (already
        checked, and for THIS worker's network). The file is encrypted
        with the password like every other wallet. SECURITY: never log it.
        """
        self._validate_network(network)
        wallet_name = self._validate_wallet_name(wallet_name)

        if not isinstance(password, str) or not password:
            raise ValueError("Password cannot be empty")

        wallet_path = self.wallet_directory / wallet_name
        daemon = self._get_daemon(self.network)

        with ElectrumWalletCreator._file_lock:
            if wallet_path.exists():
                raise FileExistsError("Wallet already exists")
            restore_wallet_from_text(
                text=restore_text,
                path=str(wallet_path),
                config=daemon.config,
                password=password,
                encrypt_file=True,
            )

        self.wallet = daemon.load_wallet(
            path=str(wallet_path),
            password=password
        )
        if self.wallet is None:
            raise RuntimeError("Electrum could not open the new wallet")

        self._ensure_wallet_network(self.wallet)
        return self.wallet


    def open_wallet(
        self,
        wallet_name,
        password,
        network=None
    ):


        self._validate_network(network)
        wallet_name = self._validate_wallet_name(wallet_name)


        if not isinstance(password, str) or not password:
            raise ValueError("Password cannot be empty")


        wallet_path = (
            self.wallet_directory / wallet_name
            if self._custom_directory
            else find_wallet_file(wallet_name)
        )


        if wallet_path is None or not wallet_path.exists():
            # Each network has its own folder. A wallet created only on the
            # other network gets its copy for this network here.
            self._copy_from_peer_network(wallet_name, password)
            wallet_path = self.wallet_directory / wallet_name


        daemon = self._get_daemon(self.network)


        password_guard.ensure_not_locked(wallet_path)


        try:
            # The daemon is shared, so a wallet opened once stays cached and
            # Electrum would skip the password check on later requests.
            self.wallet = daemon.load_wallet(
                path=str(wallet_path),
                password=password,
                force_check_password=True
            )
        except InvalidPassword as exc:
            password_guard.record_failure(wallet_path)
            raise InvalidPasswordError() from exc


        password_guard.record_success(wallet_path)


        self._ensure_wallet_network(self.wallet)


        if self.wallet is None:
            raise RuntimeError("Electrum could not open the wallet")

        # Electrum returns an already-loaded wallet WITHOUT checking the
        # password, so always check it (raises InvalidPassword).
        self.wallet.check_password(password)

        return self.wallet


    # --------------------------------------------------
    # Wallet Details: show seed, change password, delete
    # --------------------------------------------------
    def _existing_wallet_path(self, wallet_name):
        """Path of this wallet on THIS network, or WalletNotFoundError.

        Unlike open_wallet, never makes a copy from the other network.
        """
        wallet_path = (
            self.wallet_directory / wallet_name
            if self._custom_directory
            else find_wallet_file(wallet_name)
        )
        if wallet_path is None or not wallet_path.exists():
            raise WalletNotFoundError(wallet_not_found_message(self.network))
        return wallet_path

    def reveal_seed(self, wallet_name, password, network=None):
        """(seed, custom words) of a wallet, after checking the password.

        SECURITY: the caller must only return these to the app over HTTPS
        and never log them.
        """
        self._validate_network(network)
        wallet_name = self._validate_wallet_name(wallet_name)
        self._existing_wallet_path(wallet_name)

        # Checks the password (and the wrong-password lockout)
        wallet = self.open_wallet(
            wallet_name=wallet_name,
            password=password,
            network=self.network
        )

        seed, seed_extension = get_wallet_mnemonic(wallet, password)
        if seed is None:
            raise WalletError("This wallet has no seed", "NO_SEED")

        return seed, seed_extension

    def reveal_master_private_key(self, wallet_name, password, network=None):
        """Master private key (vprv... / zprv...) after checking the password.

        It can spend every coin of the wallet. SECURITY: the caller must
        only return it to the app over HTTPS and never log it.
        """
        self._validate_network(network)
        wallet_name = self._validate_wallet_name(wallet_name)
        self._existing_wallet_path(wallet_name)

        # Checks the password (and the wrong-password lockout)
        wallet = self.open_wallet(
            wallet_name=wallet_name,
            password=password,
            network=self.network
        )

        keystore_ = wallet.keystore
        if keystore_ is None or not hasattr(keystore_, "get_master_private_key"):
            raise WalletError(
                "This wallet has no master private key",
                "NO_PRIVATE_KEY",
            )

        try:
            return keystore_.get_master_private_key(password)
        except InvalidPassword as exc:
            raise InvalidPasswordError() from exc

    def change_password(
        self,
        wallet_name,
        old_password,
        new_password,
        network=None
    ):
        """Re-encrypt an existing wallet file with a new password.

        Only touches the wallet on THIS network (the app calls it once per
        network). Never creates the other network's copy.
        """
        self._validate_network(network)
        wallet_name = self._validate_wallet_name(wallet_name)

        if not isinstance(new_password, str) or len(new_password) < 6:
            raise ValueError("The new password is too short")
        if new_password == old_password:
            raise ValueError("The new password must be different")

        self._existing_wallet_path(wallet_name)

        wallet = self.open_wallet(
            wallet_name=wallet_name,
            password=old_password,
            network=self.network
        )

        with ElectrumWalletCreator._file_lock:
            try:
                # Re-encrypts the file and the keystore, then saves
                wallet.update_password(
                    old_password,
                    new_password,
                    encrypt_storage=True
                )
            except InvalidPassword as exc:
                raise InvalidPasswordError() from exc

            # Hidden companion wallets use the same password
            daemon = self._get_daemon(self.network)
            for path in self._companion_paths(wallet_name):
                try:
                    companion = daemon.load_wallet(
                        path=str(path),
                        password=old_password,
                        force_check_password=True,
                    )
                    companion.update_password(
                        old_password,
                        new_password,
                        encrypt_storage=True,
                    )
                except InvalidPassword:
                    # Out of sync: rebuilt from the main seed on next use
                    daemon.delete_wallet(str(path))

        return wallet

    def delete_wallet(self, wallet_name, password, network=None):
        """Delete this wallet's file on THIS network, after checking the
        password. The app calls it once per network."""
        self._validate_network(network)
        wallet_name = self._validate_wallet_name(wallet_name)
        wallet_path = self._existing_wallet_path(wallet_name)

        # Checks the password (and the wrong-password lockout)
        self.open_wallet(
            wallet_name=wallet_name,
            password=password,
            network=self.network
        )

        daemon = self._get_daemon(self.network)
        with ElectrumWalletCreator._file_lock:
            # Stops the wallet (saves it) and removes the file
            deleted = daemon.delete_wallet(str(wallet_path))

            # Its hidden companion wallets go with it
            for path in self._companion_paths(wallet_name):
                daemon.delete_wallet(str(path))
            for path in self._companion_folder(wallet_name).glob(
                TAPROOT_DB_NAME + "*"
            ):
                try:
                    path.unlink()
                except OSError:
                    pass  # still open; only sync data, no keys
            try:
                self._companion_folder(wallet_name).rmdir()
            except OSError:
                pass  # not there (or not empty)

        password_guard.record_success(wallet_path)
        return bool(deleted)

    def rename_wallet(self, wallet_name, new_name, password, network=None):
        """Rename this wallet's file (and its hidden companions) on THIS
        network, after checking the password. The app calls it once per
        network. Returns False when there is nothing to change."""
        from Backend.security.taproot_wallet import db_lock

        self._validate_network(network)
        wallet_name = self._validate_wallet_name(wallet_name)
        new_name = self._validate_wallet_name(new_name)
        if new_name == wallet_name:
            return False

        wallet_path = self._existing_wallet_path(wallet_name)

        # Checks the password (and the wrong-password lockout)
        self.open_wallet(
            wallet_name=wallet_name,
            password=password,
            network=self.network
        )

        new_path = wallet_path.parent / new_name
        old_folder = self._companion_folder(wallet_name)
        new_folder = self._companion_folder(new_name)
        # Only a change of letter case may point at the same file (Windows)
        same_file = new_name.lower() == wallet_name.lower()

        daemon = self._get_daemon(self.network)
        with ElectrumWalletCreator._file_lock, db_lock(
            self.taproot_db_path(wallet_name)
        ):
            taken = new_path.exists() or (
                not self._custom_directory
                and find_wallet_file(new_name) is not None
            )
            if not same_file and (taken or new_folder.exists()):
                raise WalletAlreadyExistsError(
                    "A wallet with this name already exists"
                )

            # Close the wallets (saved to disk) before moving the files
            for path in self._companion_paths(wallet_name):
                daemon.stop_wallet(str(path))
            daemon.stop_wallet(str(wallet_path))

            os.replace(wallet_path, new_path)
            if old_folder.is_dir():
                os.replace(old_folder, new_folder)

        return True

    def address_public_key(self, wallet_name, password, address, network=None):
        """Public key of `address` when it belongs to this wallet (main or
        a hidden companion), else None. Public data only: never returns or
        logs seeds or private keys."""
        self._validate_network(network)
        wallet_name = self._validate_wallet_name(wallet_name)
        self._existing_wallet_path(wallet_name)

        main_wallet = self.open_wallet(
            wallet_name=wallet_name,
            password=password,
            network=self.network
        )
        wallets = [main_wallet]
        try:
            wallets += list(
                self.ensure_companion_wallets(
                    wallet_name, password, main_wallet
                ).values()
            )
        except Exception:
            pass  # companions are optional here

        for wallet in wallets:
            try:
                if wallet.is_mine(address):
                    keys = wallet.get_public_keys(address)
                    if len(keys) == 1:
                        return keys[0]
                    return None  # multisig: no single key
            except Exception:
                continue
        return None

    # --------------------------------------------------
    # Hidden companion wallets (standard, 2fa, 2fa_segwit)
    # --------------------------------------------------
    def _companion_folder(self, wallet_name):
        return self.wallet_directory / COMPANIONS_FOLDER / wallet_name

    def _companion_path(self, wallet_name, seed_type):
        return self._companion_folder(wallet_name) / seed_type

    def ensure_companion_wallets(
        self, wallet_name, password, main_wallet, only=None
    ):
        """Create (first time) and load the hidden companion wallets of an
        OPEN main wallet. Returns {seed_type: wallet}. With `only`, just
        that one companion is created / loaded.

        The companion seeds are derived from the main SegWit seed (see
        companion_seeds), so they are rebuilt identically after a restore.
        They are never returned or logged. A main wallet that is not an
        Electrum SegWit seed wallet has no companions ({}).
        """
        from Backend.security.companion_seeds import (
            COMPANION_SEED_TYPES,
            MAIN_SEED_TYPE,
            derive_companion_seed,
        )

        wallet_name = self._validate_wallet_name(wallet_name)

        # Main wallet = Electrum SegWit seed or imported BIP39 words
        main_seed, seed_extension = get_wallet_mnemonic(main_wallet, password)
        if main_seed is None or detect_seed_type(main_seed) not in (
            MAIN_SEED_TYPE,
            "bip39",
        ):
            return {}

        daemon = self._get_daemon(self.network)
        companions = {}

        bip_types = bip_companion_types(main_wallet)
        companion_types = bip_types + (
            tuple(COMPANION_SEED_TYPES)
            if has_old_companions(main_wallet) else ()
        )

        for seed_type in companion_types:
            if only is not None and seed_type != only:
                continue
            path = self._companion_path(wallet_name, seed_type)

            with ElectrumWalletCreator._file_lock:
                if not path.exists() and seed_type in bip_types:
                    from Backend.security.taproot_wallet import (
                        taproot_mnemonic,
                    )

                    path.parent.mkdir(parents=True, exist_ok=True)
                    words, passphrase = taproot_mnemonic(
                        main_seed, detect_seed_type(main_seed), seed_extension
                    )
                    purpose, xtype = BIP39_COMPANIONS[seed_type]
                    _write_bip39_wallet_file(
                        seed=words,
                        path=path,
                        password=password,
                        network=self.network,
                        passphrase=passphrase,
                        purpose=purpose,
                        xtype=xtype,
                        keep_mnemonic=False,  # only in the main wallet
                    )
                elif not path.exists():
                    path.parent.mkdir(parents=True, exist_ok=True)
                    seed = derive_companion_seed(
                        main_seed, seed_type, seed_extension
                    )
                    if is_any_2fa_seed_type(seed_type):
                        _write_2fa_wallet_file(
                            seed=seed, path=path, password=password
                        )
                    else:
                        restore_wallet_from_text(
                            text=seed,
                            path=str(path),
                            config=daemon.config,
                            password=password,
                            encrypt_file=True,
                        )

            try:
                wallet = daemon.load_wallet(
                    path=str(path),
                    password=password,
                    force_check_password=True,
                )
            except InvalidPassword as exc:
                raise InvalidPasswordError() from exc

            self._ensure_wallet_network(wallet)
            companions[seed_type] = wallet

        return companions

    @staticmethod
    def _main_seed_type(wallet):
        keystore_ = getattr(wallet, "keystore", None)
        return (
            keystore_.get_seed_type()
            if keystore_ is not None and hasattr(keystore_, "get_seed_type")
            else None
        ) or "segwit"

    def open_wallet_of_type(
        self, wallet_name, password, network=None, seed_type=None
    ):
        """Open the wallet behind one address type of a Coinstep wallet.

        seed_type None / "segwit" -> the main wallet (old behaviour);
        "standard" / "2fa"        -> that hidden companion wallet;
        "bip44" / "bip49" / "bip84" -> same, on the standard BIP paths.
        The password is always checked on the MAIN wallet first (with the
        wrong-password lockout). Returns the Electrum wallet.
        """
        from Backend.security.companion_seeds import (
            COMPANION_SEED_TYPES,
            MAIN_SEED_TYPE,
        )

        if seed_type is not None:
            seed_type = str(seed_type).strip().lower() or None
        if seed_type == "taproot":
            # Taproot is a BDK wallet (taproot_session), not Electrum
            raise WalletError(
                "This feature is not available for the Taproot address type",
                "INVALID_ADDRESS_TYPE",
            )
        if seed_type is not None and seed_type not in (
            (MAIN_SEED_TYPE,)
            + tuple(COMPANION_SEED_TYPES)
            + tuple(BIP39_COMPANIONS)
        ):
            raise WalletError(
                "Unknown address type", "INVALID_ADDRESS_TYPE"
            )

        main_wallet = self.open_wallet(
            wallet_name=wallet_name,
            password=password,
            network=network,
        )

        if seed_type is None or seed_type == self._main_seed_type(main_wallet):
            return main_wallet

        companion = self.ensure_companion_wallets(
            wallet_name, password, main_wallet, only=seed_type
        ).get(seed_type)
        if companion is None:
            raise WalletError(
                "This address type is not available for this wallet",
                "INVALID_ADDRESS_TYPE",
            )
        return companion

    def reveal_master_private_key_of_type(
        self, wallet_name, password, network=None, seed_type=None
    ):
        """Master private key of one address type (see
        reveal_master_private_key). For a 2FA wallet: the x1 key."""
        self._validate_network(network)
        wallet_name = self._validate_wallet_name(wallet_name)
        self._existing_wallet_path(wallet_name)

        if str(seed_type or "").strip().lower() == "taproot":
            return self.taproot_account(
                wallet_name, password, self.network
            )["master_private_key"]

        wallet = self.open_wallet_of_type(
            wallet_name=wallet_name,
            password=password,
            network=self.network,
            seed_type=seed_type,
        )

        keystore_ = wallet.keystore
        if keystore_ is None or not hasattr(keystore_, "get_master_private_key"):
            raise WalletError(
                "This wallet has no master private key",
                "NO_PRIVATE_KEY",
            )

        try:
            return keystore_.get_master_private_key(password)
        except InvalidPassword as exc:
            raise InvalidPasswordError() from exc

    @staticmethod
    def _wait_for_history(*wallets):
        """Wait until the wallets have synced (WALLET_SYNCING if too slow)."""
        from Backend.blockchain.bitcoin.send_manager import (
            BitcoinSendManager,
        )

        for wallet in wallets:
            BitcoinSendManager.wait_until_synced(wallet)

    def get_all_addresses(self, wallet_name, password, network=None):
        """Receiving address of the main wallet and of every companion.

        Returns a list of {seed_type, label, address, old}; no seeds or keys.

        A seed whose earlier Legacy / Native SegWit address was used keeps
        that address, also after a restore. Only a seed that never used it
        (or moved all coins off it) gets the BIP44 / BIP84 one.
        "old": not in the main list, sent only while it holds coins.
        """
        main_wallet = self.open_wallet(
            wallet_name=wallet_name,
            password=password,
            network=network,
        )

        main_type = self._main_seed_type(main_wallet)

        wallets = {main_type: main_wallet}
        wallets.update(
            self.ensure_companion_wallets(wallet_name, password, main_wallet)
        )

        def used(wallet):
            return bool(wallet.db.list_transactions())

        def has_coins(wallet):
            return any(wallet.get_balance())

        # The app has no 2FA row: 2FA is only a link while it holds coins
        extra_types = {"2fa"} - {main_type}
        for earlier, bip in ADDRESS_PAIRS:
            if earlier in wallets and bip in wallets:
                # A just restored wallet has no history until it has synced
                if not used(wallets[earlier]):
                    self._wait_for_history(
                        wallets[earlier], wallets[bip]
                    )
                use_bip = not used(wallets[earlier]) or (
                    has_coins(wallets[bip])
                    and not has_coins(wallets[earlier])
                )
                extra_types.add(earlier if use_bip else bip)

        addresses = []
        for seed_type, wallet in wallets.items():
            if seed_type in extra_types and not has_coins(wallet):
                continue
            address = (
                wallet.get_unused_address()
                or wallet.get_receiving_address()
            )
            addresses.append({
                "seed_type": seed_type,
                "label": (
                    EXTRA_ADDRESS_LABELS if seed_type in extra_types
                    else ADDRESS_TYPE_LABELS
                ).get(seed_type, seed_type),
                "address": address,
                "old": seed_type in extra_types,
            })

        # Taproot (BDK). Local derivation only, no network call. If
        # bdkpython is not installed, the other addresses still work.
        try:
            from Backend.security.taproot_wallet import db_lock
        except ImportError:
            db_lock = None

        if db_lock is not None:
            with db_lock(self.taproot_db_path(wallet_name)):
                taproot = self._taproot_wallet_for(
                    wallet_name, password, main_wallet
                )
                if taproot is not None:
                    addresses.append({
                        "seed_type": "taproot",
                        "label": ADDRESS_TYPE_LABELS["taproot"],
                        "address": taproot.address(),
                        "old": False,
                    })

        # Main list first, the extra addresses at the end
        addresses.sort(key=lambda item: (
            item["seed_type"] in extra_types,
            ADDRESS_ORDER.index(item["seed_type"])
            if item["seed_type"] in ADDRESS_ORDER else len(ADDRESS_ORDER),
        ))

        return addresses

    # --------------------------------------------------
    # Taproot wallet (BDK, see taproot_wallet.py)
    # --------------------------------------------------
    def _taproot_wallet_for(self, wallet_name, password, main_wallet):
        """TaprootWallet of an OPEN main wallet, or None if it has no seed.

        Built from the main seed on every call; keys are never stored.
        """
        from Backend.security.taproot_wallet import (
            TaprootWallet,
            taproot_mnemonic,
        )

        wallet_name = self._validate_wallet_name(wallet_name)
        main_seed, seed_extension = get_wallet_mnemonic(main_wallet, password)
        if main_seed is None:
            return None

        words, passphrase = taproot_mnemonic(
            main_seed, detect_seed_type(main_seed), seed_extension
        )
        return TaprootWallet(
            words,
            passphrase,
            self.network,
            self._companion_folder(wallet_name) / TAPROOT_DB_NAME,
        )

    def taproot_account(self, wallet_name, password, network=None):
        """Taproot account keys and path, for Wallet Details / Show private
        key. No network call. The password is checked on the main wallet
        first (with the wrong-password lockout)."""
        from Backend.security.taproot_wallet import (
            taproot_account_keys,
            taproot_account_path,
            taproot_mnemonic,
        )

        main_wallet = self.open_wallet(
            wallet_name=wallet_name,
            password=password,
            network=network,
        )
        main_seed, seed_extension = get_wallet_mnemonic(main_wallet, password)
        if main_seed is None:
            raise WalletError(
                "This address type is not available for this wallet",
                "INVALID_ADDRESS_TYPE",
            )

        words, passphrase = taproot_mnemonic(
            main_seed, detect_seed_type(main_seed), seed_extension
        )
        xpub, xprv = taproot_account_keys(words, passphrase, self.network)
        # Local only (no sync): the same address /wallet/addresses shows
        with self.taproot_session(
            wallet_name, password, self.network
        ) as taproot:
            address, index = taproot.address_and_index()

        path = taproot_account_path(self.network)
        return {
            "address": address,
            "address_derivation_path": f"{path}/0/{index}",
            "derivation_path": path,
            "master_public_key": xpub,
            "master_private_key": xprv,
            "has_seed_extension": bool(seed_extension),
        }

    def taproot_db_path(self, wallet_name):
        return (
            self._companion_folder(self._validate_wallet_name(wallet_name))
            / TAPROOT_DB_NAME
        )

    @contextmanager
    def taproot_session(self, wallet_name, password, network=None):
        """`with creator.taproot_session(...) as taproot:` for balance,
        receive, history and send on the Taproot address type.

        The password is checked on the main wallet first (with the
        wrong-password lockout). Holds the wallet's Taproot lock, so only
        one request at a time uses its sqlite file. Call taproot.sync()
        before reading balance / history or building a payment.
        """
        from Backend.security.taproot_wallet import db_lock

        main_wallet = self.open_wallet(
            wallet_name=wallet_name,
            password=password,
            network=network,
        )

        with db_lock(self.taproot_db_path(wallet_name)):
            taproot = self._taproot_wallet_for(
                wallet_name, password, main_wallet
            )
            if taproot is None:
                raise WalletError(
                    "This address type is not available for this wallet",
                    "INVALID_ADDRESS_TYPE",
                )
            yield taproot

    def _companion_paths(self, wallet_name):
        """Electrum companion wallet files (no extension). The Taproot
        sqlite files in the same folder are not Electrum wallets."""
        folder = self._companion_folder(wallet_name)
        if not folder.is_dir():
            return []
        return [
            path for path in folder.iterdir()
            if path.is_file() and not path.suffix
            and not path.name.startswith(TAPROOT_DB_NAME)
        ]

    def _ensure_wallet_network(self, wallet):
        """Last line of defence before real coins move: the wallet's own
        addresses must belong to this worker's network."""
        expected = (
            constants.BitcoinTestnet
            if self.network == "testnet"
            else constants.BitcoinMainnet
        )


        if constants.net is not expected:
            raise WalletError(
                "Server network configuration error",
                "NETWORK_MISMATCH",
            )


        address = wallet.get_receiving_address()
        if address and not bitcoin.is_address(address, net=expected):
            raise WalletError(
                f"This wallet does not belong to {self.network}",
                "NETWORK_MISMATCH",
            )


    def _copy_from_peer_network(self, wallet_name, password):
        """Create this network's copy of a wallet that exists only on the
        other network: same name, seed, seed extension and password.


        The other wallet file is only read. A wrong password raises
        InvalidPassword before anything is created. The seed is never
        logged or returned.
        """
        # This install's folder on the other network first, then the shared
        # folder used by older app versions.
        peer_path = None
        for peer_directory in (
            get_user_peer_wallet_directory(),
            get_peer_wallet_directory(),
        ):
            if (
                peer_directory is not None
                and (peer_directory / wallet_name).is_file()
            ):
                peer_path = peer_directory / wallet_name
                break


        if peer_path is None:
            raise WalletNotFoundError(wallet_not_found_message(self.network))


        # Dashboard calls arrive together: only the first one copies.
        with ElectrumWalletCreator._file_lock:


            if (self.wallet_directory / wallet_name).exists():
                return


            password_guard.ensure_not_locked(peer_path)


            try:
                seed, seed_extension = _read_seed_from_wallet_file(
                    peer_path, password
                )
            except InvalidPassword as exc:
                password_guard.record_failure(peer_path)
                raise InvalidPasswordError() from exc
            except ValueError as exc:
                # No seed (opened from a private key): a key belongs to one
                # network, so there is no copy for this one
                password_guard.record_success(peer_path)
                peer = "mainnet" if self.network == "testnet" else "testnet"
                raise WalletNotFoundError(
                    f"This wallet was opened from a private key and exists "
                    f"only on {peer}."
                ) from exc


            password_guard.record_success(peer_path)


            self.create_wallet(
                seed=seed,
                password=password,
                wallet_name=wallet_name,
                network=self.network,
                seed_extension=seed_extension
            )


    @classmethod
    def shutdown(cls, timeout=20):
        """Stop the shared daemon (saves every open wallet). Called once when
        the worker process stops."""
        import asyncio


        with cls._lock:
            daemon, loop = cls._daemon, cls._loop
            stopping_fut, loop_thread = cls._stopping_fut, cls._loop_thread
            cls._daemon = None
            cls._loop = None
            cls._stopping_fut = None
            cls._loop_thread = None


        if loop is None:
            return


        if daemon is not None:
            try:
                asyncio.run_coroutine_threadsafe(
                    daemon.stop(), loop
                ).result(timeout=timeout)
            except Exception:
                pass  # shutting down anyway; wallets resync on next start


        # Stop Electrum's background event loop too. If it keeps running
        # until interpreter exit, pending network tasks (DNS lookups) crash
        # with "cannot schedule new futures after interpreter shutdown".
        if stopping_fut is not None:
            try:
                loop.call_soon_threadsafe(
                    lambda: stopping_fut.done() or stopping_fut.set_result(1)
                )
            except RuntimeError:
                pass  # loop already closed


        if loop_thread is not None:
            loop_thread.join(timeout=timeout)


    # --------------------------------------------------
    # Close wallet session
    # --------------------------------------------------
    def close(self):


        # Do not stop the shared daemon or event loop here.
        # Other API requests may be using them.


        self.wallet = None
        self.daemon = None
        self.loop = None
        self.stopping_fut = None
        self.loop_thread = None