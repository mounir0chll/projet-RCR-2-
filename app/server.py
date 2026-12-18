"""Serveur local. Une seule inférence simultanée pour limiter la mémoire."""
import json
import argparse
import errno
import sqlite3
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
LOCK = threading.Lock()
FILES = {"/": ("index.html", "text/html"), "/style.css": ("style.css", "text/css"),
         "/app.js": ("app.js", "text/javascript"), "/campus.svg": ("campus.svg", "image/svg+xml")}


class LocalServer(ThreadingHTTPServer):
    # Sous Windows SO_REUSEADDR peut faire cohabiter deux serveurs sur le même port.
    allow_reuse_address = False


class Handler(BaseHTTPRequestHandler):
    @property
    def host(self):
        return "%s:%d" % self.server.server_address

    def stage(self, message):
        self.server.stage = message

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
        if self.headers.get("Host") != self.host:
            return self.send_error(403)
        if path in FILES:
            name, mime = FILES[path]
            return self.send((STATIC / name).read_bytes(), mime=mime)
        try:
            if path == "/api/status":
                return self.send(dict(stage=getattr(self.server, "stage", ""), corpus=fingerprint()))
            if path == "/api/corpus":
                return self.send(dict(documents=metadata(), passages=list(passages()),
                                      ready=ready(), corpus=fingerprint()))
            if path == "/api/comparison":
                file = ROOT / "evaluation" / "resultats.json"
                saved = json.loads(file.read_text("utf8")) if file.exists() else {}
                return self.send(saved if saved.get("corpus") == fingerprint() else {})
        except (ValueError, OSError, sqlite3.Error) as exc:
            return self.send({"error": f"Lecture des données impossible. {exc}"}, 503)
        self.send_error(404)

    def do_POST(self):
        origin = "http://" + self.host
        if self.headers.get("Host") != self.host or self.headers.get("Origin", origin) != origin:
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
                    self.stage("Indexation des documents modifiés")
                    build()
                version = fingerprint()
                result = answer(question, self.stage)
                if version != fingerprint():
                    raise ValueError("Les documents ont changé. Relancez la recherche.")
                result["corpus"] = version
            else:
                self.stage("Génération sans documents")
                result = {"answer": baseline(question)}
            self.send(result)
        except (ValueError, ModelError, OSError, sqlite3.Error) as exc:
            self.send({"error": str(exc)}, 503)
        finally:
            self.stage("")
            LOCK.release()


def main(browser=False, port=ADDRESS[1]):
    try:
        server = LocalServer((ADDRESS[0], port), Handler)
    except OSError as exc:
        if exc.errno != errno.EADDRINUSE and getattr(exc, "winerror", None) != 10048:
            raise
        server = LocalServer((ADDRESS[0], 0), Handler)
    with server:
        url = "http://%s:%d" % server.server_address
        print(f"Campus X • {url}   (Ctrl+C pour arrêter)", flush=True)
        if browser:
            open_browser(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=ADDRESS[1])
    parser.add_argument("--open", action="store_true")
    args = parser.parse_args()
    main(args.open, args.port)
