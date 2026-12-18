"""Vérifier le serveur HTTP en local sur un port éphémère, sans charger Ollama."""
import json
from threading import Thread
from urllib.request import Request, urlopen
from urllib.error import HTTPError

import pytest

from app import server


@pytest.fixture
def client():
    with server.ThreadingHTTPServer(("127.0.0.1",0), server.Handler) as app:
        worker = Thread(target=app.serve_forever, daemon=True)
        worker.start()
        def fetch(path, question=None, **headers):
            data = None if question is None else json.dumps({"question":question}).encode()
            req = Request("http://%s:%d"%app.server_address + path, data=data,
                          headers={"Content-Type":"application/json",**headers})
            try:
                with urlopen(req,timeout=10) as r:
                    return r.status,r.read()
            except HTTPError as exc:
                return exc.code,exc.read()
        try:
            yield fetch
        finally:
            app.shutdown()
            worker.join()


def test_static_and_readonly(client):
    for route in ("/","/campus.svg","/style.css","/app.js","/api/comparison"):
        assert client(route)[0]==200
    assert client("/app/server.py")[0]==404
    assert client("/",Host="example.com")[0]==403
    status=json.loads(client("/api/status")[1])
    corpus=json.loads(client("/api/corpus")[1])
    assert len(corpus["passages"])==39 and corpus["corpus"]==status["corpus"]


def test_validation_and_busy(client,monkeypatch):
    assert client("/api/ask","a")[0]==400
    assert client("/api/ask","x"*401)[0]==400
    assert client("/api/ask","test",Origin="https://example.com")[0]==403
    with server.LOCK:
        assert client("/api/ask","test")[0]==409
    def simulated_failure(*args):
        raise server.ModelError("Ollama indisponible")
    monkeypatch.setattr(server,"ready",lambda:True)
    monkeypatch.setattr(server,"answer",simulated_failure)
    assert client("/api/ask","test")[0]==503
    assert not server.LOCK.locked()
    assert not json.loads(client("/api/status")[1])["stage"]


def test_occupied_port(monkeypatch):
    opened = []
    monkeypatch.setattr(server, "open_browser", opened.append)
    monkeypatch.setattr(server.LocalServer, "serve_forever", lambda self: None)
    with server.LocalServer(("127.0.0.1", 0), server.Handler) as first:
        port = first.server_port
        server.main(browser=True, port=port)
        assert len(opened) == 1
        assert opened[0].startswith("http://127.0.0.1:")
        assert opened[0] != f"http://127.0.0.1:{port}"
