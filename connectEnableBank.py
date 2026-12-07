from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation

import jwt
import requests


class EnableBankConnection:
    baseUrl = "https://api.enablebanking.com"

    def __init__(self, applicationId, privateKey):
        self.applicationId = applicationId
        self.privateKey = privateKey

    def headers(self):
        now = int(datetime.now(timezone.utc).timestamp())
        token = jwt.encode(
            {
                "iss": "enablebanking.com",
                "aud": "api.enablebanking.com",
                "iat": now,
                "exp": now + 3600,
            },
            self.privateKey,
            algorithm="RS256",
            headers={"kid": self.applicationId})
        return {"Authorization": f"Bearer {token}"}

    def request(self, method, path, **arguments):
        response = requests.request(
            method, f"{self.baseUrl}{path}",
            headers=self.headers(), timeout=30, **arguments)
        try:
            response.raise_for_status()
        except requests.HTTPError as error:
            try: detail = response.json()
            except ValueError: detail = response.text.strip()
            raise requests.HTTPError(
                f"{error}; provider response: {detail}") from error
        return response.json()

    def institutions(self):
        return self.request(
            "GET", "/aspsps", params={"country": "ES"})["aspsps"]

    def applicationRedirects(self):
        return self.request("GET", "/application").get(
            "redirect_urls", [])

    def startAuthorization(
            self, institution, state, redirectUrl, validDays=180):
        return self.request(
            "POST", "/auth", json={
                "access": {
                    "valid_until": (
                        datetime.now(timezone.utc)
                        + timedelta(days=validDays)).isoformat()
                },
                "aspsp": {
                    "name": institution, "country": "ES"},
                "state": state,
                "redirect_url": redirectUrl,
                "psu_type": "personal",
                "language": "es",
            })

    def createSession(self, code):
        return self.request(
            "POST", "/sessions", json={"code": code})

    def transactions(self, accounts, dateFrom=None):
        dateFrom = dateFrom or (
            date.today() - timedelta(days=90)).isoformat()
        rows = []
        for account in accounts:
            continuation = None
            while True:
                params = {"date_from": dateFrom}
                if continuation:
                    params["continuation_key"] = continuation
                data = self.request(
                    "GET", f"/accounts/{account['uid']}/transactions",
                    params=params)
                rows.extend(
                    parseEnableTransaction(
                        transaction, account, len(rows) + index + 1)
                    for index, transaction in enumerate(
                        data.get("transactions", [])))
                continuation = data.get("continuation_key")
                if not continuation: break
        return rows


def parseEnableTransaction(transaction, account, index):
    amount = transaction.get("transaction_amount") or (
        transaction.get("amount") or {})
    if isinstance(amount, dict):
        rawAmount = amount.get("amount")
        currency = amount.get("currency", "EUR")
    else:
        rawAmount = amount
        currency = transaction.get("currency", "EUR")
    if currency != "EUR": raise ValueError(
        f"Unsupported transaction currency: {currency}")
    try: rawAmount = Decimal(str(rawAmount))
    except (InvalidOperation, TypeError) as error:
        raise ValueError("The bank returned an invalid amount.") from error
    indicator = str(
        transaction.get("credit_debit_indicator", "")).casefold()
    if indicator in ("credit", "crdt", "income"):
        rawAmount = abs(rawAmount)
    elif indicator in ("debit", "dbit", "expense"):
        rawAmount = -abs(rawAmount)
    description = (
        transaction.get("remittance_information")
        or transaction.get("remittanceInformationUnstructured")
        or transaction.get("creditor_name")
        or transaction.get("debtor_name")
        or transaction.get("description")
        or "Bank movement")
    if isinstance(description, list):
        description = " ".join(str(value) for value in description)
    movementDate = (
        transaction.get("booking_date")
        or transaction.get("value_date")
        or transaction.get("bookingDate")
        or transaction.get("valueDate"))
    if not movementDate: raise ValueError(
        "The bank transaction has no booking date.")
    accountName = (
        account.get("iban")
        or account.get("account_id")
        or account.get("name")
        or account["uid"])
    return (
        index, movementDate, "Ingreso" if rawAmount >= 0 else "Gasto",
        str(description).strip(), abs(int(rawAmount * 100)),
        str(accountName))
