
import hashlib
import secrets

from electrum.keystore import bip39_is_checksum_valid
from electrum.mnemonic import Mnemonic, calc_seed_type


class SeedManager:

    USER_SEED_TYPES = [
        "bip39",
    ]

    SEED_TYPES = [
        "standard",
        "segwit",
        "2fa",
        "2fa_segwit",
        "bip39",
    ]

    def __init__(self):
        self.mnemonic = Mnemonic("en")

    def generate_seed(self, seed_type=None):

        if seed_type is None:
            seed_type = secrets.choice(self.USER_SEED_TYPES)
        elif seed_type not in self.SEED_TYPES:
            raise ValueError(f"Unsupported seed type: {seed_type}")

        if seed_type == "bip39":
            seed = self._make_bip39_seed()
            valid = (
                bip39_is_checksum_valid(seed) == (True, True)
                and not calc_seed_type(seed)
            )
        else:
            seed = self.mnemonic.make_seed(
                seed_type=seed_type,
                num_bits=132
            )
            valid = calc_seed_type(seed) == seed_type

        return {
            "seed": seed,
            "seed_type": seed_type,
            "word_count": len(seed.split()),
            "valid": valid
        }

    def _make_bip39_seed(self):
       
        wordlist = self.mnemonic.wordlist

        while True:
            entropy = secrets.token_bytes(16)
            checksum = hashlib.sha256(entropy).digest()[0] >> 4
            value = (int.from_bytes(entropy, "big") << 4) | checksum

            words = [
                wordlist[(value >> (11 * (11 - i))) & 0x7FF]
                for i in range(12)
            ]
            seed = " ".join(words)

            if not calc_seed_type(seed):
                return seed
