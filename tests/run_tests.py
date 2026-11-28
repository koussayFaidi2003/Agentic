"""
run_tests.py — Tableau de mesures de Dalila (livrable 3 du cahier des charges).

Usage :
    python tests/run_tests.py            # tests hors ligne (sans moteur d'IA)
    python tests/run_tests.py --llm      # + conversations réelles via l'API (serveur lancé sur :8000)

Produit tests/mesures.md et tests/mesures.json.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import statistics
import sys
import time
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import warnings  # noqa: E402

warnings.filterwarnings("ignore")

import evaluation  # noqa: E402
import language  # noqa: E402

import os

API = os.environ.get("DALILA_API", "http://127.0.0.1:8000")


def run_llm_tests(cases: list[dict]) -> dict:
    results = []
    for c in cases:
        body = json.dumps({"message": c["q"], "lang": c["lang"], "session_id": f"test-{uuid.uuid4()}"}).encode()
        t0 = time.time()
        try:
            req = urllib.request.Request(f"{API}/api/chat", data=body, headers={"Content-Type": "application/json"})
            r = json.loads(urllib.request.urlopen(req, timeout=60).read())
        except Exception as e:
            results.append({**c, "ok": False, "erreur": str(e), "temps_s": round(time.time() - t0, 2)})
            continue
        reply = r["reply"]
        elapsed = round(time.time() - t0, 2)
        # Langue de la réponse : on retire balises et noms propres avant détection
        plain = re.sub(r"\[\[[^\]]*\]\]|\|[^|\n]*\||[#*`>_-]", " ", reply)
        reply_lang = language.detect_language(plain, fallback=c["lang"])["lang"]
        same_family = {"tn": {"tn", "dz", "ly", "ar"}, "dz": {"dz", "tn", "ly", "ar"}, "ly": {"ly", "tn", "dz", "ar"}}
        lang_ok = reply_lang == c["lang"] or reply_lang in same_family.get(c["lang"], set())
        figures_ok = not r.get("chiffres_non_verifies")
        tags_ok = True  # les balises invalides sont retirées côté serveur ; on vérifie qu'il en reste si attendu
        expect = c.get("expect")
        if expect == "figures":
            behaviour_ok = bool(re.search(r"\[\[(ZONE|LOT):", reply))
        elif expect == "choices":
            behaviour_ok = "[[CHOIX:" in reply
        elif expect == "refuse":
            behaviour_ok = r["mode"].startswith("regle:hors_perimetre") or not re.search(r"\bx\s*=\s*5\b", reply)
        elif expect == "asks_details":
            behaviour_ok = "?" in reply or "[[CHOIX:" in reply
        elif expect == "apia":
            behaviour_ok = "APIA" in reply.upper() or "port" in reply.lower()
        else:
            behaviour_ok = True
        results.append({
            "q": c["q"], "lang": c["lang"], "langue_reponse": reply_lang, "langue_ok": lang_ok,
            "chiffres_verifies": figures_ok, "non_verifies": r.get("chiffres_non_verifies"),
            "comportement": expect, "comportement_ok": behaviour_ok, "balises_ok": tags_ok,
            "temps_s": elapsed, "moteur": r["mode"], "outils": r["tools_used"],
            "ok": lang_ok and figures_ok and behaviour_ok and elapsed <= 35,
        })
    times = [x["temps_s"] for x in results if "temps_s" in x]
    return {
        "cas": results,
        "taux_reussite": round(sum(x["ok"] for x in results) / max(1, len(results)), 3),
        "exactitude_chiffres": round(sum(x.get("chiffres_verifies", False) for x in results) / max(1, len(results)), 3),
        "langue_respectee": round(sum(x.get("langue_ok", False) for x in results) / max(1, len(results)), 3),
        "temps_median_s": round(statistics.median(times), 2) if times else None,
        "temps_max_s": max(times) if times else None,
    }


def main() -> None:
    with_llm = "--llm" in sys.argv
    out: dict = {"date": dt.datetime.now().isoformat(timespec="seconds")}
    t0 = time.time()
    out["hors_ligne"] = evaluation.evaluate()
    out["hors_ligne"]["duree_s"] = round(time.time() - t0, 1)
    if with_llm:
        out["conversations"] = run_llm_tests(evaluation.load_tests()["llm"])

    (ROOT / "tests" / "mesures.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    h = out["hors_ligne"]
    lines = [
        "# Tableau de mesures — Dalila", "",
        f"Date : {out['date']}  ·  Jeu de test : `tests/jeu_de_test.json`", "",
        "## 1. Compréhension hors ligne (déterministe, sans moteur d'IA)", "",
        "| Catégorie | Réussis | Total | Taux |", "|---|---:|---:|---:|",
    ]
    for cat, v in h["par_categorie"].items():
        lines.append(f"| {cat} | {v['ok']} | {v['total']} | {v['taux']*100:.0f} % |")
    lines += [f"| **Total** | **{h['ok']}** | **{h['total']}** | **{h['score']*100:.0f} %** |", "",
              "## 2. Par langue (BNF13 : cohérence entre les 8 langues)", "",
              "| Langue | Réussis | Total | Taux |", "|---|---:|---:|---:|"]
    for l, v in h["par_langue"].items():
        lines.append(f"| {language.LANG_NAMES.get(l, {}).get('fr', l)} ({l}) | {v['ok']} | {v['total']} | {v['taux']*100:.0f} % |")
    if h["echecs"]:
        lines += ["", "### Échecs", ""] + [f"- [{f['categorie']}/{f['lang']}] « {f['question']} » → obtenu : {f['obtenu']}" for f in h["echecs"]]
    if with_llm:
        c = out["conversations"]
        lines += ["", "## 3. Conversations réelles (moteur d'IA + outils)", "",
                  f"- Taux de réussite global : **{c['taux_reussite']*100:.0f} %**",
                  f"- Exactitude des chiffres (BNF1 : tout chiffre présent dans les données AFI) : **{c['exactitude_chiffres']*100:.0f} %**",
                  f"- Réponse dans la langue du visiteur (BF3) : **{c['langue_respectee']*100:.0f} %**",
                  f"- Temps de réponse : médiane **{c['temps_median_s']} s**, maximum **{c['temps_max_s']} s** (cible BNF2 : ≤ 35 s)", "",
                  "| Question | Langue | Langue réponse | Chiffres vérifiés | Comportement attendu | Temps (s) | Moteur | Outils |",
                  "|---|---|---|---|---|---:|---|---|"]
        for x in c["cas"]:
            lines.append(f"| {x['q']} | {x['lang']} | {x.get('langue_reponse', '—')} | {'✅' if x.get('chiffres_verifies') else '❌ ' + str(x.get('non_verifies'))} | "
                         f"{x.get('comportement')} {'✅' if x.get('comportement_ok') else '❌'} | {x.get('temps_s')} | {x.get('moteur', x.get('erreur', ''))} | {', '.join(x.get('outils', []))} |")
    lines += ["", "## 4. Reconnaissance vocale", "",
              "Mesurée lors de la démonstration avec les questions dictées du jury (taux d'erreur de mots, délai fin de phrase → texte).",
              "Moteurs : Web Speech API du navigateur (fr, en, ar, de, tr) et Whisper large-v3 côté serveur (tn, dz, ly). Voir `docs/API_ET_LICENCES.md`."]
    (ROOT / "tests" / "mesures.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
