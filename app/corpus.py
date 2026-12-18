"""Lecture et traçabilité du corpus sans modification des originaux."""
import csv
import hashlib
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "corpus (1) (1)"
DATA = ROOT / "data"
FIELDS = ("document_id", "titre", "type", "date_publication", "version", "source_url", "fichier")


def read_text(path):
    raw = path.read_bytes()
    encoding = "utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
    return raw.decode(encoding).replace("\r\n", "\n")


def metadata(folder=CORPUS):
    rows = list(csv.DictReader(read_text(folder / "metadata.csv").splitlines()))
    if not rows or len({r.get("document_id") for r in rows}) != len(rows):
        raise ValueError("Métadonnées vides ou identifiants en double.")
    for row in rows:
        if not all((row.get(k) or "").strip() for k in FIELDS):
            raise ValueError("Une métadonnée obligatoire est absente.")
        path = (folder / row["fichier"]).resolve()
        if not path.is_relative_to(folder.resolve()) or path.suffix.lower() != ".md" or not path.is_file():
            raise ValueError(f"Document Markdown invalide pour {row['document_id']}.")
        date.fromisoformat(row["date_publication"])
    return rows


def fingerprint(folder=CORPUS):
    digest = hashlib.sha256((folder / "metadata.csv").read_bytes())
    for item in metadata(folder):
        digest.update((folder / item["fichier"]).read_bytes())
    return digest.hexdigest()


def chunks(text):
    """Conserver les offsets, préférer une fin de phrase pour les sections longues."""
    offset = 0
    while len(text)-offset > 800:
        # Réserver environ 300 caractères à la dernière tranche.
        stop = min(offset+800, len(text)-300)
        cut = max(text.rfind(token, offset+299, stop) for token in (". ", "\n", "! ", "? "))
        if cut < 0:
            cut = text.rfind(" ", offset+299, stop)
        end = cut+1 if cut >= 0 else stop
        yield offset, text[offset:end].rstrip()
        offset = end
        while offset < len(text) and text[offset].isspace():
            offset += 1
    if text[offset:]:
        yield offset, text[offset:]


def passages(folder=CORPUS):
    """Sections citables avec contexte adjacent, identifiant et lignes dans le Markdown."""
    for meta in metadata(folder):
        doc = read_text(folder / meta["fichier"])
        headings = list(re.finditer(r"(?m)^##[ \t]+(.+)$", doc))
        if not headings:
            raise ValueError(f"Aucune section dans {meta['fichier']}")
        bounds = [m.start() for m in headings] + [len(doc)]
        for i, match in enumerate(headings):
            body = doc[match.end():bounds[i+1]]
            start = match.end()+len(body)-len(body.lstrip())
            if not body.strip():
                raise ValueError(f"Section vide dans {meta['fichier']} ligne {doc.count(chr(10), 0, start)+1}")
            parts = list(chunks(body.strip()))
            for j, (offset, text) in enumerate(parts):
                context = text
                if len(parts) == 1:
                    left, right = i, i+1
                    context = doc[bounds[left]:bounds[right]].strip()
                    if len(context) > 800:
                        context = text
                    while len(context) < 300 and (left or right < len(headings)):
                        if right < len(headings) and (not left or right-i <= i-left+1):
                            right += 1
                        else:
                            left -= 1
                        candidate = doc[bounds[left]:bounds[right]].strip()
                        if len(candidate) > 800:
                            break
                        context = candidate
                line = doc.count("\n", 0, start+offset)+1
                suffix = f"-{j+1:02}" if len(parts) > 1 else ""
                yield dict(meta, id=f"{meta['document_id']}-{i+1:02}{suffix}",
                           section=match[1].strip(), text=text, context=context,
                           line_start=line, line_end=line+text.count("\n"))
