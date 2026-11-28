"""
ontology.py — Ontologie OWL 2 / RDF de Dalila (BF16, BF17, BF20, BNF15, BNF19).

- 9 familles de concepts (section IV.5) déclarées en classes OWL disjointes.
- Libellés (rdfs:label, skos:prefLabel) et synonymes (skos:altLabel) avec balise de langue
  BCP 47 pour les 8 langues : fr, en, ar, de, tr, aeb / aeb-Latn (tunisien),
  arq / arq-Latn (algérien), ayl / ayl-Latn (libyen).
- Graphe relié aux données AFI : zones, lots, commodités ; les prix, statuts et
  disponibilités restent lus dans la base AFI, le graphe garde seulement le lien.
- Relations de conseil (BF20) : secteur -> organisme compétent, secteur -> commodités
  utiles, zone -> commodités proches.
- Raisonneur OWL-RL (owlrl) pour vérifier la cohérence (BNF19).
- Versionnement : chaque reconstruction exporte une version horodatée (BNF15).
"""
from __future__ import annotations

import datetime as _dt
import re
import unicodedata
from pathlib import Path
from typing import Any, Optional

from rdflib import Graph, Literal, Namespace, RDF, RDFS, OWL, XSD, URIRef, BNode
from rdflib.collection import Collection
from rdflib.namespace import SKOS

import config
import database as db
import lexicon

AFI = Namespace("http://afi.nat.tn/ontology#")
DATA = Namespace("http://afi.nat.tn/data/")

ONTOLOGY_TTL = Path(__file__).parent / "dalila_ontology.ttl"
ONTOLOGY_OWL = Path(__file__).parent / "dalila_ontology.owl"
VERSIONS_DIR = config.DATA_DIR / "ontology_versions"

PROXIMITY_KM = 50.0  # seuil de « proche de » pour la relation afi:procheDe

# ── 9 familles de concepts + sous-classes ─────────────────────────────────────
CONCEPT_DEFINITIONS: list[dict[str, Any]] = [
    {"id": "Lieu", "labels": {"fr": "Lieu", "ar": "مكان", "en": "Location", "de": "Ort", "tr": "Yer"},
     "comment": "Localisation géographique : gouvernorat ou zone industrielle AFI."},
    {"id": "Gouvernorat", "parent": "Lieu", "labels": {"fr": "Gouvernorat", "ar": "ولاية", "en": "Governorate", "de": "Gouvernement", "tr": "Vilayet"},
     "comment": "Subdivision administrative tunisienne (24 gouvernorats)."},
    {"id": "ZoneIndustrielle", "parent": "Lieu", "labels": {"fr": "Zone industrielle", "ar": "منطقة صناعية", "en": "Industrial zone", "de": "Industriegebiet", "tr": "Sanayi bölgesi"},
     "comment": "Zone industrielle aménagée ou gérée par l'AFI."},
    {"id": "Lot", "labels": {"fr": "Lot industriel", "ar": "مقسم صناعي", "en": "Industrial plot", "de": "Industriegrundstück", "tr": "Sanayi arsası"},
     "comment": "Parcelle de terrain industriel ; prix, statut et disponibilité restent dans la base AFI."},
    {"id": "SecteurActivite", "labels": {"fr": "Secteur d'activité", "ar": "قطاع النشاط", "en": "Business sector", "de": "Branche", "tr": "Faaliyet sektörü"},
     "comment": "Domaine industriel ou activité économique."},
    {"id": "Commodite", "labels": {"fr": "Commodité et proximité", "ar": "مرافق وقرب", "en": "Utility and proximity", "de": "Infrastruktur", "tr": "Altyapı ve yakınlık"},
     "comment": "Infrastructure ou point d'accès proche d'une zone (port, aéroport, gare, autoroute...)."},
    {"id": "Demarche", "labels": {"fr": "Démarche administrative", "ar": "إجراء إداري", "en": "Administrative procedure", "de": "Verwaltungsverfahren", "tr": "İdari prosedür"},
     "comment": "Étape ou dossier requis pour l'acquisition ou un service AFI."},
    {"id": "Incitation", "labels": {"fr": "Incitation", "ar": "حوافز", "en": "Incentive", "de": "Förderung", "tr": "Teşvik"},
     "comment": "Aide financière, prime ou exonération accordée aux investisseurs."},
    {"id": "Organisme", "labels": {"fr": "Organisme", "ar": "هيكل عمومي", "en": "Agency", "de": "Behörde", "tr": "Kurum"},
     "comment": "Institution publique impliquée dans l'investissement industriel."},
    {"id": "Projet", "labels": {"fr": "Projet d'investissement", "ar": "مشروع استثماري", "en": "Investment project", "de": "Investitionsprojekt", "tr": "Yatırım projesi"},
     "comment": "Projet industriel : nature, emplois, investissement, superficie."},
    {"id": "NatureProjet", "parent": "Projet", "labels": {"fr": "Nature de projet", "ar": "طبيعة المشروع", "en": "Project type", "de": "Projektart", "tr": "Proje türü"},
     "comment": "Création, extension, relocalisation, projet exportateur."},
    {"id": "ServiceAFI", "labels": {"fr": "Service de l'AFI", "ar": "خدمة الوكالة العقارية الصناعية", "en": "AFI service", "de": "AFI-Dienstleistung", "tr": "AFI hizmeti"},
     "comment": "Prestation officielle fournie par l'AFI aux promoteurs."},
]
TOP_FAMILIES = ["Lieu", "Lot", "SecteurActivite", "Commodite", "Demarche", "Incitation", "Organisme", "Projet", "ServiceAFI"]

INCITATIONS = [
    {"id": "PrimeDevRegional", "fr": "Prime / subvention de développement régional (APII), déduite du prix du terrain",
     "ar": "منحة التنمية الجهوية", "en": "Regional development grant", "managedBy": "APII"},
    {"id": "AvantagesFiscaux", "fr": "Avantages fiscaux et sociaux du code de l'investissement (détails : TIA / APII)",
     "ar": "امتيازات جبائية واجتماعية", "en": "Tax and social incentives", "managedBy": "TIA"},
]

DEMARCHES = [
    {"id": "DemandeAcquisition", "fr": "Demande et confirmation d'acquisition", "ar": "مطلب اقتناء", "en": "Purchase application", "fiche": 16},
    {"id": "AvisComiteRegional", "fr": "Avis du comité régional de suivi des zones industrielles", "ar": "رأي اللجنة الجهوية", "en": "Regional committee opinion", "fiche": 16},
    {"id": "LettreAttribution", "fr": "Lettre d'attribution (30 jours pour payer)", "ar": "رسالة إسناد", "en": "Allocation letter", "fiche": 16},
    {"id": "Delimitation", "fr": "Délimitation topographique du lot", "ar": "تحديد المقسم", "en": "Plot staking", "fiche": 16},
    {"id": "ContratVente", "fr": "Contrat de vente", "ar": "عقد البيع", "en": "Sale contract", "fiche": 16},
    {"id": "ActeDefinitif", "fr": "Acte explicatif ou définitif", "ar": "عقد توضيحي أو نهائي", "en": "Final deed", "fiche": 20},
]

_GRAPH: Optional[Graph] = None


def _slug(text: str) -> str:
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "_", text.strip()).strip("_")
    return cleaned[:60] or "item"


_TAG_HINTS = {
    "de": {"flughafen", "hafen", "bahnhof", "autobahn", "bundesstraße"},
    "tr": {"havalimanı", "havalimani", "liman", "tren", "istasyon", "otoyol", "karayolu"},
    "en": {"airport", "seaport", "motorway", "highway", "train", "rail", "railway", "station", "national road"},
    "aeb-Latn": {"matar", "mina", "marsa", "bor", "sekka", "otoroute", "ayroport", "tran"},
}


def _guess_tag(term: str) -> str:
    """Balise de langue d'un synonyme de commodité (BNF19 : tout synonyme est balisé)."""
    if re.search(r"[؀-ۿ]", term):
        return "ar"
    low = term.lower()
    for tag, words in _TAG_HINTS.items():
        if low in words:
            return tag
    return "fr"


def _add_terms(g: Graph, node: URIRef, terms_by_tag: dict[str, list[str]]) -> None:
    for tag, terms in terms_by_tag.items():
        for i, t in enumerate(terms):
            lit = Literal(t, lang=tag)
            if i == 0:
                g.add((node, SKOS.prefLabel, lit))
            g.add((node, SKOS.altLabel, lit))


def build_ontology(export: bool = True) -> Graph:
    """Construit le graphe OWL/RDF complet depuis le lexique métier et afi.db."""
    import services_afi

    g = Graph()
    for prefix, ns in (("afi", AFI), ("data", DATA), ("owl", OWL), ("rdfs", RDFS), ("skos", SKOS), ("xsd", XSD)):
        g.bind(prefix, ns)

    onto_uri = URIRef("http://afi.nat.tn/ontology")
    version = _dt.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    g.add((onto_uri, RDF.type, OWL.Ontology))
    g.add((onto_uri, RDFS.label, Literal("Ontologie AFI Dalila", lang="fr")))
    g.add((onto_uri, OWL.versionInfo, Literal(version)))
    g.add((onto_uri, RDFS.comment, Literal(
        "Ontologie OWL 2 des 9 familles de concepts de l'investissement industriel en Tunisie (AFI), "
        "synonymes balisés dans les 8 langues de Dalila.", lang="fr")))

    # ── Propriétés ────────────────────────────────────────────────────────────
    obj_props = [
        ("locatedIn", "Lieu", "Gouvernorat"),
        ("hasLot", "ZoneIndustrielle", "Lot"),
        ("hasCommodite", "ZoneIndustrielle", "Commodite"),
        ("procheDe", "ZoneIndustrielle", "Commodite"),
        ("ofType", "Commodite", "Commodite"),
        ("hostsSecteur", "ZoneIndustrielle", "SecteurActivite"),
        ("eligibleFor", "ZoneIndustrielle", "Incitation"),
        ("managedBy", None, "Organisme"),
        ("relevantOrganisme", "SecteurActivite", "Organisme"),
        ("needsCommodite", "SecteurActivite", "Commodite"),
        ("requiresDemarche", "ServiceAFI", "Demarche"),
        ("concernsSecteur", "Projet", "SecteurActivite"),
    ]
    for prop, dom, rng in obj_props:
        p = AFI[prop]
        g.add((p, RDF.type, OWL.ObjectProperty))
        if dom:
            g.add((p, RDFS.domain, AFI[dom]))
        if rng:
            g.add((p, RDFS.range, AFI[rng]))
    for dp, rng in (("codeZone", XSD.integer), ("superficieM2", XSD.float), ("distanceKm", XSD.float),
                    ("isDevReg", XSD.boolean), ("sourceFiche", XSD.integer), ("emplois", XSD.integer),
                    ("investissementDT", XSD.decimal), ("lotId", XSD.integer)):
        g.add((AFI[dp], RDF.type, OWL.DatatypeProperty))
        g.add((AFI[dp], RDFS.range, rng))

    # ── Classes, libellés, synonymes balisés ─────────────────────────────────
    for cdef in CONCEPT_DEFINITIONS:
        cls = AFI[cdef["id"]]
        g.add((cls, RDF.type, OWL.Class))
        if "parent" in cdef:
            g.add((cls, RDFS.subClassOf, AFI[cdef["parent"]]))
        for lang_code, lbl in cdef["labels"].items():
            g.add((cls, RDFS.label, Literal(lbl, lang=lang_code)))
        g.add((cls, RDFS.comment, Literal(cdef["comment"], lang="fr")))
        if cdef["id"] in lexicon.CONCEPT_SYNONYMS:
            _add_terms(g, cls, lexicon.CONCEPT_SYNONYMS[cdef["id"]])

    # Les 9 familles sont deux à deux disjointes (permet au raisonneur de détecter une incohérence)
    disj = BNode()
    g.add((disj, RDF.type, OWL.AllDisjointClasses))
    lst = BNode()
    Collection(g, lst, [AFI[f] for f in TOP_FAMILIES])
    g.add((disj, OWL.members, lst))

    # ── Organismes ───────────────────────────────────────────────────────────
    for o in lexicon.ORGANISMES:
        uri = DATA[f"Organisme_{o['id']}"]
        g.add((uri, RDF.type, AFI.Organisme))
        for lc in ("fr", "ar", "en"):
            g.add((uri, RDFS.label, Literal(o[lc], lang=lc)))
        for tag in ("fr", "en", "aeb-Latn"):  # sigle identique dans ces langues
            g.add((uri, SKOS.altLabel, Literal(o["id"], lang=tag)))
        g.add((uri, RDFS.seeAlso, URIRef(o["url"])))
        g.add((uri, RDFS.comment, Literal(o["role"], lang="fr")))

    # ── Types de commodités (port, aéroport, gare, autoroute, route) ─────────
    for cid, t in lexicon.COMMODITE_TYPES.items():
        uri = DATA[f"CommType_{t['id']}"]
        g.add((uri, RDF.type, AFI.Commodite))
        for lc in ("fr", "en", "ar"):
            g.add((uri, RDFS.label, Literal(t[lc], lang=lc)))
        for syn in t["syn"]:
            g.add((uri, SKOS.altLabel, Literal(syn, lang=_guess_tag(syn))))

    # ── Secteurs + relations de conseil (BF20) ───────────────────────────────
    for s in lexicon.SECTEURS:
        uri = DATA[f"Secteur_{s['id']}"]
        g.add((uri, RDF.type, AFI.SecteurActivite))
        for lc in ("fr", "en", "ar"):
            g.add((uri, RDFS.label, Literal(s[lc], lang=lc)))
        _add_terms(g, uri, s["syn"])
        g.add((uri, AFI.relevantOrganisme, DATA[f"Organisme_{s['organisme']}"]))
        for need in s["needs"]:
            g.add((uri, AFI.needsCommodite, DATA[f"CommType_{need}"]))

    # ── Natures de projet (famille Projet) ───────────────────────────────────
    for n in lexicon.NATURES_PROJET:
        uri = DATA[f"NatureProjet_{n['id']}"]
        g.add((uri, RDF.type, AFI.NatureProjet))
        for lc in ("fr", "en", "ar"):
            g.add((uri, RDFS.label, Literal(n[lc], lang=lc)))

    # ── Incitations et démarches ─────────────────────────────────────────────
    for inc in INCITATIONS:
        uri = DATA[f"Incitation_{inc['id']}"]
        g.add((uri, RDF.type, AFI.Incitation))
        for lc in ("fr", "ar", "en"):
            g.add((uri, RDFS.label, Literal(inc[lc], lang=lc)))
        g.add((uri, AFI.managedBy, DATA[f"Organisme_{inc['managedBy']}"]))
    for d in DEMARCHES:
        uri = DATA[f"Demarche_{d['id']}"]
        g.add((uri, RDF.type, AFI.Demarche))
        for lc in ("fr", "ar", "en"):
            g.add((uri, RDFS.label, Literal(d[lc], lang=lc)))
        g.add((uri, AFI.sourceFiche, Literal(d["fiche"], datatype=XSD.integer)))
        g.add((uri, AFI.managedBy, DATA["Organisme_AFI"]))

    # ── Les 8 services de l'AFI (section IV.6) ───────────────────────────────
    lang_to_tag = {"fr": "fr", "en": "en", "ar": "ar", "de": "de", "tr": "tr", "tn": "aeb-Latn"}
    for s in services_afi.AFI_SERVICES:
        uri = DATA[f"Service_{s['id']}"]
        g.add((uri, RDF.type, AFI.ServiceAFI))
        for lc, title in s["titres"].items():
            g.add((uri, RDFS.label, Literal(title, lang=lang_to_tag.get(lc, lc))))
        for lc, terms in s["terms"].items():
            for t in terms:
                tag = lexicon.LANG_TAGS.get(lc, [lc])
                tag = tag[-1] if re.search(r"[a-z]", t, re.IGNORECASE) and len(tag) > 1 else tag[0]
                g.add((uri, SKOS.altLabel, Literal(t, lang=tag)))
        for fid in s["fiches"]:
            g.add((uri, AFI.sourceFiche, Literal(fid, datatype=XSD.integer)))
        g.add((uri, AFI.managedBy, DATA["Organisme_AFI"]))
        g.add((uri, RDFS.seeAlso, URIRef(services_afi.SOURCE_URL)))
        if s["id"] == "acquisition_lot":
            for d in DEMARCHES[:5]:
                g.add((uri, AFI.requiresDemarche, DATA[f"Demarche_{d['id']}"]))
        if s["id"] == "acte_precision":
            g.add((uri, AFI.requiresDemarche, DATA["Demarche_ActeDefinitif"]))

    # ── Gouvernorats ─────────────────────────────────────────────────────────
    for gid, names in db.GOUVERNORATS.items():
        g_uri = DATA[f"Gouv_{gid}"]
        g.add((g_uri, RDF.type, AFI.Gouvernorat))
        g.add((g_uri, RDFS.label, Literal(names["fr"], lang="fr")))
        g.add((g_uri, RDFS.label, Literal(names["ar"], lang="ar")))

    # ── Peuplement depuis afi.db (liens uniquement) ──────────────────────────
    if db.DB_PATH.exists():
        conn = db.get_conn()
        cur = conn.cursor()
        for z in cur.execute("SELECT code_zone, zone_libelle_francais, zone_libelle_arabe, gouv_id, zone_devReg FROM zones"):
            z_uri = DATA[f"Zone_{z['code_zone']}"]
            g.add((z_uri, RDF.type, AFI.ZoneIndustrielle))
            g.add((z_uri, AFI.codeZone, Literal(int(z["code_zone"]), datatype=XSD.integer)))
            if z["zone_libelle_francais"]:
                g.add((z_uri, RDFS.label, Literal(z["zone_libelle_francais"].strip(), lang="fr")))
            if z["zone_libelle_arabe"]:
                g.add((z_uri, RDFS.label, Literal(z["zone_libelle_arabe"].strip(), lang="ar")))
            if z["gouv_id"]:
                g.add((z_uri, AFI.locatedIn, DATA[f"Gouv_{z['gouv_id']}"]))
            if z["zone_devReg"]:
                g.add((z_uri, AFI.eligibleFor, DATA["Incitation_PrimeDevRegional"]))
            g.add((z_uri, AFI.eligibleFor, DATA["Incitation_AvantagesFiscaux"]))

        # Lots : uniquement le lien zone -> lot (prix, statut, disponibilité restent en base)
        for l in cur.execute("SELECT LOT_ID, ZONE_ID, LOT_NUM, LOT_SUP_LOTIS FROM lots WHERE LOT_SUP_LOTIS > 0"):
            l_uri = DATA[f"Lot_{l['LOT_ID']}"]
            g.add((l_uri, RDF.type, AFI.Lot))
            g.add((l_uri, AFI.lotId, Literal(int(l["LOT_ID"]), datatype=XSD.integer)))
            g.add((l_uri, RDFS.label, Literal(f"Lot {l['LOT_NUM']}", lang="fr")))
            g.add((l_uri, AFI.superficieM2, Literal(float(l["LOT_SUP_LOTIS"]), datatype=XSD.float)))
            if l["ZONE_ID"]:
                g.add((DATA[f"Zone_{l['ZONE_ID']}"], AFI.hasLot, l_uri))

        # Commodités nommées + type + proximité
        for c in cur.execute(
            """SELECT code_zone, com_id, TRIM(zc_libelle_francais) AS fr, TRIM(zc_libelle_arabe) AS ar, zc_distance
               FROM zone_commodites WHERE com_id IN (1,2,3,4,5) AND TRIM(COALESCE(zc_libelle_francais,'')) != ''"""
        ):
            t = lexicon.COMMODITE_TYPES[c["com_id"]]
            c_uri = DATA[f"Comm_{t['id']}_{_slug(c['fr'])}"]
            g.add((c_uri, RDF.type, AFI.Commodite))
            g.add((c_uri, RDFS.label, Literal(f"{t['fr']} {c['fr']}", lang="fr")))
            g.add((c_uri, AFI.ofType, DATA[f"CommType_{t['id']}"]))
            z_uri = DATA[f"Zone_{c['code_zone']}"]
            g.add((z_uri, AFI.hasCommodite, c_uri))
            if c["zc_distance"] is not None and c["zc_distance"] <= PROXIMITY_KM:
                g.add((z_uri, AFI.procheDe, DATA[f"CommType_{t['id']}"]))

        # Secteurs déjà implantés (sans nom de promoteur)
        for s in cur.execute(
            "SELECT DISTINCT ZONE_ID, TRIM(LOT_PROJET) AS p FROM lots WHERE LOT_PROJET IS NOT NULL AND TRIM(LOT_PROJET) != '' LIMIT 1500"
        ):
            s_uri = DATA[f"Sect_{_slug(s['p'])}"]
            g.add((s_uri, RDF.type, AFI.SecteurActivite))
            g.add((s_uri, RDFS.label, Literal(s["p"], lang="fr")))
            if s["ZONE_ID"]:
                g.add((DATA[f"Zone_{s['ZONE_ID']}"], AFI.hostsSecteur, s_uri))
        conn.close()

    _apply_learned_synonyms(g)

    if export:
        g.serialize(destination=str(ONTOLOGY_TTL), format="turtle")
        g.serialize(destination=str(ONTOLOGY_OWL), format="xml")
        try:
            VERSIONS_DIR.mkdir(parents=True, exist_ok=True)
            g.serialize(destination=str(VERSIONS_DIR / f"dalila_ontology_{version.replace(':', '-')}.ttl"), format="turtle")
        except Exception:
            pass
    return g


def _apply_learned_synonyms(g: Graph) -> int:
    """Ajoute au graphe les synonymes publiés par l'apprentissage (non annulés)."""
    try:
        conn = db.get_conn()
        rows = conn.execute(
            "SELECT term, lang_tag, concept FROM learned_synonyms WHERE status = 'published'"
        ).fetchall()
        conn.close()
    except Exception:
        return 0
    for r in rows:
        node = AFI[r["concept"]] if not r["concept"].startswith("data:") else DATA[r["concept"][5:]]
        g.add((node, SKOS.altLabel, Literal(r["term"], lang=r["lang_tag"] or None)))
    return len(rows)


def get_graph() -> Graph:
    """Retourne le graphe RDF en cache (ou le charge / construit)."""
    global _GRAPH
    if _GRAPH is None:
        if ONTOLOGY_TTL.exists():
            g = Graph()
            g.parse(str(ONTOLOGY_TTL), format="turtle")
            _apply_learned_synonyms(g)
            _GRAPH = g
        else:
            _GRAPH = build_ontology(export=True)
    return _GRAPH


def invalidate() -> None:
    global _GRAPH, _TERM_INDEX
    _GRAPH = None
    _TERM_INDEX = None


# ── Résolution de concepts (BF17) ─────────────────────────────────────────────
def _norm(text: str) -> str:
    text = (text or "").lower()
    text = "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn" or "؀" <= c <= "ۿ")
    text = re.sub(r"[أإآ]", "ا", text).replace("ة", "ه").replace("ى", "ي")
    return re.sub(r"\s+", " ", text).strip()


_TERM_INDEX: Optional[list[tuple[str, str, str, str]]] = None  # (terme normalisé, uri, kind, lang)


def _term_index() -> list[tuple[str, str, str, str]]:
    global _TERM_INDEX
    if _TERM_INDEX is not None:
        return _TERM_INDEX
    g = get_graph()
    idx = []
    classes = set(g.subjects(RDF.type, OWL.Class))
    for pred in (RDFS.label, SKOS.altLabel, SKOS.prefLabel):
        for s, _, lbl in g.triples((None, pred, None)):
            if not isinstance(s, URIRef):
                continue
            us = str(s)
            if "/data/Lot_" in us or "/data/Sect_" in us or "/data/Comm_" in us:
                continue
            t = _norm(str(lbl))
            if len(t) < 2:
                continue
            idx.append((t, us, "class" if s in classes else "instance", getattr(lbl, "language", None) or ""))
    _TERM_INDEX = idx
    return idx


def _match(hay: str, term: str) -> bool:
    if re.search(r"[؀-ۿ]", term):
        return term in hay
    # Langues à suffixes (turc, allemand...) : « artırma » doit reconnaître « artırmaya »
    suffix = r"\w{0,5}" if len(term) >= 5 else ""
    return re.search(rf"(?<![\w]){re.escape(term)}{suffix}(?![\w])", hay) is not None


def resolve_concept(term: str) -> list[dict[str, Any]]:
    """
    Résout un terme ou une question (8 langues, arabizi compris) vers les classes et
    instances de l'ontologie (ex : 'terrain', 'plot', 'أرض', '9at3a' -> afi:Lot).
    """
    import language

    raw = (term or "").strip()
    if not raw:
        return []
    hay = " " + _norm(language.normalize_for_understanding(raw)) + " "
    g = get_graph()
    found: dict[str, dict[str, Any]] = {}
    for t, uri, kind, lang in _term_index():
        if not _match(hay, t):
            continue
        key = uri
        if key not in found:
            node = URIRef(uri)
            if kind == "class":
                cid = uri.split("#")[-1]
                found[key] = {
                    "kind": "class", "concept": f"afi:{cid}",
                    "labels": {l.language: str(l) for l in g.objects(node, RDFS.label) if l.language in ("fr", "ar", "en")},
                    "matched_synonyms": [],
                }
            else:
                types = [str(x).split("#")[-1] for x in g.objects(node, RDF.type) if str(x).startswith(str(AFI))]
                if not types:
                    continue
                found[key] = {
                    "kind": "instance", "uri": uri.split("/")[-1], "type": types[0],
                    "label": next((str(l) for l in g.objects(node, RDFS.label) if l.language == "fr"), uri.split("/")[-1]),
                    "matched_synonyms": [],
                }
        syns = found[key]["matched_synonyms"]
        if len(syns) < 6:
            syns.append(f"{t}@{lang}" if lang else t)
    # Une instance implique sa famille (ex : Secteur_Peche -> afi:SecteurActivite)
    for m in list(found.values()):
        if m["kind"] == "instance":
            fam = _family_of(m["type"])
            key = str(AFI[fam])
            if key not in found:
                found[key] = {"kind": "class", "concept": f"afi:{fam}", "labels": {}, "matched_synonyms": [f"via {m['uri']}"]}
    return list(found.values())


def _family_of(cls: str) -> str:
    parents = {c["id"]: c.get("parent") for c in CONCEPT_DEFINITIONS}
    while parents.get(cls):
        cls = parents[cls]
    return cls


def run_sparql(sparql_query: str) -> list[dict[str, str]]:
    """Exécute une requête SPARQL 1.1 SELECT sur l'ontologie AFI."""
    g = get_graph()
    res = g.query(sparql_query)
    cols = [str(v) for v in res.vars] if res.vars else []
    return [{cols[i]: str(row[i]) if row[i] is not None else "" for i in range(len(cols))} for row in res]


def query_ontology(query: str, concept_filter: Optional[str] = None) -> dict[str, Any]:
    """Point d'entrée sémantique pour l'agent : concepts, instances et conseils liés."""
    g = get_graph()
    matches = resolve_concept(query)
    classes = [m for m in matches if m["kind"] == "class" and (not concept_filter or concept_filter.lower() in m["concept"].lower())]
    instances = [m for m in matches if m["kind"] == "instance"][:12]
    advice = advise_for_project(query) if any(m.get("type") == "SecteurActivite" for m in instances) else None
    return {
        "query": query,
        "resolved_concepts": classes,
        "matching_instances": instances,
        "conseil_secteur": advice,
        "ontology_stats": {"triples_count": len(g), "classes_count": len(set(g.subjects(RDF.type, OWL.Class)))},
    }


# ── Raisonnement de conseil par SPARQL (BF20) ─────────────────────────────────
def advise_for_project(text: str, limit_zones: int = 5) -> Optional[dict[str, Any]]:
    """
    Relie un projet à son secteur, à l'organisme compétent et aux commodités utiles,
    puis aux zones proches de ces commodités, avec l'explication du lien.
    Ex. : projet de pêche -> APIA + zones proches d'un port.
    """
    sectors = [m for m in resolve_concept(text) if m["kind"] == "instance" and m["type"] == "SecteurActivite"
               and m["uri"].startswith("Secteur_")]
    if not sectors:
        return None
    sec_uri = DATA[sectors[0]["uri"]]
    q = f"""
    PREFIX afi: <{AFI}> PREFIX rdfs: <{RDFS}>
    SELECT ?orgLabel ?orgUrl ?typeLabel ?zone ?zoneLabel ?code WHERE {{
      <{sec_uri}> afi:relevantOrganisme ?org ; afi:needsCommodite ?type .
      ?org rdfs:label ?orgLabel . FILTER(lang(?orgLabel) = "fr")
      OPTIONAL {{ ?org rdfs:seeAlso ?orgUrl }}
      ?type rdfs:label ?typeLabel . FILTER(lang(?typeLabel) = "fr")
      OPTIONAL {{
        ?zone afi:procheDe ?type ; rdfs:label ?zoneLabel ; afi:codeZone ?code .
        FILTER(lang(?zoneLabel) = "fr")
      }}
    }}"""
    rows = run_sparql(q)
    if not rows:
        return None
    org = rows[0]["orgLabel"]
    types = sorted({r["typeLabel"] for r in rows})
    zones: dict[str, dict] = {}
    for r in rows:
        if r.get("code") and r["code"] not in zones:
            zones[r["code"]] = {"code_zone": int(r["code"]), "nom": r["zoneLabel"], "proche_de": r["typeLabel"]}
    # Garder les zones qui ont des lots disponibles (donnée lue en base, pas dans le graphe)
    ranked = []
    if zones:
        conn = db.get_conn()
        for z in zones.values():
            n = conn.execute(
                "SELECT COUNT(*) FROM lots WHERE ZONE_ID = ? AND LOT_ETAT = 1 AND (LOT_PROMOTEUR IS NULL OR LOT_PROMOTEUR = '')",
                (str(z["code_zone"]),),
            ).fetchone()[0]
            if n:
                z["lots_disponibles"] = n
                ranked.append(z)
        conn.close()
    ranked.sort(key=lambda z: -z["lots_disponibles"])
    sec = next(s for s in lexicon.SECTEURS if f"Secteur_{s['id']}" == sectors[0]["uri"])
    return {
        "secteur": sec["fr"],
        "organisme": org,
        "organisme_url": rows[0].get("orgUrl", ""),
        "commodites_utiles": types,
        "zones_proposees": ranked[:limit_zones],
        "explication": (
            f"Le secteur « {sec['fr']} » relève de {org} (afi:relevantOrganisme) et a besoin de : "
            f"{', '.join(types)} (afi:needsCommodite). Les zones proposées sont reliées à ces commodités "
            f"par afi:procheDe (≤ {int(PROXIMITY_KM)} km, distances de la base AFI) et ont des lots disponibles."
        ),
        "sparql": " ".join(q.split()),
    }


# ── Contrôle de cohérence (BNF19, BF19) ──────────────────────────────────────
def check_consistency(g: Optional[Graph] = None) -> dict[str, Any]:
    """
    Applique le raisonneur OWL-RL (owlrl) sur la partie terminologique + instances
    et signale toute incohérence (individu dans deux familles disjointes, owl:Nothing).
    """
    import owlrl

    g = g or get_graph()
    work = Graph()
    # Le raisonneur porte sur le schéma et les instances de référence (hors 6 000 lots, pour la rapidité)
    for t in g:
        s = str(t[0])
        if "/data/Lot_" in s or "/data/Comm_" in s:
            continue
        work.add(t)
    owlrl.DeductiveClosure(owlrl.OWLRL_Semantics, axiomatic_triples=False, datatype_axioms=False).expand(work)
    problems = []
    for s in work.subjects(RDF.type, OWL.Nothing):
        problems.append(f"{s} est de type owl:Nothing")
    # Violations de disjonction : un individu typé par deux familles
    fam_uris = {AFI[f] for f in TOP_FAMILIES}
    seen: dict[Any, set] = {}
    for s, _, o in work.triples((None, RDF.type, None)):
        if o in fam_uris and not isinstance(s, BNode) and (s, RDF.type, OWL.Class) not in work:
            seen.setdefault(s, set()).add(o)
    for s, fams in seen.items():
        if len(fams) > 1:
            problems.append(f"{s} appartient à des familles disjointes : {', '.join(str(f).split('#')[-1] for f in fams)}")
    families = {f: len(set(g.subjects(RDF.type, AFI[f]))) +
                sum(len(set(g.subjects(RDF.type, AFI[c["id"]]))) for c in CONCEPT_DEFINITIONS if c.get("parent") == f)
                for f in TOP_FAMILIES}
    # BNF19 : une requête SPARQL 1.1 de test par famille de concepts + rechargement de l'export Turtle
    sparql_tests = {}
    for fam in TOP_FAMILIES:
        q = (f"PREFIX afi: <{AFI}> PREFIX rdfs: <{RDFS}> "
             f"SELECT (COUNT(DISTINCT ?x) AS ?n) WHERE {{ ?x a ?c . ?c rdfs:subClassOf* afi:{fam} . }}")
        sparql_tests[fam] = int(next(iter(g.query(q)))[0])
    turtle_ok, turtle_err = True, ""
    try:
        Graph().parse(str(ONTOLOGY_TTL), format="turtle")
    except Exception as e:
        turtle_ok, turtle_err = False, str(e)[:200]
    tagged = sum(1 for _, _, o in g.triples((None, SKOS.altLabel, None)) if getattr(o, "language", None))
    total_alt = sum(1 for _ in g.triples((None, SKOS.altLabel, None)))
    return {"consistent": not problems, "sparql_par_famille": sparql_tests,
            "sparql_ok": all(v > 0 for v in sparql_tests.values()),
            "export_turtle_recharge": turtle_ok, "erreur_turtle": turtle_err,
            "synonymes_balises": f"{tagged}/{total_alt}", "problems": problems[:20], "instances_par_famille": families,
            "triples": len(g)}


def check_term_consistency(term: str, concept: str) -> dict[str, Any]:
    """Teste l'ajout d'un synonyme : le concept existe et l'ajout ne crée pas d'incohérence."""
    g = get_graph()
    node = AFI[concept] if (AFI[concept], RDF.type, OWL.Class) in g else DATA[concept]
    if (node, None, None) not in g:
        return {"ok": False, "reason": f"Concept inconnu : {concept}"}
    if re.fullmatch(r"[\d\s.,]+(dt|dinars?|m2|m²|%)?", term.strip().lower()):
        return {"ok": False, "reason": "Un nombre, un prix ou une surface ne peut pas être un synonyme"}
    # Le terme ne doit pas déjà désigner une autre famille (ambiguïté)
    other = [m["concept"] for m in resolve_concept(term) if m["kind"] == "class" and m["concept"] != f"afi:{concept}"]
    return {"ok": True, "autres_concepts_du_terme": other}
