# API, modèles et bibliothèques : licences et coûts (BNF12)

Les coûts indiqués sont ceux de l'offre gratuite utilisée pendant le hackathon. Pour une mise en production, il faut vérifier les tarifs en vigueur sur la page de chaque fournisseur, car ils changent souvent.

## Moteurs d'IA et de voix

| Rôle | API / modèle | Type | Licence | Coût (hackathon) | Remarque |
|---|---|---|---|---|---|
| Rédaction + appel d'outils (1er choix) | Groq : `openai/gpt-oss-120b` | API cloud, modèle ouvert | Modèle Apache-2.0 ; service commercial Groq | Offre gratuite (quota journalier de jetons, atteint pendant les tests) | Offre payante facturée au million de jetons (groq.com/pricing) |
| Rédaction (secours) | Groq : `qwen/qwen3.8-27b`, `openai/gpt-oss-20b` | API cloud | Modèles ouverts ; service commercial | Offre gratuite (quotas par minute) | |
| Rédaction (secours 2) | Google Gemini `gemini-3.5-flash-lite` | API cloud | Commerciale (Google) | Offre gratuite (quota par minute et par jour) | Choisi pour sa latence d'environ 3 à 5 s avec outils |
| Rédaction locale (secours 3) | Ollama + `qwen2.5:7b` (configurable) | Modèle local | Apache-2.0 | Gratuit (serveur AFI : 8 vCPU, 16 Go) | Aucune donnée envoyée à l'extérieur ; plus lent sur processeur |
| Embeddings multilingues | Google `gemini-embedding-001` (768 dimensions) | API cloud | Commerciale | Offre gratuite (indexation par lots avec pauses) | Indexation unique de 456 passages ; une requête par question |
| Reconnaissance vocale (tn, dz, ly) | Groq `whisper-large-v3` | API cloud, modèle ouvert | Modèle Apache-2.0 | Offre gratuite (facturé à l'heure d'audio en payant) | Audio traité en mémoire, jamais conservé (BNF8) |
| Reconnaissance vocale (fr, en, ar, de, tr) | Web Speech API du navigateur | Navigateur | Selon le navigateur | Gratuit | Exige HTTPS ; dépend de Chrome ou Edge |
| Synthèse vocale | gTTS (Google Translate TTS) | Bibliothèque + service web | MIT (bibliothèque) | Gratuit | Pas de voix tunisienne : lecture en arabe, avec un avis affiché (BF8). Remplaçable par Azure `ar-TN-ReemNeural` via `DALILA_TTS_ENGINE` |

## Bibliothèques

| Bibliothèque | Usage | Licence |
|---|---|---|
| FastAPI, Uvicorn, Pydantic | API HTTP | MIT / BSD |
| rdflib | Graphe RDF, SPARQL 1.1, export Turtle / RDF-XML | BSD-3 |
| owlrl | Raisonneur OWL 2 RL (contrôle de cohérence) | W3C Software License |
| numpy | Similarité vectorielle | BSD-3 |
| pypdf | Lecture des PDF (cahiers des charges, sources) | BSD-3 |
| groq, google-generativeai | Clients API | Apache-2.0 |
| marked, DOMPurify (page web, CDN) | Rendu Markdown sécurisé | MIT / Apache-2.0 ou MPL-2.0 |

## Données

| Donnée | Source | Condition |
|---|---|---|
| Zones, lots, commodités, base de connaissances, sources | Export `afi.sql` fourni par l'AFI (copie de démonstration) | Usage limité au hackathon ; non versionné (`data/` ignoré par git) |
| Cahiers des charges des zones (23 PDF) | Drive du hackathon | Idem |
