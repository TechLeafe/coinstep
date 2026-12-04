"""What a pasted private key is: single key(s) or a master key, which
network it belongs to, and the Electrum text to restore it from.

Works the same on every network worker (only the key's own bytes are
read), so the app can ask before it knows the network.

SECURITY: never log or return the key itself.
"""

from electrum import constants
from electrum.bitcoin import DecodeBase58Check

from Backend.exceptions.wallet_exceptions import WalletError

# Electrum script-type prefixes allowed in front of a single key
WIF_SCRIPT_TYPES = ("p2pkh", "p2wpkh", "p2wpkh-p2sh")

# A bare single key does not say which address it was used for, so it is
# imported as every single-key type: coins on any of them are found.
BARE_WIF_TYPES = ("p2wpkh", "p2wpkh-p2sh", "p2pkh")

MASTER_TYPE_LABELS = {
    "standard": "Legacy",
    "p2wpkh-p2sh": "Nested SegWit",
    "p2wpkh": "Native SegWit",
}

MAX_KEYS = 50


class InvalidPrivateKeyError(WalletError):
    def __init__(self, message):
        super().__init__(message, "INVALID_PRIVATE_KEY")


def _headers(net, kind):
    return {
        value.to_bytes(4, "big"): script
        for script, value in getattr(net, kind).items()
    }


_NETS = {"mainnet": constants.BitcoinMainnet, "testnet": constants.BitcoinTestnet}
_XPRV = {name: _headers(net, "XPRV_HEADERS") for name, net in _NETS.items()}
_XPUB = {name: _headers(net, "XPUB_HEADERS") for name, net in _NETS.items()}
_WIF = {net.WIF_PREFIX: name for name, net in _NETS.items()}


def _decode(text):
    try:
        return DecodeBase58Check(text)
    except Exception:
        return None


def _master(text):
    """(network, script_type) of an extended private key, or None."""
    raw = _decode(text)
    if raw is None or len(raw) != 78:
        return None
    version = raw[:4]
    for network in _NETS:
        if version in _XPUB[network]:
            raise InvalidPrivateKeyError(
                "This is a public key, not a private key. To only watch it, "
                "use Observation wallet."
            )
        if version in _XPRV[network]:
            script = _XPRV[network][version]
            if script not in MASTER_TYPE_LABELS:
                raise InvalidPrivateKeyError(
                    "Multisig master keys are not supported"
                )
            return network, script
    return None


def _wif(item):
    """(network, script_type or None) of one single key, or None."""
    script = None
    if ":" in item:
        script, item = item.split(":", 1)
        if script not in WIF_SCRIPT_TYPES:
            return None
    raw = _decode(item)
    if raw is None or len(raw) not in (33, 34):
        return None
    if len(raw) == 34 and raw[33] != 0x01:
        return None
    network = _WIF.get(raw[0])
    if network is None:
        return None
    return network, script


def detect(text):
    """{kind, network, key_count, script_type, restore_text}.

    restore_text is what Electrum's restore_wallet_from_text gets
    (bare single keys expanded to every single-key address type).
    Raises InvalidPrivateKeyError with a readable reason.
    """
    text = (text or "").strip()
    if not text:
        raise InvalidPrivateKeyError("Paste or scan your private key")

    # bitcoin:?... QR wrappers sometimes carry a key after a scheme
    for prefix in ("bitcoin:", "wif:"):
        if text.lower().startswith(prefix):
            text = text[len(prefix):]

    items = text.split()

    if len(items) == 1:
        master = _master(items[0])
        if master is not None:
            network, script = master
            return {
                "kind": "master",
                "network": network,
                "key_count": 1,
                "script_type": script,
                "script_type_label": MASTER_TYPE_LABELS[script],
                "restore_text": items[0],
            }

    if len(items) > MAX_KEYS:
        raise InvalidPrivateKeyError(f"At most {MAX_KEYS} keys at once")

    networks, restore = set(), []
    for position, item in enumerate(items, start=1):
        found = _wif(item)
        if found is None:
            raise InvalidPrivateKeyError(
                "This is not a valid private key"
                + (f" (key {position})" if len(items) > 1 else "")
                + ". Check that it was copied completely."
            )
        network, script = found
        networks.add(network)
        if script:
            restore.append(item)
        else:
            restore.extend(f"{t}:{item}" for t in BARE_WIF_TYPES)

    if len(networks) > 1:
        raise InvalidPrivateKeyError(
            "These keys mix mainnet and testnet. Import them separately."
        )

    return {
        "kind": "wif",
        "network": networks.pop(),
        "key_count": len(items),
        "script_type": None,
        "script_type_label": None,
        "restore_text": " ".join(restore),
    }


def public_info(result):
    """What may go back to the app: never the key."""
    return {k: v for k, v in result.items() if k != "restore_text"}
