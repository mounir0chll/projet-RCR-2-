"""Comparaison reproductible. Le moteur ne lit jamais le corrigé."""
import argparse
import csv
import json
import time

from .corpus import CORPUS, DATA, ROOT, read_text, fingerprint
from . import models
from .index import similarities, build, ready
from .rag import respond
from .search import rank
from .rubric import grade


def cases():
    lines = read_text(CORPUS / "questions_test.csv").splitlines()
    header = lines[0].rstrip(";").split(",")
    for line in lines[1:]:
        # Certaines lignes sont des champs CSV eux-mêmes entourés de guillemets.
        line = line.removesuffix(";")
        if line.startswith('"'):
            line, = next(csv.reader([line]))
        fields = next(csv.reader([line]))
        yield dict(zip(header, fields, strict=True))


def run_baseline():
    DATA.mkdir(exist_ok=True)
    with (DATA / "baseline.jsonl").open("w", encoding="utf8") as out:
        for case in cases():
            start = time.perf_counter()
            answer = models.baseline(case["question"])
            row = dict(id=case["question_id"], question=case["question"], answer=answer,
                       seconds=round(time.perf_counter()-start, 2))
            print(json.dumps(row, ensure_ascii=False), file=out, flush=True)
            print(row, flush=True)


def compare(reuse=False):
    tests = list(cases())
    if not ready():
        build()
    # Séparer embeddings et génération pour éviter les permutations en RAM.
    rankings = []
    for i, case in enumerate(tests):
        q = case["question"]
        rows = similarities(q, keep="0" if i == len(tests)-1 else "2m")
        rankings.append(rank(q, rows))
    models.KEEP = "2m"
    if not reuse:
        run_baseline()
    raw = (DATA / "baseline.jsonl").read_text("utf8").splitlines()
    baselines = [json.loads(line) for line in raw]
    results = []
    for case, control, ranked in zip(tests, baselines, rankings, strict=True):
        if control["question"] != case["question"]:
            raise ValueError("Le cache du LLM seul est périmé.")
        start = time.perf_counter()
        response = respond(case["question"], ranked)
        cited = [p["id"] for p in response["sources"]]
        row = dict(case, baseline=control["answer"], rag=response["answer"],
                   mode=response["mode"], citations=cited, segments=response["segments"],
                   baseline_seconds=control["seconds"], generation_seconds=round(time.perf_counter()-start, 2),
                   top3=[p["id"] for p in ranked[:3]])
        row["checks"] = grade(row)
        results.append(row)
        print(row["question_id"], row["rag"], cited, flush=True)
    save_results(results)


def save_results(results):
    """Agréger les mesures sans réinterroger le modèle."""
    known = [r for r in results if r["source_attendue"]]
    unknown = [r for r in results if not r["source_attendue"]]

    def hits(field):
        return sum(any(s.startswith(r["source_attendue"]+"-") for s in r[field]) for r in known)

    metrics = dict(known=len(known), unknown=len(unknown), top3=hits("top3"),
                   citations=hits("citations"), refusals=sum(r["mode"] == "refus" for r in unknown),
                   false_refusals=sum(r["mode"] == "refus" for r in known))
    metrics["complete_sources"] = sum(not r["checks"]["missing"] for r in known)
    for system in ("baseline", "rag"):
        metrics[system+"_markers"] = sum(sum(r["checks"][system]) for r in results)
    metrics["total_markers"] = sum(len(r["checks"]["rag"]) for r in results)
    metrics["total"] = len(results)
    report = dict(generator=models.CHAT, embedding=models.EMBED, corpus=fingerprint(),
                  metrics=metrics, results=results)
    path = ROOT / "evaluation" / "resultats.json"
    path.parent.mkdir(exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(report, indent=2, ensure_ascii=False)+"\n", encoding="utf8")
    tmp.replace(path)
    print(metrics)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--reuse-baseline", action="store_true", help="Réutiliser le dernier témoin")
    compare(parser.parse_args().reuse_baseline)
