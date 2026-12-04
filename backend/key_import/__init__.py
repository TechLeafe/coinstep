"""Open an existing wallet from a private key (instead of a seed).

    detect.py   what a pasted key is (single key / master key), its network
                and address type; never echoes the key
    routes.py   POST /wallet/key/validate, POST /wallet/restore-key

Accepted:
    single private keys (WIF): mainnet K.. / L.. / 5.., testnet c.. / 9..
        optionally with Electrum's type prefix ("p2wpkh:K..."); several keys
        separated by spaces or new lines
    master private keys: xprv / yprv / zprv (mainnet),
        tprv / uprv / vprv (testnet)

A key belongs to ONE network, so the wallet is created only there.
SECURITY: the key goes into the encrypted wallet file; never logged or
returned.
"""
