"""
evaluation.py — Évaluation hors ligne de Dalila sur le jeu de test (BNF1, BNF5, BNF13, BNF17).

Mesures déterministes (sans moteur d'IA) :
  - langue      : détection parmi les 8 langues (BF1)
  - concept     : compréhension par l'ontologie, synonymes multilingues (BF2, BF17)
  - service     : orientation vers le bon service ou question à choix (BF22-BF24)
  - connaissance: la bonne fiche est dans les 3 premiers résultats (BF17)
Utilisée par l'apprentissage (BF19 : un ajout qui dégrade le jeu de test est rejeté)
et par tests/run_tests.py (tableau de mesures).
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

TEST_FILE = Path(__file__).parent / "tests" / "jeu_de_test.json"


def load_tests() -> dict[str, Any]:
    return json.loads(TEST_FILE.read_text(encoding="utf-8"))


def evaluate(categories: tuple[str, ...] = ("langue", "concept", "service", "connaissance", "coherence"),
             use_dense: bool = True) -> dict[str, Any]:
    import language
    import ontology
    import semantic_search
    import services_afi

    tests = load_tests()
    per_cat: dict[str, dict[str, int]] = {}
    per_lang: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    failures: list[dict] = []

    def record(cat: str, case: dict, ok: bool, got: Any) -> None:
        c = per_cat.setdefault(cat, {"ok": 0, "total": 0})
        c["total"] += 1
        c["ok"] += int(ok)
        pl = per_lang[case.get("lang", "?")]
        pl[1] += 1
        pl[0] += int(ok)
        if not ok:
            failures.append({"categorie": cat, "question": case["q"], "lang": case.get("lang"), "obtenu": got})

    if "langue" in categories:
        for case in tests["langue"]:
            got = language.detect_language(case["q"])["lang"]
            record("langue", case, got == case["lang"], got)

    if "concept" in categories:
        for case in tests["concept"]:
            got = [m["concept"] for m in ontology.resolve_concept(case["q"]) if m["kind"] == "class"]
            record("concept", case, case["concept"] in got, got)

    if "service" in categories:
        for case in tests["service"]:
            r = services_afi.route_need(case["q"])
            ok = r["status"] == case["status"]
            if ok and case.get("service"):
                ok = r["service"]["id"] == case["service"]
            if ok and case.get("choices_include"):
                target = services_afi._service_by_id(case["choices_include"])
                ok = any(services_afi.route_need(ch)["status"] == "found" and
                         services_afi.route_need(ch)["service"]["id"] == target["id"] for ch in r.get("choices", []))
            record("service", case, ok, r.get("service", {}).get("id") or r["status"])

    if "connaissance" in categories:
        previous = semantic_search._DENSE_DISABLED
        if not use_dense:
            semantic_search._DENSE_DISABLED = True
        try:
            for case in tests["connaissance"]:
                res = semantic_search.search(case["q"], limit=3)
                ids = [c["id"] for c in res["connaissances"]]
                record("connaissance", case, any(f in ids for f in case["fiches"]), ids)
        finally:
            semantic_search._DENSE_DISABLED = previous  # ne pas désactiver le moteur dense pour le serveur

    if "coherence" in categories:
        # BNF13 : la même demande dans les 8 langues doit donner exactement les mêmes zones, lots et chiffres
        import agent
        import database as db
        for grp in tests.get("coherence", []):
            sigs = []
            for case in grp["questions"]:
                crit = agent._extract_criteria(case["q"])
                res = db.find_best_lots(**crit, limit=6)["resultats"] if any(crit.values()) else []
                sigs.append((tuple((x["code_zone"], x["LOT_ID"], x["prixunitaire"]) for x in res), crit))
            ref = sigs[0][0]
            for case, (sig, crit) in zip(grp["questions"], sigs):
                record("coherence", case, bool(sig) and sig == ref, {"criteres": crit, "zones": [z for z, _, _ in sig]})

    total_ok = sum(c["ok"] for c in per_cat.values())
    total = sum(c["total"] for c in per_cat.values()) or 1
    return {
        "score": round(total_ok / total, 4),
        "ok": total_ok,
        "total": total,
        "par_categorie": {k: {**v, "taux": round(v["ok"] / v["total"], 3)} for k, v in per_cat.items()},
        "par_langue": {k: {"ok": v[0], "total": v[1], "taux": round(v[0] / v[1], 3)} for k, v in sorted(per_lang.items())},
        "echecs": failures,
    }


if __name__ == "__main__":
    print(json.dumps(evaluate(), ensure_ascii=False, indent=2))
