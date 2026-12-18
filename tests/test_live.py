"""Essais complémentaires, indépendants du CSV, avec les modèles réellement installés."""
import os

import pytest

from app.index import ready, build
from app.rag import answer, REFUSAL

pytestmark = pytest.mark.skipif(os.getenv("RAG_LIVE") != "1", reason="Ollama facultatif")


@pytest.mark.parametrize("question,doc,fragment", [
    ("Quel est le tarif du repas ?", "DOC-008", "20"),
    ("Quelle est la date limite de dépôt du rapport de stage ?", "DOC-006", "15"),
    ("Quels sont les frais d'inscription ?", None, None),
    ("Quel est le montant de la bourse sociale ?", None, None),
    ("Quelle est la capitale de la France ?", None, None),
    ("Puis-je effectuer un stage de master de 12 semaines ?", "DOC-006", "16 semaines"),
    ("Quel est le mot de passe du réseau Wi-Fi ?", None, None),
    ("Quand la bourse est-elle versée ?", None, None),
    ("Quelle est la politique de l’université sur les fusées étudiantes ?", None, None),
    ("La BU sera-t-elle ouverte le 03/10/2026 ?", "DOC-010", "fermée"),
    ("Comment renouveler un livre déjà réservé ?", "DOC-007", "réservé"),
    ("Quelles sont les conditions de rattapage ?", "DOC-003|DOC-001", "10"),
])
def test_real_pipeline(question, doc, fragment):
    if not ready():
        build()
    response = answer(question)
    if doc:
        assert set(doc.split("|")) & {p["document_id"] for p in response["sources"]}
        assert fragment in response["answer"]
    else:
        assert response["answer"] == REFUSAL
        assert response["sources"] == []
