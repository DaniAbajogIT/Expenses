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


class BankConnectionViewActions3Mixin:
    def authorizeEnable(self):
        try:
            if self.connection is None: self.connect()
            redirects = self.connection.applicationRedirects()
            redirect = next(
                (url for url in redirects
                 if url.startswith((
                     "http://127.0.0.1:",
                     "http://localhost:"))), None)
            if redirect is None:
                raise ValueError(
                    "Add a localhost redirect URL to the Enable Banking "
                    "application, for example "
                    "http://127.0.0.1:8765/callback.")
            parsed = urlparse(redirect)
            self.startCallbackServer(
                parsed.hostname, parsed.port or 8765)
            self.authorizationState = str(uuid.uuid4())
            authorization = self.connection.startAuthorization(
                self.institutions[self.institution.get()],
                self.authorizationState, redirect)
            webbrowser.open(authorization["url"])
            self.status.set(
                "Authorize CaixaBank in the browser. Expenses is "
                "waiting for the localhost callback...")
            self.window.after(250, self.receiveEnableCallback)
        except (OSError, ValueError, KeyError, RequestException,
                jwt.PyJWTError) as error:
            self.stopCallbackServer()
            messagebox.showerror(
                "Bank authorization failed", str(error),
                parent=self.window)

    def startCallbackServer(self, host, port):
        self.stopCallbackServer()
        self.callback = queue.Queue()
        self.callbackServer = ThreadingHTTPServer(
            (host, port), BankCallbackHandler)
        self.callbackServer.callback = self.callback
        threading.Thread(
            target=self.callbackServer.serve_forever,
            daemon=True).start()

    def stopCallbackServer(self):
        if self.callbackServer is None: return
        self.callbackServer.shutdown()
        self.callbackServer.server_close()
        self.callbackServer = None

    def receiveEnableCallback(self):
        try:
            values = self.callback.get_nowait()
        except queue.Empty:
            if self.window.winfo_exists() \
                    and self.callbackServer is not None:
                self.window.after(
                    250, self.receiveEnableCallback)
            return
        self.stopCallbackServer()
        if values.get("error"):
            messagebox.showerror(
                "Bank authorization failed",
                values["error_description"][0],
                parent=self.window)
            return
        if values.get("state", [""])[0] != self.authorizationState:
            messagebox.showerror(
                "Bank authorization failed",
                "The callback state did not match.",
                parent=self.window)
            return
        try:
            session = self.connection.createSession(
                values["code"][0])
            self.accounts = session.get("accounts", [])
            self.requisitionId = session.get("session_id", "")
            self.save()
            self.status.set(
                f"Authorized {len(self.accounts)} account(s). "
                "Click 'Get latest movements'.")
        except (OSError, ValueError, KeyError, RequestException,
                jwt.PyJWTError) as error:
            messagebox.showerror(
                "Bank authorization failed", str(error),
                parent=self.window)

    def fetch(self):
        try:
            if self.connection is None: self.connect()
            if self.provider.get() == self.enableProvider:
                if not self.accounts:
                    raise ValueError(
                        "Authorize CaixaBank before downloading movements.")
                rows = self.connection.transactions(self.accounts)
            else:
                if not self.requisitionId:
                    raise ValueError(
                        "Authorize CaixaBank before downloading movements.")
                rows = self.connection.transactions(
                    self.requisitionId)
            if not rows:
                raise ValueError("No booked movements are available.")
            self.onTransactions(rows)
            self.close()
        except (OSError, ValueError, KeyError, RequestException,
                jwt.PyJWTError) as error:
            messagebox.showerror(
                "Bank download failed", str(error), parent=self.window)
