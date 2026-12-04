
import requests


class CoinGeckoClient:

    BASE_URL = "https://api.coingecko.com/api/v3"

    def __init__(self, api_key=None):
        self.api_key = api_key

    def _get_headers(self):
        headers = {}

        if self.api_key:
            headers["x-cg-demo-api-key"] = self.api_key

        return headers

    def get_btc_price(self, currency="inr"):

        url = f"{self.BASE_URL}/simple/price"

        params = {
            "ids": "bitcoin",
            "vs_currencies": currency.lower()
        }

        response = requests.get(
            url,
            params=params,
            headers=self._get_headers(),
            timeout=15
        )

        response.raise_for_status()

        data = response.json()

        return {
            "provider": "CoinGecko",
            "coin": "BTC",
            "currency": currency.upper(),
            "price": data["bitcoin"][currency.lower()]
        }

    def get_btc_market_chart(self, currency="inr", days=1):

        url = f"{self.BASE_URL}/coins/bitcoin/market_chart"

        params = {
            "vs_currency": currency.lower(),
            "days": days
        }

        response = requests.get(
            url,
            params=params,
            headers=self._get_headers(),
            timeout=20
        )

        response.raise_for_status()

        data = response.json()

        return {
            "provider": "CoinGecko",
            "coin": "BTC",
            "currency": currency.upper(),
            "prices": data["prices"]
        }
