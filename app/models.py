"""Seul point de communication avec Ollama, sur la boucle locale."""
import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener, ProxyHandler

EMBED = "embeddinggemma:latest"
CHAT = "qwen3:1.7b"
LOCAL = build_opener(ProxyHandler({}))
KEEP = os.getenv("RAG_KEEP_ALIVE", "0")


class ModelError(RuntimeError):
    pass


def post(route, **data):
    request = Request("http://127.0.0.1:11434/api/" + route,
                      data=json.dumps(data).encode(),
                      headers={"Content-Type": "application/json"})
    try:
        with LOCAL.open(request, timeout=180) as response:
            return json.load(response)
    except HTTPError as exc:
        raise ModelError(f"Ollama ({data['model']}) : {exc.read().decode()[:300]}") from exc
    except (URLError, TimeoutError, ConnectionError) as exc:
        raise ModelError("Ollama ne répond pas. Vérifiez son lancement et la mémoire disponible.") from exc


def embed(texts, keep=KEEP):
    return post("embed", model=EMBED, input=texts, truncate=False,
                options={"num_thread": 4, "num_batch": 512}, keep_alive=keep)["embeddings"]


def generate(system, question, schema=None):
    extra = {"format": schema} if schema else {}
    response = post("chat", model=CHAT, stream=False, think=False, keep_alive=KEEP,
                    messages=[{"role": "system", "content": system},
                              {"role": "user", "content": question}],
                    options={"temperature": 0, "seed": 42, "num_ctx": 2048,
                             "num_thread": 4, "num_batch": 128, "num_predict": 170}, **extra)
    return response["message"]["content"].strip()


def baseline(question):
    return generate("Tu réponds aux étudiants de l'université fictive X. Réponds en français "
                    "en deux phrases maximum. Si tu ignores la réponse, dis-le.", question)
