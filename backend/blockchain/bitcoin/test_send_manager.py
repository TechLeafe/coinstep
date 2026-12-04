from decimal import Decimal
from Backend.blockchain.bitcoin.send_manager import BitcoinSendManager


def main():

    testnet_manager = BitcoinSendManager("testnet")
    mainnet_manager = BitcoinSendManager("mainnet")

    testnet_address = input("Enter Testnet address: ").strip()
    mainnet_address = input("Enter Mainnet address: ").strip()

    print("\nTestnet validation:")
    try:
        print(testnet_manager.validate_address(testnet_address))
    except ValueError as error:
        print(error)

    print("\nMainnet validation:")
    try:
        print(mainnet_manager.validate_address(mainnet_address))
    except ValueError as error:
        print(error)

    #  INGA paste pannu
    print("\nAmount validation:")

    balance = Decimal("0.005")

    test_amounts = [
        "0.001",
        "0",
        "-0.001",
        "abc",
        "0.000000001",
        "0.01"
    ]

    for amount in test_amounts:
        try:
            result = testnet_manager.validate_amount(amount, balance)
            print(f"{amount} BTC -> Valid: {result}")
        except ValueError as error:
            print(f"{amount} BTC -> {error}")
            balance_satoshi = 500000

            balance_btc = testnet_manager.convert_satoshi_to_btc(
           balance_satoshi
        )

    print("\nWallet Balance:")
    print(f"{balance_btc} BTC")


if __name__ == "__main__":
    main()