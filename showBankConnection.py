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


class BankCallbackHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        values = parse_qs(urlparse(self.path).query)
        self.server.callback.put(values)
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(
            b"<h2>Authorization received</h2>"
            b"<p>You can return to Expenses.</p>")

    def log_message(self, format, *args):
        return


from manageBankConnectionActions1 import BankConnectionViewActions1Mixin
from manageBankConnectionActions2 import BankConnectionViewActions2Mixin
from manageBankConnectionActions3 import BankConnectionViewActions3Mixin

class BankConnectionView(BankConnectionViewActions1Mixin, BankConnectionViewActions2Mixin, BankConnectionViewActions3Mixin):
    configName = "bankConnection.json"
    enableProvider = "Enable Banking"
    goCardlessProvider = "GoCardless Bank Account Data"
    initialInstitutions = {
        "CaixaBank": "CaixaBank",
        "BBVA": "BBVA",
        "Banco Santander": "Banco Santander",
        "Banco Sabadell": "Banco Sabadell",
        "Bankinter": "Bankinter",
        "ING": "ING",
        "Unicaja": "Unicaja",
        "Abanca": "Abanca",
        "EVO Banco": "EVO Banco",
    }
    goCardlessInstitutions = {
        "CaixaBank": "CAIXABANK_CAIXESBB",
        "BBVA": "BBVA_BBVAESMM",
        "Banco Santander": "SANTANDER_BSCHESMM",
        "Banco Sabadell": "SABADELL_BSABESBB",
        "Bankinter": "BANKINTER_BKBKESMM",
        "ING": "ING_INGDESMM",
        "Unicaja": "UNICAJA_UCJAES2M",
        "Abanca": "ABANCA_CAGLESMM",
        "EVO Banco": "EVOBANCO_EVOBESMM",
    }
