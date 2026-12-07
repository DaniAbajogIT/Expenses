import json
import queue
import threading
import tkinter as tk
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from urllib.parse import parse_qs, urlparse
import jwt
from requests.exceptions import RequestException
from configureToolWindow import configureToolWindow
from connectBank import BankConnection
from connectEnableBank import EnableBankConnection
from getApplicationPath import getApplicationPath
from protectBankSecret import protectBankSecret, unprotectBankSecret


class BankConnectionViewActions2Mixin:
    def save(self):
        path = self.configPath()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({
            "provider": self.provider.get(),
            "secretId": protectBankSecret(self.secretId.get()),
            "secretKey": protectBankSecret(self.secretKey.get()),
            "institution": self.institution.get(),
            "requisitionId": self.requisitionId,
            "accounts": self.accounts,
        }), encoding="utf-8")

    def changeProvider(self, event=None):
        enabled = self.provider.get() == self.enableProvider
        self.firstLabel.set(
            "Application ID:" if enabled else "Secret ID:")
        self.secondLabel.set(
            "Private key (PEM):" if enabled else "Secret key:")
        self.status.set(
            ("Enable Banking: register a production app, "
             "link your own account and whitelist a localhost callback."
             if enabled else
             "GoCardless requires an existing Bank Account Data account."))
        self.institutions = dict(
            self.initialInstitutions if enabled
            else self.goCardlessInstitutions)
        self.institutionPicker.configure(
            values=tuple(self.institutions))
        self.loadKeyButton.configure(
            state="normal" if enabled else "disabled")
        self.connection = None

    def openSignup(self):
        webbrowser.open(
            "https://enablebanking.com/sign-in/"
            if self.provider.get() == self.enableProvider
            else "https://bankaccountdata.gocardless.com/")

    def openProvider(self):
        webbrowser.open(
            "https://enablebanking.com/cp/applications"
            if self.provider.get() == self.enableProvider
            else "https://bankaccountdata.gocardless.com/user-secrets/")

    def openGuide(self):
        webbrowser.open(
            "https://enablebanking.com/docs/api/quick-start/"
            if self.provider.get() == self.enableProvider
            else "https://docs.gocardless.com/docs/bank-account-data/"
            "quickstart-guide")

    def copyCallback(self):
        callback = "http://127.0.0.1:8765/callback"
        self.window.clipboard_clear()
        self.window.clipboard_append(callback)
        self.status.set(
            f"Copied callback URL: {callback}. Add it to the "
            "provider application's redirect URLs.")

    def loadPrivateKey(self):
        path = filedialog.askopenfilename(
            parent=self.window,
            title="Load Enable Banking private key",
            filetypes=(("PEM key", "*.pem"), ("All files", "*.*")))
        if not path: return
        try:
            self.secretKey.set(
                Path(path).read_text(encoding="utf-8"))
            self.status.set(
                "Private key loaded. It will be stored encrypted "
                "with Windows protection.")
        except (OSError, UnicodeError) as error:
            messagebox.showerror(
                "Load key failed", str(error), parent=self.window)

    def connect(self):
        first = self.secretId.get().strip()
        second = self.secretKey.get().strip()
        if not first or not second:
            raise ValueError(
                "Load the provider credentials first. "
                "For Enable Banking, use the Application ID and PEM key.")
        self.connection = (
            EnableBankConnection(first, second)
            if self.provider.get() == self.enableProvider
            else BankConnection(first, second))
        self.save()

    def loadInstitutions(self):
        try:
            self.connect()
            institutions = self.connection.institutions()
            self.institutions = {
                institution["name"]:
                    (institution["name"]
                     if self.provider.get() == self.enableProvider
                     else institution["id"])
                for institution in institutions}
            names = sorted(
                self.institutions, key=lambda name: name.casefold())
            self.institutionPicker.configure(values=names)
            preferred = next(
                (name for name in names
                 if "caixa" in name.casefold()),
                names[0] if names else "")
            self.institution.set(
                self.institution.get()
                if self.institution.get() in self.institutions
                else preferred)
            self.status.set(
                f"{len(names)} banks loaded. Select CaixaBank.")
        except (OSError, ValueError, KeyError, RequestException,
                jwt.PyJWTError) as error:
            messagebox.showerror(
                "Bank connection", str(error), parent=self.window)

    def authorize(self):
        if self.provider.get() != self.enableProvider:
            return self.authorizeGoCardless()
        self.authorizeEnable()

    def authorizeGoCardless(self):
        try:
            if self.connection is None: self.connect()
            institutionId = self.institutions.get(
                self.institution.get())
            if not institutionId:
                raise ValueError("Load the banks and select CaixaBank.")
            requisition = self.connection.createRequisition(
                institutionId, "http://127.0.0.1:8765/expenses")
            self.requisitionId = requisition["id"]
            self.save()
            webbrowser.open(requisition["link"])
            self.status.set(
                "Authorize the account, then click "
                "'Get latest movements'.")
        except (OSError, ValueError, KeyError, RequestException) as error:
            messagebox.showerror(
                "Bank authorization failed", str(error),
                parent=self.window)
