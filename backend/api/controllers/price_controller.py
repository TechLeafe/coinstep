import os

from fastapi import HTTPException
from dotenv import load_dotenv

from Backend.market_data.price_manager import PriceManager

load_dotenv()


def create_price_manager():
    """Create a PriceManager using configured API keys."""
    return PriceManager(
        coinmarketcap_key=os.getenv("COINMARKETCAP_API_KEY")
    )


def get_btc_price_controller(
    currency: str = "INR"
):
    """Fetch the latest BTC market price."""
    try:
        price_manager = create_price_manager()
        price_manager.currency = currency.upper()

        price_data = price_manager.refresh_btc_price()

        return {
            "success": True,
            "price": price_data
        }

    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Unable to fetch BTC price"
        ) from exc


def get_btc_chart_controller(
    currency: str = "INR",
    days: int = 1
):
    """Fetch historical BTC market chart data."""
    try:
        if days <= 0:
            raise ValueError("Days must be greater than zero")

        price_manager = create_price_manager()

        chart_data = price_manager.get_btc_market_chart(
            currency=currency.upper(),
            days=days
        )

        return {
            "success": True,
            "currency": currency.upper(),
            "days": days,
            "chart": chart_data
        }

    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Unable to fetch BTC chart data"
        ) from exc