"""Index persistant SQLite, recherche exacte par distance cosinus."""
import json
import sqlite3
from contextlib import closing

import sqlite_vec

from .corpus import DATA, passages, fingerprint
from .models import EMBED, KEEP, embed

DB = DATA / "corpus.sqlite3"
VERSION = "v1:" + EMBED


def connect(path=DB):
    db = sqlite3.connect(path)
    db.enable_load_extension(True)
    sqlite_vec.load(db)
    db.enable_load_extension(False)
    return db


def signature():
    return VERSION + ":" + fingerprint()


def ready(path=DB):
    if not path.exists():
        return False
    with closing(sqlite3.connect(path)) as db:
        try:
            return db.execute("SELECT signature FROM info").fetchone() == (signature(),)
        except sqlite3.OperationalError:
            return False


def build(path=DB):
    path.parent.mkdir(exist_ok=True)
    key = signature()
    rows = list(passages())
    vectors = []
    for i in range(0, len(rows), 4):
        batch = rows[i:i+4]
        # Deux vues : la section cible et son contexte élargi.
        inputs = [f"title: {p['titre']} | text: {body}" for p in batch
                  for body in (p['section'] + "\n" + p['text'], p['context'])]
        keep = "2m" if i + len(batch) < len(rows) else "0"
        vectors.extend(map(sqlite_vec.serialize_float32, embed(inputs, keep)))
        print(f"Indexation : {i+len(batch)}/{len(rows)}", flush=True)
    if key != signature() or len(vectors) != 2*len(rows):
        raise ValueError("Corpus modifié ou embeddings incomplets. Relancez l'indexation.")
    # La transaction conserve l'ancien index si la construction échoue.
    with closing(connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("DROP TABLE IF EXISTS passages")
        db.execute("DROP TABLE IF EXISTS info")
        db.execute("CREATE TABLE info(signature TEXT)")
        db.execute("INSERT INTO info VALUES (?)", (key,))
        db.execute("CREATE TABLE passages(id TEXT PRIMARY KEY, payload TEXT, focus BLOB, window BLOB)")
        db.executemany("INSERT INTO passages VALUES (?,?,?,?)",
                       [(p["id"], json.dumps(p), vectors[2*i], vectors[2*i+1])
                        for i, p in enumerate(rows)])


def similarities(question, path=DB, keep=KEEP):
    if not ready(path):
        raise ValueError("Index absent ou périmé. Lancez python -m app.index.")
    vector = embed(["task: search result | query: " + question], keep)[0]
    with closing(connect(path)) as db:
        scores = db.execute("""
            SELECT payload, 1-vec_distance_cosine(focus, ?1),
                            1-vec_distance_cosine(window, ?1)
            FROM passages
        """, (sqlite_vec.serialize_float32(vector),))
        return [(json.loads(row), focus, window) for row, focus, window in scores]


if __name__ == "__main__":
    build()
