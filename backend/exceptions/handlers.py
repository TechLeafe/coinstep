
from fastapi import Request
from fastapi.responses import JSONResponse

from Backend.exceptions.wallet_exceptions import WalletError


STATUS_BY_ERROR_CODE = {
    "WALLET_NOT_FOUND": 404,
    "WALLET_ALREADY_EXISTS": 409,
    "SEND_IN_PROGRESS": 409,
    "TOO_MANY_ATTEMPTS": 429,
    "NETWORK_MISMATCH": 400,
    "WATCH_ONLY_WALLET": 403,
    "INTERNAL_ERROR": 500,
}


async def wallet_exception_handler(
    request: Request,
    exc: WalletError
):
    headers = None
    retry_after = getattr(exc, "retry_after_seconds", None)
    if retry_after is not None:
        headers = {"Retry-After": str(retry_after)}

    return JSONResponse(
        status_code=STATUS_BY_ERROR_CODE.get(exc.error_code, 400),
        content={
            "success": False,
            "message": exc.message,
            # The frontend reads `message` or `detail`
            "detail": exc.message,
            "error_code": exc.error_code
        },
        headers=headers
    )
