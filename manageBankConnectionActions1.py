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


class BankConnectionViewActions1Mixin:
    def __init__(self, parent, onTransactions):
        frame = self.initializeConnectionView(parent, onTransactions)
        self.buildCredentialControls(frame)
        self.buildConnectionActions(frame)
        frame.columnconfigure(1, weight=1)
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self.load()

    def initializeConnectionView(self, parent, onTransactions):
        self.window = tk.Toplevel(parent)
        configureToolWindow(
            self.window, "Connect CaixaBank", "820x430")
        self.window.transient(parent)
        self.onTransactions = onTransactions
        self.connection = None
        self.callbackServer = None
        self.callback = queue.Queue()
        self.authorizationState = ""
        self.accounts = []
        self.institutions = dict(self.initialInstitutions)
        self.requisitionId = ""
        self.provider = tk.StringVar(value=self.enableProvider)
        self.secretId = tk.StringVar()
        self.secretKey = tk.StringVar()
        self.institution = tk.StringVar(value="CaixaBank")
        self.firstLabel = tk.StringVar(value="Application ID:")
        self.secondLabel = tk.StringVar(value="Private key (PEM):")
        self.status = tk.StringVar(
            value=("Enable Banking supports personal use of your own "
                   "accounts. Register a production app and whitelist "
                   "a localhost callback."))
        frame = ttk.Frame(self.window, padding=12)
        frame.pack(fill="both", expand=True)
        return frame

    def buildCredentialControls(self, frame):
        ttk.Label(frame, text="Provider:").grid(
            row=0, column=0, sticky="w")
        providerPicker = ttk.Combobox(
            frame, textvariable=self.provider,
            values=(self.enableProvider, self.goCardlessProvider),
            state="readonly", width=49)
        providerPicker.grid(
            row=0, column=1, sticky="ew")
        providerPicker.bind(
            "<<ComboboxSelected>>", self.changeProvider)
        ttk.Label(
            frame, textvariable=self.firstLabel).grid(
                row=1, column=0, sticky="w", pady=(12, 0))
        ttk.Entry(
            frame, textvariable=self.secretId, width=52).grid(
                row=1, column=1, sticky="ew", pady=(12, 0))
        ttk.Label(
            frame, textvariable=self.secondLabel).grid(
                row=2, column=0, sticky="w", pady=(8, 0))
        keyFrame = ttk.Frame(frame)
        keyFrame.grid(row=2, column=1, sticky="ew", pady=(8, 0))
        self.keyEntry = ttk.Entry(
            keyFrame, textvariable=self.secretKey, show="*",
            width=48)
        self.keyEntry.pack(side="left", fill="x", expand=True)
        self.loadKeyButton = ttk.Button(
            keyFrame, text="Load PEM...",
            command=self.loadPrivateKey)
        self.loadKeyButton.pack(
                side="left", padx=(8, 0))
        ttk.Label(frame, text="Bank:").grid(
            row=3, column=0, sticky="w", pady=(8, 0))
        self.institutionPicker = ttk.Combobox(
            frame, textvariable=self.institution,
            state="readonly", width=49,
            values=tuple(self.initialInstitutions))
        self.institutionPicker.grid(
            row=3, column=1, sticky="ew", pady=(8, 0))

    def buildConnectionActions(self, frame):
        setup = ttk.LabelFrame(
            frame, text="1. Create provider account and credentials")
        setup.grid(
            row=4, column=0, columnspan=2, sticky="ew", pady=(14, 0))
        ttk.Button(
            setup, text="Create / sign in",
            command=self.openSignup).pack(
                side="left", padx=(8, 0), pady=6)
        ttk.Button(
            setup, text="Applications / secrets",
            command=self.openProvider).pack(
                side="left", padx=(8, 0), pady=6)
        ttk.Button(
            setup, text="Provider guide",
            command=self.openGuide).pack(
                side="left", padx=(8, 0), pady=6)
        ttk.Button(
            setup, text="Copy callback URL",
            command=self.copyCallback).pack(
                side="left", padx=(8, 0), pady=6)
        actions = ttk.Frame(frame)
        actions.grid(
            row=5, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        ttk.Button(
            actions, text="Load banks",
            command=self.loadInstitutions).pack(side="left")
        ttk.Button(
            actions, text="Authorize CaixaBank",
            command=self.authorize).pack(
                side="left", padx=(8, 0))
        ttk.Button(
            actions, text="Get latest movements",
            command=self.fetch).pack(
                side="left", padx=(8, 0))
        ttk.Button(
            actions, text="Use file instead",
            command=self.useFile).pack(
                side="left", padx=(8, 0))
        ttk.Label(
            frame, textvariable=self.status, wraplength=720).grid(
                row=6, column=0, columnspan=2, sticky="w",
                pady=(14, 0))

    def useFile(self):
        self.close(False)
        self.onTransactions(None)

    def close(self, destroy=True):
        if self.callbackServer is not None:
            self.callbackServer.shutdown()
            self.callbackServer.server_close()
            self.callbackServer = None
        if destroy: self.window.destroy()
        elif self.window.winfo_exists(): self.window.destroy()

    def configPath(self):
        return getApplicationPath() / self.configName

    def load(self):
        path = self.configPath()
        if not path.is_file(): return
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            self.provider.set(data.get("provider", self.enableProvider))
            self.secretId.set(unprotectBankSecret(data["secretId"]))
            self.secretKey.set(unprotectBankSecret(data["secretKey"]))
            self.requisitionId = data.get("requisitionId", "")
            self.accounts = data.get("accounts", [])
            if data.get("institution"):
                self.institution.set(data["institution"])
            self.changeProvider()
        except (OSError, ValueError, KeyError,
                json.JSONDecodeError) as error:
            self.status.set(f"Cannot load saved connection: {error}")
