"""Audit philologique et technique d'homogénéité du corpus MT-TR-66."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from pathlib import Path

from bible_analysis.config import TR_DIAGNOSTIC_REFS


@dataclass
class ValidationReport:
    """Résultat structuré de validation du corpus et des index."""

    ok: bool
    checks: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    stats: dict[str, object] = field(default_factory=dict)


def validate_database(db_path: Path) -> ValidationReport:
    """Vérifie l'intégrité canonique, l'homogénéité MT-TR-66 et la couverture analytique."""
    report = ValidationReport(ok=True)
    if not db_path.exists():
        report.ok = False
        report.errors.append(f"Base introuvable: {db_path}")
        return report

    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        # 1. Canon 66 livres & 31 102 versets (socle MT-TR-66 préservé intact)
        books_cnt = conn.execute("SELECT COUNT(*) FROM books WHERE book_id BETWEEN 1 AND 66").fetchone()[0]
        ot_cnt = conn.execute("SELECT COUNT(*) FROM books WHERE book_id BETWEEN 1 AND 66 AND testament = 'OT'").fetchone()[0]
        nt_cnt = conn.execute("SELECT COUNT(*) FROM books WHERE book_id BETWEEN 1 AND 66 AND testament = 'NT'").fetchone()[0]
        verses_cnt = conn.execute("SELECT COUNT(*) FROM verses WHERE verse_id BETWEEN 1 AND 31102").fetchone()[0]

        if books_cnt != 66 or ot_cnt != 39 or nt_cnt != 27:
            report.ok = False
            report.errors.append(f"Canon invalide: {books_cnt} livres (OT={ot_cnt}, NT={nt_cnt})")
        else:
            report.checks.append(f"Canon 66 livres vérifié (AT={ot_cnt}, NT={nt_cnt})")

        if verses_cnt != 31102:
            report.ok = False
            report.errors.append(f"Attendu 31 102 versets canoniques, trouvé {verses_cnt}")
        else:
            report.checks.append("31 102 versets canoniques alignés")

        # 2. Langues prioritaires et validation Textus Receptus
        langs = conn.execute("SELECT * FROM languages ORDER BY priority_tier, lang_code").fetchall()
        lang_codes = {r["lang_code"] for r in langs}
        for required in ("fr", "es", "el", "grc", "en"):
            if required not in lang_codes:
                report.ok = False
                report.errors.append(f"Langue prioritaire manquante: {required}")

        diag_vids = [
            row["verse_id"]
            for row in conn.execute(
                f"SELECT verse_id, usfm_ref FROM verses WHERE usfm_ref IN ({','.join('?' for _ in TR_DIAGNOSTIC_REFS)})",
                TR_DIAGNOSTIC_REFS,
            ).fetchall()
        ]
        if len(diag_vids) != len(TR_DIAGNOSTIC_REFS):
            report.ok = False
            report.errors.append("Versets diagnostiques TR incomplets dans la table verses")

        tr_summary: dict[str, str] = {}
        for lang in langs:
            lc = lang["lang_code"]
            scope = lang["scope"]
            vc = lang["verse_count"]
            if str(lang["source_tradition"]) == "Alexandrian-Critical":
                tr_summary[lc] = f"Alexandrin({vc})"
                continue
            if scope == "ALL" and vc < 30000:
                report.ok = False
                report.errors.append(f"{lc}: couverture trop faible ({vc} versets)")
            if scope != "OT":
                present = conn.execute(
                    f"SELECT COUNT(*) FROM verse_texts WHERE lang_code = ? AND TRIM(text) != '' AND verse_id IN ({','.join('?' for _ in diag_vids)})",
                    [lc, *diag_vids],
                ).fetchone()[0]
                tr_summary[lc] = f"{present}/{len(diag_vids)}"
                if present < len(diag_vids):
                    report.ok = False
                    report.errors.append(
                        f"Homogénéité TR échouée pour {lc}: seulement {present}/{len(diag_vids)} versets TR présents"
                    )
            else:
                tr_summary[lc] = f"OT({vc})"
        report.checks.append(f"Homogénéité MT-TR-66 validée sur {len(langs)} éditions: {tr_summary}")

        # 3. Sujets topiques & étiquettes multilingues
        topics_cnt = conn.execute("SELECT COUNT(*) FROM topics").fetchone()[0]
        domains_cnt = conn.execute("SELECT COUNT(*) FROM macro_domains").fetchone()[0]
        vt_cnt = conn.execute("SELECT COUNT(*) FROM verse_topics").fetchone()[0]
        edges_cnt = conn.execute("SELECT COUNT(*) FROM topic_edges_global").fetchone()[0]
        empty_labels = conn.execute(
            "SELECT COUNT(*) FROM topics WHERE TRIM(label_fr)='' OR TRIM(label_es)='' OR TRIM(label_el)=''"
        ).fetchone()[0]
        if topics_cnt < 5000 or empty_labels > 0 or domains_cnt != 16:
            report.ok = False
            report.errors.append(
                f"Sujets incomplets: topics={topics_cnt}, domains={domains_cnt}, empty_labels={empty_labels}"
            )
        else:
            report.checks.append(
                f"{topics_cnt} sujets répartis en {domains_cnt} domaines, {vt_cnt} liens versets, {edges_cnt} arêtes globales"
            )

        # 4. Personnages clés demandés par l'utilisateur
        key_personas = ("jesus", "moses", "john_apostle", "john_baptist", "luke", "peter", "paul", "david", "god")
        prow_map = {
            r["persona_id"]: dict(r)
            for r in conn.execute("SELECT * FROM personas").fetchall()
        }
        persona_counts: dict[str, int] = {}
        for pid in key_personas:
            info = prow_map.get(pid)
            if not info or info["propos_verse_count"] <= 0:
                report.ok = False
                report.errors.append(f"Personnage manquant ou sans propos attribués: {pid}")
            else:
                persona_counts[pid] = info["propos_verse_count"]
        report.checks.append(f"Personnages validés (propos): {persona_counts}")

        # 5. Audit des traditions et courants étendus (si peuplés)
        trad_summary: dict[str, int] = {}
        try:
            for tr_id, cnt in conn.execute(
                "SELECT tradition_id, COUNT(*) FROM book_traditions GROUP BY tradition_id"
            ):
                trad_summary[str(tr_id)] = int(cnt)
        except sqlite3.OperationalError:
            pass
        if trad_summary:
            total_books = conn.execute("SELECT COUNT(*) FROM books").fetchone()[0]
            total_verses = conn.execute("SELECT COUNT(*) FROM verses").fetchone()[0]
            report.checks.append(
                f"Multi-traditions actif: {len(trad_summary)} traditions, {total_books} livres, {total_verses} entrées"
            )

        # 6. Audit optionnel des embeddings sémantiques 3D (si peuplés)
        emb_counts: dict[str, int] = {}
        try:
            for etype, cnt in conn.execute(
                "SELECT entity_type, COUNT(*) FROM concept_embeddings GROUP BY entity_type"
            ):
                emb_counts[str(etype)] = int(cnt)
        except sqlite3.OperationalError:
            pass
        if emb_counts:
            emb_model_row = conn.execute(
                "SELECT value FROM embedding_meta WHERE key = 'model_name'"
            ).fetchone()
            emb_model = str(emb_model_row[0]) if emb_model_row else "inconnu"
            report.checks.append(
                f"Espace sémantique 3D actif ({emb_model}): {emb_counts}"
            )

        # 7. Audit optionnel morphologie Strong, SBLGNT et versets UMAP
        morph_stats: dict[str, int] = {}
        for tbl, key in (
            ("strongs_lexicon", "strongs"),
            ("verse_morphology", "morph_verses"),
            ("verse_umap", "umap_verses"),
            ("vocab_embeddings", "vocab_tokens"),
        ):
            try:
                cnt = int(conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0])
                if cnt > 0:
                    morph_stats[key] = cnt
            except sqlite3.OperationalError:
                pass
        if morph_stats:
            report.checks.append(f"Interlinéaire Strong / UMAP Versets : {morph_stats}")

        # 8. Audit optionnel contexte historique, vecteurs purs et profils 2026
        ctx_stats: dict[str, int] = {}
        for tbl, key in (
            ("historical_contexts", "historical_contexts"),
            ("modern_contexts_2026", "modern_2026"),
            ("verse_umap_pure", "umap_pure_verses"),
            ("polar_axes_embeddings", "polar_axes"),
            ("cross_context_links", "cross_links"),
        ):
            try:
                cnt = int(conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0])
                if cnt > 0:
                    ctx_stats[key] = cnt
            except sqlite3.OperationalError:
                pass
        if ctx_stats:
            report.checks.append(f"Contextes historiques & Hors-Contexte 2026 : {ctx_stats}")

        report.stats = {
            "languages": len(langs),
            "books": books_cnt,
            "verses": verses_cnt,
            "topics": topics_cnt,
            "verse_topics": vt_cnt,
            "edges_global": edges_cnt,
            "tr_scores": tr_summary,
            "persona_propos_counts": persona_counts,
            "traditions": trad_summary,
            "embeddings": emb_counts,
            "morphology_umap": morph_stats,
            "context_layer": ctx_stats,
        }
    finally:
        conn.close()
    return report
