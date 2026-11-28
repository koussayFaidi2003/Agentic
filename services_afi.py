"""
services_afi.py — Services de l'AFI (BF22, BF23, BF24).

- Les 8 services de la section IV.6 du cahier des charges, construits à partir des
  fiches officielles de la base de connaissances (fiches 12 à 25, source :
  www.afi.nat.tn/fr/nos-services/). Les frais sont ceux de la source, jamais une estimation.
- Orientation guidée (BF22) : l'investisseur décrit son besoin avec ses mots, dans
  l'une des 8 langues ; si le besoin est ambigu, Dalila pose une question à choix.
- Besoin hors liste (BF24) : contact AFI + enregistrement dans l'analyse des besoins.
"""
from __future__ import annotations

import json
import re
import unicodedata
from typing import Any, Optional

import config
import database as db
import language

SOURCE_URL = "https://www.afi.nat.tn/fr/nos-services/"
DEPOT_SIEGE = (
    "Demande adressée au Président Directeur Général de l'AFI, déposée au bureau d'accueil / bureau d'ordre "
    "central du siège (9 et 13 rue Chott Mariem, Montplaisir, 1002 Tunis Belvédère) ou d'une délégation régionale"
)

# ── Les 8 services (contenu repris des fiches officielles) ───────────────────
AFI_SERVICES: list[dict[str, Any]] = [
    {
        "id": "acquisition_lot",
        "fiches": [12, 13, 14, 15, 16, 17],
        "titres": {
            "fr": "Acquisition d'un lot industriel", "en": "Buying an industrial plot", "ar": "اقتناء مقسم صناعي",
            "tn": "Nechri 9at3a ardh sina3iya", "de": "Kauf eines Industriegrundstücks", "tr": "Sanayi arsası satın alma",
        },
        "besoin": "Acheter un lot industriel",
        "conditions": [
            "Dépôt d'une demande d'acquisition et d'une confirmation d'acquisition (fiches 13, 15).",
            "Attribution selon la disponibilité des terrains à vendre dans la zone.",
            "Validation par la commission d'attribution de l'AFI (emplois, ratio emploi/surface, qualifications du promoteur, "
            "taux d'encadrement, calendrier, taux de construction, innovation, export).",
            "Approbation préliminaire du financement du projet.",
            "Projet conforme aux activités autorisées dans la zone et approuvé par l'ANPE.",
            "Réalisation du projet et entrée en production dans un délai maximum de 3 ans (fiche 16).",
        ],
        "pieces": [
            "Demande d'acquisition d'un lot industriel et confirmation d'acquisition.",
            "Rapport motivé justifiant la superficie demandée.",
            "Étude économique et technique du projet.",
            "Attestation de dépôt du projet auprès de l'APII.",
            "Documents juridiques de l'entreprise + copie de la CIN du représentant légal (ou CIN pour une personne physique).",
            "Autorisations administratives nécessaires pour l'activité projetée.",
            "En zone de développement régional : décision d'octroi d'avantages financiers (APII) (fiche 14).",
            "Validation de l'étude d'impact environnemental par l'ANPE (phase de paiement).",
        ],
        "frais": "Prix du lot (prix au m² de la zone, lu dans les données AFI) + frais de rédaction du contrat de vente + "
                 "frais de délimitation topographique. Le montant de ces frais n'est pas publié dans la source.",
        "lieu_depot": "Bureau d'ordre central, délégations ou représentations régionales de l'AFI ; le dossier est aussi "
                      "déposé au gouvernorat compétent, à l'attention du président du comité régional de suivi des zones "
                      "industrielles (fiches 12, 16). Formulaire disponible sur www.afi.nat.tn et en ligne.",
        "delai": "Lettre d'attribution : 30 jours pour régler le prix ; entrée en production sous 3 ans maximum (fiche 16).",
        "terms": {
            "fr": ["acheter", "achat", "acquérir", "acquisition", "réserver un terrain", "demande d'affectation", "affectation",
                   "acheter un lot", "acheter un terrain"],
            "en": ["buy", "purchase", "acquire", "buy a plot", "buy land"],
            "ar": ["اقتناء", "شراء", "نشتري", "أشتري", "حجز أرض"],
            "de": ["kaufen", "erwerben", "Kauf"], "tr": ["satın almak", "satın alma", "almak istiyorum"],
            "tn": ["nechri", "nchri", "nechri 9at3a", "نشري", "شراء"], "dz": ["nechri", "نشري"], "ly": ["nishri", "نشري"],
        },
    },
    {
        "id": "vente_encheres",
        "fiches": [24, 25],
        "titres": {
            "fr": "Vente aux enchères publiques", "en": "Public auction", "ar": "البيع بالمزاد العلني",
            "tn": "Bay3 bel mzed", "de": "Öffentliche Versteigerung", "tr": "Açık artırma ile satış",
        },
        "besoin": "Participer à une vente publique",
        "conditions": [
            "Retirer le cahier des charges et régler la garantie au plus tard 2 jours avant la date de la vente.",
            "Projet conforme aux activités autorisées dans la zone et approuvé par l'ANPE.",
            "Vente finalisée après approbation du procès-verbal par le PDG et enregistrement à la recette des finances.",
        ],
        "pieces": [
            "Cahier des charges de la vente (fourni par l'AFI).",
            "Copie de la CIN du représentant légal (ou CIN pour une personne physique).",
            "Extrait du Registre National des Entreprises (RNE).",
            "Chèque certifié au nom de l'AFI du montant fixé dans le cahier des charges (garantie provisoire).",
            "Après la vente : étude économique et technique, attestation de dépôt APII, documents légaux, approbation ANPE si projet polluant.",
        ],
        "frais": "Garantie provisoire fixée dans le cahier des charges de chaque vente ; à l'adjudication, 30 % du prix total "
                 "et 10 % des frais annexes ; solde sous 60 jours maximum ; plus frais de rédaction du contrat et de "
                 "délimitation topographique (fiches 24, 25).",
        "lieu_depot": "Cahier des charges retiré auprès de l'AFI ; séance publique en présence d'un huissier, à la date "
                      "annoncée dans les quotidiens et sur le site de l'AFI.",
        "delai": "Garantie au plus tard 2 jours avant la vente ; solde sous 60 jours après information de l'acheteur.",
        "terms": {
            "fr": ["enchère", "enchères", "adjudication", "vente publique", "mise aux enchères"],
            "en": ["auction", "bid", "bidding", "public sale"], "ar": ["مزاد", "مزايدة", "بتة", "بيع بالمزاد"],
            "de": ["Versteigerung", "Auktion"], "tr": ["açık artırma", "ihale", "müzayede"],
            "tn": ["mzed", "bay3 bel mzed", "بتة", "مزاد"], "dz": ["mzad", "مزاد"], "ly": ["mazad", "مزاد"],
        },
    },
    {
        "id": "situation_fonciere",
        "fiches": [18],
        "titres": {
            "fr": "Attestation de situation foncière", "en": "Land status certificate", "ar": "شهادة في الوضعية العقارية",
            "tn": "Chhada fel wadh3iya el 3a9ariya", "de": "Bescheinigung über die Grundstückslage", "tr": "Tapu durum belgesi",
        },
        "besoin": "Connaître la situation d'un lot",
        "conditions": [
            "Demande écrite justifiée adressée au PDG de l'AFI.",
            "Vérification juridique et foncière de la parcelle, puis approbation par le comité d'examen des documents administratifs.",
        ],
        "pieces": [
            "Demande écrite.",
            "Formulaire fourni par l'AFI dûment rempli.",
            "Copie conforme du contrat de vente enregistré (ou des actes explicatifs / complémentaires si la zone est liquidée sur le plan foncier).",
            "Reçu de paiement des 50 DT.",
        ],
        "frais": "50 DT (fiche 18).",
        "lieu_depot": DEPOT_SIEGE,
        "delai": "Délai non précisé dans la source.",
        "terms": {
            "fr": ["situation foncière", "situation du lot", "situation juridique", "certificat de situation", "état du terrain",
                   "savoir la situation"],
            "en": ["land status", "status of my plot", "title status", "land certificate"],
            "ar": ["وضعية عقارية", "الوضعية العقارية", "وضعية الأرض"], "de": ["Grundstückslage", "Rechtslage des Grundstücks"],
            "tr": ["tapu durumu", "arsa durumu"], "tn": ["wadh3iya", "wadh3iyet el ardh", "وضعية"], "dz": ["وضعية"], "ly": ["وضع الأرض"],
        },
    },
    {
        "id": "insertion_hypotheque",
        "fiches": [19],
        "titres": {
            "fr": "Attestation d'insertion d'hypothèque (prêt bancaire)", "en": "Mortgage registration certificate (bank loan)",
            "ar": "شهادة في ترسيم رهن (قرض بنكي)", "tn": "Chhada bech tra7en el ardh lel bank (9ardh)",
            "de": "Bescheinigung zur Eintragung einer Hypothek (Bankkredit)", "tr": "İpotek tescil belgesi (banka kredisi)",
        },
        "besoin": "Obtenir un prêt bancaire",
        "conditions": [
            "Demande écrite justifiée au nom du PDG de l'AFI.",
            "Vérification de la situation légale et foncière de la parcelle et approbation par le comité d'examen des documents administratifs.",
        ],
        "pieces": [
            "Demande écrite.",
            "Formulaire selon le modèle fourni.",
            "Copie conforme du contrat de vente enregistré.",
            "Copie légale de l'approbation préliminaire de l'établissement prêteur ou du contrat de prêt enregistré.",
            "Certificat d'entrée en phase de production (APII) pour les contrats de plus de 3 ans.",
            "Quittance de paiement de 50 DT.",
        ],
        "frais": "50 DT (fiche 19).",
        "lieu_depot": DEPOT_SIEGE,
        "delai": "Délai non précisé dans la source.",
        "terms": {
            "fr": ["hypothèque", "insertion d'hypothèque", "inscription d'hypothèque", "hypothéquer", "nouveau prêt", "obtenir un prêt"],
            "en": ["mortgage", "mortgage registration", "get a loan", "new loan"], "ar": ["رهن", "ترسيم رهن", "رهن عقاري", "قرض جديد"],
            "de": ["Hypothek", "Eintragung einer Hypothek", "neuer Kredit"], "tr": ["ipotek", "ipotek tescili", "yeni kredi"],
            "tn": ["rahn", "nra7en", "9ardh jdid", "رهن"], "dz": ["rahn", "رهن"], "ly": ["rahn", "رهن"],
        },
    },
    {
        "id": "mainlevee",
        "fiches": [23],
        "titres": {
            "fr": "Attestation de mainlevée", "en": "Release (mainlevée) certificate", "ar": "شهادة رفع اليد",
            "tn": "Chhada raf3 el yed", "de": "Löschungsbewilligung (Mainlevée)", "tr": "İpotek kaldırma (fek) belgesi",
        },
        "besoin": "Obtenir la mainlevée sur son terrain",
        "conditions": [
            "Demande écrite justifiée au nom du PDG de l'AFI.",
            "Vérification du statut légal et foncier du terrain et des documents, approbation par le comité d'examen des documents administratifs.",
        ],
        "pieces": [
            "Demande justifiée et formulaire selon le modèle fourni.",
            "Copie conforme d'un acte de précision enregistré.",
            "Extrait du Registre National des Entreprises.",
            "Certificat de propriété récent (Direction de la propriété foncière).",
            "Plan de masse établi par un expert géomètre.",
            "Déclaration sur l'honneur de ne pas hypothéquer la propriété, signée.",
            "Quittance des frais du GMG.",
            "Certificat d'entrée en phase de production (APII).",
        ],
        "frais": "50 DT (fiche 23).",
        "lieu_depot": DEPOT_SIEGE,
        "delai": "Délai non précisé dans la source.",
        "terms": {
            "fr": ["mainlevée", "main levée", "main-levée", "lever l'hypothèque", "levée d'hypothèque", "prêt remboursé",
                   "lever la garantie", "libérer mon terrain"],
            "en": ["release", "lift the mortgage", "loan repaid", "discharge"], "ar": ["رفع اليد", "رفع الرهن", "سددت القرض"],
            "de": ["Löschung", "Hypothek löschen", "Kredit zurückgezahlt"], "tr": ["ipotek kaldırma", "fek", "kredi ödendi"],
            "tn": ["raf3 el yed", "rfa3 el rahn", "khallast el 9ardh", "رفع اليد"], "dz": ["رفع اليد"], "ly": ["رفع اليد"],
        },
    },
    {
        "id": "acte_precision",
        "fiches": [20],
        "titres": {
            "fr": "Acte de précision ou contrat final", "en": "Precision deed or final contract", "ar": "عقد توضيحي أو عقد نهائي",
            "tn": "3a9d tawdhi7i walla 3a9d nihe2i", "de": "Präzisierungsurkunde oder endgültiger Vertrag", "tr": "Kesin sözleşme (tavzih senedi)",
        },
        "besoin": "Isoler le lot comme propriété distincte",
        "conditions": [
            "Régularisation foncière de la zone achevée.",
            "Engagement du promoteur à entrer en production dans un délai de 3 ans maximum (contrat de vente).",
        ],
        "pieces": [
            "Demande justifiée et formulaire selon le modèle fourni.",
            "Copie conforme du contrat de vente enregistré.",
            "Documents légaux à jour de la société, avec la liste des nouveaux associés.",
            "Copie de la carte d'identité nationale.",
            "Procès-verbal officiel de fin des travaux par un huissier de justice, avec photos.",
            "Déclaration sur l'honneur de ne pas hypothéquer la propriété, signée.",
            "Quittance des frais du Groupement de Maintenance et de Gestion (GMG).",
            "Quittance de 150 DT (AFI).",
        ],
        "frais": "150 DT (fiche 20).",
        "lieu_depot": DEPOT_SIEGE,
        "delai": "Délai non précisé dans la source.",
        "terms": {
            "fr": ["acte de précision", "contrat final", "contrat définitif", "acte définitif", "titre foncier", "propriété distincte",
                   "acte explicatif"],
            "en": ["final contract", "precision deed", "land title", "title deed"], "ar": ["عقد توضيحي", "عقد نهائي", "رسم عقاري", "شهادة ملكية"],
            "de": ["endgültiger Vertrag", "Grundbuch", "Eigentumsurkunde"], "tr": ["kesin sözleşme", "tapu", "tavzih"],
            "tn": ["3a9d nihe2i", "contrat final", "titre bleu", "عقد نهائي"], "dz": ["عقد نهائي"], "ly": ["عقد نهائي"],
        },
    },
    {
        "id": "autorisation_vente",
        "fiches": [21],
        "titres": {
            "fr": "Autorisation de vente (société de leasing)", "en": "Sale authorisation (leasing company)",
            "ar": "ترخيص في البيع (شركة إيجار مالي)", "tn": "Rokhsa bech tbi3 (leasing)",
            "de": "Verkaufsgenehmigung (Leasinggesellschaft)", "tr": "Satış izni (leasing şirketi)",
        },
        "besoin": "Vente d'un lot par une société de leasing",
        "conditions": [
            "Réservée aux institutions de leasing.",
            "Contrat de vente enregistré auprès du Trésor public.",
            "Entrée en phase de production.",
            "Frais du GMG payés.",
            "Le lot ne fait pas l'objet d'une procédure de déchéance.",
        ],
        "pieces": [
            "Demande justifiée et formulaire selon le modèle fourni.",
            "Copie conforme du contrat de vente enregistré.",
            "Copie légale du contrat de prêt (leasing) enregistré.",
            "Procès-verbal officiel de fin des travaux par huissier, avec photos.",
            "Certificat de fin de travaux délivré par la municipalité de la zone.",
            "Quittance des frais du GMG.",
        ],
        "frais": "Aucun frais AFI n'est indiqué dans la source ; la quittance des frais du GMG est exigée (fiche 21).",
        "lieu_depot": DEPOT_SIEGE,
        "delai": "Délai non précisé dans la source.",
        "terms": {
            "fr": ["leasing", "crédit-bail", "autorisation de vente", "société de leasing", "vendre le lot", "vendre mon lot"],
            "en": ["leasing", "lease", "sale authorisation", "sell the plot"], "ar": ["إيجار مالي", "ليزينغ", "ترخيص في البيع", "بيع المقسم"],
            "de": ["Leasing", "Verkaufsgenehmigung"], "tr": ["leasing", "finansal kiralama", "satış izni"],
            "tn": ["leasing", "nbi3 el 9at3a", "rokhsa bech nbi3", "ليزينغ"], "dz": ["leasing"], "ly": ["leasing"],
        },
    },
    {
        "id": "copie_conforme",
        "fiches": [22],
        "titres": {
            "fr": "Copie conforme (contrat ou acte)", "en": "Certified copy (contract or deed)", "ar": "نسخة مطابقة للأصل (عقد)",
            "tn": "Copie conforme mta3 el 3a9d", "de": "Beglaubigte Kopie (Vertrag oder Urkunde)", "tr": "Aslı gibidir suret (sözleşme)",
        },
        "besoin": "Obtenir une copie du contrat ou de l'acte",
        "conditions": ["Demande écrite motivée au nom du PDG de l'AFI ; vérification de l'identité du demandeur."],
        "pieces": [
            "Demande justifiée et formulaire selon le modèle fourni.",
            "Copie des documents justifiant l'identité du demandeur.",
            "Reçu de paiement des frais de copie.",
        ],
        "frais": "15 DT par copie (fiche 22).",
        "lieu_depot": DEPOT_SIEGE,
        "delai": "Délai non précisé dans la source.",
        "terms": {
            "fr": ["copie conforme", "copie du contrat", "duplicata", "copie de l'acte", "perdu mon contrat", "double du contrat"],
            "en": ["certified copy", "copy of the contract", "duplicate", "lost my contract"], "ar": ["نسخة مطابقة", "نسخة من العقد", "ضاع العقد"],
            "de": ["beglaubigte Kopie", "Kopie des Vertrags", "Duplikat"], "tr": ["aslı gibidir", "sözleşme sureti", "kopya"],
            "tn": ["copie", "nousekha mel 3a9d", "dhay3t el contrat", "نسخة"], "dz": ["نسخة"], "ly": ["نسخة"],
        },
    },
]

# ── Besoins ambigus : une question à choix avant d'orienter (BF22) ───────────
CLARIFY_GROUPS: list[dict[str, Any]] = [
    {
        "id": "banque_pret",
        "triggers": ["banque", "bancaire", "prêt", "pret", "crédit", "credit", "emprunt", "financement bancaire",
                     "bank", "loan", "kredit", "darlehen", "banka", "kredi", "بنك", "بنكة", "البنكة", "قرض", "كريدي", "سلفة",
                     "9ardh", "9ard", "kridi", "selfa"],
        # « banque » seul ne suffit pas : il faut un mot de prêt ou de document
        "require_any": ["prêt", "pret", "crédit", "credit", "emprunt", "loan", "kredit", "darlehen", "kredi", "قرض", "كريدي",
                        "سلفة", "9ardh", "9ard", "kridi", "selfa", "papier", "document", "attestation", "certificat", "paper",
                        "dokument", "belge", "ورقة", "وثيقة", "شهادة", "war9a", "wra9", "chhada"],
        "candidates": ["insertion_hypotheque", "mainlevee", "situation_fonciere"],
        "question": {
            "fr": "Pour bien vous orienter : pourquoi la banque vous demande-t-elle ce document ?",
            "en": "To guide you: why does the bank need this document?",
            "ar": "لتوجيهك بدقة: لماذا يطلب منك البنك هذه الوثيقة؟",
            "tn": "Bech nwajjhek mli7 : 3lech el bank t7eb el war9a hethi ?",
            "de": "Damit ich Sie richtig berate: Wofür verlangt die Bank dieses Dokument?",
            "tr": "Sizi doğru yönlendirmem için: Banka bu belgeyi neden istiyor?",
        },
        "choice_labels": {
            "insertion_hypotheque": {"fr": "Pour obtenir un nouveau prêt (hypothèque)", "en": "To get a new loan (mortgage)",
                                     "ar": "للحصول على قرض جديد (رهن)", "tn": "Bech nekhou 9ardh jdid (rahn)",
                                     "de": "Für einen neuen Kredit (Hypothek)", "tr": "Yeni kredi almak için (ipotek)"},
            "mainlevee": {"fr": "Prêt remboursé : lever l'hypothèque (mainlevée)", "en": "Loan repaid: lift the mortgage (release)",
                          "ar": "سددت القرض: رفع اليد", "tn": "Khallast el 9ardh : raf3 el yed",
                          "de": "Kredit zurückgezahlt: Hypothek löschen", "tr": "Kredi ödendi: ipotek kaldırma"},
            "situation_fonciere": {"fr": "Pour prouver la situation de mon lot (situation foncière)", "en": "To prove my plot's status (land status)",
                                   "ar": "لإثبات وضعية مقسمي (الوضعية العقارية)", "tn": "Bech nthabet wadh3iyet el 9at3a",
                                   "de": "Nachweis der Grundstückslage", "tr": "Arsamın durumunu kanıtlamak için (tapu durumu)"},
        },
    },
    {
        "id": "document_generique",
        "triggers": ["attestation", "certificat", "papier", "document", "certificate", "paper", "bescheinigung", "dokument",
                     "belge", "evrak", "شهادة", "ورقة", "وثيقة", "war9a", "chhada", "wra9", "papiers"],
        "candidates": ["situation_fonciere", "insertion_hypotheque", "mainlevee", "copie_conforme", "acte_precision"],
        "question": {
            "fr": "De quel document avez-vous besoin, et pour quoi faire ?",
            "en": "Which document do you need, and what for?",
            "ar": "ما هي الوثيقة التي تحتاجها ولأي غرض؟",
            "tn": "Chnowa el war9a elli t7ebha w 3lech ?",
            "de": "Welches Dokument benötigen Sie und wofür?",
            "tr": "Hangi belgeye ve ne için ihtiyacınız var?",
        },
        "choice_labels": {},
    },
]

NOT_COVERED_MSG = {
    "fr": "Ce service ne figure pas parmi les services de l'AFI que je peux décrire. Je n'invente pas de démarche : "
          "contactez directement l'AFI.",
    "en": "This service is not among the AFI services I can describe. I won't invent a procedure: please contact AFI directly.",
    "ar": "هذه الخدمة ليست ضمن خدمات الوكالة العقارية الصناعية التي يمكنني شرحها. لن أخترع إجراءً: يرجى الاتصال مباشرة بالوكالة.",
    "tn": "El khedma hethi mouch mawjouda fel khadamet elli na3refha. Ma nekhtra3ch ijra2et : ettasel direct bel AFI.",
    "de": "Dieser Dienst gehört nicht zu den AFI-Diensten, die ich beschreiben kann. Bitte wenden Sie sich direkt an die AFI.",
    "tr": "Bu hizmet açıklayabileceğim AFI hizmetleri arasında değil. Prosedür uydurmam: lütfen doğrudan AFI ile iletişime geçin.",
}


# ── Outils de normalisation ──────────────────────────────────────────────────
def _norm(text: str) -> str:
    text = (text or "").lower()
    text = "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn" or "؀" <= c <= "ۿ")
    text = re.sub(r"[أإآ]", "ا", text).replace("ة", "ه").replace("ى", "ي")
    return re.sub(r"\s+", " ", text).strip()


def _contains(hay: str, term: str) -> bool:
    t = _norm(term)
    if not t:
        return False
    if re.search(r"[؀-ۿ]", t):
        return t in hay
    # Langues à suffixes (turc, allemand...) : « artırma » doit reconnaître « artırmaya »
    suffix = r"\w{0,5}" if len(t) >= 5 else ""
    return re.search(rf"(?<![\w]){re.escape(t)}{suffix}(?![\w])", hay) is not None


def _title(service: dict, lang: str) -> str:
    t = service["titres"]
    if lang in t:
        return t[lang]
    if lang in ("dz", "ly"):
        return t["ar"]
    return t["fr"]


def _label_lang(lang: str, script: str) -> str:
    if lang == "tn" and script == "arab":
        return "ar"
    if lang in ("dz", "ly"):
        return "ar"
    return lang if lang in ("fr", "en", "ar", "tn", "de", "tr") else "fr"


def _service_by_id(sid: str) -> Optional[dict]:
    return next((s for s in AFI_SERVICES if s["id"] == sid), None)


def _all_labels(service: dict) -> list[str]:
    labels = list(service["titres"].values())
    for g in CLARIFY_GROUPS:
        labels += list(g["choice_labels"].get(service["id"], {}).values())
    return labels


def score_services(text: str) -> list[tuple[str, float, list[str]]]:
    """Score de chaque service pour un texte (toutes langues confondues)."""
    hay = _norm(language.normalize_for_understanding(text))
    results = []
    for s in AFI_SERVICES:
        hits: list[str] = []
        for terms in s["terms"].values():
            hits += [t for t in terms if _contains(hay, t)]
        score = float(len(set(hits)))
        # Clic sur un bouton de choix / titre exact : correspondance certaine
        if any(_norm(lbl) and _norm(lbl) in hay for lbl in _all_labels(s)):
            score += 5
        if s["id"] == hay.replace(" ", "_"):
            score += 10
        results.append((s["id"], score, sorted(set(hits))))
    return sorted(results, key=lambda r: -r[1])


def build_sheet(service: dict, lang: str = "fr") -> dict[str, Any]:
    """Fiche complète d'un service (BF23) avec le texte source des fiches officielles."""
    sources = []
    try:
        conn = db.get_conn()
        for fid in service["fiches"]:
            row = conn.execute("SELECT id, question, reponse FROM chatbot_connaissances WHERE id = ? AND actif = 1", (fid,)).fetchone()
            if row:
                sources.append({"fiche": row["id"], "titre": row["question"], "texte": row["reponse"][:1500]})
        conn.close()
    except Exception:
        pass
    return {
        "id": service["id"],
        "titre": _title(service, lang),
        "titre_fr": service["titres"]["fr"],
        "besoin": service["besoin"],
        "conditions": service["conditions"],
        "pieces": service["pieces"],
        "frais": service["frais"],
        "lieu_depot": service["lieu_depot"],
        "delai": service["delai"],
        "source": SOURCE_URL,
        "fiches_base_connaissances": service["fiches"],
        "texte_source": sources,
        "regle": "Les frais indiqués sont ceux de la source officielle ; ne jamais les estimer ni les arrondir.",
    }


def route_need(text: str, lang: Optional[str] = None) -> dict[str, Any]:
    """
    Oriente un besoin exprimé librement vers un service de l'AFI (BF22).
    Retourne status = found | clarify | not_covered.
    """
    det = language.detect_language(text, fallback=lang or "fr")
    lang = lang or det["lang"]
    lab = _label_lang(lang, det["script"])
    hay = _norm(language.normalize_for_understanding(text))
    scored = score_services(text)
    top_id, top_score, top_hits = scored[0]
    second_score = scored[1][1] if len(scored) > 1 else 0

    # 1. Besoin explicite : un service se détache nettement
    if top_score >= 1 and top_score > second_score:
        # Un mot comme « prêt » seul reste ambigu entre hypothèque et mainlevée
        group = _matching_group(hay)
        specific = top_score >= 2 or not group or top_id not in group["candidates"]
        if specific:
            return {"status": "found", "lang": lang, "matched_terms": top_hits,
                    "service": build_sheet(_service_by_id(top_id), lab)}

    # 2. Besoin ambigu : question à choix
    group = _matching_group(hay)
    if group:
        cands = group["candidates"]
        if top_score >= 1:
            cands = [sid for sid, sc, _ in scored if sc >= top_score and sid in cands] or cands
            if len(cands) == 1:
                return {"status": "found", "lang": lang, "service": build_sheet(_service_by_id(cands[0]), lab)}
        choices = []
        for sid in group["candidates"]:
            labels = group["choice_labels"].get(sid)
            choices.append((labels or {}).get(lab) or (labels or {}).get("fr") or _title(_service_by_id(sid), lab))
        return {
            "status": "clarify",
            "lang": lang,
            "question": group["question"].get(lab, group["question"]["fr"]),
            "choices": choices,
            "formatted": group["question"].get(lab, group["question"]["fr"]) + "\n" + " ".join(f"[[CHOIX:{c}]]" for c in choices),
        }

    # 3. Hors liste : contact AFI (BF24)
    return {
        "status": "not_covered",
        "lang": lang,
        "message": NOT_COVERED_MSG.get(lab, NOT_COVERED_MSG["fr"]),
        "contact": config.AFI_CONTACT,
        "available_services": [s["titres"]["fr"] for s in AFI_SERVICES],
    }


def _matching_group(hay: str) -> Optional[dict]:
    best, best_n = None, 0
    for g in CLARIFY_GROUPS:
        n = sum(1 for t in g["triggers"] if _contains(hay, t))
        if g.get("require_any") and not any(_contains(hay, t) for t in g["require_any"]):
            continue
        if n > best_n:
            best, best_n = g, n
    return best


def list_services(lang: str = "fr") -> list[dict[str, Any]]:
    return [
        {"id": s["id"], "titre": _title(s, lang), "titre_fr": s["titres"]["fr"], "besoin": s["besoin"],
         "frais": s["frais"], "fiches": s["fiches"]}
        for s in AFI_SERVICES
    ]


def get_service_details(query: str, lang: Optional[str] = None) -> dict[str, Any]:
    """Compatibilité : renvoie la fiche du service le plus proche, ou une question à choix."""
    sid = (query or "").strip().lower()
    direct = _service_by_id(sid)
    if direct:
        return {"found": True, "status": "found", "service": build_sheet(direct, lang or "fr")}
    routed = route_need(query, lang)
    routed["found"] = routed["status"] == "found"
    return routed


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
    BF24 : enregistre une demande non couverte dans chatbot_besoins (analyse des besoins).
    La question est anonymisée avant stockage (BNF16).
    """
    import privacy

    conn = db.get_conn()
    try:
        next_id = conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM chatbot_besoins").fetchone()[0]
        conn.execute(
            """
            INSERT INTO chatbot_besoins
            (id, session_id, nb_questions, lieux, superficie, secteurs, budget, questions, langue, derniere_activite, created_at, updated_at)
            VALUES (?, ?, 1, ?, ?, ?, ?, ?, ?, datetime('now'), datetime('now'), datetime('now'))
            """,
            (next_id, session_id, lieux, superficie, secteurs, budget,
             json.dumps([privacy.anonymize(question)], ensure_ascii=False), lang),
        )
        conn.commit()
        return {"ok": True, "besoin_id": next_id, "session_id": session_id, "contact": config.AFI_CONTACT}
    finally:
        conn.close()
