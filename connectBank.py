import requests
from decimal import Decimal

class BankConnection:
    baseUrl = "https://bankaccountdata.gocardless.com/api/v2"

    def post(self, path, payload):
        response = requests.post(
            f"{self.baseUrl}{path}", json=payload, timeout=30)
        if response.status_code == 401:
            raise ValueError(
                "GoCardless rejected the provider credentials. "
                "Copy the Secret ID and Secret key from "
                "Bank Account Data > User Secrets; these are not "
                "your CaixaBank login.")
        try:
            response.raise_for_status()
        except requests.HTTPError as error:
            try:
                detail = response.json()
            except ValueError:
                detail = response.text.strip()
            raise requests.HTTPError(
                f"{error}; provider response: {detail}") from error
        return response.json()

    def __init__(self, secretId, secretKey):
        refresh = self.post(
            "/token/new/",
            {"secret_id": secretId, "secret_key": secretKey})["refresh"]
        self.token = self.post(
            "/token/refresh/", {"refresh": refresh})["access"]
        self.headers = {"Authorization": f"Bearer {self.token}"}

    def request(self, method, path, **arguments):
        response = requests.request(
            method, f"{self.baseUrl}{path}",
            headers=self.headers, timeout=30, **arguments)
        try:
            response.raise_for_status()
        except requests.HTTPError as error:
            try:
                detail = response.json()
            except ValueError:
                detail = response.text.strip()
            raise requests.HTTPError(
                f"{error}; provider response: {detail}") from error
        return response.json()

    def institutions(self):
        data = self.request("GET", "/institutions/?country=ES")
        return data.get("results", data) if isinstance(data, dict) else data

    def createRequisition(self, institutionId, redirectUrl):
        agreement = self.request(
            "POST", "/agreements/enduser/",
            json={
                "institution_id": institutionId,
                "max_historical_days": 90,
                "access_valid_for_days": 30,
                "access_scope": ["balances", "details", "transactions"],
            })
        return self.request(
            "POST", "/requisitions/",
            json={
                "institution_id": institutionId,
                "agreement": agreement["id"],
                "reference": "Expenses",
                "redirect": redirectUrl,
                "user_language": "ES",
            })

    def requisition(self, requisitionId):
        return self.request(
            "GET", f"/requisitions/{requisitionId}/")

    def transactions(self, requisitionId):
        requisition = self.requisition(requisitionId)
        rows = []
        for accountId in requisition.get("accounts", []):
            account = self.request("GET", f"/accounts/{accountId}/details/")
            accountName = (
                account.get("account", {}).get("iban")
                or accountId)
            data = self.request(
                "GET", f"/accounts/{accountId}/transactions/")
            booked = data.get("transactions", {}).get("booked", [])
            for index, transaction in enumerate(booked):
                amount = transaction["transactionAmount"]
                rawAmount = Decimal(amount["amount"])
                cents = abs(int(rawAmount * 100))
                movementType = (
                    "Ingreso" if rawAmount > 0
                    else "Gasto")
                description = (
                    transaction.get("remittanceInformationUnstructured")
                    or transaction.get("proprietaryBankTransactionCode")
                    or "Bank movement")
                rows.append((
                    index + 1,
                    transaction.get("bookingDate")
                    or transaction.get("valueDate"),
                    movementType, str(description).strip(),
                    cents, str(accountName)))
        return rows
