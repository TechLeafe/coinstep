
import requests
from datetime import datetime, timedelta, timezone


class CoinMarketCapClient:

    BASE_URL = "https://pro-api.coinmarketcap.com"

    # CoinMarketCap ID for Bitcoin
    BITCOIN_ID = 1

    def __init__(self, api_key):

        if not api_key:
            raise ValueError(
                "CoinMarketCap API key is required"
            )

        self.api_key = api_key

        self.session = requests.Session()

        self.session.headers.update({
            "Accept": "application/json",
            "X-CMC_PRO_API_KEY": self.api_key
        })

    def _check_response(self, response):

        response.raise_for_status()

        data = response.json()

        status = data.get("status", {})

        error_code = status.get("error_code", 0)

        if str(error_code) != "0":
            raise RuntimeError(
                "CoinMarketCap API error: "
                f"{status.get('error_message')}"
            )

        return data

    # ---------------------------------
    # GET BITCOIN LIVE PRICE
    # ---------------------------------

    def get_btc_price(self, currency="INR"):

        url = (
            f"{self.BASE_URL}/v3/"
            "cryptocurrency/quotes/latest"
        )

        currency = currency.upper()

        params = {
            "id": self.BITCOIN_ID,
            "convert": currency
        }

        try:

            response = self.session.get(
                url,
                params=params,
                timeout=(10, 20)
            )

            data = self._check_response(response)

            btc_data = data["data"][0]

            quote = next(
                (
                    item for item in btc_data["quote"]
                    if item["symbol"] == currency
                ),
                None
            )

            if quote is None:
                raise ValueError(
                    f"{currency} quote not found"
                )

            return {
                "provider": "CoinMarketCap",
                "coin": "BTC",
                "currency": currency,
                "price": quote["price"],
                "last_updated": quote.get("last_updated")
            }

        except requests.exceptions.Timeout as error:
            raise RuntimeError(
                "CoinMarketCap connection timed out"
            ) from error

        except requests.exceptions.RequestException as error:
            raise RuntimeError(
                f"CoinMarketCap request failed: {error}"
            ) from error

    # ---------------------------------
    # GET BITCOIN HISTORICAL PRICE
    # ---------------------------------

    def get_btc_market_chart(
        self,
        currency="INR",
        days=1
    ):

        if not isinstance(days, int) or not 1 <= days <= 30:
            raise ValueError(
                "days must be an integer between 1 and 30"
            )

        url = (
            f"{self.BASE_URL}/v3/"
            "cryptocurrency/quotes/historical"
        )

        currency = currency.upper()

        end_time = datetime.now(timezone.utc)

        start_time = end_time - timedelta(days=days)

        params = {
            "id": self.BITCOIN_ID,
            "convert": currency,
            "time_start": start_time.isoformat(),
            "time_end": end_time.isoformat(),
            "interval": "5m"
        }

        try:

            response = self.session.get(
                url,
                params=params,
                timeout=(10, 30)
            )

            data = self._check_response(response)

            btc_data = data["data"].get(
                str(self.BITCOIN_ID)
            )

            if not btc_data:
                raise ValueError(
                    "Bitcoin historical data not found"
                )

            quotes = btc_data.get("quotes", [])

            prices = []

            for item in quotes:

                timestamp = item["timestamp"]

                price = item["quote"][currency]["price"]

                timestamp_ms = int(
                    datetime.fromisoformat(
                        timestamp.replace("Z", "+00:00")
                    ).timestamp() * 1000
                )

                prices.append([
                    timestamp_ms,
                    price
                ])

            return {
                "provider": "CoinMarketCap",
                "coin": "BTC",
                "currency": currency,
                "prices": prices
            }

        except requests.exceptions.Timeout as error:
            raise RuntimeError(
                "CoinMarketCap chart request timed out"
            ) from error

        except requests.exceptions.RequestException as error:
            raise RuntimeError(
                f"CoinMarketCap chart request failed: {error}"
            ) from error
