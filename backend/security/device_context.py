"""Which app install a request comes from (the X-Device-Id header).

The app creates a random id on first launch and sends it with every request.
Each id gets its own wallet folder, so wallet names only have to be unique
per install: after clearing app data the app gets a new id and can use
Wallet_1, Moni, ... again without clashing with the old wallets.

The id only separates folders. It is not a secret and not a login: every
wallet file is still encrypted with its password.
"""

import re
from contextvars import ContextVar

DEVICE_HEADER = "x-device-id"

_DEVICE_ID_PATTERN = re.compile(r"^[A-Za-z0-9-]{8,64}$")

_current_device_id: ContextVar[str | None] = ContextVar(
    "coinstep_device_id", default=None
)


def is_valid_device_id(value):
    return isinstance(value, str) and bool(_DEVICE_ID_PATTERN.match(value))


def get_device_id():
    """Device id of the current request, or None (older app / no header)."""
    return _current_device_id.get()


def set_device_id(device_id):
    """Returns a token for reset_device_id."""
    return _current_device_id.set(device_id)


def reset_device_id(token):
    _current_device_id.reset(token)
