from fastapi import APIRouter
from pydantic import BaseModel, Field

from Backend.api.controllers.message_controller import (
    sign_message_controller,
    verify_message_controller,
)
from Backend.api.network_params import NetworkField

router = APIRouter(prefix="/wallet", tags=["Message Signing"])


class SignMessageRequest(BaseModel):
    wallet_name: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1)
    network: str = NetworkField()
    address: str = Field(min_length=1, max_length=100)
    message: str  # length checked in message_signer
    # Optional: omitted = found from the address
    seed_type: str | None = Field(
        default=None,
        description="Leave out to find the type from the address",
        examples=["bip84"],
    )


# Plain "def": the Electrum calls block, so FastAPI must run this in a
# worker thread instead of on the event loop.
@router.post("/sign-message")
def sign_message(request: SignMessageRequest):
    return sign_message_controller(
        wallet_name=request.wallet_name,
        password=request.password,
        address=request.address,
        message=request.message,
        network=request.network,
        seed_type=request.seed_type,
    )


class VerifyMessageRequest(BaseModel):
    network: str = NetworkField()
    address: str = Field(min_length=1, max_length=100)
    message: str
    signature: str = Field(max_length=200)


# No wallet or password needed: works for Watch-Only too
@router.post("/verify-message")
def verify_message(request: VerifyMessageRequest):
    return verify_message_controller(
        address=request.address,
        message=request.message,
        signature=request.signature,
        network=request.network,
    )
