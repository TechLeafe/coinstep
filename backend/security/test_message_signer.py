"""Run: python -m unittest Backend.security.test_message_signer

Temporary testnet wallets only, through the real API routes."""

import asyncio
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

_TMP = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["COINSTEP_NETWORK"] = "testnet"
os.environ["COINSTEP_WALLET_DIR"] = _TMP.name

import httpx
from electrum import bitcoin, constants, keystore, segwit_addr
from electrum.simple_config import SimpleConfig
from electrum.wallet import restore_wallet_from_text
from fastapi import FastAPI

from Backend.api.message import router
from Backend.exceptions.handlers import wallet_exception_handler
from Backend.exceptions.wallet_exceptions import WalletError
from Backend.security.message_signer import verify_message
from Backend.security.wallet_creator import ElectrumWalletCreator

constants.net = constants.BitcoinTestnet
PASSWORD = "123456"
MESSAGE = " Vanakkam வணக்கம் \n"


def make_keys(byte, purpose, xtype):
    return keystore.from_bip43_rootseed(
        bytes([byte]) * 64, derivation=f"m/{purpose}h/1h/0h", xtype=xtype
    )


def make_wallet(text, encrypted=True):
    path = str(Path(_TMP.name) / os.urandom(6).hex())
    return restore_wallet_from_text(
        text,
        path=path,
        config=SimpleConfig({"electrum_path": _TMP.name}),
        password=PASSWORD if encrypted else None,
        encrypt_file=encrypted,
        gap_limit=2,
    )["wallet"]


class MessageApiTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        ElectrumWalletCreator()._get_daemon("testnet")  # event loop
        cls.app = FastAPI()
        cls.app.include_router(router)
        cls.app.add_exception_handler(WalletError, wallet_exception_handler)
        keys = make_keys(1, 84, "p2wpkh")
        cls.hot = make_wallet(keys.xprv)
        cls.watch = make_wallet(keys.xpub, encrypted=False)
        cls.address = cls.hot.get_receiving_addresses()[0]

    def post(self, path, **body):
        async def call():
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=self.app),
                base_url="http://test",
            ) as client:
                return await client.post("/wallet/" + path, json=body)
        return asyncio.run(call())

    def sign(self, wallet=None, companions=None, **body):
        payload = {
            "wallet_name": "w", "password": PASSWORD, "network": "testnet",
            "address": self.address, "message": MESSAGE, **body,
        }
        with patch.object(
            ElectrumWalletCreator, "open_wallet",
            return_value=wallet or self.hot,
        ), patch.object(
            ElectrumWalletCreator, "ensure_companion_wallets",
            return_value=companions or {},
        ):
            return self.post("sign-message", **payload)

    def verify(self, signed, **changes):
        fields = ("network", "address", "message", "signature")
        return self.post(
            "verify-message", **{**{k: signed[k] for k in fields}, **changes}
        )

    def assert_error(self, response, status, code):
        self.assertEqual(
            (response.status_code, response.json().get("error_code")),
            (status, code), response.text)

    def test_sign_and_verify(self):
        signed = self.sign().json()
        self.assertEqual(signed["message"], MESSAGE)
        self.assertIs(self.verify(signed).json()["valid"], True)
        for change in (
            {"message": "tampered"},
            {"message": MESSAGE.strip()},
            {"address": self.hot.get_receiving_addresses()[1]},
        ):
            self.assertIs(self.verify(signed, **change).json()["valid"], False)
        self.assertIs(
            self.verify(signed, address=self.address.upper()).json()["valid"],
            True)

    def test_all_single_key_types(self):
        for xtype, purpose in (
            ("standard", 44), ("p2wpkh-p2sh", 49), ("p2wpkh", 84)
        ):
            with self.subTest(xtype):
                wallet = make_wallet(make_keys(2, purpose, xtype).xprv)
                # seed_type omitted: companion found from the address
                response = self.sign(
                    companions={"x": wallet},
                    address=wallet.get_receiving_addresses()[0])
                self.assertEqual(response.status_code, 200, response.text)
                self.assertIs(
                    self.verify(response.json()).json()["valid"], True)

    def test_mainnet_known_vector(self):
        # Public test vector from Electrum's own tests
        with patch.object(constants, "net", constants.BitcoinMainnet):
            self.assertTrue(verify_message(
                "15hETetDmcXm1mM4sEf7U2KXC9hDHFMSzz",
                "Chancellor on brink of second bailout for banks",
                "H/9jMOnj4MFbH3d7t4yCQ9i7DgZU/VZ278w3+ySv2F4yIsdqjsc5ng3kmN8"
                "OZAThgyfCZOQxZCWza9V5XzlVY0Y="))

    def test_watch_only_cannot_sign_but_can_verify(self):
        self.assert_error(
            self.sign(wallet=self.watch), 403, "WATCH_ONLY_WALLET")
        self.assert_error(
            self.sign(wallet=self.watch, seed_type="bip84"),
            403, "WATCH_ONLY_WALLET")
        self.assert_error(
            self.sign(wallet=make_wallet(self.address, encrypted=False)),
            403, "WATCH_ONLY_WALLET")
        self.assertIs(self.verify(self.sign().json()).json()["valid"], True)
        # Taproot: blocked before any key is derived
        taproot = segwit_addr.encode_segwit_address("tb", 1, b"\x01" * 32)
        self.assert_error(
            self.sign(wallet=self.watch, address=taproot),
            403, "WATCH_ONLY_WALLET")

    def test_sign_rejections(self):
        other = make_wallet(make_keys(3, 84, "p2wpkh").xprv)
        taproot = segwit_addr.encode_segwit_address("tb", 1, b"\x01" * 32)
        p2wsh = segwit_addr.encode_segwit_address("tb", 0, b"\x01" * 32)
        for body, code in (
            ({"address": other.get_receiving_addresses()[0]},
             "ADDRESS_NOT_IN_WALLET"),
            ({"address": "nope"}, "INVALID_ADDRESS"),
            ({"address": "15hETetDmcXm1mM4sEf7U2KXC9hDHFMSzz"},
             "INVALID_ADDRESS"),
            ({"address": p2wsh}, "ADDRESS_TYPE_NOT_SUPPORTED"),
            # This test wallet has no seed, so no Taproot address type
            ({"address": taproot}, "INVALID_ADDRESS_TYPE"),
            ({"seed_type": "taproot"}, "ADDRESS_NOT_IN_WALLET"),
            ({"message": "  "}, "INVALID_MESSAGE"),
            ({"message": "x" * 10_001}, "INVALID_MESSAGE"),
            ({"password": "wrong"}, "INVALID_PASSWORD"),
        ):
            with self.subTest(code=code, keys=list(body)):
                self.assert_error(self.sign(**body), 400, code)
        # 2FA (multisig) address
        with patch.object(self.hot, "get_txin_type", return_value="p2sh"):
            self.assert_error(self.sign(), 400, "ADDRESS_TYPE_NOT_SUPPORTED")

    def test_verify_wrong_signature_gives_one_answer(self):
        signed = self.sign().json()
        self.assertEqual(
            self.verify(signed).json()["message"], "Signature verified")
        # Bad format and wrong content: same 200 answer
        for bad in ("", "***", "hi", "AAAA", "é",
                    signed["signature"][:-4], "A" * 87 + "="):
            with self.subTest(bad=bad):
                response = self.verify(signed, signature=bad)
                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual(response.json(), {
                    "success": True, "network": "testnet", "valid": False,
                    "message": "Signature verification failed",
                })

    def test_network_mismatch(self):
        self.assertEqual(self.sign(network="mainnet").status_code, 400)

    def test_real_created_wallets(self):
        """Real create -> sign -> verify on every address type, for an
        Electrum seed and a BIP39 seed (Taproot comes from either)."""
        from bdkpython import Mnemonic as Bip39, WordCount
        from electrum.mnemonic import Mnemonic

        seeds = {
            "real_electrum": Mnemonic("en").make_seed(seed_type="segwit"),
            "real_bip39": str(Bip39(WordCount.WORDS12)),
        }
        for name, seed in seeds.items():
            creator = ElectrumWalletCreator()
            try:
                creator.create_wallet(
                    wallet_name=name, password=PASSWORD, network="testnet",
                    seed=seed)
                addresses = creator.get_all_addresses(
                    name, PASSWORD, "testnet")
            finally:
                creator.close()
            types = {item["seed_type"] for item in addresses}
            self.assertIn("taproot", types)

            for item in addresses:
                with self.subTest(wallet=name, type=item["seed_type"]):
                    response = self.post(
                        "sign-message", wallet_name=name, password=PASSWORD,
                        network="testnet", address=item["address"],
                        message=MESSAGE)
                    if item["seed_type"] == "2fa":
                        self.assert_error(
                            response, 400, "ADDRESS_TYPE_NOT_SUPPORTED")
                        continue
                    self.assertEqual(response.status_code, 200, response.text)
                    signed = response.json()
                    if item["seed_type"] == "taproot":
                        self.assertTrue(signed["signature"].startswith("smp"))
                        self.assertEqual(
                            signed["signature_legacy"],
                            signed["signature"][3:])
                        self.assertIs(self.verify(
                            signed, signature=signed["signature_legacy"]
                        ).json()["valid"], True)
                    else:
                        self.assertIsNone(signed["signature_legacy"])
                    self.assertIs(self.verify(signed).json()["valid"], True)
                    self.assertIs(self.verify(
                        signed, message=MESSAGE.strip()).json()["valid"],
                        False)

            other_taproot = segwit_addr.encode_segwit_address(
                "tb", 1, b"\x01" * 32)
            self.assert_error(
                self.post("sign-message", wallet_name=name,
                          password=PASSWORD, network="testnet",
                          address=other_taproot, message="hi"),
                400, "ADDRESS_NOT_IN_WALLET")
            self.assert_error(
                self.post("sign-message", wallet_name=name,
                          password="000000", network="testnet",
                          address=other_taproot, message="hi"),
                400, "INVALID_PASSWORD")


class Bip322VectorTest(unittest.TestCase):
    """Official BIP322 test vectors (bip322_test_vectors.json)."""

    @classmethod
    def setUpClass(cls):
        import json
        path = Path(__file__).with_name("bip322_test_vectors.json")
        cls.vectors = json.loads(path.read_text(encoding="utf-8"))

    def setUp(self):
        patcher = patch.object(constants, "net", constants.BitcoinMainnet)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_hashes_and_transactions(self):
        from Backend.security import bip322
        for item in self.vectors["tx_hashes"]:
            with self.subTest(message=item["message"]):
                script = bitcoin.address_to_script(item["address"])
                self.assertEqual(
                    bip322.message_hash(item["message"]).hex(),
                    item["message_hash"])
                self.assertEqual(
                    bip322.to_spend_txid(item["message"], script)[::-1].hex(),
                    item["to_spend_tx_hash"])
                self.assertEqual(
                    bip322.to_sign_txid(item["message"], script)[::-1].hex(),
                    item["to_sign_tx_hash"])

    def test_valid_signatures(self):
        from Backend.security import bip322
        for item in self.vectors["simple"]:
            for signature in item["bip322_signatures"]:
                with self.subTest(type=item["type"], message=item["message"]):
                    self.assertTrue(bip322.verify_simple(
                        item["address"], item["message"], signature))
                    # Through the API path too (it refuses empty messages)
                    if item["message"]:
                        self.assertTrue(verify_message(
                            item["address"], item["message"], signature))

    def test_invalid_signatures(self):
        from Backend.security import bip322
        for item in self.vectors["error"]:
            with self.subTest(item["description"]):
                self.assertFalse(bip322.verify_simple(
                    item["address"], item["message"], item["signature"]))

    def test_sign_taproot_with_vector_key(self):
        """Our signer, with the vectors' private keys, makes signatures
        for exactly the vectors' addresses (checks the BIP86 tweak)."""
        from Backend.security import bip322
        for item in self.vectors["simple"]:
            if item["type"] != "p2tr":
                continue
            _, key, _ = bitcoin.deserialize_privkey(item["private_keys"][0])
            signature = bip322.sign_taproot(
                key, item["address"], item["message"])
            self.assertTrue(bip322.verify_simple(
                item["address"], item["message"], signature))
            self.assertFalse(bip322.verify_simple(
                item["address"], item["message"] + "!", signature))
            # Unprefixed (pre-final BIP) form is accepted too
            self.assertTrue(bip322.verify_simple(
                item["address"], item["message"], signature[3:]))


def tearDownModule():
    ElectrumWalletCreator.shutdown()


if __name__ == "__main__":
    unittest.main()
