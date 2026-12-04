
class WalletError(Exception):
    """Base exception for Coinstep wallet errors."""

    def __init__(self, message, error_code="WALLET_ERROR"):
        self.message = message
        self.error_code = error_code
        super().__init__(message)


class InvalidSeedError(WalletError):
    def __init__(self, message="Invalid Electrum seed"):
        super().__init__(message, "INVALID_SEED")


class InvalidPasswordError(WalletError):
    def __init__(self, message="Invalid wallet password"):
        super().__init__(message, "INVALID_PASSWORD")


class WalletAlreadyExistsError(WalletError):
    def __init__(self, message="Wallet already exists"):
        super().__init__(message, "WALLET_ALREADY_EXISTS")


class WalletNotFoundError(WalletError):
    def __init__(self, message="Wallet not found"):
        super().__init__(message, "WALLET_NOT_FOUND")


class InsufficientBalanceError(WalletError):
    def __init__(self, message="Insufficient balance"):
        super().__init__(message, "INSUFFICIENT_BALANCE")


class InvalidAddressError(WalletError):
    def __init__(self, message="Invalid Bitcoin address"):
        super().__init__(message, "INVALID_ADDRESS")


class TransactionFailedError(WalletError):
    def __init__(self, message="Bitcoin transaction failed"):
        super().__init__(message, "TRANSACTION_FAILED")


class WatchOnlyWalletError(WalletError):
    def __init__(
        self,
        message="This is a Watch-Only wallet. It cannot sign messages."
    ):
        super().__init__(message, "WATCH_ONLY_WALLET")


class AddressNotInWalletError(WalletError):
    def __init__(self, message="This address does not belong to this wallet"):
        super().__init__(message, "ADDRESS_NOT_IN_WALLET")


class AddressTypeNotSupportedError(WalletError):
    def __init__(
        self,
        message="Message signing is not available for this address type"
    ):
        super().__init__(message, "ADDRESS_TYPE_NOT_SUPPORTED")


class InvalidMessageError(WalletError):
    def __init__(self, message="Invalid message"):
        super().__init__(message, "INVALID_MESSAGE")
