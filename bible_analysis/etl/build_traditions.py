"""ETL incrémental multi-traditions : Deutérocanoniques (eBible) + courants de pensée mondiaux."""

from __future__ import annotations

import json
import os
import re
import shutil
import sqlite3
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from bible_analysis.config import PACKAGE_DIR, resolve_data_dir, resolve_db_path
from bible_analysis.etl.build_db import (
    DIVERGENCES_SCHEMA_SQL,
    TOPICS_SCHEMA_SQL,
    TRADITIONS_SCHEMA_SQL,
    _build_global_edges,
    _load_agent_curation,
)
from bible_analysis.etl.download import _download_one
from bible_analysis.langextract_pipeline import ground_char_interval
from bible_analysis.traditions import (
    BOOK_TRADITION_IDS,
    EXTENDED_BOOKS,
    EXTENDED_BOOKS_BY_ID,
    EXTENDED_PERSONAS,
    TRADITIONS,
)

DEUTEROCANON_SOURCES: dict[str, tuple[str, str]] = {
    "vref": ("https://raw.githubusercontent.com/BibleNLP/ebible/main/metadata/vref.txt", "vref.txt"),
    "fra_francl": ("https://raw.githubusercontent.com/BibleNLP/ebible/main/corpus/fra-francl.txt", "fra-francl.txt"),
    "fra_frasbl": ("https://raw.githubusercontent.com/BibleNLP/ebible/main/corpus/fra-frasbl.txt", "fra-frasbl.txt"),
    "spa_spablm": ("https://raw.githubusercontent.com/BibleNLP/ebible/main/corpus/spa-spablm.txt", "spa-spablm.txt"),
    "grc_grcbrent": ("https://raw.githubusercontent.com/BibleNLP/ebible/main/corpus/grc-grcbrent.txt", "grc-grcbrent.txt"),
    "eng_engwebu": ("https://raw.githubusercontent.com/BibleNLP/ebible/main/corpus/eng-engwebu.txt", "eng-engwebu.txt"),
}

_DEUT_USFM_TO_BOOK_ID: dict[str, int] = {
    "TOB": 101,
    "JDT": 102,
    "WIS": 103,
    "SIR": 104,
    "BAR": 105,
    "LJE": 105,  # Lettre de Jérémie intégrée comme Baruch ch. 6
    "1MA": 106,
    "2MA": 107,
    "1ES": 108,
    "3MA": 109,
    "4MA": 110,
    "MAN": 111,
    "PS2": 112,
}

_VREF_RE = re.compile(r"^([A-Z0-9]+)\s+(\d+):(\d+)$")
_WS_RE = re.compile(r"\s+")
_LATIN_FOLD_TR = str.maketrans({
    "à": "a", "á": "a", "â": "a", "ä": "a", "ã": "a",
    "é": "e", "è": "e", "ê": "e", "ë": "e",
    "í": "i", "ì": "i", "î": "i", "ï": "i",
    "ó": "o", "ò": "o", "ô": "o", "ö": "o",
    "ú": "u", "ù": "u", "û": "u", "ü": "u",
    "ç": "c", "ñ": "n", "œ": "oe", "æ": "ae",
})


def _fold_latin(text: str) -> str:
    return text.lower().translate(_LATIN_FOLD_TR)


def _clean(text: str) -> str:
    return _WS_RE.sub(" ", text).strip()


def _download_deut_sources(raw_dir: Path) -> dict[str, Path]:
    paths: dict[str, Path] = {}
    for key, (url, fn) in DEUTEROCANON_SOURCES.items():
        sub = "aux" if key == "vref" else "bibles"
        dest = raw_dir / sub / fn
        _download_one(url, dest, force=False)
        paths[key] = dest
    return paths


def _parse_deuterocanonical_entries(
    paths: dict[str, Path],
    start_verse_id: int = 100001,
) -> tuple[list[dict[str, Any]], int]:
    """Aligne les 12 livres deutérocanoniques et orthodoxes depuis BibleNLP/ebible via vref.txt."""
    vrefs = paths["vref"].read_text(encoding="utf-8-sig").splitlines()
    raw_lines: dict[str, list[str]] = {}
    for k in ("fra_francl", "fra_frasbl", "spa_spablm", "grc_grcbrent", "eng_engwebu"):
        raw_lines[k] = paths[k].read_text(encoding="utf-8-sig").splitlines()

    collected: dict[tuple[int, int, int], dict[str, str]] = {}
    last_in_chap: dict[tuple[str, int, int], str] = {}

    for idx, ref_raw in enumerate(vrefs):
        m = _VREF_RE.match(ref_raw.strip())
        if not m:
            continue
        bk, ch_str, vs_str = m.groups()
        book_id = _DEUT_USFM_TO_BOOK_ID.get(bk)
        if book_id is None:
            continue
        chapter = 6 if bk == "LJE" else int(ch_str)
        verse = int(vs_str)

        texts_for_ref: dict[str, str] = {}
        # Priorité néo-Crampon Libre sur les 7 deutérocanoniques catholiques, Sainte Bible libre sur les orthodoxes
        fr_order = ("fra_francl", "fra_frasbl") if book_id <= 107 else ("fra_frasbl", "fra_francl")
        fr_val = ""
        for fk in fr_order:
            lines = raw_lines[fk]
            val = _clean(lines[idx]) if idx < len(lines) else ""
            if val == "<range>":
                val = last_in_chap.get((fk, book_id, chapter), "")
                if val:
                    val = f"↳ {val}"
            elif val:
                last_in_chap[(fk, book_id, chapter)] = val
            if val and not fr_val:
                fr_val = val
        if fr_val:
            texts_for_ref["fr"] = fr_val

        for lc, src_k in (("es", "spa_spablm"), ("grc", "grc_grcbrent"), ("en", "eng_engwebu")):
            lines = raw_lines[src_k]
            val = _clean(lines[idx]) if idx < len(lines) else ""
            if val == "<range>":
                prev = last_in_chap.get((src_k, book_id, chapter), "")
                val = f"↳ {prev}" if prev else ""
            elif val:
                last_in_chap[(src_k, book_id, chapter)] = val
            if val:
                texts_for_ref[lc] = val
                if lc == "grc":
                    texts_for_ref["el"] = val

        if texts_for_ref:
            collected[(book_id, chapter, verse)] = texts_for_ref

    entries: list[dict[str, Any]] = []
    vid = start_verse_id
    for (book_id, chapter, verse) in sorted(collected):
        spec = EXTENDED_BOOKS_BY_ID[book_id]
        entries.append({
            "verse_id": vid,
            "book_id": book_id,
            "chapter": chapter,
            "verse": verse,
            "usfm_ref": f"{spec.usfm_code} {chapter}:{verse}",
            "osis_ref": f"{spec.osis_code}.{chapter}.{verse}",
            "texts": collected[(book_id, chapter, verse)],
            "persona_id": "ben_sira" if book_id == 104 else None,
            "role": "authored",
            "topic_keys": [],
            "divergence": None,
        })
        vid += 1
    return entries, vid


def _curated_deuterocanon_divergences() -> list[dict[str, Any]]:
    """Renvoie des divergences canoniques et philologiques emblématiques des Deutérocanoniques."""
    return [
        {
            "usfm_ref": "2MA 12:45",
            "category": "theological_tension",
            "severity": "major",
            "source_lang": "grc",
            "source_term": "ὑπὲρ νεκρῶν εὔχεσθαι",
            "source_gloss": "prier / offrir un sacrifice pour les morts",
            "title_fr": "Prière pour les défunts & résurrection (2 Maccabées 12:45)",
            "analysis_fr": (
                "Passage majeur distinguant les canons catholique et orthodoxe du canon protestant (66 livres) : "
                "l'acte de Judas Maccabée fondant la prière pour les morts et le purgatoire est reçu dans le canon "
                "catholique/orthodoxe (Septante), mais écarté des Écritures canoniques dans le judaïsme rabbinique et la Réforme."
            ),
            "related_usfm": "HEB 9:27",
            "prism_tags": ["translation_critical", "grace_faith"],
            "extractions": [
                {"lang_code": "grc", "extraction_class": "terme_source", "extraction_text": "νεκρῶν", "note_fr": "les morts"},
                {"lang_code": "fr", "extraction_class": "notion_canonique", "extraction_text": "morts", "note_fr": "prière/expiation pour les défunts"},
            ],
        },
        {
            "usfm_ref": "SIR 15:14",
            "category": "semantic_shift",
            "severity": "notable",
            "source_lang": "grc",
            "source_term": "διαβουλίου αὐτοῦ",
            "source_gloss": "son propre conseil / libre arbitre",
            "title_fr": "Libre arbitre humain dès l'origine (Siracide 15:14)",
            "analysis_fr": (
                "Ben Sira affirme l'autonomie de la volonté humaine (« διαβουλίου αὐτοῦ », litt. « de son propre conseil / "
                "libre choix »), offrant un parallèle direct au débat rabbinique (Pirkei Avot 3:15) et augustinien sur grâce et liberté."
            ),
            "related_usfm": "DEU 30:19",
            "prism_tags": ["translation_critical", "law_covenant"],
            "extractions": [
                {"lang_code": "grc", "extraction_class": "terme_source", "extraction_text": "διαβουλίου", "note_fr": "décision / libre choix"},
            ],
        },
        {
            "usfm_ref": "WIS 2:24",
            "category": "ot_nt_quote_shift",
            "severity": "major",
            "source_lang": "grc",
            "source_term": "φθόνῳ διαβόλου",
            "source_gloss": "par l'envie du diable",
            "title_fr": "L'envie du diable et l'entrée de la mort (Sagesse 2:24)",
            "analysis_fr": (
                "La Sagesse de Salomon relit Genèse 3 en identifiant explicitement le serpent à l'envie du « diable » "
                "(διαβόλου), pont théologique décisif entre la Genèse hébraïque et la théologie paulinienne de Romains 5:12."
            ),
            "related_usfm": "ROM 5:12",
            "prism_tags": ["translation_critical", "messianic_promise"],
            "extractions": [
                {"lang_code": "grc", "extraction_class": "terme_source", "extraction_text": "διαβόλου", "note_fr": "diable / calomniateur"},
                {"lang_code": "fr", "extraction_class": "motif_theologique", "extraction_text": "mort", "note_fr": "entrée de la mort dans le monde"},
            ],
        },
        {
            "usfm_ref": "4MA 1:1",
            "category": "semantic_shift",
            "severity": "notable",
            "source_lang": "grc",
            "source_term": "αὐτοκράτωρ ὁ εὐσεβὴς λογισμός",
            "source_gloss": "la raison pieuse est souveraine des passions",
            "title_fr": "Synthèse judéo-stoïcienne : raison pieuse et passions (4 Maccabées 1:1)",
            "analysis_fr": (
                "4 Maccabées s'ouvre par une thèse philosophique purement grecque (« ὁ εὐσεβὴς λογισμός », la raison guidée "
                "par la piété maîtresse des passions *pathê*), illustrant la rencontre entre Torah hébraïque et stoïcisme."
            ),
            "related_usfm": "ROM 7:22",
            "prism_tags": ["translation_critical", "inner_freedom_detachment"],
            "extractions": [
                {"lang_code": "grc", "extraction_class": "terme_source", "extraction_text": "λογισμός", "note_fr": "raison / jugement moral"},
                {"lang_code": "grc", "extraction_class": "terme_source", "extraction_text": "παθῶν", "note_fr": "passions / affects"},
            ],
        },
    ]


def _build_keyword_topic_matcher(conn: sqlite3.Connection) -> tuple[dict[str, int], list[tuple[int, re.Pattern[str]]]]:
    """Construit un index léger d'association thématique pour les versets étendus."""
    key_to_id: dict[str, int] = {}
    matchers: list[tuple[int, re.Pattern[str]]] = []

    rows = conn.execute(
        "SELECT topic_id, topic_key, label_fr, keywords_fr, keywords_en, verse_count "
        "FROM topics ORDER BY verse_count DESC"
    ).fetchall()
    for tid, tkey, lbl_fr, kw_fr, kw_en, vc in rows:
        itid = int(tid)
        key_to_id[str(tkey).lower()] = itid
        if len(matchers) >= 240 or int(vc) < 25:
            continue
        raw_terms = set()
        for src in (str(lbl_fr or ""), str(kw_fr or "")):
            for tok in re.findall(r"[a-z]{4,}", _fold_latin(src)):
                if tok not in {"dans", "avec", "pour", "sans", "être", "avoir", "cette", "leur", "tout", "tous", "dieu"}:
                    raw_terms.add(tok[:7])
        if raw_terms:
            pat = re.compile(r"\b(?:" + "|".join(re.escape(w) + r"\w*" for w in sorted(raw_terms)[:4]) + r")\b")
            matchers.append((itid, pat))
    return key_to_id, matchers


def run_build_traditions(
    data_dir: Path | None = None,
    db_path: Path | None = None,
) -> Path:
    """Ingère les canons Deutérocanoniques/Orthodoxes et les 18 corpus de pensée mondiaux."""
    eff_data = data_dir if data_dir is not None else resolve_data_dir()
    eff_db = db_path if db_path is not None else resolve_db_path(data_dir=eff_data)
    if not eff_db.exists():
        raise FileNotFoundError(f"Base introuvable: {eff_db}. Lancer d'abord 'ingest'.")

    t0 = time.monotonic()
    raw_dir = eff_data / "raw"
    world_json = PACKAGE_DIR / "data_curated" / "world_traditions_corpus.json"
    if not world_json.exists():
        raise FileNotFoundError(f"Corpus curé manquant: {world_json}")

    print("[1/5] Vérification/téléchargement des éditions Deutérocanoniques & Orthodoxes (eBible)...", flush=True)
    deut_paths = _download_deut_sources(raw_dir)
    deut_entries, next_vid = _parse_deuterocanonical_entries(deut_paths, start_verse_id=100001)

    world_raw = json.loads(world_json.read_text(encoding="utf-8"))
    world_entries: list[dict[str, Any]] = []
    for item in sorted(world_raw, key=lambda x: (int(x["book_id"]), int(x["chapter"]), int(x["verse"]))):
        bid = int(item["book_id"])
        spec = EXTENDED_BOOKS_BY_ID[bid]
        ch = int(item["chapter"])
        vs = int(item["verse"])
        world_entries.append({
            "verse_id": next_vid,
            "book_id": bid,
            "chapter": ch,
            "verse": vs,
            "usfm_ref": f"{spec.usfm_code} {ch}:{vs}",
            "osis_ref": f"{spec.osis_code}.{ch}.{vs}",
            "texts": dict(item.get("texts") or {}),
            "persona_id": item.get("persona_id"),
            "role": str(item.get("role") or "authored"),
            "topic_keys": [str(k).strip().lower() for k in (item.get("topic_keys") or [])],
            "divergence": item.get("divergence"),
        })
        next_vid += 1

    all_extended = deut_entries + world_entries
    print(
        f"  - Deutérocanoniques/LXX: {len(deut_entries)} versets | Traditions mondiales: {len(world_entries)} passages",
        flush=True,
    )

    # Calcul des bornes par livre étendu
    book_bounds: dict[int, tuple[int, int, int, int]] = {}
    by_bid: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for e in all_extended:
        by_bid[int(e["book_id"])].append(e)
    for bid, items in by_bid.items():
        vids = [int(x["verse_id"]) for x in items]
        max_ch = max(int(x["chapter"]) for x in items)
        book_bounds[bid] = (max_ch, len(items), min(vids), max(vids))

    work_db = Path("/tmp/bible_traditions.db")
    for sidecar in (work_db, Path(str(work_db) + "-wal"), Path(str(work_db) + "-shm")):
        if sidecar.exists():
            sidecar.unlink()
    print(f"[2/5] Copie de travail vers {work_db}...", flush=True)
    shutil.copyfile(eff_db, work_db)

    conn = sqlite3.connect(str(work_db))
    try:
        conn.execute("PRAGMA journal_mode = DELETE")
        conn.execute("PRAGMA synchronous = OFF")
        conn.execute("PRAGMA temp_store = MEMORY")
        conn.execute("PRAGMA cache_size = -24000")
        conn.execute("PRAGMA foreign_keys = OFF")

        # Nettoyage idempotent des tables et données étendues
        conn.execute("DROP TABLE IF EXISTS book_traditions")
        conn.execute("DROP TABLE IF EXISTS traditions")
        conn.executescript(TRADITIONS_SCHEMA_SQL)

        conn.execute("DELETE FROM langextract_spans WHERE divergence_id >= 10001 OR verse_id >= 100001")
        conn.execute("DELETE FROM translation_divergences WHERE divergence_id >= 10001 OR verse_id >= 100001")
        conn.execute("DELETE FROM verse_personas WHERE verse_id >= 100001")
        conn.execute("DELETE FROM personas WHERE persona_id IN ({})".format(",".join("?" for _ in EXTENDED_PERSONAS)), [p.persona_id for p in EXTENDED_PERSONAS])
        conn.execute("DELETE FROM verse_topics WHERE verse_id >= 100001")
        conn.execute("DELETE FROM verses_fts WHERE verse_id >= 100001")
        conn.execute("DELETE FROM verse_texts WHERE verse_id >= 100001")
        conn.execute("DELETE FROM verses WHERE verse_id >= 100001")
        conn.execute("DELETE FROM books WHERE book_id >= 101")

        print("[3/5] Insertion des traditions, livres étendus, textes et personnages...", flush=True)
        conn.executemany(
            "INSERT INTO traditions VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    tr.tradition_id, tr.sort_order, tr.family, tr.icon, tr.color_hex,
                    tr.name_fr, tr.name_es, tr.name_el, tr.name_en, tr.description_fr, tr.default_book_id,
                )
                for tr in TRADITIONS
            ],
        )

        ext_book_rows = []
        for spec in EXTENDED_BOOKS:
            max_ch, v_cnt, s_vid, e_vid = book_bounds.get(spec.book_id, (spec.chapter_count, 0, 0, 0))
            ext_book_rows.append((
                spec.book_id, spec.testament, spec.category_key, spec.usfm_code, spec.osis_code,
                max_ch, v_cnt, s_vid, e_vid,
                spec.name_fr, spec.name_es, spec.name_el, spec.name_en,
                spec.abbrev_fr, spec.abbrev_es, spec.abbrev_el, spec.abbrev_en,
            ))
        conn.executemany(
            "INSERT INTO books VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ext_book_rows,
        )

        bt_rows = [
            (tr_id, bid)
            for bid, tr_ids in BOOK_TRADITION_IDS.items()
            for tr_id in tr_ids
        ]
        conn.executemany("INSERT INTO book_traditions VALUES (?, ?)", bt_rows)

        verse_rows = []
        vt_rows = []
        fts_rows = []
        vp_rows = []
        persona_counts: dict[str, set[int]] = defaultdict(set)
        persona_roles: dict[tuple[str, str], set[int]] = defaultdict(set)
        fts_langs = {"fr", "es", "el", "grc", "en"}
        usfm_to_entry: dict[str, dict[str, Any]] = {}

        for e in all_extended:
            vid = int(e["verse_id"])
            usfm_to_entry[e["usfm_ref"]] = e
            verse_rows.append((vid, e["book_id"], e["chapter"], e["verse"], e["usfm_ref"], e["osis_ref"]))
            for lc, txt in e["texts"].items():
                if not txt:
                    continue
                vt_rows.append((lc, vid, str(txt), 0))
                if lc in fts_langs:
                    fts_rows.append((lc, vid, str(txt)))
            pid = e.get("persona_id")
            if pid:
                role = str(e.get("role") or "authored")
                vp_rows.append((pid, role, vid, "Tradition"))
                persona_counts[pid].add(vid)
                persona_roles[(pid, role)].add(vid)

        conn.executemany("INSERT INTO verses VALUES (?, ?, ?, ?, ?, ?)", verse_rows)
        conn.executemany("INSERT INTO verse_texts VALUES (?, ?, ?, ?)", vt_rows)
        conn.executemany("INSERT INTO verses_fts(lang_code, verse_id, text) VALUES (?, ?, ?)", fts_rows)
        conn.executemany(
            "INSERT INTO personas VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    p.persona_id,
                    1 if p.is_featured else 0,
                    p.sort_order,
                    p.name_fr,
                    p.name_es,
                    p.name_el,
                    p.name_en,
                    p.role_summary_fr,
                    len(persona_roles[(p.persona_id, "spoken")]),
                    len(persona_roles[(p.persona_id, "authored")]),
                    len(persona_counts[p.persona_id]),
                    0,
                )
                for p in EXTENDED_PERSONAS
            ],
        )
        conn.executemany("INSERT INTO verse_personas VALUES (?, ?, ?, ?)", vp_rows)

        print("[4/5] Indexation topique (claire + lexicale) et divergences LangExtract...", flush=True)
        key_to_id, matchers = _build_keyword_topic_matcher(conn)
        vt_topic_rows: list[tuple[int, int, int]] = []
        for e in all_extended:
            vid = int(e["verse_id"])
            assigned: dict[int, int] = {}
            for tk in e.get("topic_keys", []):
                tid = key_to_id.get(tk)
                if tid is not None:
                    assigned[tid] = 8
            if len(assigned) < 4:
                fr_fold = _fold_latin(str(e["texts"].get("fr", "")))
                for tid, pat in matchers:
                    if tid in assigned:
                        continue
                    if pat.search(fr_fold):
                        assigned[tid] = 5
                        if len(assigned) >= 5:
                            break
            for tid, w in assigned.items():
                vt_topic_rows.append((tid, vid, w))

        conn.executemany("INSERT INTO verse_topics VALUES (?, ?, ?)", vt_topic_rows)

        # Divergences comparatives ancrées par CharInterval
        div_records: list[tuple[int, dict[str, Any], dict[str, str]]] = []
        next_div_id = 10001
        for e in world_entries:
            d = e.get("divergence")
            if isinstance(d, dict) and d.get("title_fr"):
                div_records.append((
                    next_div_id,
                    {**d, "verse_id": e["verse_id"], "usfm_ref": e["usfm_ref"]},
                    e["texts"],
                ))
                next_div_id += 1
        for d in _curated_deuterocanon_divergences():
            target = usfm_to_entry.get(d["usfm_ref"])
            if target:
                div_records.append((
                    next_div_id,
                    {**d, "verse_id": target["verse_id"], "usfm_ref": target["usfm_ref"]},
                    target["texts"],
                ))
                next_div_id += 1

        div_insert = []
        span_insert = []
        for did, rec, texts in div_records:
            div_insert.append((
                did,
                int(rec["verse_id"]),
                str(rec["usfm_ref"]),
                str(rec.get("category") or "semantic_shift"),
                str(rec.get("severity") or "notable"),
                str(rec.get("source_lang") or "grc"),
                str(rec.get("source_term") or ""),
                str(rec.get("source_gloss") or ""),
                str(rec["title_fr"]),
                str(rec.get("analysis_fr") or ""),
                str(rec.get("related_usfm") or ""),
                ",".join(str(x) for x in rec.get("prism_tags", ["translation_critical"])),
                "tradition_curator",
            ))
            for sp in rec.get("extractions", []):
                lc = str(sp.get("lang_code") or "").lower()
                raw_snip = str(sp.get("extraction_text") or "")
                grounded = ground_char_interval(texts.get(lc, ""), raw_snip)
                if grounded is None:
                    continue
                s, end_p, st = grounded
                span_insert.append((
                    did,
                    int(rec["verse_id"]),
                    lc,
                    str(sp.get("extraction_class") or "terme_cle"),
                    texts[lc][s:end_p],
                    s,
                    end_p,
                    st,
                    str(sp.get("note_fr") or ""),
                ))

        if div_insert:
            conn.executemany(
                "INSERT INTO translation_divergences VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                div_insert,
            )
        if span_insert:
            conn.executemany(
                "INSERT INTO langextract_spans(divergence_id, verse_id, lang_code, extraction_class, extraction_text, start_pos, end_pos, alignment_status, note_fr) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                span_insert,
            )

        # Rafraîchit verse_count/total_weight et reconstruit topic_edges_global en préservant la curation
        print("[5/5] Rafraîchissement des compteurs topiques et des arêtes globales...", flush=True)
        total_v = int(conn.execute("SELECT COUNT(*) FROM verses").fetchone()[0])
        topic_verse_count: dict[int, int] = {}
        topic_total_weight: dict[int, int] = {}
        for tid, vc, tw in conn.execute(
            "SELECT topic_id, COUNT(*), SUM(weight) FROM verse_topics GROUP BY topic_id"
        ):
            topic_verse_count[int(tid)] = int(vc)
            topic_total_weight[int(tid)] = int(tw)

        conn.execute("UPDATE topics SET verse_count = 0, total_weight = 0")
        conn.executemany(
            "UPDATE topics SET verse_count = ?, total_weight = ? WHERE topic_id = ?",
            [(vc, topic_total_weight[tid], tid) for tid, vc in topic_verse_count.items()],
        )
        conn.execute("DROP TABLE IF EXISTS book_topics")
        conn.execute(
            """
            CREATE TABLE book_topics (
                book_id INTEGER NOT NULL,
                topic_id INTEGER NOT NULL,
                verse_count INTEGER NOT NULL,
                weight_sum INTEGER NOT NULL,
                PRIMARY KEY (book_id, topic_id)
            ) WITHOUT ROWID
            """
        )
        conn.execute(
            """
            INSERT INTO book_topics
            SELECT v.book_id, vt.topic_id, COUNT(*), SUM(vt.weight)
            FROM verse_topics vt
            JOIN verses v ON v.verse_id = vt.verse_id
            GROUP BY v.book_id, vt.topic_id
            """
        )
        topic_key_by_id = {
            int(r[0]): str(r[1])
            for r in conn.execute("SELECT topic_id, topic_key FROM topics")
        }
        _, _, typed_edges = _load_agent_curation()
        conn.execute("DROP TABLE IF EXISTS topic_edges_global")
        conn.execute(
            """
            CREATE TABLE topic_edges_global (
                topic_a INTEGER NOT NULL,
                topic_b INTEGER NOT NULL,
                shared_verses INTEGER NOT NULL,
                jaccard REAL NOT NULL,
                pmi REAL NOT NULL,
                relation_type TEXT NOT NULL DEFAULT '',
                rationale_fr TEXT NOT NULL DEFAULT '',
                PRIMARY KEY (topic_a, topic_b)
            ) WITHOUT ROWID
            """
        )
        edges_cnt = _build_global_edges(
            conn,
            total_verses=total_v,
            topic_verse_count=topic_verse_count,
            topic_key_by_id=topic_key_by_id,
            typed_edges=typed_edges,
        )
        conn.execute("ANALYZE")
        conn.commit()
        print(
            f"  - Insertions: {len(vt_topic_rows)} liens topic-verset, {len(div_insert)} divergences ({len(span_insert)} spans CharInterval), {edges_cnt} arêtes",
            flush=True,
        )
    finally:
        conn.close()

    tmp_db = eff_db.with_name(eff_db.name + ".tmp")
    shutil.copyfile(work_db, tmp_db)
    work_db.unlink()
    for ext in ("-wal", "-shm"):
        old_p = Path(str(eff_db) + ext)
        if old_p.exists():
            old_p.unlink()
    os.replace(tmp_db, eff_db)

    elapsed = time.monotonic() - t0
    print(f"[OK] Multi-traditions construit en {elapsed:.1f}s -> {eff_db}")
    return eff_db
