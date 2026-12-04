"""Coinstep public API server: mainnet AND testnet on one server.

Run (one command, one port, both networks):

    python -m uvicorn Backend.api.main:app --host 0.0.0.0 --port 8000

Swagger: http://<server>:8000/docs

Wallet requests are forwarded to an internal worker process per network
(see Backend.api.network_gateway for why). Pick the network with the
`network` field / query parameter, exactly as before.
"""

import logging
import re
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi

from Backend import settings
from Backend.api.device_middleware import DeviceIdMiddleware
from Backend.api.network_gateway import (
    NetworkProxyMiddleware,
    WorkerSupervisor,
    should_proxy,
)
from Backend.api.routes import include_api_routes


# ------------------------------------------------------------------
# Never write passcodes into the access log (some GET APIs take
# ?password=... for compatibility with the app).
# ------------------------------------------------------------------
_SECRET_QUERY = re.compile(
    r"((?:password|seed|seed_extension)=)[^&\s]*", re.IGNORECASE
)


class _RedactSecretsFilter(logging.Filter):
    def filter(self, record):
        if isinstance(record.args, tuple):
            record.args = tuple(
                _SECRET_QUERY.sub(r"\1***", arg) if isinstance(arg, str) else arg
                for arg in record.args
            )
        return True


logging.getLogger("uvicorn.access").addFilter(_RedactSecretsFilter())
logging.basicConfig(level=logging.INFO)
# httpx logs every proxied URL (incl. ?password=) at INFO: keep it quiet
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)


supervisor = WorkerSupervisor()


# ------------------------------------------------------------------
# "//wallet/..." -> "/wallet/...". The live proxy already merges repeated
# slashes; plain uvicorn (local) did not, so an app base URL ending in "/"
# worked on live but gave 404 locally. Same behaviour everywhere now.
# ------------------------------------------------------------------
_REPEATED_SLASHES = re.compile(r"/{2,}")
_REPEATED_SLASHES_BYTES = re.compile(rb"/{2,}")


class CollapseSlashesMiddleware:

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] in ("http", "websocket") and "//" in scope["path"]:
            scope = dict(scope)
            scope["path"] = _REPEATED_SLASHES.sub("/", scope["path"])
            raw_path = scope.get("raw_path")
            if raw_path:
                scope["raw_path"] = _REPEATED_SLASHES_BYTES.sub(b"/", raw_path)
        await self.app(scope, receive, send)


@asynccontextmanager
async def lifespan(_app):
    await supervisor.start()
    try:
        yield
    finally:
        await supervisor.stop()


app = FastAPI(
    title="Coinstep Wallet API",
    description=(
        "Bitcoin Wallet Backend API: **mainnet and testnet on one server**.\n\n"
        "Choose the network per request with the `network` field "
        "(JSON body) or `network` query parameter: `testnet` (default) or "
        "`mainnet`. Each network has its own wallet files and Electrum "
        "configuration.\n\n"
        "Optional header `X-Device-Id` (8-64 letters, digits or '-') keeps "
        "each app install's wallets in its own folder.\n\n"
        "**Mainnet moves real BTC.** Test sends on testnet first."
    ),
    version="2.0.0",
    lifespan=lifespan,
)

include_api_routes(app)

# Order: the proxy runs first (outermost), so wallet requests go straight
# to the worker, which applies X-Device-Id itself.
app.add_middleware(DeviceIdMiddleware)
if settings.CORS_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_methods=["*"],
        allow_headers=["*"],
    )
app.add_middleware(NetworkProxyMiddleware, supervisor=supervisor)
# Added last = runs first: the proxy and the routes see the clean path
app.add_middleware(CollapseSlashesMiddleware)


@app.get("/", tags=["Server"])
def root():
    return {
        "message": "Coinstep Wallet API is running",
        "status": "success",
        "networks": list(settings.enabled_networks()),
    }


@app.get("/health", tags=["Server"])
def health_check():
    networks = supervisor.status()
    return {
        "status": "healthy",
        "ready": all(
            networks[n] == "up" for n in settings.enabled_networks()
        ),
        "networks": networks,
        # connected / server_height / local_height / synced per network
        # (started=false until the first wallet request on that network)
        "electrum": supervisor.electrum_status(),
    }


# ------------------------------------------------------------------
# Swagger: show the optional X-Device-Id header on the wallet APIs
# ------------------------------------------------------------------
def _custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema

    schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
    )
    device_header = {
        "name": "X-Device-Id",
        "in": "header",
        "required": False,
        "schema": {"type": "string", "pattern": "^[A-Za-z0-9-]{8,64}$"},
        "description": "App install id (separates wallet folders per install)",
    }
    for path, operations in schema.get("paths", {}).items():
        if not should_proxy(path):
            continue
        for operation in operations.values():
            params = operation.setdefault("parameters", [])
            if not any(p.get("name") == "X-Device-Id" for p in params):
                params.append(device_header)

    app.openapi_schema = schema
    return schema


app.openapi = _custom_openapi
