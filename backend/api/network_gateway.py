"""Mainnet + testnet on one server.

Electrum keeps the Bitcoin network in process-wide globals (constants.net,
a Network singleton, one header chain), so ONE Python process can only
serve ONE network safely. To still run both networks behind one FastAPI
server / one port / one Swagger page, the public app:

  1. starts one private worker process per network on 127.0.0.1
     (Backend.api.worker, each with its own wallet folder and Electrum
     config) and restarts it if it dies;
  2. sends every wallet request to the worker of the network named in the
     request (`network` in the JSON body or query string, or the
     X-Network header; default testnet).

Network-independent endpoints (seed generation/validation, market price,
QR validation, /network/*) are answered by the gateway itself.
"""

import asyncio
import json
import logging
import os
import secrets
import subprocess
import sys
import time
from urllib.parse import parse_qs, quote

import httpx

from Backend import settings
from Backend.settings import normalize_network

log = logging.getLogger("coinstep.gateway")

INTERNAL_TOKEN_HEADER = "x-coinstep-internal-token"
NETWORK_HEADER = "x-network"

# Paths forwarded to a network worker
PROXY_PREFIXES = ("/wallet/", "/explorer/")

# ...except these, which do not depend on the network
LOCAL_PATHS = frozenset({
    "/wallet/seed/generate",
    "/wallet/seed/validate",
})

# Never copied between client <-> worker
_HOP_BY_HOP = frozenset({
    "host", "connection", "keep-alive", "proxy-authenticate",
    "proxy-authorization", "te", "trailers", "transfer-encoding",
    "upgrade", "content-length", "content-encoding",
    INTERNAL_TOKEN_HEADER,
})


class GatewayError(Exception):
    def __init__(self, status_code, message, error_code):
        self.status_code = status_code
        self.message = message
        self.error_code = error_code
        super().__init__(message)


# ------------------------------------------------------------------
# Which network does a request want?
# ------------------------------------------------------------------
def extract_network(scope, body):
    """Network named by the request: JSON body, query string or the
    X-Network header. All that are present must agree."""
    found = []

    query = parse_qs(scope.get("query_string", b"").decode("latin-1"))
    if query.get("network"):
        found.append(query["network"][0])

    if body:
        try:
            payload = json.loads(body)
        except (ValueError, UnicodeDecodeError):
            payload = None  # the worker answers 422 for a broken body
        if isinstance(payload, dict) and payload.get("network") is not None:
            found.append(payload["network"])

    for name, value in scope.get("headers", []):
        if name.lower() == NETWORK_HEADER.encode():
            found.append(value.decode("latin-1"))
            break

    if not found:
        return settings.DEFAULT_NETWORK

    try:
        networks = {normalize_network(value) for value in found}
    except ValueError as exc:
        raise GatewayError(400, str(exc), "INVALID_NETWORK") from exc

    if len(networks) > 1:
        raise GatewayError(
            400,
            "The request names more than one network",
            "NETWORK_CONFLICT",
        )

    return networks.pop()


# ------------------------------------------------------------------
# Worker processes
# ------------------------------------------------------------------
class WorkerProcess:

    def __init__(self, network, token):
        self.network = network
        self.token = token
        self.port = settings.worker_port(network)
        self.url = settings.worker_url(network)
        self.process = None
        self.restarts = 0
        self.healthy = False
        self.electrum = None  # last Electrum status from /health

    def _env(self):
        other = "testnet" if self.network == "mainnet" else "mainnet"
        env = dict(os.environ)
        env.update({
            "COINSTEP_ROLE": "worker",
            "COINSTEP_NETWORK": self.network,
            "COINSTEP_WALLET_DIR": str(
                settings.network_wallet_directory(self.network)
            ),
            "COINSTEP_PEER_WALLET_DIR": str(
                settings.network_wallet_directory(other)
            ),
            "COINSTEP_INTERNAL_TOKEN": self.token,
            "COINSTEP_WATCH_PARENT": "1",
            "PYTHONUNBUFFERED": "1",
        })
        return env

    def start(self):
        settings.network_wallet_directory(self.network).mkdir(
            parents=True, exist_ok=True
        )
        command = [
            sys.executable, "-m", "uvicorn", "Backend.api.worker:app",
            "--host", settings.WORKER_HOST,
            "--port", str(self.port),
            "--workers", "1",  # one Electrum daemon per network
            "--no-access-log",  # GET urls carry the passcode
            "--timeout-graceful-shutdown", "25",
        ]
        log.info("Starting %s worker on port %s", self.network, self.port)
        self.process = subprocess.Popen(
            command,
            cwd=str(settings.PROJECT_ROOT),
            env=self._env(),
            stdin=subprocess.PIPE,  # closed = "gateway is gone, stop"
        )

    def is_running(self):
        return self.process is not None and self.process.poll() is None

    def stop(self, timeout=30):
        process = self.process
        if process is None:
            return
        try:
            if process.stdin:
                process.stdin.close()  # asks the worker to stop cleanly
            process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
        except Exception:
            pass
        self.healthy = False


class WorkerSupervisor:
    """Starts the workers, watches them and restarts a crashed one."""

    def __init__(self):
        self.networks = settings.enabled_networks()
        self.managed = settings.manage_workers()
        self.token = (
            os.getenv("COINSTEP_INTERNAL_TOKEN")
            or secrets.token_urlsafe(32)
        )
        if not self.managed and not os.getenv("COINSTEP_INTERNAL_TOKEN"):
            # External workers only accept the token they were started with
            self.token = ""
        self.workers = {
            network: WorkerProcess(network, self.token)
            for network in self.networks
        }
        self.client = None
        self._monitor_task = None
        self._stopping = False

    # -------------------------------------------------- lifecycle
    async def start(self):
        self.client = httpx.AsyncClient(
            timeout=httpx.Timeout(
                settings.PROXY_TIMEOUT_SECONDS, connect=5
            ),
            follow_redirects=False,
        )
        if self.managed:
            for worker in self.workers.values():
                worker.start()

        await self._wait_until_healthy(timeout=60)
        self._monitor_task = asyncio.create_task(self._monitor())

    async def stop(self):
        self._stopping = True
        if self._monitor_task:
            self._monitor_task.cancel()
        if self.managed:
            await asyncio.gather(*(
                asyncio.to_thread(worker.stop)
                for worker in self.workers.values()
            ))
        if self.client:
            await self.client.aclose()

    async def _check(self, worker):
        try:
            response = await self.client.get(
                f"{worker.url}/health", timeout=3
            )
            data = response.json()
            worker.healthy = (
                response.status_code == 200
                and data.get("network") == worker.network
            )
            worker.electrum = data.get("electrum") if worker.healthy else None
        except Exception:
            worker.healthy = False
            worker.electrum = None
        return worker.healthy

    async def _wait_until_healthy(self, timeout):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            results = await asyncio.gather(
                *(self._check(w) for w in self.workers.values())
            )
            if all(results):
                log.info("Network workers ready: %s", ", ".join(self.networks))
                return
            await asyncio.sleep(0.5)
        log.warning(
            "Not every network worker is ready yet: %s",
            {n: w.healthy for n, w in self.workers.items()},
        )

    async def _monitor(self):
        backoff = {network: 2 for network in self.workers}
        while not self._stopping:
            await asyncio.sleep(5)
            for network, worker in self.workers.items():
                if self.managed and not worker.is_running():
                    worker.healthy = False
                    log.error(
                        "%s worker stopped (exit code %s). Restarting in %ss",
                        network,
                        worker.process.returncode if worker.process else None,
                        backoff[network],
                    )
                    await asyncio.sleep(backoff[network])
                    if self._stopping:
                        return
                    backoff[network] = min(backoff[network] * 2, 60)
                    worker.restarts += 1
                    worker.start()
                    continue
                if await self._check(worker):
                    backoff[network] = 2

    def status(self):
        return {
            network: (
                "up"
                if network in self.workers and self.workers[network].healthy
                else ("disabled" if network not in self.workers else "down")
            )
            for network in settings.ALL_NETWORKS
        }

    def electrum_status(self):
        """Per network: Electrum connected / header heights, as last seen
        by the health check (refreshed every few seconds)."""
        return {
            network: getattr(worker, "electrum", None)
            for network, worker in self.workers.items()
        }

    # -------------------------------------------------- proxy
    async def forward(self, network, scope, body):
        worker = self.workers.get(network)
        if worker is None:
            raise GatewayError(
                503,
                f"{network} is disabled on this server",
                "NETWORK_DISABLED",
            )

        headers = [
            (name.decode("latin-1"), value.decode("latin-1"))
            for name, value in scope.get("headers", [])
            if name.decode("latin-1").lower() not in _HOP_BY_HOP
        ]
        if self.token:
            headers.append((INTERNAL_TOKEN_HEADER, self.token))
        client = scope.get("client")
        if client:
            headers.append(("x-forwarded-for", client[0]))

        raw_path = scope.get("raw_path")
        path = (
            raw_path.decode("latin-1").split("?", 1)[0]
            if raw_path
            else quote(scope["path"])
        )
        url = worker.url + path
        query = scope.get("query_string", b"").decode("latin-1")
        if query:
            url = f"{url}?{query}"

        # Never retried: a repeated POST /wallet/send could pay twice.
        try:
            return await self.client.request(
                scope["method"], url, headers=headers, content=body
            )
        except httpx.TimeoutException as exc:
            raise GatewayError(
                504,
                f"The {network} request timed out. If you were sending "
                "bitcoin, check the transaction history before trying "
                "again.",
                "NETWORK_TIMEOUT",
            ) from exc
        except httpx.TransportError as exc:
            worker.healthy = False
            raise GatewayError(
                503,
                f"The {network} service is starting or unavailable. "
                "Please try again shortly.",
                "NETWORK_UNAVAILABLE",
            ) from exc


# ------------------------------------------------------------------
# ASGI middleware
# ------------------------------------------------------------------
def should_proxy(path):
    return path.startswith(PROXY_PREFIXES) and path not in LOCAL_PATHS


async def _send_json(send, status, content, extra_headers=()):
    body = json.dumps(content).encode("utf-8")
    await send({
        "type": "http.response.start",
        "status": status,
        "headers": [
            (b"content-type", b"application/json"),
            (b"content-length", str(len(body)).encode()),
            *extra_headers,
        ],
    })
    await send({"type": "http.response.body", "body": body})


class NetworkProxyMiddleware:

    def __init__(self, app, supervisor):
        self.app = app
        self.supervisor = supervisor

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not should_proxy(scope["path"]):
            await self.app(scope, receive, send)
            return

        try:
            body = await self._read_body(receive)
            network = extract_network(scope, body)
            response = await self.supervisor.forward(network, scope, body)
        except GatewayError as exc:
            await _send_json(send, exc.status_code, {
                "success": False,
                "message": exc.message,
                "detail": exc.message,
                "error_code": exc.error_code,
            })
            return

        headers = [
            (name.encode("latin-1"), value.encode("latin-1"))
            for name, value in response.headers.multi_items()
            if name.lower() not in _HOP_BY_HOP
        ]
        content = response.content
        headers.append((b"content-length", str(len(content)).encode()))
        headers.append((b"x-coinstep-network", network.encode()))

        await send({
            "type": "http.response.start",
            "status": response.status_code,
            "headers": headers,
        })
        await send({"type": "http.response.body", "body": content})

    @staticmethod
    async def _read_body(receive):
        chunks, size = [], 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                raise GatewayError(400, "Client disconnected", "BAD_REQUEST")
            chunk = message.get("body", b"")
            size += len(chunk)
            if size > settings.MAX_REQUEST_BODY_BYTES:
                raise GatewayError(413, "Request body too large", "BAD_REQUEST")
            chunks.append(chunk)
            if not message.get("more_body"):
                return b"".join(chunks)
