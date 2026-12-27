import unittest
from web3.exceptions import Web3RPCError

from python.service import StreamTip, parse_amount


class Integration(unittest.TestCase):
    def setUp(self):
        self.api = StreamTip()
        self.web = self.api.web
        self.chain = self.web.eth
        self.owner, self.streamer, self.donor = self.chain.accounts[:3]
        self.d = self.api.donation.functions
        self.p = self.api.platform.functions
        self.snapshot = self.web.provider.make_request("evm_snapshot", [])["result"]

    def tearDown(self):
        self.assertTrue(self.web.provider.make_request("evm_revert", [self.snapshot])["result"])

    def rejected(self, action, sender, reason, value=0):
        with self.assertRaisesRegex(Web3RPCError, reason):
            action.transact({"from": sender, "value": value, "gas": 500000})

    def test_signed_tip(self):
        donor = self.chain.account.create()
        self.chain.send_transaction({"from": self.donor, "to": donor.address, "value": 2*10**18})
        before = self.api.snapshot()
        balance = self.chain.get_balance(self.streamer)
        self.api.send(donor.key.hex(), "1", "Дякую!")
        total, paid, fees, _, count, rows = self.api.snapshot()
        self.assertEqual(total - before[0], 10**18)
        self.assertEqual(paid - before[1], 95*10**16)
        self.assertEqual(fees - before[2], 5*10**16)
        self.assertEqual(self.chain.get_balance(self.streamer) - balance, 95*10**16)
        self.assertEqual(count, before[4]+1)
        self.assertEqual(rows[0][0], donor.address)
        self.assertEqual(rows[0][3], "Дякую!")
        self.assertEqual(self.chain.get_balance(self.api.donation.address), 0)

    def test_withdraw(self):
        self.d.donate("").transact({"from": self.donor, "value": 101})
        self.rejected(self.p.withdrawFees(), self.donor, "Owner only")
        amount = self.p.availableFees().call()
        before = self.chain.get_balance(self.owner)
        tx = self.p.withdrawFees().transact({"from": self.owner})
        receipt = self.chain.wait_for_transaction_receipt(tx)
        self.assertEqual(self.chain.get_balance(self.owner), before + amount - receipt.gasUsed * receipt.effectiveGasPrice)
        self.assertEqual(self.p.availableFees().call(), 0)
        self.rejected(self.p.withdrawFees(), self.owner, "No fees")

    def test_invalid_donations(self):
        before = self.api.snapshot()
        self.rejected(self.d.donate(""), self.donor, "Empty donation")
        self.rejected(self.d.donate("я"*141), self.donor, "Message too long", 1)
        self.assertEqual(before, self.api.snapshot())

    def test_boundary_and_rounding(self):
        fees = self.p.availableFees().call()
        self.d.donate("я"*140).transact({"from": self.donor, "value": 39})
        self.assertEqual(self.p.availableFees().call(), fees+1)

    def test_access(self):
        self.rejected(self.p.distribute(), self.donor, "Donation only", 100)
        self.rejected(self.p.bindDonation(self.api.donation.address), self.owner, "Invalid binding")
        self.rejected(self.p.bindDonation(self.api.donation.address), self.donor, "Owner only")

    def test_inputs(self):
        for text in ("", "0", "-1", "1e10", "0.0000000000000000001", "NaN"):
            with self.assertRaises(ValueError):
                parse_amount(text)
        self.assertEqual(parse_amount("0,1"), 10**17)
        with self.assertRaises(ValueError):
            self.api.send("invalid", "1", "")
