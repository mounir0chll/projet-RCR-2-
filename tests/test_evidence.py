"""Contre-exemples. Les propositions simulées incluent des erreurs observées en local."""
from pathlib import Path

import pytest

from app.corpus import CORPUS, passages, read_text
from app.evidence import REFUSAL, citations, grounded, measures, validate
from app.policy import calendar_day, select
from app.search import rank

DOCS = {p["id"]:p for p in passages()}


def fixture(*keys):
    return [dict(DOCS["DOC-0"+key], score=.65, cosine=.66) for key in keys]


@pytest.mark.parametrize("query,expected", [
    ("le 03/10/2026", (3, 10, 2026)),
    ("3 octobre 2026", (3, 10, 2026)),
    ("1er août", (1, 8, None)),
    ("31 février 2025", None),
    ("12/20", None),
])
def test_date(query, expected):
    assert calendar_day(query) == expected


def test_same_month_different_date():
    rows = fixture("10-01","07-01")
    assert select("Bibliothèque ouverte le 03/10/2026 ?", rows)==rows
    assert select("Bibliothèque ouverte le 10 octobre 2026 ?", rows)==rows[1:]
    assert select("Bibliothèque ouverte le 3 octobre 2027 ?", rows)==rows[1:]
    assert select("À quelle heure ouvre la bibliothèque ?",rows)==rows[1:]


def test_october():
    rows = fixture("02-01", "01-01", "02-02")
    answer, refs, _ = validate("Puis-je m'inscrire début octobre ?", "Oui", rows[:1], rows)
    assert answer.startswith("Non.") and "30 septembre" in answer
    assert len(refs) == 3 and "scolarité" in answer
    assert {k for segment in citations(answer, refs) for k in segment["ids"]} == {p["id"] for p in rows}


@pytest.mark.parametrize("q, ids, fragment", [
    ("Puis-je effectuer un stage de master de 12 semaines ?", "06-01", "16 semaines"),
    ("Puis-je emprunter cinq ouvrages ?", "07-02", "3 documents"),
    ("Quatre appareils sur le Wi-Fi ?", "05-03", "trois appareils"),
    ("Bourse avec une moyenne de 11,5 ?", "04-01", "12 sur 20"),
    ("Bourse avec 15/20 de moyenne et 13/20 d’assiduité ?", "04-01", "16 sur 20"),
])
def test_bound(q, ids, fragment):
    rows = fixture(ids)
    answer, refs, _ = validate(q, "Oui, vous remplissez les conditions.", rows, rows)
    assert answer.startswith("Non.") and fragment in answer and refs==rows


@pytest.mark.parametrize("q, key", [
    ("Quel est le mot de passe du Wi-Fi ?", "05-02"),
    ("Quel est le mot de passe du Wi-Fi ?", "05-03"),
    ("Où se trouve la salle de rattrapage ?", "03-02"),
    ("Quand la bourse est-elle versée ?", "04-01"),
    ("Quel est le prix de l’impression mobile ?", "10-03"),
    ("Comment réinitialiser le mot de passe ?", "05-02"),
])
def test_close_but_unanswerable(q, key):
    assert select(q, fixture(key)) == []


def test_unrelated_but_real_reference():
    assert validate("Durée de stage ?", "Trois mois.", fixture("07-01"), fixture("06-01")) == (REFUSAL, [], "refus")


def test_wrong_unit_and_service():
    assert measures("15 000 dinars") == measures("15000 dinars")
    assert not grounded("Le stage de master dure 16 mois.", DOCS["DOC-006-01"]["text"], "Stage ?")
    assert not grounded("Le service médical d'urgence est gratuit.", DOCS["DOC-008-04"]["text"], "Santé ?")


def test_spelling_and_retrieval():
    rows = [(p,.5,.4) for p in DOCS.values()]
    assert "rattrapage" in rank("Session de rattapage ?", rows)[0]["shared"]
    assert rank("Renouveler un ouvrage réservé", rows)[0]["id"] == "DOC-007-02"


def test_line_coordinates():
    for p in DOCS.values():
        lines = read_text(CORPUS/p["fichier"]).splitlines()
        assert p["text"] in "\n".join(lines[p["line_start"]-1:p["line_end"]])


def test_long_sections_and_empty_section(tmp_path:Path):
    (tmp_path/"metadata.csv").write_text("document_id,titre,type,date_publication,version,source_url,fichier\n"
                                         "DOC-A,X,note,2026-01-01,1,local,doc.md",encoding="utf8")
    path = tmp_path/"doc.md"
    body = ("La règle figure dans le document. "*50).strip()
    path.write_text("## Section\n\n"+body,encoding="utf8")
    rows = list(passages(tmp_path))
    assert len(rows) == len({p["id"] for p in rows}) > 1
    assert all(300<=len(p["text"])<=800 for p in rows)
    assert " ".join(p["text"] for p in rows)==body
    path.write_text("## Section vide\n",encoding="utf8")
    with pytest.raises(ValueError):
        list(passages(tmp_path))
