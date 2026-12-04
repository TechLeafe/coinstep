
from fastapi import APIRouter, Query

from Backend.api.controllers.price_controller import (
    get_btc_price_controller,
    get_btc_chart_controller
)

router = APIRouter(
    prefix="/market",
    tags=["Market Price"]
)


@router.get("/price")
def get_market_price(
    currency: str = Query(default="INR")
):
    return get_btc_price_controller(
        currency=currency
    )


@router.get("/chart")
def get_market_chart(
    currency: str = Query(default="INR"),
    days: int = Query(default=1, gt=0)
):
    return get_btc_chart_controller(
        currency=currency,
        days=days
    )
