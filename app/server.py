"""Serveur local. Une seule inférence simultanée pour limiter la mémoire."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from webbrowser import open as open_browser

from .corpus import ROOT, metadata, passages, fingerprint
from .index import ready, build
from .models import ModelError, baseline
from .rag import answer

STATIC = ROOT / "web"
ADDRESS = ("127.0.0.1", 8765)
HOST = f"{ADDRESS[0]}:{ADDRESS[1]}"
URL = "http://" + HOST
LOCK = threading.Lock()
FILES = {"/": ("index.html", "text/html"), "/style.css": ("style.css", "text/css"),
         "/app.js": ("app.js", "text/javascript"), "/campus.svg": ("campus.svg", "image/svg+xml")}


class Handler(BaseHTTPRequestHandler):
    def send(self, data, status=200, mime="application/json"):
        if not isinstance(data, bytes):
            data = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlsplit(self.path).path
        if self.headers.get("Host") != HOST:
            return self.send_error(403)
        if path in FILES:
            name, mime = FILES[path]
            return self.send((STATIC / name).read_bytes(), mime=mime)
        if path == "/api/corpus":
            return self.send(dict(documents=metadata(), passages=list(passages()), ready=ready()))
        if path == "/api/comparison":
            file = ROOT / "evaluation" / "resultats.json"
            saved = json.loads(file.read_text("utf8")) if file.exists() else {}
            return self.send(saved if saved.get("corpus") == fingerprint() else {})
        self.send_error(404)

    def do_POST(self):
        if self.headers.get("Host") != HOST or self.headers.get("Origin", URL) != URL:
            return self.send_error(403)
        if self.path not in ("/api/ask", "/api/baseline"):
            return self.send_error(404)
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 4096 or self.headers.get_content_type() != "application/json":
                raise ValueError
            question = json.loads(self.rfile.read(size))["question"].strip()
            if not 3 <= len(question) <= 400:
                raise ValueError
        except (ValueError, KeyError, AttributeError, TypeError):
            return self.send({"error": "Saisissez une question de 3 à 400 caractères."}, 400)
        if not LOCK.acquire(blocking=False):
            return self.send({"error": "Une réponse est en cours. Réessayez dans un instant."}, 409)
        try:
            if self.path == "/api/ask":
                if not ready():
                    build()
                result = answer(question)
            else:
                result = {"answer": baseline(question)}
            self.send(result)
        except (ValueError, ModelError) as exc:
            self.send({"error": str(exc)}, 503)
        finally:
            LOCK.release()


def main(browser=False):
    with ThreadingHTTPServer(ADDRESS, Handler) as server:
        print(f"Campus X • {URL}   (Ctrl+C pour arrêter)", flush=True)
        if browser:
            open_browser(URL)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
