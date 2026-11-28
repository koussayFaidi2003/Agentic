# Limites connues et travail restant avant la mise en production

**Quotas des API gratuites.** Pendant les tests, Groq a atteint son quota journalier et Gemini son quota par minute. Dalila a continué à répondre grâce à la chaîne de secours (Groq, puis Gemini, puis Ollama, puis le mode sans IA). En production, il faut une offre payante, ou bien Ollama sur le serveur AFI comme moteur principal pour les données sensibles.

**Voix tunisienne.** gTTS n'a pas de voix `ar-TN`. Les dialectes sont lus en arabe standard, avec un avis affiché (BF8). Il faut évaluer à l'écoute Azure `ar-TN-ReemNeural` ou les modèles ouverts `silma-tts-derja` et `tunisian-xtts-v1`, puis les brancher via `DALILA_TTS_ENGINE`.

**Reconnaissance vocale des dialectes.** Whisper large-v3 générique n'est pas affiné pour le tunisien : le cahier des charges signale jusqu'à 79 % d'erreurs de mots pour un Whisper non affiné. Il faut mesurer le taux d'erreur sur les questions dictées du jury, puis tester `whisper-tn-ct2` (Apache-2.0, exécutable sur le serveur AFI).

**Détection des dialectes.** Elle repose sur des marqueurs lexicaux. Elle est fiable sur le jeu de test (19/19), mais une phrase courte et neutre (« terrain Sfax ») reste ambiguë et reçoit la langue choisie dans l'interface. Il faut entraîner un classifieur (TunBERT, corpus TUNIZI / TArC) sur des questions réelles anonymisées.

**Apprentissage.** Il faut au moins deux conversations distinctes avant tout ajout. Au démarrage, avec peu de trafic, l'apprentissage sera donc rare : c'est voulu, pour éviter qu'un seul visiteur influence Dalila (BNF18). Le rattachement d'un nouveau synonyme à un concept utilise le moteur d'IA, puis est contrôlé ; il faudra ajouter une validation par similarité d'embeddings.

**Contrôle des chiffres.** Les chiffres de chaque réponse sont comparés aux données renvoyées par les outils. Un écart est journalisé (`chiffres_non_verifies`) mais la réponse n'est pas bloquée. En production, il faudrait régénérer la réponse ou retirer la phrase concernée.

**Sources.** Certaines pages sont rendues par JavaScript (TIA) ou protégées par un captcha (sites AFI, INS, ministères). L'échec est visible dans l'administration et la dernière version reste utilisée. Il faudrait un lecteur avec navigateur sans interface (Playwright) pour ces pages.

**Données.** La base de démonstration contient des lots dont le prix vaut 0 : il est affiché « non renseigné » et n'est jamais estimé. Les frais d'acquisition (rédaction du contrat, délimitation) ne sont pas publiés dans les fiches. Il faut les obtenir auprès de l'AFI.

**Intégration.** Le service Python expose déjà `POST /carte/chatbot` au format de l'application. Il reste à :

- brancher la base MariaDB de production à la place de la copie SQLite (couche `database.py`) ;
- relier les comptes promoteurs (suivi des demandes, mémoire) à l'authentification Laravel ;
- servir le micro en HTTPS.

**Sécurité.** L'administration est protégée par un jeton unique. En production, il faut l'authentification et les rôles Laravel (agent AFI, administrateur), une limitation du débit par IP, et une revue des en-têtes CORS.
