"""All API routers, registered the same way on the public gateway (for
Swagger and the network-independent endpoints) and on every network
worker (which runs the wallet endpoints)."""

from Backend.api.controllers.wallet_controller import (
    generate_wallet_seed_controller,
)
from Backend.exceptions.handlers import wallet_exception_handler
from Backend.exceptions.wallet_exceptions import WalletError
from Backend.api.fee import router as fee_router
from Backend.api.send import router as send_router
from Backend.api.receive import router as receive_router
from Backend.api.balance import router as balance_router
from Backend.api.transactions import router as transactions_router
from Backend.api.wallet_name import router as wallet_name_router
from Backend.api.wallet_create import router as wallet_create_router
from Backend.api.wallet_restore import router as wallet_restore_router
from Backend.api.wallet_open import router as wallet_open_router
from Backend.api.market_price import router as market_price_router
from Backend.api.wallet_value import router as wallet_value_router
from Backend.observation.routes import router as observation_router
from Backend.api.explorer_public_key import (
    router as explorer_public_key_router,
)
from Backend.api.explorer_transaction import (
    router as explorer_transaction_router,
)
from Backend.api.network import router as network_router
from Backend.api.receive_qr import router as receive_qr_router
from Backend.api.message import router as message_router
from Backend.utxo.routes import router as utxo_router
from Backend.utxo.send_routes import router as utxo_send_router
from Backend.utxo.psbt_routes import router as utxo_psbt_router
from Backend.key_import.routes import router as key_import_router


def include_api_routes(app):

    app.add_exception_handler(WalletError, wallet_exception_handler)

    # Older app versions call this one (same as /wallet/seed/generate)
    @app.post("/generate-seed", tags=["Wallet Management"])
    def generate_wallet_seed():
        return generate_wallet_seed_controller()

    for router in (
        send_router,
        receive_router,
        balance_router,
        fee_router,
        transactions_router,
        wallet_name_router,
        wallet_create_router,
        wallet_restore_router,
        wallet_open_router,
        market_price_router,
        wallet_value_router,
        observation_router,
        explorer_public_key_router,
        explorer_transaction_router,
        network_router,
        receive_qr_router,
        message_router,
        utxo_router,
        utxo_send_router,
        utxo_psbt_router,
        key_import_router,
    ):
        app.include_router(router)
