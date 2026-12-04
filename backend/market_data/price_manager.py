
import threading
from datetime import datetime

from .coingecko import CoinGeckoClient
from .coinmarketcap import CoinMarketCapClient


class PriceManager:

    def __init__(
        self,
        coingecko_key=None,
        coinmarketcap_key=None
    ):

        self.coingecko = CoinGeckoClient(coingecko_key)

        self.coinmarketcap = (
            CoinMarketCapClient(coinmarketcap_key)
            if coinmarketcap_key
            else None
        )

        # Refresh settings
        self.refresh_interval = 60 * 60  # 1 hour
        self.currency = "INR"

        # Cached price
        self.latest_price = None
        self.last_refresh_time = None

        # Thread safety
        self.price_lock = threading.Lock()
        self.stop_event = threading.Event()
        self.refresh_thread = None

    # ---------------------------------
    # FETCH LIVE BTC PRICE
    # ---------------------------------

    def refresh_btc_price(self):

        try:
            price_data = self.coingecko.get_btc_price(
                self.currency
            )

        except Exception as error:

            print("CoinGecko failed:", error)
            print("Trying CoinMarketCap...")

            if self.coinmarketcap is None:
                raise RuntimeError(
                    "CoinMarketCap API key is not configured"
                ) from error

            price_data = self.coinmarketcap.get_btc_price(
                self.currency
            )

        with self.price_lock:
            self.latest_price = price_data
            self.last_refresh_time = datetime.now().strftime(
                "%Y-%m-%d %H:%M:%S"
            )

        print(
            f"BTC price refreshed: "
            f"{price_data['currency']} "
            f"{price_data['price']} "
            f"({price_data['provider']})"
        )

        return price_data

    # ---------------------------------
    # AUTOMATIC HOURLY REFRESH
    # ---------------------------------

    def _auto_refresh_loop(self):

        while not self.stop_event.wait(
            self.refresh_interval
        ):

            try:
                self.refresh_btc_price()

            except Exception as error:
                print(
                    "Automatic price refresh failed:",
                    error
                )

    # ---------------------------------
    # START AUTOMATIC REFRESH
    # ---------------------------------

    def start_auto_refresh(self, currency="INR"):

        if (
            self.refresh_thread
            and self.refresh_thread.is_alive()
        ):
            return

        self.currency = currency.upper()
        self.stop_event.clear()

        # Fetch price immediately at startup
        self.refresh_btc_price()

        # Start background hourly refresh
        self.refresh_thread = threading.Thread(
            target=self._auto_refresh_loop,
            name="BTC-Price-Refresh",
            daemon=True
        )

        self.refresh_thread.start()

        print("Automatic BTC price refresh started.")
        print("Refresh interval: 1 hour")

    # ---------------------------------
    # GET CACHED BTC PRICE
    # ---------------------------------

    def get_btc_price(self, currency="INR"):

        currency = currency.upper()

        with self.price_lock:

            if currency != self.currency:
                raise ValueError(
                    "Currency differs from the active price timer. "
                    "Restart the timer with the required currency."
                )

            price_data = self.latest_price
            last_refresh = self.last_refresh_time

        if price_data is None:
            raise RuntimeError(
                "BTC price is not available. "
                "Start automatic price refresh first."
            )

        print("Last BTC price refresh:", last_refresh)

        # Return cached price; do not call the API again
        return price_data

    # ---------------------------------
    # STOP AUTOMATIC REFRESH
    # ---------------------------------

    def stop_auto_refresh(self):

        self.stop_event.set()

        if (
            self.refresh_thread
            and self.refresh_thread.is_alive()
        ):
            self.refresh_thread.join(timeout=20)

        print("Automatic BTC price refresh stopped.")

    # ---------------------------------
    # GET HISTORICAL BTC PRICE
    # ---------------------------------

    def get_btc_market_chart(
        self,
        currency="INR",
        days=1
    ):

        try:
            return self.coingecko.get_btc_market_chart(
                currency,
                days
            )

        except Exception as error:

            print("CoinGecko chart failed:", error)

            if self.coinmarketcap is None:
                raise RuntimeError(
                    "CoinMarketCap API key is not configured"
                ) from error

            return self.coinmarketcap.get_btc_market_chart(
                currency,
                days
            )
