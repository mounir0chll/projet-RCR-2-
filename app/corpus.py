"""Lecture du corpus sans modification des originaux."""
import csv
import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "corpus (1) (1)"
DATA = ROOT / "data"


def read_text(path):
    raw = path.read_bytes()
    encoding = "utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
    return raw.decode(encoding).replace("\r\n", "\n")


def metadata(folder=CORPUS):
    rows = list(csv.DictReader(read_text(folder / "metadata.csv").splitlines()))
    if not rows or len({r["document_id"] for r in rows}) != len(rows):
        raise ValueError("Métadonnées vides ou identifiants en double.")
    return rows


def fingerprint(folder=CORPUS):
    digest = hashlib.sha256((folder / "metadata.csv").read_bytes())
    for item in metadata(folder):
        digest.update((folder / item["fichier"]).read_bytes())
    return digest.hexdigest()


def passages(folder=CORPUS):
    """Un passage par section avec une fenêtre de contexte de sections entières."""
    for meta in metadata(folder):
        doc = read_text(folder / meta["fichier"])
        blocks = re.split(r"(?m)^## +", doc)[1:]
        if not blocks:
            raise ValueError(f"Aucune section dans {meta['fichier']}")
        for i, block in enumerate(blocks):
            title, text = block.strip().split("\n", 1)
            # Élargir la fenêtre autour du passage court, sans couper de règle.
            left, right = i, i + 1
            context = "## " + block.strip()
            while len(context) < 300 and (left or right < len(blocks)):
                if right < len(blocks) and (left == 0 or right - i <= i - left + 1):
                    right += 1
                else:
                    left -= 1
                candidate = "## " + "## ".join(blocks[left:right]).strip()
                if len(candidate) > 800:
                    break
                context = candidate
            yield dict(meta, id=f"{meta['document_id']}-{i+1:02}", section=title.strip(),
                       text=text.strip(), context=context)
