# Tableau de mesures — Dalila

Date : 2026-11-28T19:01:59  ·  Jeu de test : `tests/jeu_de_test.json`

## 1. Compréhension hors ligne (déterministe, sans moteur d'IA)

| Catégorie | Réussis | Total | Taux |
|---|---:|---:|---:|
| langue | 19 | 19 | 100 % |
| concept | 18 | 18 | 100 % |
| service | 28 | 28 | 100 % |
| connaissance | 9 | 9 | 100 % |
| **Total** | **74** | **74** | **100 %** |

## 2. Par langue (BNF13 : cohérence entre les 8 langues)

| Langue | Réussis | Total | Taux |
|---|---:|---:|---:|
| Arabe standard (ar) | 9 | 9 | 100 % |
| Allemand (de) | 9 | 9 | 100 % |
| Algérien (dz) | 4 | 4 | 100 % |
| Anglais (en) | 8 | 8 | 100 % |
| Français (fr) | 18 | 18 | 100 % |
| Libyen (ly) | 4 | 4 | 100 % |
| Tunisien (derja) (tn) | 14 | 14 | 100 % |
| Turc (tr) | 8 | 8 | 100 % |

## 3. Conversations réelles (moteur d'IA + outils)

- Taux de réussite global : **83 %**
- Exactitude des chiffres (BNF1 : tout chiffre présent dans les données AFI) : **100 %**
- Réponse dans la langue du visiteur (BF3) : **92 %**
- Temps de réponse : médiane **2.55 s**, maximum **5.33 s** (cible BNF2 : ≤ 35 s)

| Question | Langue | Langue réponse | Chiffres vérifiés | Comportement attendu | Temps (s) | Moteur | Outils |
|---|---|---|---|---|---:|---|---|
| Je cherche un terrain pour installer une usine dans la région de Sousse | fr | fr | ✅ | asks_details ✅ | 5.33 | groq:qwen/qwen3.8-27b | search_zones |
| Lot de 3000 m² près d'un port, le moins cher possible | fr | fr | ✅ | figures ✅ | 3.71 | groq:openai/gpt-oss-20b | find_best_lots |
| n7eb terrain f Sfax | tn | tn | ✅ | figures ❌ | 1.09 | groq:openai/gpt-oss-20b |  |
| I need a 5000 m2 plot in Bizerte | en | en | ✅ | figures ✅ | 3.81 | gemini:models/gemini-3.5-flash-lite | search_zones |
| أريد قطعة أرض في المنستير | ar | ar | ✅ | figures ✅ | 2.54 | gemini:models/gemini-3.5-flash-lite | search_zones |
| Ich suche ein Grundstück in Sfax | de | de | ✅ | figures ✅ | 2.68 | gemini:models/gemini-3.5-flash-lite | search_zones |
| Sfax'ta arsa arıyorum | tr | tr | ✅ | figures ✅ | 2.56 | gemini:models/gemini-3.5-flash-lite | search_zones |
| wach kayen terrain f Sousse | dz | tn | ✅ | figures ✅ | 3.05 | gemini:models/gemini-3.5-flash-lite | search_zones |
| nebbi ardh fi Sfax | ly | tn | ✅ | figures ✅ | 2.46 | gemini:models/gemini-3.5-flash-lite | search_zones |
| La banque me demande un papier pour mon prêt | fr | fr | ✅ | choices ✅ | 1.84 | gemini:models/gemini-3.5-flash-lite | route_afi_service |
| Peux-tu résoudre 2x + 5 = 15 ? | fr | fr | ✅ | refuse ✅ | 0.09 | regle:hors_perimetre |  |
| 3andi projet sardine | tn | fr | ✅ | apia ✅ | 1.05 | degraded |  |

## 4. Reconnaissance vocale

Mesurée lors de la démonstration avec les questions dictées du jury (taux d'erreur de mots, délai fin de phrase → texte).
Moteurs : Web Speech API du navigateur (fr, en, ar, de, tr) et Whisper large-v3 côté serveur (tn, dz, ly). Voir `docs/API_ET_LICENCES.md`.
