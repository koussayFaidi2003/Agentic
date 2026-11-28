"""
ontology.py — Ontologie OWL / RDF pour Dalila (BF16).
Modélise les 9 familles de concepts AFI avec libellés multilingues (FR, AR, EN, Derja/Arabizi)
et peuple le graphe RDF depuis afi.db. Permet la résolution sémantique de synonymes
et l'interrogation via SPARQL.
"""
from __future__ import annotations

import re
import sqlite3
from pathlib import Path
from typing import Any, Optional

from rdflib import Graph, Literal, Namespace, RDF, RDFS, OWL, XSD, URIRef
from rdflib.namespace import SKOS

import database as db

AFI = Namespace("http://afi.nat.tn/ontology#")
DATA = Namespace("http://afi.nat.tn/data/")

ONTOLOGY_TTL = Path(__file__).parent / "dalila_ontology.ttl"
ONTOLOGY_OWL = Path(__file__).parent / "dalila_ontology.owl"

# ── 9 Familles de Concepts + Synonymes Multilingues (FR, AR, EN, Derja/Arabizi) ──
CONCEPT_DEFINITIONS: list[dict[str, Any]] = [
    {
        "id": "Lieu",
        "labels": {"fr": "Lieu", "ar": "مكان", "en": "Location"},
        "alt": ["emplacement", "région", "wilaya", "gouvernorat", "adresse", "localisation", "ولاية", "جهة", "موقع", "blassa", "manta9a", "place", "region"],
        "comment": "Localisation géographique : gouvernorat ou zone industrielle AFI.",
    },
    {
        "id": "Gouvernorat",
        "parent": "Lieu",
        "labels": {"fr": "Gouvernorat", "ar": "ولاية", "en": "Governorate"},
        "alt": ["wilaya", "province", "département", "ولاية", "wileya", "region"],
        "comment": "Subdivision administrative tunisienne (24 gouvernorats).",
    },
    {
        "id": "ZoneIndustrielle",
        "parent": "Lieu",
        "labels": {"fr": "Zone industrielle", "ar": "منطقة صناعية", "en": "Industrial Zone"},
        "alt": ["zi", "zone", "parc industriel", "pôle", "منطقة صناعية", "حي صناعي", "manta9a sina3iya", "zone afi", "industrial park"],
        "comment": "Zone industrielle aménagée ou gérée par l'AFI.",
    },
    {
        "id": "Lot",
        "labels": {"fr": "Lot industriel", "ar": "مقسم صناعي", "en": "Industrial Plot"},
        "alt": ["terrain", "lot", "parcelle", "plot", "land", "lotissement", "أرض", "مقسم", "قطعة أرض", "9at3a", "kat3a", "ardh", "tarf ardh", "lot disponibles"],
        "comment": "Parcelle de terrain industriel à acquérir auprès de l'AFI.",
    },
    {
        "id": "SecteurActivite",
        "labels": {"fr": "Secteur d'activité", "ar": "قطاع النشاط", "en": "Business Sector"},
        "alt": ["secteur", "activité", "industrie", "branche", "domaine", "filière", "نشاط", "قطاع", "صناعة", "khedma", "sina3a", "sector", "industry", "voisinage"],
        "comment": "Domaine industriel ou activité économique autorisée dans une zone.",
    },
    {
        "id": "Commodite",
        "labels": {"fr": "Commodité et infrastructure", "ar": "مرافق وبنية تحتية", "en": "Utility and Proximity"},
        "alt": ["commodité", "infrastructure", "réseau", "accès", "proximité", "port", "autoroute", "gaz", "électricité", "eau", "fibre", "assainissement", "مرافق", "بنية تحتية", "طريق", "ميناء", "غاز", "كهرباء", "ماء", "utilities", "amenities", "highway"],
        "comment": "Infrastructure ou point d'accès proche d'une zone industrielle.",
    },
    {
        "id": "Demarche",
        "labels": {"fr": "Démarche administrative", "ar": "إجراء إداري", "en": "Administrative Procedure"},
        "alt": ["démarche", "procédure", "étape", "dossier", "pièces", "documents", "formalité", "délai", "affectation", "piquetage", "contrat", "إجراءات", "وثائق", "ملف", "مراحل", "wra9", "ijra2et", "procedure", "steps", "paperwork"],
        "comment": "Étape ou dossier requis pour l'acquisition ou les services AFI.",
    },
    {
        "id": "Incitation",
        "labels": {"fr": "Incitation et avantage", "ar": "حوافز وامتيازات", "en": "Incentive and Grant"},
        "alt": ["incitation", "aide", "subvention", "prime", "avantage", "exonération", "fiscale", "développement régional", "tva", "impôt", "حوافز", "منحة", "امتيازات", "إعفاء جبائي", "تنمية جهوية", "min7a", "aides", "grant", "subsidy", "tax exemption"],
        "comment": "Aide financière, prime ou exonération fiscale accordée aux investisseurs.",
    },
    {
        "id": "Organisme",
        "labels": {"fr": "Organisme partenaire", "ar": "هيكل عمومي شريك", "en": "Partner Agency"},
        "alt": ["organisme", "agence", "institution", "partenaire", "afi", "apii", "apia", "tia", "sicad", "steg", "sonede", "onas", "وكالة", "هيكل", "مؤسسة", "agency", "authority"],
        "comment": "Institution publique tunisienne impliquée dans l'investissement industriel.",
    },
    {
        "id": "Projet",
        "labels": {"fr": "Projet d'investissement", "ar": "مشروع استثماري", "en": "Investment Project"},
        "alt": ["projet", "investissement", "usine", "entreprise", "société", "startup", "unité industrielle", "مشروع", "استثمار", "مصنع", "شركة", "machrou3", "ma3mel", "project", "factory", "investment"],
        "comment": "Projet industriel porté par un promoteur ou investisseur.",
    },
    {
        "id": "ServiceAFI",
        "labels": {"fr": "Service de l'AFI", "ar": "خدمة الوكالة العقارية الصناعية", "en": "AFI Service"},
        "alt": ["service", "prestation", "enchères", "attestation", "mainlevée", "hypothèque", "situation foncière", "acte de précision", "cahier des charges", "خدمة", "شهادة", "رفع يد", "رهن", "مزايدة", "khedma afi", "auction", "certificate"],
        "comment": "Prestation officielle fournie par l'AFI aux promoteurs.",
    },
]

# Instances de référence (Organismes, Incitations, Démarches, 8 Services AFI)
CORE_INSTANCES: dict[str, list[dict[str, Any]]] = {
    "Organisme": [
        {"id": "AFI", "fr": "Agence Foncière Industrielle (AFI)", "ar": "الوكالة العقارية الصناعية", "en": "Industrial Land Agency (AFI)"},
        {"id": "APII", "fr": "Agence de Promotion de l'Industrie et de l'Innovation (APII)", "ar": "وكالة النهوض بالصناعة والتجديد", "en": "Agency for the Promotion of Industry and Innovation (APII)"},
        {"id": "APIA", "fr": "Agence de Promotion des Investissements Agricoles (APIA)", "ar": "وكالة النهوض بالاستثمارات الفلاحية", "en": "Agricultural Investment Promotion Agency (APIA)"},
        {"id": "TIA", "fr": "Tunisia Investment Authority (TIA)", "ar": "الهيئة التونسية للاستثمار", "en": "Tunisia Investment Authority (TIA)"},
        {"id": "SICAD", "fr": "Système d'Information et de Communication Administrative à Distance (SICAD)", "ar": "منظومة سيكاد للإجراءات الإدارية", "en": "SICAD Administrative Portal"},
    ],
    "Incitation": [
        {"id": "PrimeAPII_DevReg", "fr": "Prime APII de développement régional (jusqu'à 85% / déduite du prix du terrain)", "ar": "منحة التنمية الجهوية APII", "en": "APII Regional Development Grant", "managedBy": "APII"},
        {"id": "Exoneration_TVA", "fr": "Exonération de TVA pendant 5 ans", "ar": "إعفاء من الأداء على القيمة المضافة لمدة 5 سنوات", "en": "5-year VAT Exemption", "managedBy": "TIA"},
        {"id": "Exoneration_IS", "fr": "Exonération d'impôt sur les sociétés (IS) jusqu'à 10 ans", "ar": "إعفاء من الضريبة على الشركات لمدة تصل إلى 10 سنوات", "en": "Corporate Tax Exemption up to 10 years", "managedBy": "TIA"},
    ],
    "Demarche": [
        {"id": "DemandeAffectation", "fr": "Demande de lettre d'affectation", "ar": "طلب رسالة تخصيص", "en": "Allocation Letter Application", "managedBy": "AFI"},
        {"id": "DepotDossier", "fr": "Dépôt du dossier complet (4 mois en zone dev. rég.)", "ar": "إيداع الملف الكامل", "en": "Full Dossier Submission", "managedBy": "AFI"},
        {"id": "PaiementPiquetage", "fr": "Paiement du terrain et piquetage", "ar": "دفع ثمن الأرض والتحديد", "en": "Land Payment and Staking", "managedBy": "AFI"},
        {"id": "ContratCession", "fr": "Signature du contrat de cession notarié", "ar": "إمضاء عقد البيع", "en": "Final Sale Contract Signature", "managedBy": "AFI"},
    ],
    "ServiceAFI": [
        {"id": "AcquisitionLot", "fr": "Acquisition d'un lot industriel", "ar": "اقتناء مقسم صناعي", "en": "Industrial Plot Acquisition", "managedBy": "AFI"},
        {"id": "VenteEncheres", "fr": "Vente aux enchères publiques", "ar": "البيع بالمزاد العلني", "en": "Public Auction Sale", "managedBy": "AFI"},
        {"id": "AttestationSituationFonciere", "fr": "Attestation de situation foncière", "ar": "شهادة في الوضعية العقارية", "en": "Land Status Certificate", "managedBy": "AFI"},
        {"id": "AttestationHypotheque", "fr": "Attestation d'inscription d'hypothèque", "ar": "شهادة ترسيم رهن عقاري", "en": "Mortgage Registration Certificate", "managedBy": "AFI"},
        {"id": "AttestationMainlevee", "fr": "Attestation de mainlevée", "ar": "شهادة رفع اليد", "en": "Mortgage Release Certificate", "managedBy": "AFI"},
        {"id": "ActePrecision", "fr": "Acte de précision / contrat final", "ar": "عقد توضيحي / العقد النهائي", "en": "Precision Deed / Final Contract", "managedBy": "AFI"},
        {"id": "CahierCharges", "fr": "Consultation du cahier des charges", "ar": "الاطلاع على كراس الشروط", "en": "Specifications Consultation", "managedBy": "AFI"},
        {"id": "SuiviInvestisseur", "fr": "Accompagnement et suivi des investisseurs", "ar": "مرافقة ومتابعة المستثمرين", "en": "Investor Advisory and Follow-up", "managedBy": "AFI"},
    ],
}

_GRAPH: Optional[Graph] = None


def _slug(text: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "_", text.strip()).strip("_")
    return cleaned[:60] or "item"


def build_ontology(export: bool = True) -> Graph:
    """Construit le graphe OWL/RDF complet depuis la définition métier et afi.db."""
    g = Graph()
    g.bind("afi", AFI)
    g.bind("data", DATA)
    g.bind("owl", OWL)
    g.bind("rdfs", RDFS)
    g.bind("skos", SKOS)

    # Déclaration de l'ontologie
    onto_uri = URIRef("http://afi.nat.tn/ontology")
    g.add((onto_uri, RDF.type, OWL.Ontology))
    g.add((onto_uri, RDFS.label, Literal("Ontologie AFI Dalila", lang="fr")))
    g.add((onto_uri, RDFS.comment, Literal("Ontologie OWL/RDF des 9 familles de concepts pour l'investissement industriel en Tunisie (AFI).", lang="fr")))

    # Propriétés OWL (Object & Data)
    obj_props = [
        ("locatedIn", "Lieu", "Gouvernorat"),
        ("hasLot", "ZoneIndustrielle", "Lot"),
        ("hasCommodite", "ZoneIndustrielle", "Commodite"),
        ("hostsSecteur", "ZoneIndustrielle", "SecteurActivite"),
        ("eligibleFor", "ZoneIndustrielle", "Incitation"),
        ("managedBy", None, "Organisme"),
        ("requiresDemarche", None, "Demarche"),
    ]
    for prop, dom, rng in obj_props:
        p = AFI[prop]
        g.add((p, RDF.type, OWL.ObjectProperty))
        if dom:
            g.add((p, RDFS.domain, AFI[dom]))
        if rng:
            g.add((p, RDFS.range, AFI[rng]))

    data_props = ["codeZone", "prixUnitaire", "superficieM2", "isDevReg", "distance", "disponible"]
    for dp in data_props:
        g.add((AFI[dp], RDF.type, OWL.DatatypeProperty))

    # 1. Classes des 9 familles (+ sous-classes)
    for cdef in CONCEPT_DEFINITIONS:
        cls = AFI[cdef["id"]]
        g.add((cls, RDF.type, OWL.Class))
        if "parent" in cdef:
            g.add((cls, RDFS.subClassOf, AFI[cdef["parent"]]))
        for lang_code, lbl in cdef["labels"].items():
            g.add((cls, RDFS.label, Literal(lbl, lang=lang_code)))
        for alt in cdef["alt"]:
            g.add((cls, SKOS.altLabel, Literal(alt)))
        g.add((cls, RDFS.comment, Literal(cdef["comment"], lang="fr")))

    # 2. Instances de référence
    for cls_name, items in CORE_INSTANCES.items():
        for item in items:
            uri = DATA[f"{cls_name}_{item['id']}"]
            g.add((uri, RDF.type, AFI[cls_name]))
            for lang_code in ("fr", "ar", "en"):
                if item.get(lang_code):
                    g.add((uri, RDFS.label, Literal(item[lang_code], lang=lang_code)))
            if item.get("managedBy"):
                g.add((uri, AFI.managedBy, DATA[f"Organisme_{item['managedBy']}"]))

    # 3. Peuplement depuis afi.db
    for gid, names in db.GOUVERNORATS.items():
        g_uri = DATA[f"Gouv_{gid}"]
        g.add((g_uri, RDF.type, AFI.Gouvernorat))
        g.add((g_uri, RDFS.label, Literal(names["fr"], lang="fr")))
        g.add((g_uri, RDFS.label, Literal(names["ar"], lang="ar")))

    if db.DB_PATH.exists():
        conn = db.get_conn()
        cur = conn.cursor()

        # Zones industrielles
        zones = cur.execute(
            "SELECT code_zone, zone_libelle_francais, zone_libelle_arabe, gouv_id, prixunitaire, zone_devReg FROM zones"
        ).fetchall()
        for z in zones:
            z_uri = DATA[f"Zone_{z['code_zone']}"]
            g.add((z_uri, RDF.type, AFI.ZoneIndustrielle))
            g.add((z_uri, AFI.codeZone, Literal(int(z["code_zone"]), datatype=XSD.integer)))
            if z["zone_libelle_francais"]:
                g.add((z_uri, RDFS.label, Literal(z["zone_libelle_francais"], lang="fr")))
            if z["zone_libelle_arabe"]:
                g.add((z_uri, RDFS.label, Literal(z["zone_libelle_arabe"], lang="ar")))
            if z["gouv_id"]:
                g.add((z_uri, AFI.locatedIn, DATA[f"Gouv_{z['gouv_id']}"]))
            if z["prixunitaire"]:
                g.add((z_uri, AFI.prixUnitaire, Literal(float(z["prixunitaire"]), datatype=XSD.float)))
            is_dr = bool(z["zone_devReg"])
            g.add((z_uri, AFI.isDevReg, Literal(is_dr, datatype=XSD.boolean)))
            if is_dr:
                g.add((z_uri, AFI.eligibleFor, DATA["Incitation_PrimeAPII_DevReg"]))
                g.add((z_uri, AFI.eligibleFor, DATA["Incitation_Exoneration_TVA"]))
                g.add((z_uri, AFI.eligibleFor, DATA["Incitation_Exoneration_IS"]))

        # Lots disponibles (échantillon structuré pour ne pas alourdir le graphe)
        lots = cur.execute(
            """SELECT LOT_ID, ZONE_ID, LOT_NUM, LOT_SUP_LOTIS
               FROM lots
               WHERE LOT_ETAT = 1 AND (LOT_PROMOTEUR IS NULL OR LOT_PROMOTEUR = '')
               LIMIT 1500"""
        ).fetchall()
        for l in lots:
            l_uri = DATA[f"Lot_{l['LOT_ID']}"]
            g.add((l_uri, RDF.type, AFI.Lot))
            g.add((l_uri, RDFS.label, Literal(f"Lot {l['LOT_NUM']}", lang="fr")))
            g.add((l_uri, AFI.disponible, Literal(True, datatype=XSD.boolean)))
            if l["LOT_SUP_LOTIS"]:
                g.add((l_uri, AFI.superficieM2, Literal(float(l["LOT_SUP_LOTIS"]), datatype=XSD.float)))
            if l["ZONE_ID"]:
                g.add((DATA[f"Zone_{l['ZONE_ID']}"], AFI.hasLot, l_uri))

        # Commodités
        comms = cur.execute(
            "SELECT DISTINCT code_zone, zc_libelle_francais, zc_libelle_arabe FROM zone_commodites WHERE zc_libelle_francais IS NOT NULL"
        ).fetchall()
        for c in comms:
            c_slug = _slug(c["zc_libelle_francais"])
            c_uri = DATA[f"Comm_{c_slug}"]
            g.add((c_uri, RDF.type, AFI.Commodite))
            g.add((c_uri, RDFS.label, Literal(c["zc_libelle_francais"], lang="fr")))
            if c["zc_libelle_arabe"]:
                g.add((c_uri, RDFS.label, Literal(c["zc_libelle_arabe"], lang="ar")))
            if c["code_zone"]:
                g.add((DATA[f"Zone_{c['code_zone']}"], AFI.hasCommodite, c_uri))

        # Secteurs d'activité déjà implantés (sans noms personnels)
        secteurs = cur.execute(
            "SELECT DISTINCT ZONE_ID, LOT_PROJET FROM lots WHERE LOT_PROJET IS NOT NULL AND TRIM(LOT_PROJET) != '' LIMIT 800"
        ).fetchall()
        for s in secteurs:
            s_txt = s["LOT_PROJET"].strip()
            s_uri = DATA[f"Sect_{_slug(s_txt)}"]
            g.add((s_uri, RDF.type, AFI.SecteurActivite))
            g.add((s_uri, RDFS.label, Literal(s_txt, lang="fr")))
            if s["ZONE_ID"]:
                g.add((DATA[f"Zone_{s['ZONE_ID']}"], AFI.hostsSecteur, s_uri))

        conn.close()

    if export:
        g.serialize(destination=str(ONTOLOGY_TTL), format="turtle")
        g.serialize(destination=str(ONTOLOGY_OWL), format="xml")

    return g


def get_graph() -> Graph:
    """Retourne le graphe RDF en cache (ou le charge/construit)."""
    global _GRAPH
    if _GRAPH is None:
        if ONTOLOGY_TTL.exists():
            g = Graph()
            g.parse(str(ONTOLOGY_TTL), format="turtle")
            _GRAPH = g
        else:
            _GRAPH = build_ontology(export=True)
    return _GRAPH


def resolve_concept(term: str) -> list[dict[str, Any]]:
    """
    Résout un terme multilingue (FR, AR, EN, Derja/Arabizi) vers les classes
    et instances de l'ontologie AFI (ex: 'terrain', 'plot', 'أرض', '9at3a' -> afi:Lot).
    """
    g = get_graph()
    q = term.strip().lower()
    if not q:
        return []

    matches: list[dict[str, Any]] = []
    seen: set[str] = set()

    # 1. Recherche sur les classes OWL (labels + altLabels)
    for cls in g.subjects(RDF.type, OWL.Class):
        cls_id = str(cls).split("#")[-1]
        labels = [str(l) for l in g.objects(cls, RDFS.label)]
        alts = [str(a) for a in g.objects(cls, SKOS.altLabel)]
        all_terms = labels + alts
        if any(q == t.lower() or q in t.lower() or t.lower() in q for t in all_terms if len(t) >= 2):
            if cls_id not in seen:
                seen.add(cls_id)
                fr_lbl = next((str(l) for l in g.objects(cls, RDFS.label) if l.language == "fr"), cls_id)
                ar_lbl = next((str(l) for l in g.objects(cls, RDFS.label) if l.language == "ar"), "")
                en_lbl = next((str(l) for l in g.objects(cls, RDFS.label) if l.language == "en"), "")
                matches.append({
                    "kind": "class",
                    "concept": f"afi:{cls_id}",
                    "labels": {"fr": fr_lbl, "ar": ar_lbl, "en": en_lbl},
                    "matched_synonyms": [t for t in alts if q in t.lower() or t.lower() in q][:6],
                })

    # 2. Recherche sur les instances (Organismes, Services, Incitations, Zones, Commodités)
    tokens = [w for w in re.split(r"[\s,;.!?'\"]+", q) if len(w) >= 3]
    for s, _, lbl in g.triples((None, RDFS.label, None)):
        lbl_str = str(lbl)
        lbl_low = lbl_str.lower()
        if q in lbl_low or (tokens and any(tok in lbl_low for tok in tokens)):
            uri_str = str(s)
            if "#" in uri_str or uri_str == "http://afi.nat.tn/ontology":
                continue
            if uri_str in seen:
                continue
            seen.add(uri_str)
            rdf_types = [str(t).split("#")[-1] for t in g.objects(s, RDF.type) if str(t).startswith(str(AFI))]
            if not rdf_types or "Lot" in rdf_types:
                continue
            matches.append({
                "kind": "instance",
                "uri": uri_str.split("/")[-1],
                "type": rdf_types[0],
                "label": lbl_str,
                "lang": lbl.language or "",
            })
            if len(matches) >= 15:
                break

    return matches


def run_sparql(sparql_query: str) -> list[dict[str, str]]:
    """Exécute une requête SPARQL SELECT sur l'ontologie AFI."""
    g = get_graph()
    res = g.query(sparql_query)
    cols = [str(v) for v in res.vars] if res.vars else []
    rows = []
    for row in res:
        rows.append({cols[i]: str(row[i]) if row[i] is not None else "" for i in range(len(cols))})
    return rows


def query_ontology(query: str, concept_filter: Optional[str] = None) -> dict[str, Any]:
    """
    Point d'entrée sémantique pour l'agent IA :
    - Résout les concepts/synonymes multilingues
    - Retourne les relations associées dans l'ontologie (ex: Zone -> Incitation -> Organisme).
    """
    g = get_graph()
    tokens = [t for t in re.split(r"[\s,;.!?'\"]+", query.strip()) if len(t) >= 2]
    resolved_classes: dict[str, dict] = {}
    resolved_instances: list[dict] = []

    for tok in ([query] + tokens)[:8]:
        for m in resolve_concept(tok):
            if m["kind"] == "class":
                c = m["concept"]
                if concept_filter and concept_filter.lower() not in c.lower():
                    continue
                resolved_classes[c] = m
            elif len(resolved_instances) < 10:
                resolved_instances.append(m)

    # Enrichir avec les services/organismes/incitations liés si pertinent
    stats = {
        "triples_count": len(g),
        "classes_count": len(list(g.subjects(RDF.type, OWL.Class))),
    }
    return {
        "query": query,
        "resolved_concepts": list(resolved_classes.values()),
        "matching_instances": resolved_instances[:10],
        "ontology_stats": stats,
    }
