"""Hidden companion seeds of a Coinstep wallet.

The user only ever sees ONE Electrum SegWit seed. Next to that main wallet
the backend keeps three companion wallets, one per other Electrum seed type
(standard, 2fa, 2fa_segwit), so the app can show four address types.

The companion seeds are NOT random: each one is derived from the user's
SegWit seed (+ seed extension). Restoring the same SegWit seed therefore
rebuilds the same companion wallets and the same addresses, on any device or
network. Nothing extra has to be backed up, and the companion seeds never
leave the server.

Do not change COMPANION_SEED_TAG or the derivation: that would give every
existing wallet different companion addresses (and hide coins sent to the
old ones).
"""

import hashlib
import hmac
import math

from electrum import version
from electrum.keystore import bip39_is_checksum_valid
from electrum.mnemonic import (
    Mnemonic,
    calc_seed_type,
    is_new_seed,
    is_old_seed,
    normalize_text,
)


# The seed type the user sees, and the hidden ones derived from it.
MAIN_SEED_TYPE = "segwit"
COMPANION_SEED_TYPES = ("standard", "2fa")

COMPANION_SEED_TAG = b"coinstep/companion-seed/v1"

# Same strength as a normal Electrum seed (12 words).
_SEED_BITS = 132


def derive_companion_seed(main_seed, seed_type, seed_extension=""):
    """Deterministic Electrum seed of `seed_type` for this main seed.

    Same algorithm as Electrum's Mnemonic.make_seed, only the starting
    entropy comes from HMAC-SHA512(main seed) instead of the OS random
    generator.
    """
    if seed_type not in COMPANION_SEED_TYPES:
        raise ValueError(f"Unsupported companion seed type: {seed_type}")

    main_seed = normalize_text(main_seed)
    if (
        calc_seed_type(main_seed) != MAIN_SEED_TYPE
        and bip39_is_checksum_valid(main_seed) != (True, True)
    ):
        raise ValueError(
            "Companion seeds need an Electrum SegWit or BIP39 seed"
        )

    mnemonic = Mnemonic("en")
    prefix = version.seed_prefix(seed_type)
    bits_per_word = math.log(len(mnemonic.wordlist), 2)
    num_bits = int(math.ceil(_SEED_BITS / bits_per_word) * bits_per_word)

    message = "\n".join(
        (seed_type, main_seed, seed_extension or "")
    ).encode("utf-8")

    # Starting entropy (re-drawn, deterministically, if it would give a
    # seed with too few words; same rule as Electrum)
    counter = 0
    while True:
        digest = hmac.new(
            COMPANION_SEED_TAG,
            message + counter.to_bytes(4, "big"),
            hashlib.sha512,
        ).digest()
        entropy = int.from_bytes(digest, "big") % pow(2, num_bits)
        if entropy >= pow(2, num_bits - bits_per_word):
            break
        counter += 1

    # Search for a seed with the right version prefix (as in Electrum)
    nonce = 0
    while True:
        nonce += 1
        value = entropy + nonce
        seed = mnemonic.mnemonic_encode(value)
        if value != mnemonic.mnemonic_decode(seed):
            raise RuntimeError("Cannot extract same entropy from mnemonic")
        if is_old_seed(seed):
            continue
        if bip39_is_checksum_valid(seed, wordlist=mnemonic.wordlist) == (
            True,
            True,
        ):
            continue
        if is_new_seed(seed, prefix):
            return seed
