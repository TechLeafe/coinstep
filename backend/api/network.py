
from fastapi import APIRouter

from Backend.api.controllers.network_controller import (
    get_supported_networks_controller,
    validate_network_controller
)

router = APIRouter(
    prefix="/network",
    tags=["Network"]
)


@router.get("/supported")
def get_supported_networks():
    return get_supported_networks_controller()


@router.get("/validate")
def validate_network(network: str):
    return validate_network_controller(network)
