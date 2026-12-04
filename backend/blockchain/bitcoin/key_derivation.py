
class BitcoinKeyDerivation:

    DERIVATION_PATHS = {
        "legacy": "m/44'/0'/0'",
        "nested_segwit": "m/49'/0'/0'",
        "native_segwit": "m/84'/0'/0'",
        "taproot": "m/86'/0'/0'"
    }

    @classmethod
    def get_derivation_path(cls, address_type):
        if address_type not in cls.DERIVATION_PATHS:
            raise ValueError(f"Unsupported address type: {address_type}")

        return cls.DERIVATION_PATHS[address_type]

    @classmethod
    def derive_child_key(cls, master_key, derivation_path):
        child_key = master_key.DerivePath(derivation_path)

        return {
            "private_key": child_key.PrivateKey().Raw().ToHex(),
            "public_key": child_key.PublicKey().RawCompressed().ToHex()
        }

    @classmethod
    def create_mock_master_key(cls):
        from bip_utils import Bip32Secp256k1

        seed_bytes = bytes.fromhex(
            "000102030405060708090a0b0c0d0e0f10"
        )

        master_key = Bip32Secp256k1.FromSeed(seed_bytes)

        return master_key
    
    @classmethod
    def create_real_master_key(cls):
        import secrets
        from bip_utils import Bip32Secp256k1

        seed_bytes = secrets.token_bytes(32)

        master_key = Bip32Secp256k1.FromSeed(seed_bytes)

        return master_key


    @classmethod
    def verify_key_pair(cls, master_key, derivation_path):
        from bip_utils import Secp256k1PrivateKey

        child_key = master_key.DerivePath(derivation_path)

        private_key = child_key.PrivateKey().Raw().ToHex()

        derived_public_key = (
            Secp256k1PrivateKey.FromBytes(
                bytes.fromhex(private_key)
            )
            .PublicKey()
            .RawCompressed()
            .ToHex()
        )

        original_public_key = (
            child_key.PublicKey().RawCompressed().ToHex()
        )

        return derived_public_key == original_public_key

    @classmethod
    def validate_all_paths(cls, master_key):
        results = {}

        for name, path in cls.DERIVATION_PATHS.items():
            results[name] = cls.verify_key_pair(master_key, path)

        return results
