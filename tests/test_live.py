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
])
def test_real_pipeline(question, doc, fragment):
    if not ready():
        build()
    response = answer(question)
    if doc:
        assert doc in {p["document_id"] for p in response["sources"]}
        assert fragment in response["answer"]
    else:
        assert response["answer"] == REFUSAL
        assert response["sources"] == []
