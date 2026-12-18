# Campus X — Assistant documentaire RAG

Application locale en français pour les dix documents de l’université fictive X. La question, les extraits et la réponse restent sur la machine. Le modèle sans corpus est isolé dans la fonction de comparaison.

## Lancer sur ce PC

1. Ouvrir Ollama. Dans PowerShell, `ollama list` doit afficher `qwen3:1.7b` et `embeddinggemma:latest`.
2. Double-cliquer sur **lancer.bat** dans RCR. Laisser la console ouverte pendant l’utilisation. Le navigateur ouvre [Campus X](http://127.0.0.1:8765/).
3. Choisir une suggestion ou saisir une question, puis appuyer sur Entrée. Les numéros dans la réponse ouvrent les citations. **Lire dans le document** affiche la section dans son contexte. Les lignes correspondent au fichier Markdown d’origine. Le détail de la recherche explique les trois composantes du score. Le bouton de comparaison appelle Qwen3 sans documents sur la même question.
4. Arrêter le serveur avec Ctrl+C dans la console. Les dix dernières questions restent en mémoire dans l’onglet jusqu’à son rechargement ou à l’effacement de l’historique. Le bouton **Exporter la réponse** enregistre volontairement une copie texte avec les sources.

Si le navigateur ne s’ouvre pas, exécuter cette commande depuis RCR puis ouvrir l’adresse indiquée dans la console.

```powershell
.\.venv\Scripts\python.exe -m app.server
```

L’index local existe déjà sur le poste de développement. Après copie du dépôt, la première question le reconstruit si nécessaire. Pour lancer cette étape à l’avance, exécuter `.\.venv\Scripts\python.exe -m app.index`.

## Installer dans un autre dossier

Environnement testé sous Windows x64 avec Python 3.13.3 et Ollama. Dans une copie propre du dépôt, utiliser PowerShell. Les commandes de téléchargement des modèles sont inutiles si ceux-ci figurent déjà dans `ollama list`.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
ollama pull embeddinggemma
ollama pull qwen3:1.7b
.\.venv\Scripts\python.exe -m app.index
.\lancer.bat
```

Pour l’utilisation seule, `requirements.txt` suffit. L’extension SQLite nécessite un Python prenant en charge le chargement d’extensions. Aucun compte cloud, serveur vectoriel séparé ou outil de compilation JavaScript n’est nécessaire.

## Suivre une question dans le code

| Étape | Fonctionnement |
|---|---|
| Lecture · `app/corpus.py` | Lecture de `metadata.csv` et des Markdown UTF-16 dans `corpus (1) (1)`. Chaque titre de niveau 2 donne une section citable. Une fenêtre de sections voisines préserve le contexte sans couper les règles. Les 39 fenêtres du corpus mesurent de 303 à 461 caractères. |
| Encodage · `app/models.py` | Appels HTTP directs à Ollama sur 127.0.0.1, port 11434. EmbeddingGemma représente chaque section et sa fenêtre par deux vecteurs de 768 composantes. |
| Index · `app/index.py` | SQLite et sqlite-vec stockent les vecteurs, le texte et les métadonnées de provenance dans `data/campus.sqlite3`. Les entrées identiques réutilisent le même vecteur (65 vecteurs distincts pour les 78 entrées). L’écriture est transactionnelle. L’option `--force` désactive cette réutilisation. Avec 39 sections, une recherche exacte par cosinus reste simple et évite un service supplémentaire. L’empreinte SHA-256 détecte les changements de corpus. |
| Classement · `app/search.py` | Le score additionne 67 % de similarité avec la section, 13 % avec la fenêtre et 20 % de couverture lexicale pondérée par la rareté. Les synonymes courants et les accents sont normalisés. Une faute sur un terme d’au moins sept lettres est rapprochée du vocabulaire si un seul candidat dépasse le seuil de 0,87. |
| Sélection · `app/policy.py` | Refus sous 0,42 de score global ou 0,35 de similarité de section. Jusqu’à quatre passages proches sont retenus, puis certaines sections complémentaires peuvent être ajoutées, dans une limite de cinq. Une demande composite sur les critères et pièces d’une bourse peut être retenue dès 0,34 de similarité si le thème concorde. Les notes de fermeture sont comparées à la date visée. Les règles sur les attributs manquants distinguent un seuil de revenu d’un montant de bourse. |
| Génération et contrôle · `app/rag.py`, `app/evidence.py` | Qwen3 reçoit les extraits numérotés et produit du JSON. Le code vérifie les références, les chiffres et la proximité du vocabulaire. Les unités, formations, limites et exceptions font l’objet de contrôles complémentaires. Le mode **extraits** privilégie les formulations du corpus et peut ajouter une conclusion déterministe. Les renvois identifient le passage exact quand il est reconnu, sinon le groupe de sources de la synthèse. En cas de refus, aucune source fictive n’est attribuée. |
| Interface · `app/server.py` et `web/` | Serveur Python limité à la boucle locale. L’onglet Corpus filtre les sections. L’onglet Comparaison présente les essais enregistrés, y compris les réponses non vérifiées du modèle seul. |

Exemple à défendre à l’oral — Pour le samedi 3 octobre 2026, la règle habituelle de la bibliothèque indique une ouverture de 9 h à 17 h. La note de service annonce une fermeture pour travaux ce jour-là. Le système présente les deux passages et donne priorité à la note datée. Le lecteur peut vérifier le fichier, la section, la version et l’extrait exact.

## Reproduire les essais

Depuis RCR, avec Ollama disponible pour les deux dernières commandes Python, lancer les étapes l’une après l’autre.

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_pipeline.py tests/test_evidence.py tests/test_server.py
.\.venv\Scripts\python.exe -m app.evaluate
$env:RAG_LIVE = "1"
.\.venv\Scripts\python.exe -m pytest -q tests/test_live.py
Remove-Item Env:RAG_LIVE
```

La première commande vérifie notamment la provenance, le décodage du CSV, la recherche SQLite avec des vecteurs simulés et les contrôles de réponse. Les 12 tests en direct incluent des formulations différentes, des nombres, une faute de frappe et des questions proches du corpus auxquelles il faut refuser de répondre. Ils restent désactivés tant que `RAG_LIVE` ne vaut pas `1`.

L’évaluation traite les lignes CSV parfois entourées de guillemets supplémentaires et conserve le point-virgule interne de Q06. Elle sépare la recherche et la génération pour réduire les chargements en mémoire. Elle compare Qwen3 seul et le système RAG avec les mêmes questions, le même modèle et une température nulle. Les consignes diffèrent pour imposer les sources côté RAG. Le moteur de réponse ne consulte jamais le corrigé. L’option `--reuse-baseline` réemploie le témoin local si les questions sont identiques.

Les réponses et les identifiants de passage sont enregistrés dans [evaluation/resultats.json](evaluation/resultats.json). Le document attendu apparaît parmi les trois premiers passages pour 14 questions sur 14 documentées. Il est cité dans les 14 réponses. La seule question hors sujet est refusée. Ces mesures portent sur les documents et les refus. Elles ne mesurent ni la justesse de chaque phrase ni la pertinence de toutes les citations supplémentaires.

La grille de lecture de [app/rubric.py](app/rubric.py) est séparée du moteur. Elle exige des sections précises, dont trois pour l’inscription tardive et deux pour la fermeture de la bibliothèque. Elle vérifie aussi 28 indices textuels sur les 15 réponses de chaque système. Sur la dernière exécution, 28 indices sur 28 sont présents avec le RAG et 5 sur 28 avec le modèle seul. La présence de « 30 septembre » ne garantit pas que la date est bien interprétée. Une formulation équivalente peut ne pas être reconnue. Cette comparaison est descriptive et ne constitue pas une note académique. Les temps enregistrés incluent éventuellement le chargement des modèles et ne sont pas un banc d’essai de vitesse.

Pour contrôler la qualité, lire côte à côte la réponse, le corrigé et les extraits. En Q13, Qwen3 seul propose décembre et le RAG retrouve février. En Q05, le texte nomme le réseau « Université-X », alors que la question mentionne « X-Campus ». En Q09, le document parle de revenu mensuel et exige une attestation de travail. La question mentionne le revenu familial et le corrigé un contrat. Le texte source fait foi.

## Limites et dépannage

- Les seuils et les règles métier ont été ajustés en examinant le corpus et les essais fournis. Le résultat sur quinze questions ne prédit pas la précision sur de nouvelles formulations. Une paraphrase peut être refusée et une synthèse peut mal interpréter un extrait. Vérifier les citations avant de prendre une décision.
- Les sections longues sont segmentées en priorité en fin de phrase, avec une limite de 800 caractères par extrait. Pour un corpus différent, vérifier les titres de sections et les seuils de sélection. Après changement du modèle d’embedding sous la même étiquette, forcer `python -m app.index --force` avec l’interpréteur de l’environnement.
- Pour 8 Go de RAM, le serveur sérialise les demandes et libère par défaut chaque modèle après l’appel. Prévoir plusieurs dizaines de secondes à froid. Fermer les applications lourdes si nécessaire. Sur un PC disposant de plus de mémoire, définir `$env:RAG_KEEP_ALIVE = "2m"` avant le démarrage pour conserver les modèles chargés.
- Si Ollama est inaccessible, démarrer l’application Ollama ou exécuter `ollama serve` dans une autre console si aucun service ne tourne. Une panne technique est signalée séparément d’un refus documentaire.
- Si le port 8765 est occupé, la nouvelle instance choisit un port libre et affiche son adresse. Pour imposer un port de départ, utiliser `python -m app.server --port 8766 --open` dans l’environnement virtuel. Le serveur est destiné à un usage individuel et local.
