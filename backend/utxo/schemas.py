from pydantic import BaseModel, Field

from Backend.api.network_params import NetworkField


class UtxoListRequest(BaseModel):
    address: str = Field(min_length=1)
    network: str = NetworkField()


class Utxo(BaseModel):
    txid: str
    vout: int
    # "<txid>:<vout>", the id used when coins are picked for a payment
    outpoint: str
    value_satoshi: int
    value_btc: str
    confirmed: bool
    block_height: int | None = None
    block_time: int | None = None


class UtxoListResponse(BaseModel):
    success: bool = True
    address: str
    network: str
    utxo_count: int
    total_satoshi: int
    total_btc: str
    utxos: list[Utxo]
