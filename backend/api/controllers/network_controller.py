from fastapi.responses import JSONResponse

from Backend import settings


def get_supported_networks_controller():
    """Networks this server serves (mainnet and testnet unless one is
    switched off with COINSTEP_ENABLED_NETWORKS)."""
    return {
        "success": True,
        "networks": {
            "bitcoin": list(settings.enabled_networks())
        },
        "default_network": settings.DEFAULT_NETWORK,
    }


def validate_network_controller(
    network: str
):
    """Validate the network selected in the app."""
    enabled = settings.enabled_networks()

    try:
        network = settings.normalize_network(network or "")
        supported = network in enabled
    except ValueError:
        network = (network or "").strip().lower()
        supported = False

    if not supported:
        return JSONResponse(
            status_code=400,
            content={
                "success": False,
                "network": network,
                "message": (
                    "Supported networks: " + ", ".join(enabled)
                ),
                "error_code": "UNSUPPORTED_NETWORK"
            }
        )

    return {
        "success": True,
        "network": network,
        "message": "Network selection is valid"
    }
