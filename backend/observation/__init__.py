"""Observation (watch-only) wallet.

The user pastes any Bitcoin address; the app shows its balance, history
and UTXOs. No seed, no wallet file: only public address data is looked up.

    testnet -> Blockstream (Esplora API, testnet3)
    mainnet -> Blockchain.com (blockchain.info API), Blockstream as backup

Routes (all POST, body {"address": ..., "network": ...}):
    /explorer/address        balance and totals
    /explorer/address/txs    latest 50 transactions
    /explorer/address/utxos  unspent outputs
"""
