"""
learning.py — Boucle d'auto-apprentissage (BF18), auto-contrôle avant publication (BF19)
et journal avec rollback (BF21) pour Dalila.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any, Optional

from dotenv import load_dotenv

import database as db
import ontology
import semantic_search

load_dotenv(Path(__file__).parent / ".env", override=True)

FORBIDDEN_PATTERNS = [
    r"\+216\s*71\s*123\s*456",
    r"commercial@afi\.tn",
    r"contact@afi\.tn",
    r"\b(?:résoudre|équation|météo|recette de cuisine)\b",
]


def _ensure_journal_table(conn) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS learning_journal (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            entry_type TEXT NOT NULL,
            target_id INTEGER,
            question TEXT NOT NULL,
            answer TEXT NOT NULL,
            mots_cles TEXT DEFAULT '',
            lang TEXT DEFAULT 'fr',
            concepts TEXT DEFAULT '[]',
            status TEXT NOT NULL,
            validation_report TEXT DEFAULT '{}',
            source_log_id INTEGER,
            created_at TEXT DEFAULT (datetime('now')),
            rolled_back_at TEXT
        )
        """
    )


def validate_candidate(
    question: str,
    answer: str,
    source_ref: str = "",
    allow_duplicate_topic: bool = False,
) -> dict[str, Any]:
    """
    BF19 : Auto-contrôle obligatoire avant publication.
    Vérifie :
      1. Cohérence ontologique (appartient aux 9 familles AFI)
      2. Garde-fous anti-hallucination et longueur minimale
      3. Non-duplication sémantique excessive
      4. Traçabilité de la source
    """
    checks: dict[str, Any] = {}
    reasons: list[str] = []

    q_clean = (question or "").strip()
    a_clean = (answer or "").strip()

    # 1. Longueur et qualité minimale
    if len(q_clean) < 5 or len(a_clean) < 20:
        checks["min_length"] = False
        reasons.append("Question (<5 car.) ou réponse (<20 car.) insuffisante.")
    else:
        checks["min_length"] = True

    # 2. Cohérence ontologique (doit toucher au moins 1 concept AFI)
    onto_res = ontology.query_ontology(f"{q_clean} {a_clean}")
    concepts = [c["concept"] for c in onto_res.get("resolved_concepts", [])]
    if not concepts:
        checks["ontology_coherence"] = False
        reasons.append("Aucun concept de l'ontologie AFI détecté (risque hors-sujet).")
    else:
        checks["ontology_coherence"] = True

    # 3. Garde-fou anti-hallucination
    bad_hits = [p for p in FORBIDDEN_PATTERNS if re.search(p, a_clean, re.IGNORECASE)]
    if bad_hits:
        checks["guardrails"] = False
        reasons.append("Contenu interdit ou contact fictif détecté.")
    else:
        checks["guardrails"] = True

    # 4. Traçabilité source
    if not source_ref:
        checks["source_traceable"] = False
        reasons.append("Aucune source ou log d'origine spécifié.")
    else:
        checks["source_traceable"] = True

    # 5. Anti-duplication sémantique
    dup = semantic_search.search(q_clean, limit=1, min_score=0.92)
    if not allow_duplicate_topic and dup.get("connaissances"):
        checks["non_duplicate"] = False
        reasons.append(f"Doublon sémantique détecté (id={dup['connaissances'][0]['id']}).")
    else:
        checks["non_duplicate"] = True

    passed = all(checks.values())
    return {
        "passed": passed,
        "checks": checks,
        "concepts": concepts,
        "reasons": reasons,
    }


def propose_and_publish(
    question: str,
    answer: str,
    mots_cles: str = "",
    lang: str = "fr",
    source_log_id: Optional[int] = None,
    source_ref: str = "feedback_loop",
    entry_type: str = "knowledge",
    allow_duplicate_topic: bool = False,
) -> dict[str, Any]:
    """Valide (BF19), publie dans chatbot_connaissances si conforme, et journalise (BF21)."""
    report = validate_candidate(
        question=question,
        answer=answer,
        source_ref=source_ref or (f"log:{source_log_id}" if source_log_id else ""),
        allow_duplicate_topic=allow_duplicate_topic,
    )

    conn = db.get_conn()
    _ensure_journal_table(conn)
    target_id: Optional[int] = None
    status = "rejected"

    if report["passed"]:
        next_kb_id = conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM chatbot_connaissances").fetchone()[0]
        conn.execute(
            """
            INSERT INTO chatbot_connaissances
            (id, question, reponse, mots_cles, lang, reponse_directe, actif, nb_utilisations, source_log_id, created_by, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, 0, 1, 0, ?, 'dalila_auto_learn', datetime('now'), datetime('now'))
            """,
            (next_kb_id, question.strip(), answer.strip(), mots_cles, lang, source_log_id),
        )
        target_id = next_kb_id
        status = "published"

    cur = conn.execute(
        """
        INSERT INTO learning_journal
        (entry_type, target_id, question, answer, mots_cles, lang, concepts, status, validation_report, source_log_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            entry_type,
            target_id,
            question.strip(),
            answer.strip(),
            mots_cles,
            lang,
            json.dumps(report["concepts"], ensure_ascii=False),
            status,
            json.dumps(report, ensure_ascii=False),
            source_log_id,
        ),
    )
    journal_id = cur.lastrowid
    conn.commit()
    conn.close()

    if status == "published":
        semantic_search.index_all(force=False)

    return {
        "journal_id": journal_id,
        "status": status,
        "target_id": target_id,
        "validation": report,
    }


def _synthesize_answer_from_sources(question: str) -> Optional[tuple[str, str]]:
    """Tente de synthétiser une réponse vérifiée depuis les sources AFI ou Groq."""
    sem = semantic_search.search(question, limit=3, min_score=0.18)
    snippets = [s["extrait"] for s in sem.get("sources", []) if s.get("extrait")]
    if not snippets:
        return None

    context = "\n---\n".join(snippets[:2])[:1800]
    groq_key = os.environ.get("GROQ_API_KEY", "").strip()
    if groq_key:
        try:
            from groq import Groq
            client = Groq(api_key=groq_key)
            resp = client.chat.completions.create(
                model="openai/gpt-oss-120b",
                messages=[
                    {
                        "role": "system",
                        "content": "Tu rédiges une fiche FAQ concise et factuelle pour la base de connaissances AFI uniquement à partir du contexte fourni. Zéro invention.",
                    },
                    {
                        "role": "user",
                        "content": f"Question : {question}\n\nContexte officiel AFI :\n{context}\n\nRédige une réponse claire (2-4 phrases).",
                    },
                ],
                temperature=0.1,
                max_tokens=300,
            )
            ans = (resp.choices[0].message.content or "").strip()
            if ans:
                return ans, "groq_from_sources"
        except Exception:
            pass

    # Fallback déterministe basé sur l'extrait source
    return f"D'après la documentation officielle AFI : {snippets[0][:350].strip()}...", "source_extract"


def run_learning_cycle(limit: int = 5) -> dict[str, Any]:
    """
    BF18 : Analyse les retours négatifs (useful = 0) dans chatbot_feedback
    et tente de générer, valider (BF19) et publier des améliorations.
    """
    conn = db.get_conn()
    _ensure_journal_table(conn)

    negatives = conn.execute(
        """
        SELECT f.id AS feedback_id, f.log_id, l.question, l.lang, f.comment
        FROM chatbot_feedback f
        JOIN chatbot_logs l ON f.log_id = l.id
        WHERE f.useful = 0
          AND l.id NOT IN (SELECT COALESCE(source_log_id, -1) FROM learning_journal)
        ORDER BY f.id DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    conn.close()

    results = []
    for row in negatives:
        q = row["question"]
        synthesized = _synthesize_answer_from_sources(q)
        if not synthesized:
            # Enregistrer le rejet faute de source fiable
            res = propose_and_publish(
                question=q,
                answer="",
                lang=row["lang"] or "fr",
                source_log_id=row["log_id"],
                source_ref="",
            )
            results.append(res)
            continue

        ans, src_ref = synthesized
        res = propose_and_publish(
            question=q,
            answer=ans,
            lang=row["lang"] or "fr",
            source_log_id=row["log_id"],
            source_ref=src_ref,
        )
        results.append(res)

    return {
        "analyzed_negative_feedbacks": len(negatives),
        "processed": len(results),
        "published": sum(1 for r in results if r["status"] == "published"),
        "rejected": sum(1 for r in results if r["status"] == "rejected"),
        "details": results,
    }


def get_journal(limit: int = 50) -> dict[str, Any]:
    """BF21 : Retourne le journal d'auto-apprentissage."""
    conn = db.get_conn()
    _ensure_journal_table(conn)
    rows = conn.execute(
        "SELECT * FROM learning_journal ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    entries = []
    for r in rows:
        d = dict(r)
        d["concepts"] = json.loads(d.get("concepts") or "[]")
        d["validation_report"] = json.loads(d.get("validation_report") or "{}")
        entries.append(d)
    return {
        "count": len(entries),
        "entries": entries,
    }


def rollback_entry(journal_id: int) -> dict[str, Any]:
    """BF21 : Annule (rollback) une entrée publiée par l'auto-apprentissage."""
    conn = db.get_conn()
    _ensure_journal_table(conn)
    row = conn.execute("SELECT * FROM learning_journal WHERE id = ?", (journal_id,)).fetchone()
    if not row:
        conn.close()
        return {"ok": False, "error": "Entrée introuvable dans le journal"}

    if row["status"] == "rolled_back":
        conn.close()
        return {"ok": True, "already_rolled_back": True, "journal_id": journal_id}

    if row["target_id"] and row["entry_type"] == "knowledge":
        conn.execute(
            "UPDATE chatbot_connaissances SET actif = 0, updated_at = datetime('now') WHERE id = ?",
            (row["target_id"],),
        )
        conn.execute(
            "DELETE FROM semantic_embeddings WHERE doc_type = 'connaissance' AND doc_id = ?",
            (row["target_id"],),
        )

    conn.execute(
        "UPDATE learning_journal SET status = 'rolled_back', rolled_back_at = datetime('now') WHERE id = ?",
        (journal_id,),
    )
    conn.commit()
    conn.close()
    semantic_search.invalidate_cache()
    return {"ok": True, "journal_id": journal_id, "target_id": row["target_id"], "status": "rolled_back"}
