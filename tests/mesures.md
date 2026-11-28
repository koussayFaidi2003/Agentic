# Tableau de mesures — Dalila

Date : 2026-11-28T19:53:48  ·  Jeu de test : `tests/jeu_de_test.json`

## 1. Compréhension hors ligne (déterministe, sans moteur d'IA)

| Catégorie | Réussis | Total | Taux |
|---|---:|---:|---:|
| langue | 19 | 19 | 100 % |
| concept | 18 | 18 | 100 % |
| service | 28 | 28 | 100 % |
| connaissance | 6 | 9 | 67 % |
| **Total** | **71** | **74** | **96 %** |

## 2. Par langue (BNF13 : cohérence entre les 8 langues)

| Langue | Réussis | Total | Taux |
|---|---:|---:|---:|
| Arabe standard (ar) | 8 | 9 | 89 % |
| Allemand (de) | 9 | 9 | 100 % |
| Algérien (dz) | 4 | 4 | 100 % |
| Anglais (en) | 8 | 8 | 100 % |
| Français (fr) | 18 | 18 | 100 % |
| Libyen (ly) | 4 | 4 | 100 % |
| Tunisien (derja) (tn) | 13 | 14 | 93 % |
| Turc (tr) | 7 | 8 | 88 % |

### Échecs

- [connaissance/tn] « قداش تكلف شهادة الوضعية العقارية » → obtenu : [26, 92, 22]
- [connaissance/ar] « ما هي الوثائق المطلوبة للمشاركة في البتة؟ » → obtenu : [18, 92, 19]
- [connaissance/tr] « Tapu durum belgesi ne kadar? » → obtenu : [26, 58, 19]

## 3. Conversations réelles (moteur d'IA + outils)

- Taux de réussite global : **100 %**
- Exactitude des chiffres (BNF1 : tout chiffre présent dans les données AFI) : **100 %**
- Réponse dans la langue du visiteur (BF3) : **100 %**
- Temps de réponse : médiane **3.46 s**, maximum **5.55 s** (cible BNF2 : ≤ 35 s)

| Question | Langue | Langue réponse | Chiffres vérifiés | Comportement attendu | Temps (s) | Moteur | Outils |
|---|---|---|---|---|---:|---|---|
| Je cherche un terrain pour installer une usine dans la région de Sousse | fr | fr | ✅ | asks_details ✅ | 4.58 | groq:openai/gpt-oss-20b | find_best_lots |
| Lot de 3000 m² près d'un port, le moins cher possible | fr | fr | ✅ | figures ✅ | 3.9 | gemini:models/gemini-3.5-flash-lite | find_best_lots |
| n7eb terrain f Sfax | tn | tn | ✅ | figures ✅ | 3.47 | gemini:models/gemini-3.5-flash-lite | search_zones |
| I need a 5000 m2 plot in Bizerte | en | en | ✅ | figures ✅ | 2.67 | gemini:models/gemini-3.5-flash-lite | find_best_lots |
| أريد قطعة أرض في المنستير | ar | ar | ✅ | figures ✅ | 2.89 | gemini:models/gemini-3.5-flash-lite | search_zones |
| Ich suche ein Grundstück in Sfax | de | de | ✅ | figures ✅ | 3.17 | gemini:models/gemini-3.5-flash-lite | search_zones |
| Sfax'ta arsa arıyorum | tr | tr | ✅ | figures ✅ | 3.45 | gemini:models/gemini-3.5-flash-lite | search_zones |
| wach kayen terrain f Sousse | dz | tn | ✅ | figures ✅ | 3.38 | gemini:models/gemini-3.5-flash-lite | search_zones |
| nebbi ardh fi Sfax | ly | tn | ✅ | figures ✅ | 3.59 | gemini:models/gemini-3.5-flash-lite | search_zones |
| La banque me demande un papier pour mon prêt | fr | fr | ✅ | choices ✅ | 5.55 | degraded |  |
| Peux-tu résoudre 2x + 5 = 15 ? | fr | fr | ✅ | refuse ✅ | 0.06 | regle:hors_perimetre |  |
| 3andi projet sardine | tn | tn | ✅ | apia ✅ | 3.81 | gemini:models/gemini-3.5-flash-lite | advise_project |

## 4. Reconnaissance vocale

Mesurée lors de la démonstration avec les questions dictées du jury (taux d'erreur de mots, délai fin de phrase → texte).
Moteurs : Web Speech API du navigateur (fr, en, ar, de, tr) et Whisper large-v3 côté serveur (tn, dz, ly). Voir `docs/API_ET_LICENCES.md`.
