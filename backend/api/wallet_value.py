
import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from Backend.api.network_params import NetworkField

from Backend.exceptions.wallet_exceptions import WalletError
from Backend.security.wallet_creator import (
    ElectrumWalletCreator,
    check_requested_network,
)

router = APIRouter(
    prefix="/wallet",
    tags=["Wallet Value"]
)


class WalletValueRequest(BaseModel):
    wallet_name: str = Field(min_length=1)
    password: str = Field(min_length=1)
    network: str = NetworkField()


# Plain "def": the Electrum calls block, so FastAPI must run this in a
# worker thread instead of on the event loop.
@router.post("/value")
def get_wallet_value(request: WalletValueRequest):

    creator = None

    try:
        network = check_requested_network(request.network)
        creator = ElectrumWalletCreator()

        # Open wallet
        wallet = creator.open_wallet(
            wallet_name=request.wallet_name,
            password=request.password,
            network=network
        )

        # Get wallet balance
        confirmed, unconfirmed, unmatured = wallet.get_balance()

        total_satoshi = confirmed + unconfirmed
        total_btc = total_satoshi / 100_000_000

        # Fetch market price
        request_url = (
            "https://api.coingecko.com/api/v3/simple/price"
            "?ids=bitcoin&vs_currencies=inr,usd"
        )

        def fetch_market_price():
            market_request = Request(
                request_url,
                headers={"Accept": "application/json"}
            )
            with urlopen(market_request, timeout=15) as response:
                return json.loads(response.read())

        price_data = fetch_market_price()["bitcoin"]

        btc_price_inr = price_data["inr"]
        btc_price_usd = price_data["usd"]

        # Calculate wallet value
        wallet_value_inr = total_btc * btc_price_inr
        wallet_value_usd = total_btc * btc_price_usd

        return {
            "success": True,
            "wallet_name": request.wallet_name,
            "network": network,
            # Testnet coins have no real market value
            "has_market_value": network == "mainnet",
            "balance_satoshi": total_satoshi,
            "balance_btc": total_btc,
            "btc_price_inr": btc_price_inr,
            "btc_price_usd": btc_price_usd,
            "wallet_value_inr": round(wallet_value_inr, 2),
            "wallet_value_usd": round(wallet_value_usd, 2),
            "provider": "CoinGecko"
        }

    except WalletError:
        raise

    except (HTTPError, URLError, TimeoutError) as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Market provider error: {str(exc)}"
        )

    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )

    finally:
        if creator is not None:
            creator.close()
