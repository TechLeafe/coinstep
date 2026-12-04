"""`network` parameter shared by the API models.

Shown as a mainnet/testnet dropdown in Swagger, but still accepts any
casing ("Mainnet") like before; the wallet code normalises and checks it.
"""

from fastapi import Query
from pydantic import Field

_NETWORK_SCHEMA = {"enum": ["testnet", "mainnet"]}
_DESCRIPTION = "Bitcoin network: testnet (default) or mainnet"


def NetworkField(default="testnet"):
    return Field(
        default=default,
        description=_DESCRIPTION,
        json_schema_extra=_NETWORK_SCHEMA,
    )


def NetworkQuery(default="testnet"):
    return Query(
        default=default,
        description=_DESCRIPTION,
        json_schema_extra=_NETWORK_SCHEMA,
    )
