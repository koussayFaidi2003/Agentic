"""
lexicon.py — Lexique multilingue de Dalila (BF2, BF16, BF17, BF22, BNF19).

Synonymes par concept, avec une balise de langue BCP 47 pour chacune des 8 langues :
  fr, en, ar (arabe standard), de, tr,
  aeb / aeb-Latn  : tunisien en lettres arabes / en arabizi
  arq / arq-Latn  : algérien
  ayl / ayl-Latn  : libyen
Ces balises sont reprises telles quelles dans l'ontologie OWL (skos:altLabel@lang).
"""
from __future__ import annotations

# Code de langue Dalila -> balises BCP 47 utilisées dans le graphe
LANG_TAGS = {
    "fr": ["fr"], "en": ["en"], "ar": ["ar"], "de": ["de"], "tr": ["tr"],
    "tn": ["aeb", "aeb-Latn"], "dz": ["arq", "arq-Latn"], "ly": ["ayl", "ayl-Latn"],
}

# ── 9 familles de concepts (section IV.5) ────────────────────────────────────
CONCEPT_SYNONYMS: dict[str, dict[str, list[str]]] = {
    "Lieu": {
        "fr": ["lieu", "emplacement", "région", "localisation", "adresse", "endroit"],
        "en": ["location", "place", "region", "area", "site"],
        "ar": ["مكان", "موقع", "جهة", "منطقة"],
        "de": ["Ort", "Standort", "Region", "Lage"],
        "tr": ["yer", "konum", "bölge", "lokasyon"],
        "aeb": ["بلاصة", "جهة"], "aeb-Latn": ["blassa", "jiha", "manta9a"],
        "arq": ["بلاصة", "جيهة"], "arq-Latn": ["blassa", "jiha"],
        "ayl": ["مكان", "منطقة"], "ayl-Latn": ["makan", "mante9a"],
    },
    "Gouvernorat": {
        "fr": ["gouvernorat", "wilaya", "province"],
        "en": ["governorate", "province"],
        "ar": ["ولاية"],
        "de": ["Gouvernement", "Provinz"],
        "tr": ["vilayet", "il"],
        "aeb": ["ولاية"], "aeb-Latn": ["wileya", "wilaya"],
        "arq": ["ولاية"], "arq-Latn": ["wilaya"],
        "ayl": ["بلدية"], "ayl-Latn": ["baladiya"],
    },
    "ZoneIndustrielle": {
        "fr": ["zone industrielle", "zi", "parc industriel", "pôle industriel"],
        "en": ["industrial zone", "industrial park", "industrial estate"],
        "ar": ["منطقة صناعية", "حي صناعي"],
        "de": ["Industriegebiet", "Gewerbegebiet", "Industriepark"],
        "tr": ["sanayi bölgesi", "organize sanayi", "endüstri bölgesi"],
        "aeb": ["منطقة صناعية", "زونة"], "aeb-Latn": ["manta9a sina3iya", "zone"],
        "arq": ["منطقة صناعية", "زونة"], "arq-Latn": ["zone industrielle", "manti9a sina3iya"],
        "ayl": ["منطقة صناعية"], "ayl-Latn": ["mante9a sena3iya"],
    },
    "Lot": {
        "fr": ["lot", "terrain", "parcelle", "lotissement", "foncier"],
        "en": ["plot", "land", "lot", "parcel", "site"],
        "ar": ["أرض", "مقسم", "قطعة أرض", "عقار"],
        "de": ["Grundstück", "Parzelle", "Fläche", "Bauland"],
        "tr": ["arsa", "parsel", "arazi"],
        "aeb": ["قطعة", "أرض", "مقسم"], "aeb-Latn": ["9at3a", "kat3a", "ardh", "terrain", "mi9sem"],
        "arq": ["قطعة", "أرض", "تيران"], "arq-Latn": ["terrain", "9et3a", "ardh"],
        "ayl": ["قطعة أرض", "أرض"], "ayl-Latn": ["ga6a3", "ardh", "9et3et ardh"],
    },
    "SecteurActivite": {
        "fr": ["secteur", "activité", "industrie", "filière", "branche"],
        "en": ["sector", "activity", "industry", "business"],
        "ar": ["قطاع", "نشاط", "صناعة"],
        "de": ["Branche", "Sektor", "Tätigkeit", "Industrie"],
        "tr": ["sektör", "faaliyet", "sanayi"],
        "aeb": ["قطاع", "خدمة"], "aeb-Latn": ["khedma", "sina3a", "9ta3"],
        "arq": ["قطاع", "خدمة"], "arq-Latn": ["khedma", "9ita3"],
        "ayl": ["قطاع", "شغل"], "ayl-Latn": ["shoghol", "9ita3"],
    },
    "Commodite": {
        "fr": ["commodité", "infrastructure", "proximité", "accès", "réseau"],
        "en": ["utility", "amenity", "infrastructure", "access", "proximity"],
        "ar": ["مرافق", "بنية تحتية", "قرب"],
        "de": ["Infrastruktur", "Anbindung", "Nähe"],
        "tr": ["altyapı", "ulaşım", "yakınlık"],
        "aeb": ["مرافق", "قريب"], "aeb-Latn": ["9rib", "mrafe9"],
        "arq": ["مرافق", "قريب"], "arq-Latn": ["9rib"],
        "ayl": ["مرافق", "قريب"], "ayl-Latn": ["griib"],
    },
    "Demarche": {
        "fr": ["démarche", "procédure", "étape", "dossier", "pièces", "documents", "formalité", "délai"],
        "en": ["procedure", "steps", "paperwork", "documents", "process"],
        "ar": ["إجراءات", "وثائق", "ملف", "مراحل"],
        "de": ["Verfahren", "Unterlagen", "Schritte", "Antrag"],
        "tr": ["prosedür", "belgeler", "adımlar", "başvuru"],
        "aeb": ["وراق", "إجراءات"], "aeb-Latn": ["wra9", "war9a", "ijra2et", "dossier"],
        "arq": ["وراق", "دوسي"], "arq-Latn": ["lwra9", "dossier"],
        "ayl": ["أوراق", "إجراءات"], "ayl-Latn": ["awra9"],
    },
    "Incitation": {
        "fr": ["incitation", "aide", "subvention", "prime", "avantage", "exonération", "avantage fiscal"],
        "en": ["incentive", "grant", "subsidy", "tax exemption", "benefit"],
        "ar": ["حوافز", "منحة", "امتيازات", "إعفاء جبائي"],
        "de": ["Förderung", "Zuschuss", "Steuerbefreiung", "Anreiz"],
        "tr": ["teşvik", "hibe", "vergi muafiyeti", "destek"],
        "aeb": ["منحة", "إعانة"], "aeb-Latn": ["min7a", "i3ana", "aide"],
        "arq": ["منحة", "دعم"], "arq-Latn": ["mon7a", "da3m"],
        "ayl": ["منحة", "دعم"], "ayl-Latn": ["men7a", "da3m"],
    },
    "Organisme": {
        "fr": ["organisme", "agence", "institution", "administration"],
        "en": ["agency", "authority", "institution"],
        "ar": ["وكالة", "هيكل", "مؤسسة", "إدارة"],
        "de": ["Behörde", "Agentur", "Institution"],
        "tr": ["kurum", "ajans", "kuruluş"],
        "aeb": ["إدارة", "وكالة"], "aeb-Latn": ["idara", "wkala"],
        "arq": ["إدارة"], "arq-Latn": ["l'idara"],
        "ayl": ["إدارة"], "ayl-Latn": ["idara"],
    },
    "Projet": {
        "fr": ["projet", "investissement", "usine", "entreprise", "unité industrielle", "société"],
        "en": ["project", "investment", "factory", "plant", "company"],
        "ar": ["مشروع", "استثمار", "مصنع", "شركة"],
        "de": ["Projekt", "Investition", "Fabrik", "Werk", "Unternehmen"],
        "tr": ["proje", "yatırım", "fabrika", "şirket"],
        "aeb": ["مشروع", "معمل"], "aeb-Latn": ["machrou3", "ma3mel", "projet", "chirka"],
        "arq": ["مشروع", "لوزين"], "arq-Latn": ["machrou3", "l'usine", "projet"],
        "ayl": ["مشروع", "مصنع"], "ayl-Latn": ["mashroo3", "masna3"],
    },
    "ServiceAFI": {
        "fr": ["service", "prestation", "attestation", "certificat", "document administratif"],
        "en": ["service", "certificate", "administrative document"],
        "ar": ["خدمة", "شهادة", "وثيقة إدارية"],
        "de": ["Dienstleistung", "Bescheinigung", "Urkunde"],
        "tr": ["hizmet", "belge", "sertifika"],
        "aeb": ["خدمة", "شهادة", "ورقة"], "aeb-Latn": ["khedma", "chhada", "war9a"],
        "arq": ["خدمة", "شهادة"], "arq-Latn": ["khedma", "chahada"],
        "ayl": ["خدمة", "شهادة"], "ayl-Latn": ["khedma", "shahada"],
    },
}

# Types de commodités dans zone_commodites.com_id (données AFI)
COMMODITE_TYPES: dict[int, dict] = {
    1: {"id": "Aeroport", "fr": "Aéroport", "en": "Airport", "ar": "مطار",
        "syn": ["aéroport", "aeroport", "airport", "مطار", "Flughafen", "havalimanı", "havalimani", "matar", "ayroport"]},
    2: {"id": "Port", "fr": "Port", "en": "Seaport", "ar": "ميناء",
        "syn": ["port", "seaport", "ميناء", "مرسى", "Hafen", "liman", "mina", "marsa", "bor", "بور"]},
    3: {"id": "Gare", "fr": "Gare ferroviaire", "en": "Railway station", "ar": "محطة قطار",
        "syn": ["gare", "train", "rail", "railway", "station", "محطة قطار", "قطار", "Bahnhof", "tren", "istasyon", "tran", "sekka"]},
    4: {"id": "Autoroute", "fr": "Autoroute", "en": "Motorway", "ar": "طريق سيارة",
        "syn": ["autoroute", "motorway", "highway", "طريق سيارة", "أوتوروت", "Autobahn", "otoyol", "otoroute", "l'autoroute"]},
    5: {"id": "RouteNationale", "fr": "Route nationale / principale", "en": "National road", "ar": "طريق وطنية",
        "syn": ["route nationale", "route principale", "national road", "طريق وطنية", "Bundesstraße", "karayolu", "GP", "RN"]},
}

# ── Secteurs d'activité, organismes compétents et commodités utiles (BF20) ────
# Relations du domaine : un secteur relève d'un organisme et a besoin de commodités.
SECTEURS: list[dict] = [
    {"id": "Peche", "fr": "Pêche et produits de la mer", "en": "Fishing and seafood", "ar": "الصيد البحري",
     "organisme": "APIA", "needs": ["Port"],
     "syn": {"fr": ["pêche", "poisson", "sardine", "thon", "conserverie de poisson", "mer"],
             "en": ["fishing", "fish", "sardine", "tuna", "seafood"], "ar": ["صيد بحري", "سمك", "سردين", "تن"],
             "de": ["Fischerei", "Fisch", "Sardine", "Thunfisch"], "tr": ["balıkçılık", "balık", "sardalya", "ton balığı"],
             "aeb": ["حوت", "سردين", "صيد"], "aeb-Latn": ["7out", "sardine", "sayd", "7outa"],
             "arq": ["حوت", "سردين"], "arq-Latn": ["7out", "sardine"],
             "ayl": ["حوت", "سردين"], "ayl-Latn": ["7oot", "sardin"]}},
    {"id": "Agroalimentaire", "fr": "Agroalimentaire", "en": "Agri-food", "ar": "الصناعات الغذائية",
     "organisme": "APIA", "needs": ["Autoroute"],
     "syn": {"fr": ["agroalimentaire", "alimentaire", "huile d'olive", "dattes", "lait", "conserves", "agriculture"],
             "en": ["food", "agri-food", "olive oil", "dates", "dairy", "agriculture"], "ar": ["صناعات غذائية", "زيت زيتون", "تمور", "حليب", "فلاحة"],
             "de": ["Lebensmittel", "Olivenöl", "Datteln", "Landwirtschaft"], "tr": ["gıda", "zeytinyağı", "hurma", "tarım"],
             "aeb": ["ماكلة", "زيت", "دقلة", "فلاحة"], "aeb-Latn": ["makla", "zit", "deglet", "fle7a"],
             "arq": ["ماكلة", "فلاحة"], "arq-Latn": ["makla", "fla7a"], "ayl": ["أكل", "زراعة"], "ayl-Latn": ["mekla", "zira3a"]}},
    {"id": "Textile", "fr": "Textile et habillement", "en": "Textile and clothing", "ar": "النسيج والملابس",
     "organisme": "APII", "needs": ["Port", "Autoroute"],
     "syn": {"fr": ["textile", "habillement", "confection", "vêtements", "couture"], "en": ["textile", "clothing", "garment", "apparel"],
             "ar": ["نسيج", "ملابس", "خياطة"], "de": ["Textil", "Bekleidung"], "tr": ["tekstil", "konfeksiyon", "giyim"],
             "aeb": ["خياطة", "حوايج"], "aeb-Latn": ["khyata", "7wayej", "confection"], "arq": ["خياطة"], "arq-Latn": ["khiyata"],
             "ayl": ["خياطة"], "ayl-Latn": ["khiyata"]}},
    {"id": "Mecanique", "fr": "Industries mécaniques et électriques", "en": "Mechanical and electrical industries", "ar": "الصناعات الميكانيكية والكهربائية",
     "organisme": "APII", "needs": ["Autoroute", "Port"],
     "syn": {"fr": ["mécanique", "électrique", "câblage", "automobile", "métallurgie", "électronique"],
             "en": ["mechanical", "electrical", "wiring", "automotive", "electronics", "metal"], "ar": ["ميكانيك", "كهرباء", "سيارات", "إلكترونيك"],
             "de": ["Mechanik", "Elektro", "Kabel", "Automobil", "Elektronik"], "tr": ["mekanik", "elektrik", "otomotiv", "kablo", "elektronik"],
             "aeb": ["ميكانيك", "تريسيتي"], "aeb-Latn": ["mécanique", "trisiti", "karhba"], "arq": ["ميكانيك"], "arq-Latn": ["mécanique"],
             "ayl": ["ميكانيكا"], "ayl-Latn": ["mekanika"]}},
    {"id": "Chimie", "fr": "Chimie et plastique", "en": "Chemicals and plastics", "ar": "الكيمياء والبلاستيك",
     "organisme": "APII", "needs": ["Port", "Autoroute"],
     "syn": {"fr": ["chimie", "plastique", "pharmaceutique", "cosmétique", "peinture"], "en": ["chemical", "plastic", "pharmaceutical", "cosmetics"],
             "ar": ["كيمياء", "بلاستيك", "أدوية"], "de": ["Chemie", "Kunststoff", "Pharma"], "tr": ["kimya", "plastik", "ilaç"],
             "aeb": ["بلاستيك", "دواء"], "aeb-Latn": ["plastique", "dwe"], "arq": ["بلاستيك"], "arq-Latn": ["plastik"],
             "ayl": ["بلاستيك"], "ayl-Latn": ["blastik"]}},
    {"id": "MateriauxConstruction", "fr": "Matériaux de construction et céramique", "en": "Building materials and ceramics", "ar": "مواد البناء والخزف",
     "organisme": "APII", "needs": ["Autoroute", "RouteNationale"],
     "syn": {"fr": ["matériaux de construction", "céramique", "brique", "ciment", "marbre"], "en": ["building materials", "ceramics", "brick", "cement", "marble"],
             "ar": ["مواد بناء", "خزف", "آجر", "إسمنت", "رخام"], "de": ["Baustoffe", "Keramik", "Zement", "Marmor"], "tr": ["yapı malzemesi", "seramik", "çimento", "mermer"],
             "aeb": ["ياجور", "سيمان"], "aeb-Latn": ["yajour", "siman", "marbre"], "arq": ["ياجور"], "arq-Latn": ["brique"],
             "ayl": ["طوب"], "ayl-Latn": ["toob"]}},
    {"id": "Logistique", "fr": "Logistique et entreposage", "en": "Logistics and warehousing", "ar": "اللوجستيك والتخزين",
     "organisme": "APII", "needs": ["Port", "Autoroute", "Aeroport"],
     "syn": {"fr": ["logistique", "entrepôt", "stockage", "export", "exportation"], "en": ["logistics", "warehouse", "storage", "export"],
             "ar": ["لوجستيك", "مخزن", "تخزين", "تصدير"], "de": ["Logistik", "Lager", "Export"], "tr": ["lojistik", "depo", "ihracat"],
             "aeb": ["دبو", "مخزن", "تصدير"], "aeb-Latn": ["dépôt", "dbou", "export"], "arq": ["ديبو"], "arq-Latn": ["dépôt"],
             "ayl": ["مخزن"], "ayl-Latn": ["makhzan"]}},
]

ORGANISMES: list[dict] = [
    {"id": "AFI", "fr": "Agence Foncière Industrielle (AFI)", "ar": "الوكالة العقارية الصناعية", "en": "Industrial Land Agency (AFI)",
     "url": "https://www.afi.nat.tn", "role": "Aménagement et vente des terrains industriels"},
    {"id": "APII", "fr": "Agence de Promotion de l'Industrie et de l'Innovation (APII)", "ar": "وكالة النهوض بالصناعة والتجديد",
     "en": "Agency for the Promotion of Industry and Innovation (APII)", "url": "https://www.tunisieindustrie.nat.tn",
     "role": "Déclaration des projets industriels, primes de développement régional"},
    {"id": "APIA", "fr": "Agence de Promotion des Investissements Agricoles (APIA)", "ar": "وكالة النهوض بالاستثمارات الفلاحية",
     "en": "Agricultural Investment Promotion Agency (APIA)", "url": "https://www.apia.com.tn",
     "role": "Projets agricoles, de pêche et de première transformation"},
    {"id": "TIA", "fr": "Tunisia Investment Authority (TIA)", "ar": "الهيئة التونسية للاستثمار", "en": "Tunisia Investment Authority (TIA)",
     "url": "https://tia.gov.tn", "role": "Grands projets d'investissement et incitations"},
    {"id": "FIPA", "fr": "Agence de Promotion de l'Investissement Extérieur (FIPA)", "ar": "وكالة النهوض بالاستثمار الخارجي",
     "en": "Foreign Investment Promotion Agency (FIPA)", "url": "https://investintunisia.tn", "role": "Investisseurs étrangers"},
    {"id": "SICAD", "fr": "SICAD (cahiers des charges administratifs)", "ar": "منظومة سيكاد", "en": "SICAD portal",
     "url": "http://www.sicad.gov.tn", "role": "Cahiers des charges des activités réglementées"},
    {"id": "ANPE", "fr": "Agence Nationale de Protection de l'Environnement (ANPE)", "ar": "الوكالة الوطنية لحماية المحيط",
     "en": "National Environmental Protection Agency (ANPE)", "url": "https://www.anpe.nat.tn", "role": "Validation de l'étude d'impact environnemental"},
    {"id": "INS", "fr": "Institut National de la Statistique (INS)", "ar": "المعهد الوطني للإحصاء", "en": "National Institute of Statistics (INS)",
     "url": "https://www.ins.tn", "role": "Statistiques"},
]

# ── Natures de projet (famille « Projet ») ────────────────────────────────────
NATURES_PROJET: list[dict] = [
    {"id": "Creation", "fr": "Création d'une nouvelle unité", "en": "New plant", "ar": "إحداث مشروع جديد"},
    {"id": "Extension", "fr": "Extension d'une unité existante", "en": "Extension", "ar": "توسعة مشروع قائم"},
    {"id": "Relocalisation", "fr": "Relocalisation / transfert", "en": "Relocation", "ar": "نقل المشروع"},
    {"id": "Exportateur", "fr": "Projet totalement exportateur", "en": "Fully exporting project", "ar": "مشروع مصدّر كليا"},
]


def all_concept_terms() -> dict[str, list[tuple[str, str]]]:
    """concept_id -> [(terme, balise_langue)] pour toutes les familles et secteurs."""
    out: dict[str, list[tuple[str, str]]] = {}
    for cid, by_lang in CONCEPT_SYNONYMS.items():
        out[cid] = [(t, tag) for tag, terms in by_lang.items() for t in terms]
    return out
