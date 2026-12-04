
class BitcoinAddressGenerator:

    NETWORK = "testnet"

    ADDRESS_TYPES = {
        "legacy": "P2PKH",
        "nested_segwit": "P2SH-P2WPKH",
        "native_segwit": "P2WPKH",
        "taproot": "P2TR"
    }

    @classmethod
    def get_address_type(cls, address_type):
        if address_type not in cls.ADDRESS_TYPES:
            raise ValueError(f"Unsupported address type: {address_type}")

        return cls.ADDRESS_TYPES[address_type]

    @classmethod
    def generate_all_addresses(cls, seed_bytes):
        from bip_utils import (
            Bip44,
            Bip49,
            Bip84,
            Bip86,
            Bip44Coins,
            Bip49Coins,
            Bip84Coins,
            Bip86Coins,
            Bip44Changes
        )

        change = Bip44Changes.CHAIN_EXT

        legacy = (
            Bip44.FromSeed(seed_bytes, Bip44Coins.BITCOIN_TESTNET)
            .Purpose()
            .Coin()
            .Account(0)
            .Change(change)
            .AddressIndex(0)
            .PublicKey()
            .ToAddress()
        )

        nested_segwit = (
            Bip49.FromSeed(seed_bytes, Bip49Coins.BITCOIN_TESTNET)
            .Purpose()
            .Coin()
            .Account(0)
            .Change(change)
            .AddressIndex(0)
            .PublicKey()
            .ToAddress()
        )

        native_segwit = (
            Bip84.FromSeed(seed_bytes, Bip84Coins.BITCOIN_TESTNET)
            .Purpose()
            .Coin()
            .Account(0)
            .Change(change)
            .AddressIndex(0)
            .PublicKey()
            .ToAddress()
        )

        taproot = (
            Bip86.FromSeed(seed_bytes, Bip86Coins.BITCOIN_TESTNET)
            .Purpose()
            .Coin()
            .Account(0)
            .Change(change)
            .AddressIndex(0)
            .PublicKey()
            .ToAddress()
        )

        return {
            "legacy": legacy,
            "nested_segwit": nested_segwit,
            "native_segwit": native_segwit,
            "taproot": taproot
        }

    @classmethod
    def validate_address_format(cls, address_type, address):
        if address_type == "legacy":
            return address.startswith(("m", "n"))

        elif address_type == "nested_segwit":
            return address.startswith("2")

        elif address_type == "native_segwit":
            return address.startswith("tb1q")

        elif address_type == "taproot":
            return address.startswith("tb1p")

        else:
            raise ValueError(f"Unsupported address type: {address_type}")
