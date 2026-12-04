
from fastapi import APIRouter
from pydantic import BaseModel, Field

from Backend.api.controllers.receive_qr_controller import (
    validate_receive_qr_controller
)

router = APIRouter(
    prefix="/receive",
    tags=["Receive QR Validation"]
)


class ReceiveQRValidationRequest(BaseModel):
    qr_data: str = Field(min_length=1)
    network: str = Field(pattern="^(mainnet|testnet)$")


@router.post("/validate-qr")
def validate_receive_qr(request: ReceiveQRValidationRequest):
    return validate_receive_qr_controller(
        qr_data=request.qr_data,
        network=request.network
    )
