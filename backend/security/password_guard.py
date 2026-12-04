"""Wrong-passcode lockout.

The app passcode is only 6 digits, so without a limit anyone who knows a
wallet name could try all 1,000,000 codes through the API. After
PASSWORD_MAX_FAILURES wrong codes for the same wallet file, that wallet is
locked for PASSWORD_LOCKOUT_SECONDS; every further wrong code doubles the
wait (up to PASSWORD_MAX_LOCKOUT_SECONDS). A correct code clears it.

Keyed by the wallet FILE (not the device id), so switching X-Device-Id
does not reset the counter. State is in memory of the network worker:
each network counts on its own, and a restart clears it.
"""

import time
from threading import Lock

from Backend import settings
from Backend.exceptions.wallet_exceptions import WalletError


class TooManyPasswordAttemptsError(WalletError):
    def __init__(self, retry_after_seconds):
        self.retry_after_seconds = int(retry_after_seconds)
        super().__init__(
            "Too many wrong passcode attempts. "
            f"Try again in {self.retry_after_seconds} seconds.",
            "TOO_MANY_ATTEMPTS",
        )


_lock = Lock()
_failures = {}  # key -> [failure_count, locked_until_monotonic]

# Forget entries nobody touched for a day (keeps memory bounded)
_ENTRY_TTL_SECONDS = 24 * 3600
_last_seen = {}


def _key(wallet_path):
    return str(wallet_path).lower()


def _cleanup(now):
    stale = [k for k, seen in _last_seen.items() if now - seen > _ENTRY_TTL_SECONDS]
    for k in stale:
        _last_seen.pop(k, None)
        _failures.pop(k, None)


def ensure_not_locked(wallet_path):
    """Raise TooManyPasswordAttemptsError while the wallet is locked."""
    now = time.monotonic()
    with _lock:
        entry = _failures.get(_key(wallet_path))
        if entry and entry[1] > now:
            raise TooManyPasswordAttemptsError(entry[1] - now + 1)


def record_failure(wallet_path):
    now = time.monotonic()
    key = _key(wallet_path)
    with _lock:
        _cleanup(now)
        entry = _failures.setdefault(key, [0, 0.0])
        entry[0] += 1
        _last_seen[key] = now

        over = entry[0] - settings.PASSWORD_MAX_FAILURES
        if over >= 0:
            wait = min(
                settings.PASSWORD_LOCKOUT_SECONDS * (2 ** over),
                settings.PASSWORD_MAX_LOCKOUT_SECONDS,
            )
            entry[1] = now + wait


def record_success(wallet_path):
    key = _key(wallet_path)
    with _lock:
        _failures.pop(key, None)
        _last_seen.pop(key, None)


def reset_all():
    """Tests only."""
    with _lock:
        _failures.clear()
        _last_seen.clear()
