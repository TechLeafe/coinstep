"""UTXO management: unspent coins (UTXOs) of a Bitcoin address.

    routes.py        POST /explorer/utxos  (FastAPI router)
    schemas.py       request / response models
    utxo_service.py  fetches the coins from the block explorer

Send from the selected coins:

    send_routes.py   POST /wallet/utxo-send/preview, POST /wallet/utxo-send
    coin_send.py     finds the owning Coinstep wallet, builds the payment
                     from only the selected coins (several receivers),
                     verifies the ownership signature, signs, broadcasts

Send from a watch-only address with a PSBT (used by the app):

    psbt_routes.py   POST /wallet/psbt/create, /sign, /verify, /broadcast
    psbt_service.py  builds the unsigned PSBT, verifies the signed
                     transaction (signatures + same coins / receivers /
                     amounts), broadcasts it
"""
