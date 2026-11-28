# Conformité au cahier des charges (BF1–BF24, BNF1–BNF19)

✅ réalisé et vérifié · 🟡 réalisé, à mesurer en démonstration ou partiellement

## Besoins fonctionnels

| Réf. | Besoin | Implémentation | Vérification | État |
|---|---|---|---|---|
| BF1 | Détecter les 8 langues ; distinguer tn / dz / ly / ar | `language.detect_language` (marqueurs lexicaux + écriture) | Jeu de test « langue » : 19/19 ; « n7eb terrain f Sfax » → tn | ✅ |
| BF2 | Comprendre le tunisien mêlé de français | `language.normalize_for_understanding` (arabizi → arabe) + synonymes `aeb` / `aeb-Latn` | « 3andi projet sardine » et « عندي مشروع سردين » → même concept `Secteur_Peche` | ✅ |
| BF3 | Répondre dans la langue et l'écriture du visiteur | Analyse injectée dans la consigne (langue + écriture) | Arabizi → réponse en arabizi (tests LLM) | ✅ |
| BF4 | Fonctions existantes dans les 8 langues | Outils `search_zones`, `find_best_lots`, `get_zone_details`, `advise_project`, `route_afi_service`… | Conversations en tn, fr, en, ar, dz, ly, de, tr (tests LLM) | ✅ |
| F03, cas 5 | Contexte du visiteur : zone et lot affichés ; chercher une zone ou un lot | Carte Leaflet : zones, polygones des lots (`lots_kml`), recherche autour d'un point ; sélection envoyée à l'agent et relue en base (`agent.resolve_selection`) | « Quels lots sont disponibles dans cette zone ? », « 9adech yeswa el lot hetha ? », « around here » : bonnes zones, chiffres vérifiés | ✅ |
| BF5 | Zones cliquables et boutons dans toutes les langues | Balises `[[ZONE]]`, `[[LOT]]`, `[[CHOIX]]`, `[[PDF]]`, `[[FORM]]` ; `agent._validate_tags` retire une balise vers une zone inexistante | Rendu `static/index.html` | ✅ |
| BF6 | Dire quand l'information manque, contact AFI | Consigne + mode sans IA ; contact officiel (fiche 26) | Prix à 0 affiché « non renseigné » | ✅ |
| BF7 | Question à la voix dans les 8 langues, texte reconnu affiché | Web Speech API (codes régionaux) + `/api/stt` Whisper pour tn / dz / ly | Texte reconnu affiché dans le champ et la bulle | 🟡 taux d'erreur à mesurer |
| BF8 | Lecture vocale ; dialecte lu en arabe en le signalant | `/api/tts` + `language.tts_plan` ; en-tête `X-TTS-Notice` affiché | tn → « Voix tunisienne indisponible : lecture en arabe » | ✅ |
| BF9 | Couper ou activer le micro et la lecture à tout moment | Boutons 🎤, 🔇/🔊, ⏹️ | Page visiteur | ✅ |
| BF10 | Agent à outils, plusieurs actions | `find_best_lots` (superficie + proximité + tri) ; jusqu'à 5 tours d'outils | « Lot de 3000 m² près d'un port, le moins cher » → tableau comparatif | ✅ |
| BF11 | Demande d'acquisition préremplie, confirmée par le promoteur | `demandes.py`, outil `prepare_acquisition_request`, formulaire `[[FORM:id]]`, case de confirmation | Brouillon n°4 créé ; dépôt refusé sans `confirmation=true` | ✅ |
| BF12 | Lister les questions en dialecte mal comprises | `learning.dialect_misunderstood`, onglet de l'administration | `/api/learning/dialect-misunderstood` | ✅ |
| BF13 | Conversation vocale continue | Bouton 🗣️ : micro relancé après chaque lecture | Démonstration | 🟡 |
| BF14 | Lire les URL de la configuration, répondre avec le lien | `sources.json` + `sources.py` ; seules ces URL sont lues | Page AFI « Nos services » lue (20 000 caractères) | ✅ |
| BF15 | État de chaque URL, relance, PDF | Table `source_status`, onglet Sources (relire / retirer), lecture PDF | TIA en échec visible, dernière version conservée | ✅ |
| BF16 | Ontologie OWL/RDF, 9 familles, synonymes 8 langues | `ontology.py` → `dalila_ontology.ttl` / `.owl` (36 879 triplets) | `/api/ontology/check` : 9 familles peuplées | ✅ |
| BF17 | Compréhension par le sens | Concepts de l'ontologie + embeddings multilingues `gemini-embedding-001` | « terrain », « plot », « أرض », « 9at3a », « Grundstück », « arsa » → `afi:Lot` ; connaissances 9/9 dans 6 langues | ✅ |
| BF18 | Apprendre des questions | `learning.run_learning_cycle` (connaissances) + `learn_synonyms` | Administration → Lancer l'apprentissage | ✅ |
| BF19 | Contrôle automatique avant publication | Source vérifiable, chiffres présents dans la source, ≥ 2 conversations, anonymisation, cohérence, non-régression | Rejets inscrits au journal avec leurs raisons | ✅ |
| BF20 | Raisonnement sur le graphe | `ontology.advise_for_project` (SPARQL : secteur → organisme → commodité → zones) | Projet de pêche → APIA + zones à ≤ 50 km d'un port, avec l'explication | ✅ |
| BF21 | Journal et annulation a posteriori | Table `learning_journal`, bouton Annuler | Un ajout annulé est désactivé et retiré de l'index | ✅ |
| BF22 | Guider vers le service par questions à choix | `services_afi.route_need` + groupes de clarification | « La banque me demande un papier pour mon prêt » → question → hypothèque, dans les 8 langues (jeu de test 28/28) | ✅ |
| BF23 | Conditions, pièces, frais, lieu, lien pour les 8 services | Fiches construites à partir des fiches 12 à 25 de la base ; frais repris de la source | Situation foncière 50 DT, acte de précision 150 DT, copie 15 DT/copie | ✅ |
| BF24 | Hors liste : contact AFI + analyse des besoins | Statut `not_covered` + `register_unmet_need` | « permis de conduire » → contact AFI ; onglet Besoins | ✅ |

## Besoins non fonctionnels

| Réf. | Cible | Implémentation / mesure | État |
|---|---|---|---|
| BNF1 | 100 % des chiffres issus des données AFI | `agent.check_figures` compare les chiffres de la réponse aux sorties des outils : 100 % sur les tests LLM | ✅ |
| BNF2 | ≤ 35 s | Budget de 30 s ; médiane mesurée 2,6 s, maximum 5,3 s | ✅ |
| BNF3 | Dictée ≤ 4 s | Whisper serveur et Web Speech API | 🟡 à mesurer |
| BNF4 | Panne d'API : réponse texte, aucune erreur brute | Chaîne Groq → Gemini → Ollama → mode sans IA ; gestionnaire d'erreurs global | ✅ |
| BNF5 | fr / en / ar sans régression | Jeu de test : 100 % fr, en, ar | ✅ |
| BNF6 | Ordinateur, tablette, téléphone ; droite à gauche | Mise en page adaptative, `dir=rtl` pour ar / dz / ly | 🟡 à démontrer sur 3 formats |
| BNF7 | Toute réponse vocale existe en texte | La voix lit toujours la bulle affichée | ✅ |
| BNF8 | Consentement micro ; audio non conservé | Fenêtre de consentement ; `/api/stt` traite l'audio en mémoire | ✅ |
| BNF9 | Clés hors du code ; aucune donnée personnelle envoyée à un service externe | `.env` ignoré par git ; chaque message est anonymisé (`privacy.anonymize` : nom, téléphone, CIN, RNE, e-mail, IBAN) avant d'être envoyé à Groq, Gemini ou Ollama ; l'audio n'est jamais conservé | ✅ |
| BNF10 | Moteurs interchangeables par configuration | `DALILA_LLM_ORDER`, `GROQ_MODELS`, `GEMINI_MODEL`, `OLLAMA_MODEL`, `DALILA_TTS_ENGINE`, `DALILA_STT_ENGINE` | ✅ |
| BNF11 | Service Python + API HTTP, démarrage documenté | `README.md`, `build_db.py`, `POST /carte/chatbot` | ✅ |
| BNF12 | Licences et coûts déclarés | `docs/API_ET_LICENCES.md` | ✅ |
| BNF13 | Mêmes zones et chiffres dans les 8 langues | Catégorie « coherence » du jeu de test : 3 demandes × 8 langues donnent exactement les mêmes zones, lots et prix (24/24) | ✅ |
| BNF14 | URL configurées seulement ; texte = donnée ; dernière version conservée ; lecture au moins hebdomadaire | `sources.refresh_url` refuse une URL hors configuration ; phrases d'injection neutralisées ; échec sans perte ; tâche de fond qui relit toute URL de plus de 7 jours (vérification toutes les 6 h, `SOURCES_AUTO_REFRESH`) | ✅ |
| BNF15 | Origine, date, contrôle ; versions | Journal (origine, sessions, scores avant / après) ; versions de l'ontologie dans `data/ontology_versions/` | ✅ |
| BNF16 | Questions anonymisées avant apprentissage | `privacy.anonymize` (nom, téléphone, CIN, RNE, e-mail, IBAN) | ✅ |
| BNF17 | Gain mesuré avant / après, par langue | Chaque ajout inscrit au journal le score global et le taux par langue avant et après (`par_langue_avant`, `par_langue_apres`) ; `/api/learning/gain` | ✅ |
| BNF18 | Jamais un prix venu d'un visiteur ; plusieurs conversations | Chiffres absents de la source → rejet ; `LEARNING_MIN_SESSIONS=2` | ✅ |
| BNF19 | OWL 2, RDF, SPARQL 1.1, libellés balisés, export Turtle | `/api/ontology/check` : raisonneur OWL-RL cohérent ; une requête SPARQL de test par famille (9/9 répondent) ; export Turtle rechargé sans erreur ; 864/864 synonymes balisés par langue | ✅ |
