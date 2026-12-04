
from urllib.parse import unquote

from electrum import bitcoin, constants


def extract_address_from_qr(qr_data: str) -> str:
    qr_data = qr_data.strip()

    # Bitcoin URI format: bitcoin:address?amount=...
    if qr_data.lower().startswith("bitcoin:"):
        qr_data = qr_data.split(":", 1)[1]
        qr_data = qr_data.split("?", 1)[0]

    return unquote(qr_data).strip()


def validate_receive_qr_controller(
    qr_data: str,
    network: str
):
    network = network.strip().lower()

    # Network selection
    if network == "testnet":
        selected_network = constants.BitcoinTestnet
    elif network == "mainnet":
        selected_network = constants.BitcoinMainnet
    else:
        return {
            "valid": False,
            "network": network,
            "address": None,
            "message": "Unsupported network"
        }

    # Extract QR address
    address = extract_address_from_qr(qr_data)

    if not address:
        return {
            "valid": False,
            "network": network,
            "address": None,
            "message": "QR code does not contain an address"
        }

    # Validate address against selected network
    is_valid = bitcoin.is_address(
        address,
        net=selected_network
    )

    if not is_valid:
        return {
            "valid": False,
            "network": network,
            "address": address,
            "message": f"Invalid Bitcoin {network} address"
        }

    return {
        "valid": True,
        "network": network,
        "address": address,
        "message": f"Valid Bitcoin {network} address"
    }
