import argparse
import json
import mimetypes
import secrets
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

webPath = Path(__file__).resolve().parent
sourcePath = webPath.parent
if str(sourcePath) not in sys.path:
    sys.path.insert(0, str(sourcePath))
runtimePath = sourcePath / "code" / "runtime"
if str(runtimePath) not in sys.path:
    sys.path.insert(0, str(runtimePath))

from sourceBootstrap import prepareSourcePaths

prepareSourcePaths(sourcePath)

from web.loadWebData import loadWebData


class WebServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, handler, databasePath, accessToken):
        super().__init__(address, handler)
        self.databasePath = databasePath
        self.accessToken = accessToken


class WebHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        request = urlparse(self.path)
        if request.path.startswith("/api/"):
            return self.serveApi(request)
        return self.serveStatic(request.path)

    def authorized(self, request):
        token = (
            self.headers.get("Authorization", "").removeprefix(
                "Bearer ").strip()
            or parse_qs(request.query).get("token", [""])[0])
        return secrets.compare_digest(
            token, self.server.accessToken)

    def serveApi(self, request):
        if not self.authorized(request):
            return self.sendJson(
                401, {"error": "Enter the server access token."})
        try:
            if request.path == "/api/dashboard":
                return self.sendJson(
                    200, loadWebData(self.server.databasePath))
            return self.sendJson(
                404, {"error": "API route not found."})
        except (OSError, ValueError) as error:
            return self.sendJson(500, {"error": str(error)})

    def serveStatic(self, requestPath):
        name = "index.html" if requestPath == "/" else requestPath.lstrip("/")
        target = (webPath / "static" / name).resolve()
        staticPath = (webPath / "static").resolve()
        if staticPath not in target.parents and target != staticPath:
            return self.sendError(404)
        if not target.is_file():
            return self.sendError(404)
        content = target.read_bytes()
        contentType = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header(
            "Content-Type", f"{contentType}; charset=utf-8"
            if contentType.startswith("text/") else contentType)
        self.send_header(
            "Cache-Control",
            "no-cache" if target.name in (
                "index.html", "app.js", "sw.js")
            else "public, max-age=3600")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def sendJson(self, status, data):
        content = json.dumps(
            data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header(
            "Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def log_message(self, formatString, *args):
        print(f"{self.address_string()} {formatString % args}")


def runServer(args):
    databasePath = Path(args.database).expanduser().resolve()
    if not databasePath.is_file():
        raise SystemExit(f"Database not found: {databasePath}")
    token = args.token or secrets.token_urlsafe(18)
    server = WebServer(
        (args.host, args.port), WebHandler, databasePath, token)
    url = f"http://{args.host if args.host != '0.0.0.0' else '127.0.0.1'}:{args.port}"
    print(f"Expenses Web database: {databasePath}")
    print(f"Expenses Web address: {url}")
    print(f"Access token: {token}")
    print("Keep this token private. Stop with Ctrl+C.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def main():
    parser = argparse.ArgumentParser(
        description="Serve the Expenses browser and mobile interface.")
    parser.add_argument(
        "--database", required=True,
        help="Path to an Expenses SQLite database.")
    parser.add_argument(
        "--host", default="127.0.0.1",
        help="Use 0.0.0.0 explicitly to allow same-network access.")
    parser.add_argument(
        "--port", type=int, default=8000)
    parser.add_argument(
        "--token", help="Optional access token for this server session.")
    runServer(parser.parse_args())


if __name__ == "__main__":
    main()
