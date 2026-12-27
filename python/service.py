import json
import re
from pathlib import Path

from web3 import Web3

ROOT = Path(__file__).resolve().parents[1]
RPC = "http://127.0.0.1:8545"


class InputError(ValueError):
    pass


def parse_amount(text):
    text = text.strip().replace(",", ".")
    if not re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,18})?", text):
        raise InputError("Введіть суму в ETH, до 18 знаків після коми.")
    value = Web3.to_wei(text, "ether")
    if not value:
        raise InputError("Сума має бути більшою за нуль.")
    return value


def eth(value):
    return format(Web3.from_wei(value, "ether"), "f") + " ETH"


class StreamTip:
    def __init__(self):
        self.web = Web3(Web3.HTTPProvider(RPC, request_kwargs={"timeout": 4}))
        if not self.web.is_connected() or self.web.eth.chain_id != 31337:
            raise ConnectionError("Запустіть локальну мережу Hardhat на порту 8545.")
        path = ROOT / "ignition/deployments/chain-31337/deployed_addresses.json"
        addresses = json.loads(path.read_text())

        def contract(name):
            artifact = ROOT / f"artifacts/contracts/{name}.sol/{name}.json"
            address = addresses[f"StreamTip#{name}"]
            if not self.web.eth.get_code(address):
                raise ConnectionError("Виконайте npm run deploy у мережі localhost.")
            return self.web.eth.contract(address=address, abi=json.loads(artifact.read_text())["abi"])

        self.donation = contract("Donation")
        self.platform = contract("PlatformFee")
        if (self.donation.functions.platform().call() != self.platform.address or
                self.platform.functions.donation().call() != self.donation.address):
            raise ConnectionError("Перевірте зв’язок контрактів у Ignition.")

    def snapshot(self):
        block = self.web.eth.block_number
        d, p = self.donation.functions, self.platform.functions

        def read(fn):
            return fn.call(block_identifier=block)

        count = read(d.count())
        return (read(d.totalDonated()), read(p.totalPaid()), read(p.availableFees()),
                read(p.streamer()), count,
                [read(d.tips(i)) for i in range(count - 1, max(-1, count - 21), -1)])

    def send(self, key, amount, message, withdraw=False):
        chain = self.web.eth
        try:
            account = chain.account.from_key(key.strip())
        except (ValueError, TypeError, OverflowError) as error:
            raise InputError("Перевірте приватний ключ тестового акаунта.") from error
        if withdraw:
            if account.address != self.platform.functions.owner().call():
                raise InputError("Вивести комісію може лише власник платформи.")
            if not self.platform.functions.availableFees().call():
                raise InputError("Немає комісії для виведення.")
            value, action = 0, self.platform.functions.withdrawFees()
        else:
            value = parse_amount(amount)
            if len(message.encode()) > 280:
                raise InputError("Скоротіть повідомлення до 280 байтів.")
            action = self.donation.functions.donate(message)
        params = dict(chainId=31337, nonce=chain.get_transaction_count(account.address, "pending"),
                      gasPrice=chain.gas_price, value=value)
        params["from"] = account.address
        balance = chain.get_balance(account.address)
        if balance <= value:
            raise InputError("Недостатньо ETH для суми та газу.")
        params["gas"] = action.estimate_gas(params) * 12 // 10
        if balance < value + params["gas"] * params["gasPrice"]:
            raise InputError("Недостатньо ETH на оплату газу.")
        signed = account.sign_transaction(action.build_transaction(params))
        tx = chain.send_raw_transaction(signed.raw_transaction)
        try:
            receipt = chain.wait_for_transaction_receipt(tx, timeout=20)
        except Exception:
            return "Перевірте статус транзакції " + Web3.to_hex(tx)
        if receipt.status != 1:
            raise InputError("Транзакцію відхилено.")
        return "Підтверджено  ·  " + Web3.to_hex(tx)
