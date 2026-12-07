from tests.testSupport import prepareSourcePaths

prepareSourcePaths()

import unittest
from unittest.mock import Mock, patch

from connectBank import BankConnection
from connectEnableBank import (
    EnableBankConnection, parseEnableTransaction)


class TestBankConnection(unittest.TestCase):
    def testMapBookedTransactionsForMergeReview(self):
        refresh = Mock()
        refresh.raise_for_status.return_value = None
        refresh.json.return_value = {"refresh": "refresh-token"}
        access = Mock()
        access.raise_for_status.return_value = None
        access.json.return_value = {"access": "access-token"}
        refresh.status_code = 200
        access.status_code = 200
        with patch(
                "connectBank.requests.post",
                side_effect=[refresh, access]) as post:
            connection = BankConnection("id", "secret")
        self.assertEqual(
            post.call_args_list[1].args[0],
            f"{connection.baseUrl}/token/refresh/")
        self.assertEqual(connection.token, "access-token")
        connection.requisition = Mock(return_value={
            "accounts": ["account-1"]})
        connection.request = Mock(side_effect=[
            {"account": {"iban": "ES12...1234"}},
            {"transactions": {"booked": [{
                "bookingDate": "2026-12-01",
                "remittanceInformationUnstructured": "Salary",
                "transactionAmount": {
                    "amount": "1000.50", "currency": "EUR"}},
                {
                    "bookingDate": "2026-12-02",
                    "proprietaryBankTransactionCode": "Coffee",
                    "transactionAmount": {
                        "amount": "-3.25", "currency": "EUR"}},
            ]}},
        ])
        rows = connection.transactions("requisition-1")
        self.assertEqual(rows, [
            (1, "2026-12-01", "Ingreso", "Salary",
             100050, "ES12...1234"),
            (2, "2026-12-02", "Gasto", "Coffee",
             325, "ES12...1234"),
        ])

    def testExplainInvalidProviderCredentials(self):
        response = Mock(status_code=401)
        with patch("connectBank.requests.post", return_value=response):
            with self.assertRaisesRegex(
                    ValueError, "not.*CaixaBank login"):
                BankConnection("wrong", "wrong")

    def testParseEnableBankTransaction(self):
        parsed = parseEnableTransaction(
            {
                "booking_date": "2026-12-01",
                "credit_debit_indicator": "DBIT",
                "transaction_amount": {
                    "amount": "12.34", "currency": "EUR"},
                "remittance_information": ["Coffee", "shop"],
            },
            {"uid": "account-1", "iban": "ES12...1234"},
            7)
        self.assertEqual(parsed, (
            7, "2026-12-01", "Gasto", "Coffee shop",
            1234, "ES12...1234"))

    def testEnableBankUsesOfficialJwtClaims(self):
        connection = EnableBankConnection("app-id", "private-key")
        with patch("connectEnableBank.jwt.encode", return_value="token") \
                as encode:
            headers = connection.headers()
        self.assertEqual(headers, {"Authorization": "Bearer token"})
        payload = encode.call_args.args[0]
        self.assertEqual(payload["iss"], "enablebanking.com")
        self.assertEqual(payload["aud"], "api.enablebanking.com")
        self.assertEqual(
            encode.call_args.kwargs["headers"], {"kid": "app-id"})

    def testEnableBankAuthorizationAndPaging(self):
        connection = EnableBankConnection("app-id", "private-key")
        connection.request = Mock(side_effect=[
            {"url": "https://bank.example/authorize"},
            {
                "transactions": [{
                    "booking_date": "2026-12-01",
                    "transaction_amount": {
                        "amount": "-5.00", "currency": "EUR"},
                    "description": "Coffee",
                }],
                "continuation_key": "next",
            },
            {
                "transactions": [{
                    "booking_date": "2026-12-02",
                    "transaction_amount": {
                        "amount": "10.00", "currency": "EUR"},
                    "description": "Refund",
                    "credit_debit_indicator": "credit",
                }],
            },
        ])
        authorization = connection.startAuthorization(
            "CaixaBank", "state", "http://127.0.0.1:8765/callback")
        self.assertEqual(
            authorization["url"], "https://bank.example/authorize")
        rows = connection.transactions([{"uid": "account-1"}])
        self.assertEqual(
            [row[3] for row in rows], ["Coffee", "Refund"])
        self.assertEqual(
            connection.request.call_args_list[2].kwargs["params"],
            {
                "date_from": connection.request.call_args_list[1]
                    .kwargs["params"]["date_from"],
                "continuation_key": "next",
            })


if __name__ == "__main__":
    unittest.main()
