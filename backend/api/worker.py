"""Network worker: runs the wallet APIs for ONE Bitcoin network.

Internal only. The public server (Backend.api.main) starts one worker per
network on 127.0.0.1 and forwards requests to it, because Electrum can
only serve one network per process.

Started by the gateway like this (you normally never run it yourself):

    COINSTEP_NETWORK=mainnet python -m uvicorn Backend.api.worker:app \
        --host 127.0.0.1 --port 8101
"""

import hmac
import json
import os
import signal
import sys
import threading
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI

from Backend.api.device_middleware import DeviceIdMiddleware
from Backend.api.routes import include_api_routes
from Backend.security.wallet_creator import (
    ElectrumWalletCreator,
    activate_network,
    get_backend_network,
)

INTERNAL_TOKEN_HEADER = b"x-coinstep-internal-token"


if not os.getenv("COINSTEP_NETWORK"):
    # A worker must know its network. Falling back silently could make a
    # mainnet request run on the wrong chain.
    raise RuntimeError(
        "COINSTEP_NETWORK is not set. Start the public server "
        "(Backend.api.main:app); it starts the workers itself."
    )

NETWORK = get_backend_network()


def _watch_parent():
    """The gateway keeps our stdin open. When the gateway exits (even if it
    is killed), stdin closes: stop too, so no orphan keeps the port."""
    try:
        sys.stdin.read()
    except Exception:
        return
    signal.raise_signal(signal.SIGINT)
    # Fallback if the graceful stop hangs
    time.sleep(30)
    os._exit(0)


@asynccontextmanager
async def lifespan(_app):
    activate_network()

    if os.getenv("COINSTEP_WATCH_PARENT") == "1":
        threading.Thread(
            target=_watch_parent, name="parent-watch", daemon=True
        ).start()

    yield

    # Saves all open wallets and closes the Electrum network cleanly
    ElectrumWalletCreator.shutdown()


class InternalTokenMiddleware:
    """Only the gateway may call a worker (it adds a random per-run token)."""

    def __init__(self, app, token):
        self.app = app
        self.token = token.encode("latin-1")

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("path") == "/health":
            await self.app(scope, receive, send)
            return

        supplied = b""
        for name, value in scope.get("headers", []):
            if name.lower() == INTERNAL_TOKEN_HEADER:
                supplied = value
                break

        if not hmac.compare_digest(supplied, self.token):
            body = json.dumps({"detail": "Forbidden"}).encode()
            await send({
                "type": "http.response.start",
                "status": 403,
                "headers": [(b"content-type", b"application/json")],
            })
            await send({"type": "http.response.body", "body": body})
            return

        await self.app(scope, receive, send)


app = FastAPI(
    title=f"Coinstep {NETWORK} worker (internal)",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
    lifespan=lifespan,
)

app.add_middleware(DeviceIdMiddleware)

_token = os.getenv("COINSTEP_INTERNAL_TOKEN")
if _token:
    app.add_middleware(InternalTokenMiddleware, token=_token)

include_api_routes(app)


def electrum_status():
    """Electrum connection / header sync of this worker. Cheap: only reads
    the daemon's current state, never waits on the network.

    started=False until the first wallet request starts the daemon.
    """
    daemon = ElectrumWalletCreator._daemon
    network = getattr(daemon, "network", None) if daemon else None
    if network is None:
        return {
            "started": False,
            "connected": False,
            "server_height": None,
            "local_height": None,
            "synced": False,
        }

    try:
        connected = bool(network.is_connected())
        server_height = network.get_server_height() or None
        local_height = network.get_local_height() or None
    except Exception:
        connected, server_height, local_height = False, None, None

    return {
        "started": True,
        "connected": connected,
        "server_height": server_height,
        "local_height": local_height,
        "synced": bool(
            connected and server_height and local_height
            and local_height >= server_height
        ),
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "network": get_backend_network(),
        "electrum": electrum_status(),
    }
