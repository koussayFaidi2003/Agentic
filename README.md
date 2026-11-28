# Dalila — Agent IA de l'Agence Foncière Industrielle (AFI)

Agent IA au service des investisseurs : il comprend et répond dans **8 langues** (tunisien en lettres arabes ou en arabizi, français, anglais, arabe standard, algérien, libyen, allemand, turc), à l'écrit comme à la voix. Il trouve et compare des lots, oriente vers le bon **service de l'AFI** et prépare une demande d'acquisition. Il apprend seul des questions, sous contrôle automatique.

Tout chiffre, prix ou disponibilité vient des données de l'AFI. Le modèle d'IA reformule ces données, il ne les invente pas.

## Démarrage rapide

```bash
pip install -r requirements.txt
cp .env.example .env            # renseigner GROQ_API_KEY, GEMINI_API_KEY, ADMIN_TOKEN
# copier l'export MariaDB de l'AFI dans data/afi.sql (et les cahiers des charges PDF dans data/cahier_charges/)
python build_db.py              # base SQLite, ontologie OWL, index sémantique, sources, jeu de test
python -m uvicorn main:app --host 0.0.0.0 --port 8000
```

- Visiteur : http://localhost:8000
- Espace agent AFI : http://localhost:8000/admin (jeton `ADMIN_TOKEN`)
- Documentation de l'API : http://localhost:8000/docs
- Tableau de mesures : `python tests/run_tests.py --llm` (serveur lancé), résultat dans `tests/mesures.md`

Le micro du navigateur exige HTTPS en production. En local, `localhost` est accepté.

## Carte interactive

La page visiteur affiche une carte (Leaflet + OpenStreetMap) des 50 zones publiques de l'AFI (`zone_show = 1` ; `MAP_SHOW_HIDDEN_ZONES=1` pour toutes) :

- **clic sur une zone** : les vrais contours des lots (`lots_kml`) sont dessinés (vert = disponible, gris = occupé) avec la liste des lots disponibles, le prix, les proximités et le cahier des charges ;
- **clic sur un lot** : superficie, prix au m² et coût indicatif (prix × superficie), lus dans la base ;
- **clic n'importe où** : zones avec lots disponibles dans un rayon choisi (10 à 50 km), triées par distance ;
- **questionner Dalila** : la sélection est envoyée avec chaque message. « cette zone », « ce lot », « ici » sont compris, et le serveur relit zone, lot et distances dans la base AFI (aucun chiffre venu de la page) ;
- **lien direct** : `/?zone=930301&lot=4935` ouvre une zone et un lot.

API : `GET /api/map/zones`, `GET /api/map/zones/{code}/lots`, `GET /api/map/near?lat=&lng=&radius_km=`.

## Intégration avec l'application Laravel

Dalila est un service Python séparé qui expose une API HTTP, comme l'autorise la section VI.1 du cahier des charges. L'application Laravel appelle :

```
POST /carte/chatbot
{ "message": "...", "history": [{"role":"user","content":"..."}], "lang": "tn", "contexte": {"zone_affichee": {...}}, "session_id": "..." }
-> { "message": "... [[ZONE:id:nom]] [[LOT:id:nom]] [[CHOIX:texte]] [[PDF:url:libellé]] [[FORM:id]]", "log_id": 12, "source": "outils", "action": {"open_zone": 930919}, "lang": "tn", "voice_code": "ar-TN" }
```

## Architecture (section VI.3)

| Module du cahier des charges | Fichiers |
|---|---|
| Communication | `main.py` (FastAPI), `static/index.html` |
| Langue | `language.py` : détection des 8 langues, distinction tunisien / algérien / libyen / arabe standard, arabizi vers lettres arabes |
| Voix | `/api/tts` (gTTS, voix arabe signalée pour les dialectes), `/api/stt` (Whisper serveur), Web Speech API côté page |
| Sémantique | `ontology.py` (OWL 2 / RDF, SPARQL, raisonneur OWL-RL), `lexicon.py` (synonymes balisés par langue), `semantic_search.py` (embeddings multilingues + lexical + concepts) |
| Traitement | `database.py` (zones, lots, proximités, comparaison), `services_afi.py` (8 services), `demandes.py` (demande d'acquisition) |
| Agent à outils | `agent.py` : Groq, puis Gemini, puis Ollama local, puis mode sans IA ; contrôle des balises et des chiffres |
| Sources | `sources.py` + `sources.json` (URL configurées, PDF, état, relance, anti-injection) |
| Apprentissage | `learning.py` (repérage, regroupement, contrôle, publication, journal, annulation), `privacy.py` (anonymisation), `evaluation.py` (non-régression) |
| Administration | `static/admin.html` + routes `/api/learning/*`, `/api/sources*`, `/api/ontology/*`, `/api/besoins` |

Ajouter une langue, une source ou un outil se fait sans réécrire le reste :

- **une langue :** une entrée dans `language.MARKERS` et `lexicon.py` ;
- **une source :** une ligne dans `sources.json` ou un ajout depuis l'administration ;
- **un outil :** une fonction et son schéma dans `agent.TOOLS_SCHEMA`.

## Documents

- `docs/CONFORMITE.md` : correspondance de chaque besoin BF1–BF24 et BNF1–BNF19 avec l'implémentation et la façon de le vérifier
- `docs/API_ET_LICENCES.md` : API et modèles utilisés, licence et coût (BNF12)
- `docs/LIMITES.md` : limites connues et travail restant avant la mise en production (livrable 5)
- `tests/jeu_de_test.json`, `tests/mesures.md` : jeu de test et tableau de mesures (livrable 3)
