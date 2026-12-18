"""Index SQLite transactionnel, réemploi des embeddings par contenu."""
import hashlib
import json
import sqlite3
from contextlib import closing

import sqlite_vec

from .corpus import DATA, passages, fingerprint
from .models import EMBED, KEEP, embed

DB = DATA / "campus.sqlite3"
VERSION = "v2:" + EMBED


def connect(path=DB):
    db = sqlite3.connect(path)
    db.enable_load_extension(True)
    try:
        sqlite_vec.load(db)
    finally:
        db.enable_load_extension(False)
    return db


def signature():
    return VERSION + ":" + fingerprint()


def ready(path=DB):
    if not path.exists():
        return False
    with closing(sqlite3.connect(path)) as db:
        try:
            row = db.execute("SELECT signature, total, (SELECT count(*) FROM passages) FROM info").fetchone()
            return bool(row and row[0] == signature() and row[1] == row[2] > 0)
        except sqlite3.OperationalError:
            return False


def vector_key(text):
    return hashlib.sha256((VERSION+"\n"+text).encode()).hexdigest()


def build(path=DB, *, force=False):
    path.parent.mkdir(exist_ok=True)
    key = signature()
    rows = list(passages())
    inputs, pairs = {}, []
    for p in rows:
        texts = [f"title: {p['titre']} | text: {body}" for body in
                 (p["section"]+"\n"+p["text"], p["context"])]
        pair = [vector_key(text) for text in texts]
        inputs.update(zip(pair, texts))
        pairs.append(pair)
    vectors = {}
    if not force and path.exists():
        with closing(sqlite3.connect(path)) as db:
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='vectors'").fetchone():
                vectors = {k: v for k, v in db.execute("SELECT k, v FROM vectors") if k in inputs}
    todo = [k for k in inputs if k not in vectors]
    for i in range(0, len(todo), 8):
        batch = todo[i:i+8]
        keep = "2m" if i + len(batch) < len(todo) else "0"
        result = embed([inputs[k] for k in batch], keep)
        if len(result) != len(batch) or any(not vector for vector in result):
            raise ValueError("Embeddings incomplets. Index précédent conservé.")
        vectors.update(zip(batch, map(sqlite_vec.serialize_float32, result)))
        print(f"Vecteurs calculés : {i+len(batch)}/{len(todo)}", flush=True)
    if key != signature() or len({len(v) for v in vectors.values()}) != 1:
        raise ValueError("Corpus ou dimension des vecteurs modifiés. Réindexez avec --force.")
    with closing(connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("DROP TABLE IF EXISTS passages")
        db.execute("DROP TABLE IF EXISTS vectors")
        db.execute("DROP TABLE IF EXISTS info")
        db.execute("CREATE TABLE info(signature TEXT, total INTEGER)")
        db.execute("INSERT INTO info VALUES (?,?)", (key, len(rows)))
        db.execute("CREATE TABLE vectors(k TEXT PRIMARY KEY, v BLOB NOT NULL)")
        db.executemany("INSERT INTO vectors VALUES (?,?)", vectors.items())
        db.execute("CREATE TABLE passages(id TEXT PRIMARY KEY, payload TEXT, focus TEXT, window TEXT)")
        db.executemany("INSERT INTO passages VALUES (?,?,?,?)",
                       [(p["id"], json.dumps(p), *pair) for p, pair in zip(rows, pairs)])
    print(f"{len(rows)} passages · {len(vectors)-len(todo)} vecteurs réutilisés")


def similarities(question, path=DB, keep=KEEP):
    if not ready(path):
        raise ValueError("Index absent ou périmé. Lancez python -m app.index.")
    vector = embed(["task: search result | query: " + question], keep)[0]
    with closing(connect(path)) as db:
        scores = db.execute("""
            SELECT payload, 1-vec_distance_cosine(f.v, ?1), 1-vec_distance_cosine(w.v, ?1)
            FROM passages p JOIN vectors f ON p.focus=f.k JOIN vectors w ON p.window=w.k
        """, (sqlite_vec.serialize_float32(vector),))
        return [(json.loads(row), focus, window) for row, focus, window in scores]


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="Recalculer tous les vecteurs")
    build(force=parser.parse_args().force)
