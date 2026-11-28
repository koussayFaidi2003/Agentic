"""
services_afi.py — Couverture structurée des 8 Services de l'AFI (BF22),
Q&R guidées (BF23) et enregistrement des besoins non couverts dans chatbot_besoins (BF24).
"""
from __future__ import annotations

import json
import re
from typing import Any, Optional

import database as db

AFI_SERVICES: list[dict[str, Any]] = [
    {
        "id": "acquisition_lot",
        "titre_fr": "Acquisition d'un lot industriel",
        "titre_ar": "اقتناء مقسم صناعي",
        "keywords": ["acquisition", "acheter", "achat", "lot", "affectation", "اقتناء", "شراء", "مقسم"],
        "conditions": [
            "Être porteur d'un projet industriel ou de services liés à l'industrie.",
            "Respecter les activités autorisées par le cahier des charges de la zone choisie.",
            "Justifier de la capacité financière et technique de réalisation du projet.",
        ],
        "pieces": [
            "Formulaire officiel de demande d'affectation (rempli et signé).",
            "Copie de la CIN ou passeport du promoteur / représentant légal.",
            "Registre National des Entreprises (RNE) / statuts de la société (si constituée).",
            "Étude de faisabilité technique et financière (besoins en eau, énergie, assainissement).",
            "Attestation de capacité financière (relevés bancaires ou accord bancaire).",
            "Attestation de dépôt de déclaration d'investissement (APII / APIA / TIA selon secteur).",
        ],
        "frais": "Prix du m² selon la zone (ex: 32 à 120 DT/m²) déduction faite de la prime APII en zone de développement régional + frais d'enregistrement.",
        "lieu_depot": "Siège de l'AFI (9-13 Avenue Chott Meriem, Montplaisir, Belvédère 1002 Tunis) ou direction régionale / portail AFI.",
        "delai": "4 mois après réception de la lettre d'affectation en zone de développement régional pour compléter le dossier, payer et procéder au piquetage.",
        "source": "https://www.afi.nat.tn/",
        "next_choices": [
            "Voir les zones disponibles",
            "Estimer les aides APII",
            "Contacter un conseiller AFI",
        ],
    },
    {
        "id": "vente_encheres",
        "titre_fr": "Vente aux enchères publiques",
        "titre_ar": "البيع بالمزاد العلني",
        "keywords": ["enchère", "enchères", "adjudication", "مزايدة", "مزاد"],
        "conditions": [
            "Ouvert aux investisseurs remplissant les conditions du cahier des charges de l'appel aux enchères.",
            "Dépôt d'une caution provisoire avant la séance d'adjudication.",
        ],
        "pieces": [
            "Cahier des charges retiré et signé.",
            "Reçu de versement de la caution provisoire.",
            "Copie CIN / RNE et justificatif d'activité industrielle.",
            "Offre financière sous pli fermé selon l'avis d'appel aux enchères.",
        ],
        "frais": "Caution provisoire fixée dans l'avis + montant d'adjudication final + frais de contrat et d'enregistrement.",
        "lieu_depot": "Bureau d'ordre central de l'AFI (Tunis) ou lieu indiqué sur l'avis officiel.",
        "delai": "Selon le calendrier de chaque avis d'appel aux enchères publié par l'AFI.",
        "source": "https://www.afi.nat.tn/",
        "next_choices": [
            "Voir les zones disponibles",
            "Acquisition d'un lot industriel",
        ],
    },
    {
        "id": "situation_fonciere",
        "titre_fr": "Attestation de situation foncière",
        "titre_ar": "شهادة في الوضعية العقارية",
        "keywords": ["situation foncière", "attestation foncière", "وضعية عقارية"],
        "conditions": [
            "Être propriétaire ou acquéreur d'un lot relevant d'une zone industrielle AFI.",
            "Être à jour de ses obligations financières et contractuelles envers l'AFI.",
        ],
        "pieces": [
            "Demande écrite précisant la référence du lot et la zone industrielle.",
            "Copie du contrat de cession ou lettre d'affectation.",
            "Copie CIN / RNE du demandeur.",
        ],
        "frais": "Frais administratifs selon barème AFI en vigueur (renseignement auprès du guichet AFI).",
        "lieu_depot": "Service juridique / foncier au siège de l'AFI ou direction régionale.",
        "delai": "Traitement administratif après vérification du dossier du lot.",
        "source": "https://www.afi.nat.tn/",
        "next_choices": [
            "Attestation d'inscription d'hypothèque",
            "Attestation de mainlevée",
            "Contacter un conseiller AFI",
        ],
    },
    {
        "id": "inscription_hypotheque",
        "titre_fr": "Attestation d'inscription d'hypothèque",
        "titre_ar": "شهادة ترسيم رهن عقاري",
        "keywords": ["hypothèque", "inscription", "crédit bancaire", "رهن", "ترسيم"],
        "conditions": [
            "Promoteur ayant contracté un financement bancaire garanti par le lot industriel.",
            "Accord préalable ou vérification de la situation du lot auprès de l'AFI.",
        ],
        "pieces": [
            "Demande écrite de l'investisseur ou de la banque.",
            "Copie du contrat de prêt / acte d'hypothèque.",
            "Copie du contrat de cession AFI et attestation de paiement.",
        ],
        "frais": "Selon barème AFI et droits de conservation foncière.",
        "lieu_depot": "Service juridique de l'AFI (Tunis).",
        "delai": "Après validation de la conformité contractuelle du lot.",
        "source": "https://www.afi.nat.tn/",
        "next_choices": [
            "Attestation de mainlevée",
            "Attestation de situation foncière",
        ],
    },
    {
        "id": "mainlevee",
        "titre_fr": "Attestation de mainlevée",
        "titre_ar": "شهادة رفع اليد",
        "keywords": ["mainlevée", "mainlevee", "lever hypothèque", "رفع اليد", "رفع يد"],
        "conditions": [
            "Règlement intégral du prix du terrain et respect des clauses d'investissement / construction prévues au contrat.",
        ],
        "pieces": [
            "Demande écrite de mainlevée adressée au PDG de l'AFI.",
            "Quitus financier / justificatifs de paiement complet du lot.",
            "Constat de réalisation du projet (PV ou justificatif de mise en exploitation).",
            "Copie du contrat de cession et du RNE.",
        ],
        "frais": "Sans frais AFI supplémentaires si dossier complet (hors droits d'enregistrement foncier).",
        "lieu_depot": "Direction juridique / suivi des promoteurs au siège de l'AFI.",
        "delai": "Après vérification du quitus financier et du constat de réalisation.",
        "source": "https://www.afi.nat.tn/",
        "next_choices": [
            "Acte de précision / contrat final",
            "Contacter un conseiller AFI",
        ],
    },
    {
        "id": "acte_precision",
        "titre_fr": "Acte de précision / contrat final",
        "titre_ar": "عقد توضيحي / العقد النهائي",
        "keywords": ["acte de précision", "contrat final", "contrat définitif", "titre foncier", "عقد توضيحي", "عقد نهائي"],
        "conditions": [
            "Piquetage définitif effectué et superficie exacte arrêtée par les services techniques.",
            "Paiement de l'éventuel ajustement de superficie et régularisation financière.",
        ],
        "pieces": [
            "Certificat de piquetage définitif.",
            "Contrat initial ou promesse de cession.",
            "Reçus de paiement intégral.",
            "Copie RNE et pièce d'identité du représentant légal.",
        ],
        "frais": "Ajustement éventuel selon superficie réelle mesurée + frais d'enregistrement et de rédaction.",
        "lieu_depot": "Service juridique et foncier de l'AFI.",
        "delai": "1 à 2 semaines après réception du dossier complet et piquetage définitif.",
        "source": "https://www.afi.nat.tn/",
        "next_choices": [
            "Attestation de mainlevée",
            "Contacter un conseiller AFI",
        ],
    },
    {
        "id": "cahier_charges",
        "titre_fr": "Consultation du cahier des charges",
        "titre_ar": "الاطلاع على كراس الشروط",
        "keywords": ["cahier des charges", "règlement", "normes", "كراس الشروط"],
        "conditions": [
            "Accessible à tout investisseur souhaitant connaître les règles d'urbanisme, reculs, hauteurs et activités autorisées d'une zone AFI.",
        ],
        "pieces": [
            "Aucune pièce requise pour la consultation en ligne (PDF disponibles directement sur Dalila pour les zones dotées d'un fichier).",
        ],
        "frais": "Gratuit en consultation.",
        "lieu_depot": "En ligne via Dalila / portail AFI ou au guichet AFI.",
        "delai": "Immédiat.",
        "source": "https://www.afi.nat.tn/",
        "next_choices": [
            "Voir les zones disponibles",
            "Acquisition d'un lot industriel",
        ],
    },
    {
        "id": "accompagnement_investisseur",
        "titre_fr": "Accompagnement et suivi des investisseurs",
        "titre_ar": "مرافقة ومتابعة المستثمرين",
        "keywords": ["accompagnement", "conseiller", "rendez-vous", "rdv", "contact", "suivi", "مرافقة", "موعد"],
        "conditions": [
            "Tout porteur de projet industriel ou de service cherchant une implantation en Tunisie.",
        ],
        "pieces": [
            "Fiche descriptive succincte du projet (secteur, superficie souhaitée en m², région).",
        ],
        "frais": "Service public d'accompagnement gratuit.",
        "lieu_depot": "AFI (+216 260 124 71 / +216 242 124 71 · afi@afi.nat.tn · 9-13 Av. Chott Meriem, Montplaisir 1002 Tunis) en coordination avec APII, APIA, TIA et SICAD.",
        "delai": "Prise en charge dès réception de la demande.",
        "source": "https://www.afi.nat.tn/",
        "next_choices": [
            "Acquisition d'un lot industriel",
            "Voir les aides APII",
        ],
    },
]


def list_services() -> list[dict[str, Any]]:
    return [
        {
            "id": s["id"],
            "titre_fr": s["titre_fr"],
            "titre_ar": s["titre_ar"],
            "delai": s["delai"],
            "lieu_depot": s["lieu_depot"],
        }
        for s in AFI_SERVICES
    ]


def get_service_details(query: str) -> dict[str, Any]:
    """Retourne la fiche complète du service AFI correspondant à la requête."""
    q = (query or "").strip().lower()
    best = None
    best_score = 0
    for s in AFI_SERVICES:
        if q == s["id"].lower():
            best = s
            break
        score = sum(1 for kw in s["keywords"] if kw in q)
        if s["titre_fr"].lower() in q or q in s["titre_fr"].lower():
            score += 3
        if score > best_score:
            best_score = score
            best = s

    if not best or best_score == 0 and q != (best["id"].lower() if best else ""):
        return {
            "found": False,
            "available_services": list_services(),
            "suggested_choices": [s["titre_fr"] for s in AFI_SERVICES[:4]],
        }
    return {"found": True, "service": best}


def register_unmet_need(
    session_id: str,
    question: str,
    lieux: str = "",
    superficie: str = "",
    secteurs: str = "",
    budget: str = "",
    lang: str = "fr",
) -> dict[str, Any]:
    """
    BF24 : Enregistre une demande non couverte ou un besoin spécifique dans chatbot_besoins
    pour traitement ultérieur par les conseillers AFI.
    """
    conn = db.get_conn()
    try:
        next_id = conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM chatbot_besoins").fetchone()[0]
        conn.execute(
            """
            INSERT INTO chatbot_besoins
            (id, session_id, nb_questions, lieux, superficie, secteurs, budget, questions, langue, derniere_activite, created_at, updated_at)
            VALUES (?, ?, 1, ?, ?, ?, ?, ?, ?, datetime('now'), datetime('now'), datetime('now'))
            """,
            (
                next_id,
                session_id,
                lieux,
                superficie,
                secteurs,
                budget,
                json.dumps([question], ensure_ascii=False),
                lang,
            ),
        )
        conn.commit()
        return {"ok": True, "besoin_id": next_id, "session_id": session_id}
    finally:
        conn.close()
