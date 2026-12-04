"""cPanel "Setup Python App" (Phusion Passenger) entry point.

Passenger only speaks WSGI; FastAPI is ASGI, so a2wsgi bridges the two.
Passenger looks for a module-level WSGI callable named `application`.
"""

import asyncio
import os
import sys
import threading

ROOT = os.path.dirname(os.path.abspath(__file__))

if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

# Relative paths (the default wallets/<network> folder) resolve from here.
os.chdir(ROOT)

# Load .env BEFORE importing the app. Variables already set in cPanel's
# "Environment variables" win (override=False), so production values set
# there are never replaced by a stray .env.
from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(ROOT, ".env"), override=False)

from a2wsgi import ASGIMiddleware  # noqa: E402

from Backend.api.main import app as asgi_app  # noqa: E402

# a2wsgi's default event loop runs in a DAEMON thread. FastAPI runs sync
# endpoints in worker threads started from that loop, and those inherit the
# daemon flag. Electrum refuses to write wallet files from daemon threads
# ("daemon thread cannot write db"), so wallet create / restore / send would
# fail. Run the loop on a normal (non-daemon) thread instead.
_loop = asyncio.new_event_loop()
_loop_thread = threading.Thread(
    target=_loop.run_forever,
    name="coinstep-asgi-loop",
    daemon=False,
)
_loop_thread.start()

# a2wsgi never sends ASGI lifespan events, so the app's startup (which
# starts the per-network worker processes) would never run and every
# /wallet/... request would fail. Run the lifespan ourselves on the loop.
_lifespan = asgi_app.router.lifespan_context(asgi_app)
asyncio.run_coroutine_threadsafe(_lifespan.__aenter__(), _loop).result()


def _shutdown():
    # Stop the workers, then the loop. Otherwise the non-daemon loop thread
    # would keep the process alive until Passenger kills it.
    try:
        asyncio.run_coroutine_threadsafe(
            _lifespan.__aexit__(None, None, None), _loop
        ).result(timeout=60)
    except Exception:
        pass
    _loop.call_soon_threadsafe(_loop.stop)


# threading._register_atexit runs before non-daemon threads are joined.
_register_atexit = getattr(threading, "_register_atexit", None)
if _register_atexit is not None:
    _register_atexit(_shutdown)

application = ASGIMiddleware(asgi_app, loop=_loop)
