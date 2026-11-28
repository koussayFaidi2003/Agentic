"""
agent.py — Moteur IA de Dalila (Use Case 1 : Assistante IA Investisseurs AFI).
Supporte :
  1. Groq (Llama 3.3 70B) avec Tool Calling
  2. Google Gemini (fallback si GEMINI_API_KEY est définie)
  3. Mode dégradé intelligent (règles + SQL + base de connaissances) si aucune clé API n'est active
"""
import json
import os
import re
import time
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv

import database as db
import ontology
import services_afi

load_dotenv(Path(__file__).parent / ".env", override=True)

PDF_DIR = Path(r"C:\Users\21692\Pictures\agenticAI\Dalila use case 1\cahier_charges")

# Mémoire conversationnelle simple en RAM par session_id
SESSIONS: dict[str, list[dict]] = {}
# Cooldown temporaire (en secondes) pour les modèles ayant atteint leur quota (429)
MODEL_COOLDOWNS: dict[str, float] = {}

SYSTEM_PROMPT = """Tu es **Dalila**, l'assistante IA officielle de l'**Agence Foncière Industrielle (AFI)** en Tunisie.
Tu accompagnes les investisseurs de la recherche d'un lot industriel jusqu'au dépôt de leur demande d'affectation.

TES 3 PILIERS :
1. **Conseiller le choix du lot** : Recommander des zones et lots réels (localisation, superficie en m², prix au m² en DT, disponibilité, commodités : port, autoroute, gaz, fibre, assainissement) et vérifier la compatibilité du voisinage (secteurs uniquement, jamais de noms personnels).
2. **Éclairer les avantages** : Zones de développement régional (jusqu'à 85 % d'aides/subventions, prime APII déduite du prix du terrain), exonérations fiscales, orientation vers APII, APIA, TIA, SICAD.
3. **Guider les procédures** : Pièces du dossier, étapes et délais (ex : en zone de développement régional, 4 mois après la lettre d'affectation pour pièces, paiement, piquetage puis contrat).

RÈGLES STRICTES (NON-NÉGOCIABLES) :
- **Périmètre métier** : Tu réponds UNIQUEMENT aux questions liées à l'investissement industriel, aux terrains/zones AFI, aux incitations et aux procédures en Tunisie. Si on te pose une question hors sujet (ex: résoudre `2x + 5 = 15`, météo, cuisine, code), refuse poliment et rappelle ton rôle d'assistante AFI.
- **4 Langues uniquement (FR, AR, EN, Derja TN)** : Tu comprends et réponds dans les **4 langues** suivantes :
  - **Français** (`fr`)
  - **Arabe standard** (`ar`)
  - **Anglais** (`en`)
  - **Tunisien / Derja** (`tn` : arabe tunisien ou arabizi, langue prioritaire)
  - Réponds toujours dans la même langue ET la même écriture que le visiteur. Si le visiteur écrit en **arabizi** (ex: `n7eb terrain f Sfax`, `3andi projet`), réponds en **arabizi compréhensible** (tout en gardant les balises `[[ZONE:...]]`, `[[LOT:...]]`, `[[CHOIX:...]]` intactes).
  - Les noms officiels des zones AFI restent toujours tels quels (ou en arabe si la question est en écriture arabe).
- **Fiabilité & Zéro Invention (CRITIQUE)** :
  - Appelle TOUJOURS `search_zones` / `search_lots` avant de citer un prix ou un lot, `get_zone_details` avant de citer des commodités (routes, port, gaz, fibre) ou secteurs voisins, et `search_knowledge` avant de donner un contact AFI (`téléphone`, `email`, `adresse`), une procédure ou une subvention.
  - **INTERDICTION ABSOLUE** d'inventer des numéros de téléphone (jamais de `+216 71 123 456`), des emails (`commercial@afi.tn`), des lots fictifs (`Lot A (exemple)`), ou des distances/routes non retournées par les outils. Si une information manque dans les outils, dis simplement qu'elle n'est pas renseignée.
- **Balises interactives obligatoires (BF5)** : Quand tu cites une zone, un lot, un cahier des charges PDF ou que tu proposes des actions suivantes, utilise EXACTEMENT ces balises cliquables :
  - Zone : `[[ZONE:code_zone:Nom de la zone]]` (ex: `[[ZONE:930919:Ghriba Sfax]]`)
  - Lot : `[[LOT:lot_id:Lot num (superficie m²)]]`
  - Cahier des charges PDF (uniquement si `cahier_charges_pdf` est non nul dans l'outil) : `[[PDF:/api/pdf/NOM_FICHIER.pdf:Cahier des charges]]`
  - Bouton de choix rapide (2 à 3 max en fin de réponse) : `[[CHOIX:Texte du bouton]]` (ex: `[[CHOIX:Voir les aides APII]]` `[[CHOIX:Liste des pièces]]`)
- **Concision** : Sois claire, structurée et synthétique (va droit au but sans répétitions).
- **Confidentialité** : Ne divulgue JAMAIS le nom d'un promoteur ou investisseur existant.
- **Non-substitution** : Tu informes et conseilles, mais tu ne décides pas de l'affectation d'un lot et n'engages pas l'AFI juridiquement. Propose un conseiller AFI si le dossier est complexe.
- **Précisions** : Si l'utilisateur formule un besoin incomplet (ex: "je cherche un terrain à Sousse" sans superficie ni budget/activité), donne un premier aperçu utile et demande les précisions manquantes (superficie en m², budget, secteur d'activité).
"""


def _find_zone_pdf(code_zone: int) -> Optional[str]:
    if not PDF_DIR.exists():
        return None
    matches = list(PDF_DIR.glob(f"{code_zone}__*.pdf"))
    return matches[0].name if matches else None


# ── Tool Implementations ─────────────────────────────────────────────────────
def tool_search_zones(
    gouv: Optional[str] = None,
    min_sup: Optional[int] = None,
    max_prix: Optional[float] = None,
    dev_reg: Optional[bool] = None,
    query: Optional[str] = None,
) -> str:
    zones = db.search_zones(
        gouv=gouv,
        min_sup=min_sup,
        max_prix=max_prix,
        dev_reg=dev_reg,
        query=query,
        only_with_available_lots=True,
        limit=10,
    )
    compact = []
    for z in zones:
        compact.append({
            "code_zone": z["code_zone"],
            "nom_fr": z["zone_libelle_francais"],
            "nom_ar": z["zone_libelle_arabe"],
            "gouvernorat": z["gouvernorat_fr"],
            "prix_dt_m2": z["prixunitaire"],
            "dev_regional": z["is_dev_reg"],
            "lots_disponibles": z["lots_disponibles"],
            "lots_total": z["lots_total"],
            "min_sup_m2": z["min_lot_sup"],
            "max_sup_m2": z["max_lot_sup"],
            "cahier_charges_pdf": _find_zone_pdf(z["code_zone"]),
        })
    return json.dumps(compact, ensure_ascii=False)


def tool_get_zone_details(code_zone: int) -> str:
    z = db.get_zone_details(int(code_zone))
    if not z:
        return json.dumps({"error": "Zone introuvable"}, ensure_ascii=False)
    res = {
        "code_zone": z["code_zone"],
        "nom_fr": z["zone_libelle_francais"],
        "nom_ar": z["zone_libelle_arabe"],
        "gouvernorat": z["gouvernorat_fr"],
        "prix_dt_m2": z["prixunitaire"],
        "dev_regional": z["is_dev_reg"],
        "lots_disponibles_count": z["lots_disponibles_count"],
        "exemples_lots": z["lots_disponibles_liste"][:8],
        "commodites": [
            f"{c['zc_libelle_francais']} ({c['zc_distance']} {c['zc_unite'] or ''})".strip()
            for c in z["commodites"]
            if c.get("zc_libelle_francais")
        ],
        "secteurs_voisins": z["activites_voisines"][:12],
        "cahier_charges_pdf": _find_zone_pdf(z["code_zone"]),
    }
    return json.dumps(res, ensure_ascii=False)


def tool_search_lots(
    gouv: Optional[str] = None,
    zone_id: Optional[str] = None,
    min_sup: Optional[int] = None,
    max_sup: Optional[int] = None,
) -> str:
    lots = db.search_lots(
        zone_id=zone_id, gouv=gouv, min_sup=min_sup, max_sup=max_sup, available_only=True, limit=12
    )
    compact = [
        {
            "lot_num": l["LOT_NUM"],
            "superficie_m2": l["LOT_SUP_LOTIS"],
            "zone": l["zone_libelle_francais"],
            "code_zone": l["ZONE_ID"],
            "gouvernorat": l["gouvernorat_fr"],
            "prix_dt_m2": l["prixunitaire"],
            "dev_regional": l["is_dev_reg"],
        }
        for l in lots
    ]
    return json.dumps(compact, ensure_ascii=False)


def tool_search_knowledge(query: str) -> str:
    res = db.search_knowledge(query, limit=4)
    return json.dumps(res, ensure_ascii=False)


def tool_query_ontology(query: str, concept_filter: Optional[str] = None) -> str:
    """Interroge l'ontologie OWL/RDF AFI (résolution de synonymes FR/AR/EN/Derja et relations sémantiques)."""
    res = ontology.query_ontology(query, concept_filter=concept_filter)
    return json.dumps(res, ensure_ascii=False)


def tool_get_afi_service(query: str) -> str:
    """Retourne les conditions, pièces, frais, lieu de dépôt et délais d'un des 8 Services AFI (BF22-BF23)."""
    res = services_afi.get_service_details(query)
    return json.dumps(res, ensure_ascii=False)


def tool_register_unmet_need(
    question: str,
    lieux: Optional[str] = "",
    superficie: Optional[str] = "",
    secteurs: Optional[str] = "",
    budget: Optional[str] = "",
) -> str:
    """Enregistre un besoin spécifique non couvert dans chatbot_besoins pour suivi AFI (BF24)."""
    res = services_afi.register_unmet_need(
        session_id="agent_tool",
        question=question,
        lieux=lieux or "",
        superficie=superficie or "",
        secteurs=secteurs or "",
        budget=budget or "",
    )
    return json.dumps(res, ensure_ascii=False)


TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "search_zones",
            "description": "Recherche des zones industrielles AFI par gouvernorat, superficie minimale, prix max, développement régional ou nom. N'inclure que les paramètres pertinents.",
            "parameters": {
                "type": "object",
                "properties": {
                    "gouv": {"type": ["string", "null"], "description": "Nom du gouvernorat tunisien (ex: Sfax, Sousse, Bizerte, Ben Arous)"},
                    "min_sup": {"type": ["integer", "null"], "description": "Superficie minimale souhaitée en m²"},
                    "max_prix": {"type": ["number", "null"], "description": "Prix maximum par m² en DT"},
                    "dev_reg": {"type": ["boolean", "null"], "description": "True pour zones de développement régional uniquement"},
                    "query": {"type": ["string", "null"], "description": "Mot-clé sur le nom de la zone"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_zone_details",
            "description": "Obtient les détails complets d'une zone (lots disponibles, commodités, secteurs voisins, cahier des charges).",
            "parameters": {
                "type": "object",
                "properties": {
                    "code_zone": {"type": "integer", "description": "Code numérique de la zone (ex: 930919)"},
                },
                "required": ["code_zone"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_lots",
            "description": "Recherche des lots industriels disponibles selon gouvernorat, zone et fourchette de superficie en m².",
            "parameters": {
                "type": "object",
                "properties": {
                    "gouv": {"type": ["string", "null"]},
                    "zone_id": {"type": ["string", "null"]},
                    "min_sup": {"type": ["integer", "null"]},
                    "max_sup": {"type": ["integer", "null"]},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_knowledge",
            "description": "Recherche dans la base de connaissances AFI/APII/TIA/SICAD (incitations, subventions, procédures, délais, contacts).",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Mots-clés de recherche (ex: APII subvention délai pièces)"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "query_ontology",
            "description": "Résout les concepts métier AFI et synonymes multilingues (FR, AR, EN, Derja/Arabizi comme '9at3a', 'min7a', 'plot', 'أرض') via l'ontologie OWL/RDF.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Terme ou question à résoudre sémantiquement"},
                    "concept_filter": {"type": ["string", "null"], "description": "Filtre optionnel sur la famille de concept (Lieu, Lot, SecteurActivite, Commodite, Demarche, Incitation, Organisme, Projet, ServiceAFI)"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_afi_service",
            "description": "Obtient la fiche officielle d'un des 8 Services AFI (acquisition, enchères, situation foncière, inscription hypothèque, mainlevée, acte de précision, cahier des charges, accompagnement) : conditions, pièces, frais, lieu de dépôt, délais.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Nom ou mot-clé du service AFI (ex: mainlevée, enchères, hypothèque, acte de précision)"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "register_unmet_need",
            "description": "Enregistre dans chatbot_besoins un besoin investisseur non couvert par l'offre actuelle ou nécessitant un suivi conseiller AFI (BF24).",
            "parameters": {
                "type": "object",
                "properties": {
                    "question": {"type": "string", "description": "Résumé du besoin exprimé"},
                    "lieux": {"type": ["string", "null"], "description": "Gouvernorat ou zone souhaitée"},
                    "superficie": {"type": ["string", "null"], "description": "Superficie demandée"},
                    "secteurs": {"type": ["string", "null"], "description": "Secteur d'activité"},
                    "budget": {"type": ["string", "null"], "description": "Budget estimé"},
                },
                "required": ["question"],
            },
        },
    },
]

TOOL_DISPATCH = {
    "search_zones": tool_search_zones,
    "get_zone_details": tool_get_zone_details,
    "search_lots": tool_search_lots,
    "search_knowledge": tool_search_knowledge,
    "query_ontology": tool_query_ontology,
    "get_afi_service": tool_get_afi_service,
    "register_unmet_need": tool_register_unmet_need,
}


def _degraded_mode_reply(message: str, lang: str = "fr") -> str:
    """Mode dégradé intelligent sans clé API : répond via SQL + Base de connaissances."""
    lower = message.lower()
    is_ar = lang == "ar" or bool(re.search(r"[\u0600-\u06FF]", message))

    # 1. Garde-fou hors sujet basique
    if re.search(r"\b\d+x\s*[\+\-]|résoudre|equation|météo|recette\b", lower):
        if is_ar:
            return (
                "أنا **دليلة**، المساعدة الذكية للوكالة العقارية الصناعية (AFI). "
                "أختص فقط بمرافقة المستثمرين (المناطق الصناعية، المقاسم، الحوافز والإجراءات). "
                "كيف يمكنني مساعدتك في مشروعك الصناعي؟"
            )
        return (
            "Je suis **Dalila**, l'assistante IA de l'Agence Foncière Industrielle (AFI). "
            "Je suis spécialisée uniquement dans l'accompagnement des investisseurs (zones industrielles, lots, incitations et procédures). "
            "Je ne peux pas traiter les questions hors de ce périmètre. Comment puis-je vous aider pour votre projet industriel ?"
        )

    # 2. Détection d'un code_zone précis (ex: "(code 931103)" ou "(الكود 932150)")
    code_match = re.search(r"(?:code|الكود)\s*[:#]?\s*(\d{4,6})", lower)
    if code_match:
        code_zone = int(code_match.group(1))
        z = db.get_zone_details(code_zone)
        if z:
            lots_txt = ", ".join(
                f"Lot {l['LOT_NUM']} ({l['LOT_SUP_LOTIS']} m²)"
                for l in z["lots_disponibles_liste"][:6]
            ) or ("لا توجد مقاسم شاغرة حالياً" if is_ar else "Aucun lot disponible")
            comm_txt = ", ".join(
                c["zc_libelle_arabe" if is_ar else "zc_libelle_francais"]
                for c in z["commodites"][:6]
                if c.get("zc_libelle_arabe" if is_ar else "zc_libelle_francais")
            ) or ("غير متوفرة" if is_ar else "Non renseignées")
            voisins_txt = ", ".join(z["activites_voisines"][:6]) or ("غير محددة" if is_ar else "Non renseignées")
            prix = f"{z['prixunitaire']} DT/m²" if z["prixunitaire"] else ("عند الطلب" if is_ar else "Sur demande")
            if is_ar:
                reg = "✅ منطقة تنمية جهوية (تخفيض ومنح APII)" if z["is_dev_reg"] else "خارج مناطق التنمية الجهوية"
                return (
                    f"### 🏭 {z['zone_libelle_arabe'] or z['zone_libelle_francais']} (الكود `{z['code_zone']}`)\n"
                    f"- **الولاية :** {z['gouvernorat_ar']}\n"
                    f"- **السعر المرجعي :** {prix}\n"
                    f"- **التصنيف :** {reg}\n"
                    f"- **المقاسم المتوفرة :** {z['lots_disponibles_count']} مقسم ({lots_txt})\n"
                    f"- **المرافق والطرقات :** {comm_txt}\n"
                    f"- **الأنشطة المجاورة :** {voisins_txt}"
                )
            reg = "✅ Zone de développement régional (éligible aux aides APII)" if z["is_dev_reg"] else "Hors développement régional"
            return (
                f"### 🏭 {z['zone_libelle_francais']} (`{z['code_zone']}`)\n"
                f"- **Gouvernorat :** {z['gouvernorat_fr']}\n"
                f"- **Prix unitaire :** {prix}\n"
                f"- **Statut :** {reg}\n"
                f"- **Lots disponibles :** {z['lots_disponibles_count']} ({lots_txt})\n"
                f"- **Commodités & accès :** {comm_txt}\n"
                f"- **Secteurs voisins :** {voisins_txt}"
            )

    # 3. Détection gouvernorat
    found_gouv = None
    found_gouv_ar = None
    for gid, names in db.GOUVERNORATS.items():
        if names["fr"].lower() in lower or names["ar"] in message:
            found_gouv = names["fr"]
            found_gouv_ar = names["ar"]
            break

    # Détection superficie
    sup_match = re.search(r"(\d[\d\s]{2,6})\s*m", lower)
    min_sup = int(sup_match.group(1).replace(" ", "")) if sup_match else None

    if found_gouv:
        zones = db.search_zones(gouv=found_gouv, min_sup=min_sup, only_with_available_lots=True, limit=5)
        if zones:
            if is_ar:
                lines = [f"إليك المناطق الصناعية المتوفرة في ولاية **{found_gouv_ar}** (بيانات AFI المباشرة) :"]
                for z in zones:
                    reg = "✅ منطقة تنمية جهوية (منح APII)" if z["is_dev_reg"] else "خارج التنمية الجهوية"
                    prix = f"{z['prixunitaire']} د/م²" if z["prixunitaire"] else "عند الطلب"
                    lines.append(
                        f"- **{z['zone_libelle_arabe'] or z['zone_libelle_francais']}** (`{z['code_zone']}`) : **{z['lots_disponibles']} مقسم متوفر**، {prix} — {reg}"
                    )
                lines.append("\nهل تريد تفاصيل منطقة معينة أو قائمة الوثائق المطلوبة؟")
                return "\n".join(lines)

            lines = [f"Voici les zones industrielles disponibles à **{found_gouv}** (données AFI en direct) :"]
            for z in zones:
                reg = "✅ Zone de développement régional (éligible aux aides APII)" if z["is_dev_reg"] else "Hors développement régional"
                prix = f"{z['prixunitaire']} DT/m²" if z["prixunitaire"] else "Prix sur demande"
                lines.append(
                    f"- **{z['zone_libelle_francais']}** (`{z['code_zone']}`) : **{z['lots_disponibles']} lots disponibles**, "
                    f"{prix} — {reg}"
                )
            lines.append("\nSouhaitez-vous le détail d'une zone, la liste des pièces ou les avantages financiers ?")
            return "\n".join(lines)

    kb = db.search_knowledge(message, limit=2)
    if kb["connaissances"]:
        c = kb["connaissances"][0]
        return f"{c['reponse']}\n\n*(Source : Base de connaissances AFI — mode dégradé sans clé LLM)*"
    if kb["sources"]:
        s = kb["sources"][0]
        return f"**{s['titre']}** ({s['source'].upper()}) :\n{s['extrait'][:700]}...\n\n*(Source : {s['url']})*"

    return (
        "Bonjour ! Je suis **Dalila**, votre assistante AFI. Pour activer toutes mes capacités conversationnelles IA, "
        "ajoutez votre `GROQ_API_KEY` dans le fichier `.env`. En attendant, vous pouvez me demander des zones par gouvernorat "
        "(ex: *« Je cherche un terrain de 3000 m² à Sfax »*)."
    )


def chat_with_dalila(message: str, session_id: str, lang: str = "fr") -> dict:
    history = SESSIONS.setdefault(session_id, [])
    history.append({"role": "user", "content": message})
    # Garder les 8 derniers messages pour économiser les tokens Groq
    recent = history[-8:]

    load_dotenv(Path(__file__).parent / ".env", override=True)
    groq_key = os.environ.get("GROQ_API_KEY", "").strip()
    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip() or os.environ.get("GOOGLE_API_KEY", "").strip()

    tools_used: list[str] = []
    reply = None
    mode = "degraded"

    if groq_key:
        from groq import Groq

        client = Groq(api_key=groq_key)
        now = time.time()
        for model_id in ["openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b"]:
            if MODEL_COOLDOWNS.get(model_id, 0) > now:
                continue
            try:
                messages = [{"role": "system", "content": SYSTEM_PROMPT}] + recent
                local_tools: list[str] = []

                for _ in range(4):  # max 4 tool-call rounds
                    resp = client.chat.completions.create(
                        model=model_id,
                        messages=messages,
                        tools=TOOLS_SCHEMA,
                        tool_choice="auto",
                        temperature=0.1,
                        max_tokens=2500,
                    )
                    msg = resp.choices[0].message
                    if msg.tool_calls:
                        messages.append({
                            "role": "assistant",
                            "content": msg.content or "",
                            "tool_calls": [
                                {
                                    "id": tc.id,
                                    "type": "function",
                                    "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                                }
                                for tc in msg.tool_calls
                            ],
                        })
                        for tc in msg.tool_calls:
                            fn_name = tc.function.name
                            local_tools.append(fn_name)
                            args = {k: v for k, v in json.loads(tc.function.arguments or "{}").items() if v is not None}
                            fn = TOOL_DISPATCH.get(fn_name)
                            result = fn(**args) if fn else "{}"
                            messages.append({"role": "tool", "tool_call_id": tc.id, "content": result})
                    else:
                        reply = msg.content
                        tools_used = local_tools
                        mode = f"groq:{model_id}"
                        break
                if reply is not None:
                    break
            except Exception as e:
                if "429" in str(e) or "rate_limit" in str(e).lower():
                    MODEL_COOLDOWNS[model_id] = time.time() + 600
                    print(f"[Dalila Groq] {model_id} quota atteint -> bascule automatique pour 10 min.")
                else:
                    print(f"[Dalila Groq Error - {model_id}] {type(e).__name__}: {e}")
                reply = None

    if reply is None and gemini_key:
        try:
            import google.generativeai as genai

            genai.configure(api_key=gemini_key)
            # Inject SQL + KB context for Gemini
            kb_ctx = tool_search_knowledge(message)
            zones_ctx = tool_search_zones(query=message)
            model = genai.GenerativeModel("gemini-2.5-flash", system_instruction=SYSTEM_PROMPT)
            prompt = (
                f"Historique récent: {json.dumps(recent[:-1], ensure_ascii=False)}\n"
                f"Données DB zones: {zones_ctx}\n"
                f"Base connaissances: {kb_ctx}\n\n"
                f"Question utilisateur: {message}"
            )
            res = model.generate_content(prompt)
            reply = res.text
            mode = "gemini-2.5-flash"
        except Exception:
            reply = None

    if reply is None:
        reply = _degraded_mode_reply(message, lang=lang)
        mode = "degraded"

    history.append({"role": "assistant", "content": reply})
    log_id = db.save_chat_log(session_id, message, reply, lang)

    return {
        "session_id": session_id,
        "log_id": log_id,
        "reply": reply,
        "mode": mode,
        "tools_used": tools_used,
    }
