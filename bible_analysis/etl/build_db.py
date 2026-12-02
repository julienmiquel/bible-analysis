"""Construction transactionnelle de la base SQLite analytique bible_analysis.db."""

from __future__ import annotations

import json
import math
import os
import shutil
import sqlite3
import time
from collections import defaultdict
from pathlib import Path

from bible_analysis.canon import BOOKS, VerseIndex
from bible_analysis.config import PACKAGE_DIR, TR_DIAGNOSTIC_REFS
from bible_analysis.divergence_scanner import build_all_divergences
from bible_analysis.etl.download import download_all, select_editions
from bible_analysis.etl.parse_bibles import build_canonical_verse_index, parse_edition
from bible_analysis.etl.parse_personas import parse_personas
from bible_analysis.etl.parse_topics import ParsedTopic, parse_naves_dictionary, parse_topical_bible
from bible_analysis.multilingual_topics import (
    classify_domain,
    compute_multilingual_signatures,
    translate_topic_labels,
)
from bible_analysis.personas import FEATURED_AND_CORE_PERSONAS
from bible_analysis.topic_lexicon import MACRO_DOMAINS, MACRO_DOMAINS_BY_ID

TOPICS_SCHEMA_SQL = """
CREATE TABLE topics (
    topic_id INTEGER PRIMARY KEY,
    topic_key TEXT NOT NULL UNIQUE,
    domain_id TEXT NOT NULL,
    label_fr TEXT NOT NULL,
    label_es TEXT NOT NULL,
    label_el TEXT NOT NULL,
    label_en TEXT NOT NULL,
    keywords_fr TEXT NOT NULL,
    keywords_es TEXT NOT NULL,
    keywords_el TEXT NOT NULL,
    keywords_grc TEXT NOT NULL,
    keywords_en TEXT NOT NULL,
    nave_summary TEXT NOT NULL DEFAULT '',
    summary_fr TEXT NOT NULL DEFAULT '',
    verse_count INTEGER NOT NULL,
    ot_verse_count INTEGER NOT NULL,
    nt_verse_count INTEGER NOT NULL,
    total_weight INTEGER NOT NULL,
    FOREIGN KEY (domain_id) REFERENCES macro_domains(domain_id)
);
CREATE INDEX idx_topics_domain_vc ON topics(domain_id, verse_count DESC);

CREATE VIRTUAL TABLE topics_fts USING fts5(
    topic_id UNINDEXED,
    topic_key,
    label_fr,
    label_es,
    label_el,
    label_en,
    keywords_fr,
    keywords_es,
    keywords_el,
    summary_fr,
    tokenize = 'unicode61 remove_diacritics 2'
);

CREATE TABLE verse_topics (
    topic_id INTEGER NOT NULL,
    verse_id INTEGER NOT NULL,
    weight INTEGER NOT NULL,
    PRIMARY KEY (topic_id, verse_id)
) WITHOUT ROWID;
CREATE INDEX idx_vt_verse_topic ON verse_topics(verse_id, topic_id, weight);

CREATE TABLE IF NOT EXISTS book_topics (
    book_id INTEGER NOT NULL,
    topic_id INTEGER NOT NULL,
    verse_count INTEGER NOT NULL,
    weight_sum INTEGER NOT NULL,
    PRIMARY KEY (book_id, topic_id)
) WITHOUT ROWID;

CREATE TABLE topic_edges_global (
    topic_a INTEGER NOT NULL,
    topic_b INTEGER NOT NULL,
    shared_verses INTEGER NOT NULL,
    jaccard REAL NOT NULL,
    pmi REAL NOT NULL,
    relation_type TEXT NOT NULL DEFAULT '',
    rationale_fr TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (topic_a, topic_b)
) WITHOUT ROWID;
"""

DIVERGENCES_SCHEMA_SQL = """
CREATE TABLE translation_divergences (
    divergence_id INTEGER PRIMARY KEY,
    verse_id INTEGER NOT NULL,
    usfm_ref TEXT NOT NULL,
    category TEXT NOT NULL,
    severity TEXT NOT NULL,
    source_lang TEXT NOT NULL,
    source_term TEXT NOT NULL,
    source_gloss TEXT NOT NULL,
    title_fr TEXT NOT NULL,
    analysis_fr TEXT NOT NULL,
    related_usfm TEXT NOT NULL DEFAULT '',
    prism_tags TEXT NOT NULL DEFAULT 'translation_critical',
    source TEXT NOT NULL DEFAULT 'agent_curator'
);
CREATE INDEX idx_div_verse ON translation_divergences(verse_id);
CREATE INDEX idx_div_cat_sev ON translation_divergences(category, severity);

CREATE TABLE langextract_spans (
    span_id INTEGER PRIMARY KEY AUTOINCREMENT,
    divergence_id INTEGER NOT NULL,
    verse_id INTEGER NOT NULL,
    lang_code TEXT NOT NULL,
    extraction_class TEXT NOT NULL,
    extraction_text TEXT NOT NULL,
    start_pos INTEGER NOT NULL,
    end_pos INTEGER NOT NULL,
    alignment_status TEXT NOT NULL,
    note_fr TEXT NOT NULL DEFAULT '',
    FOREIGN KEY (divergence_id) REFERENCES translation_divergences(divergence_id) ON DELETE CASCADE
);
CREATE INDEX idx_lxs_verse_lang ON langextract_spans(verse_id, lang_code);
CREATE INDEX idx_lxs_div ON langextract_spans(divergence_id);
"""

TRADITIONS_SCHEMA_SQL = """
CREATE TABLE traditions (
    tradition_id TEXT PRIMARY KEY,
    sort_order INTEGER NOT NULL,
    family TEXT NOT NULL,
    icon TEXT NOT NULL,
    color_hex TEXT NOT NULL,
    name_fr TEXT NOT NULL,
    name_es TEXT NOT NULL,
    name_el TEXT NOT NULL,
    name_en TEXT NOT NULL,
    description_fr TEXT NOT NULL,
    default_book_id INTEGER NOT NULL
);

CREATE TABLE book_traditions (
    tradition_id TEXT NOT NULL,
    book_id INTEGER NOT NULL,
    PRIMARY KEY (tradition_id, book_id),
    FOREIGN KEY (tradition_id) REFERENCES traditions(tradition_id) ON DELETE CASCADE,
    FOREIGN KEY (book_id) REFERENCES books(book_id) ON DELETE CASCADE
) WITHOUT ROWID;
CREATE INDEX idx_bt_book ON book_traditions(book_id, tradition_id);
"""

EMBEDDINGS_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS embedding_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS concept_embeddings (
    entity_type TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    label_fr TEXT NOT NULL,
    label_es TEXT NOT NULL DEFAULT '',
    label_el TEXT NOT NULL DEFAULT '',
    label_en TEXT NOT NULL DEFAULT '',
    domain_id TEXT NOT NULL DEFAULT '',
    tradition_id TEXT NOT NULL DEFAULT '',
    book_id INTEGER NOT NULL DEFAULT 0,
    chapter INTEGER NOT NULL DEFAULT 0,
    weight INTEGER NOT NULL DEFAULT 1,
    cluster_id INTEGER NOT NULL DEFAULT 0,
    x REAL NOT NULL,
    y REAL NOT NULL,
    z REAL NOT NULL,
    vec_q8 BLOB NOT NULL,
    PRIMARY KEY (entity_type, entity_id)
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS idx_ce_type_weight ON concept_embeddings(entity_type, weight DESC);

CREATE TABLE IF NOT EXISTS embedding_neighbors (
    entity_type TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    neighbor_type TEXT NOT NULL,
    neighbor_id TEXT NOT NULL,
    rank INTEGER NOT NULL,
    cosine_sim REAL NOT NULL,
    PRIMARY KEY (entity_type, entity_id, neighbor_type, rank)
) WITHOUT ROWID;

CREATE TABLE IF NOT EXISTS verse_umap (
    verse_id   INTEGER PRIMARY KEY,
    book_id    INTEGER NOT NULL,
    chapter    INTEGER NOT NULL,
    verse      INTEGER NOT NULL,
    domain_idx INTEGER NOT NULL,
    cluster_id INTEGER NOT NULL,
    x_q16      INTEGER NOT NULL,
    y_q16      INTEGER NOT NULL,
    z_q16      INTEGER NOT NULL,
    vec_q8     BLOB NOT NULL
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS idx_verse_umap_book ON verse_umap(book_id, verse_id);

CREATE TABLE IF NOT EXISTS verse_umap_clusters (
    cluster_id INTEGER PRIMARY KEY,
    verse_count INTEGER NOT NULL,
    color_hex  TEXT NOT NULL,
    label_fr   TEXT NOT NULL,
    label_es   TEXT NOT NULL,
    label_el   TEXT NOT NULL,
    label_en   TEXT NOT NULL,
    x          REAL NOT NULL,
    y          REAL NOT NULL,
    z          REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS vocab_embeddings (
    token      TEXT PRIMARY KEY,
    idf        REAL NOT NULL,
    vec_q8     BLOB NOT NULL
) WITHOUT ROWID;
"""

MORPHOLOGY_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS strongs_lexicon (
    strong_id   TEXT PRIMARY KEY,
    lang        TEXT NOT NULL,
    lemma       TEXT NOT NULL,
    translit    TEXT NOT NULL,
    pron        TEXT NOT NULL,
    derivation  TEXT NOT NULL,
    strongs_def TEXT NOT NULL,
    kjv_def     TEXT NOT NULL
) WITHOUT ROWID;

CREATE TABLE IF NOT EXISTS verse_morphology (
    verse_id    INTEGER PRIMARY KEY,
    src_lang    TEXT NOT NULL,
    tokens_tsv  TEXT NOT NULL,
    sblgnt_text TEXT NOT NULL DEFAULT '',
    tr_sbl_diff TEXT NOT NULL DEFAULT ''
) WITHOUT ROWID;
"""

CONTEXT_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS historical_contexts (
    context_id          INTEGER PRIMARY KEY,
    book_id             INTEGER NOT NULL,
    chapter_start       INTEGER NOT NULL DEFAULT 1,
    chapter_end         INTEGER NOT NULL DEFAULT 999,
    era_slug            TEXT NOT NULL,
    era_label_fr        TEXT NOT NULL,
    era_label_es        TEXT NOT NULL DEFAULT '',
    era_label_el        TEXT NOT NULL DEFAULT '',
    era_label_en        TEXT NOT NULL DEFAULT '',
    date_start          INTEGER NOT NULL,
    date_end            INTEGER NOT NULL,
    region_slug         TEXT NOT NULL,
    place_label_fr      TEXT NOT NULL,
    place_label_en      TEXT NOT NULL DEFAULT '',
    latitude            REAL NOT NULL DEFAULT 0.0,
    longitude           REAL NOT NULL DEFAULT 0.0,
    political_regime_fr TEXT NOT NULL DEFAULT '',
    audience_fr         TEXT NOT NULL DEFAULT '',
    historical_crisis_fr TEXT NOT NULL DEFAULT '',
    wiki_title_fr       TEXT NOT NULL DEFAULT '',
    wiki_url_fr         TEXT NOT NULL DEFAULT '',
    wiki_extract_fr     TEXT NOT NULL DEFAULT '',
    license_note        TEXT NOT NULL DEFAULT 'Wikipédia (CC BY-SA 4.0)',
    vec_256_q8          BLOB NOT NULL DEFAULT X'',
    vec_64_q8           BLOB NOT NULL DEFAULT X''
);
CREATE INDEX IF NOT EXISTS idx_hc_book ON historical_contexts(book_id, chapter_start, chapter_end);

CREATE TABLE IF NOT EXISTS modern_contexts_2026 (
    profile_id         TEXT PRIMARY KEY,
    sort_order         INTEGER NOT NULL,
    flag_emoji         TEXT NOT NULL,
    label_fr           TEXT NOT NULL,
    label_es           TEXT NOT NULL,
    label_el           TEXT NOT NULL,
    label_en           TEXT NOT NULL,
    society_summary_fr TEXT NOT NULL,
    key_tensions_fr    TEXT NOT NULL,
    institutions_fr    TEXT NOT NULL,
    vec_256_q8         BLOB NOT NULL DEFAULT X'',
    vec_64_q8          BLOB NOT NULL DEFAULT X''
) WITHOUT ROWID;

CREATE TABLE IF NOT EXISTS verse_umap_pure (
    verse_id    INTEGER PRIMARY KEY,
    x_pure_q16  INTEGER NOT NULL,
    y_pure_q16  INTEGER NOT NULL,
    z_pure_q16  INTEGER NOT NULL,
    ctx_load_u8 INTEGER NOT NULL,
    era_idx     INTEGER NOT NULL,
    region_idx  INTEGER NOT NULL,
    vec_pure_q8 BLOB NOT NULL
) WITHOUT ROWID;

CREATE TABLE IF NOT EXISTS concept_embeddings_pure (
    entity_type TEXT NOT NULL,
    entity_id   TEXT NOT NULL,
    x_pure      REAL NOT NULL,
    y_pure      REAL NOT NULL,
    z_pure      REAL NOT NULL,
    ctx_load    REAL NOT NULL,
    era_slug    TEXT NOT NULL DEFAULT '',
    region_slug TEXT NOT NULL DEFAULT '',
    date_mid    INTEGER NOT NULL DEFAULT 0,
    vec_pure_q8 BLOB NOT NULL,
    PRIMARY KEY (entity_type, entity_id)
) WITHOUT ROWID;

CREATE TABLE IF NOT EXISTS polar_axes_embeddings (
    axis_key    TEXT PRIMARY KEY,
    sort_order  INTEGER NOT NULL,
    label_fr    TEXT NOT NULL,
    label_es    TEXT NOT NULL,
    label_el    TEXT NOT NULL,
    label_en    TEXT NOT NULL,
    pole_neg_fr TEXT NOT NULL,
    pole_pos_fr TEXT NOT NULL,
    vec_256_q8  BLOB NOT NULL,
    vec_64_q8   BLOB NOT NULL
) WITHOUT ROWID;

CREATE TABLE IF NOT EXISTS cross_context_links (
    src_type      TEXT NOT NULL,
    src_id        TEXT NOT NULL,
    dst_type      TEXT NOT NULL,
    dst_id        TEXT NOT NULL,
    relation_kind TEXT NOT NULL,
    rank          INTEGER NOT NULL,
    raw_sim       REAL NOT NULL,
    pure_sim      REAL NOT NULL,
    polarity      REAL NOT NULL,
    axis_key      TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (src_type, src_id, relation_kind, rank)
) WITHOUT ROWID;
"""

SCHEMA_SQL = (
    """
PRAGMA journal_mode = DELETE;
PRAGMA synchronous = OFF;
PRAGMA foreign_keys = ON;
PRAGMA temp_store = MEMORY;
PRAGMA cache_size = -24000;

CREATE TABLE languages (
    lang_code TEXT PRIMARY KEY,
    name_native TEXT NOT NULL,
    name_fr TEXT NOT NULL,
    edition_code TEXT NOT NULL,
    edition_title TEXT NOT NULL,
    source_tradition TEXT NOT NULL,
    priority_tier INTEGER NOT NULL,
    direction TEXT NOT NULL,
    scope TEXT NOT NULL,
    verse_count INTEGER NOT NULL,
    tr_signature_score TEXT NOT NULL
);

CREATE TABLE books (
    book_id INTEGER PRIMARY KEY,
    testament TEXT NOT NULL,
    category_key TEXT NOT NULL,
    usfm_code TEXT NOT NULL UNIQUE,
    osis_code TEXT NOT NULL UNIQUE,
    chapter_count INTEGER NOT NULL,
    verse_count INTEGER NOT NULL,
    start_verse_id INTEGER NOT NULL,
    end_verse_id INTEGER NOT NULL,
    name_fr TEXT NOT NULL,
    name_es TEXT NOT NULL,
    name_el TEXT NOT NULL,
    name_en TEXT NOT NULL,
    abbrev_fr TEXT NOT NULL,
    abbrev_es TEXT NOT NULL,
    abbrev_el TEXT NOT NULL,
    abbrev_en TEXT NOT NULL
);

CREATE TABLE verses (
    verse_id INTEGER PRIMARY KEY,
    book_id INTEGER NOT NULL,
    chapter INTEGER NOT NULL,
    verse INTEGER NOT NULL,
    usfm_ref TEXT NOT NULL UNIQUE,
    osis_ref TEXT NOT NULL UNIQUE,
    FOREIGN KEY (book_id) REFERENCES books(book_id)
);
CREATE INDEX idx_verses_bcv ON verses(book_id, chapter, verse);

CREATE TABLE verse_texts (
    lang_code TEXT NOT NULL,
    verse_id INTEGER NOT NULL,
    text TEXT NOT NULL,
    is_range_merged INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (lang_code, verse_id)
) WITHOUT ROWID;

CREATE VIRTUAL TABLE verses_fts USING fts5(
    lang_code UNINDEXED,
    verse_id UNINDEXED,
    text,
    tokenize = 'unicode61 remove_diacritics 2'
);

CREATE TABLE macro_domains (
    domain_id TEXT PRIMARY KEY,
    sort_order INTEGER NOT NULL,
    color_hex TEXT NOT NULL,
    name_fr TEXT NOT NULL,
    name_es TEXT NOT NULL,
    name_el TEXT NOT NULL,
    name_en TEXT NOT NULL
);
"""
    + TOPICS_SCHEMA_SQL
    + DIVERGENCES_SCHEMA_SQL
    + TRADITIONS_SCHEMA_SQL
    + EMBEDDINGS_SCHEMA_SQL
    + MORPHOLOGY_SCHEMA_SQL
    + CONTEXT_SCHEMA_SQL
    + """
CREATE TABLE personas (
    persona_id TEXT PRIMARY KEY,
    is_featured INTEGER NOT NULL,
    sort_order INTEGER NOT NULL,
    name_fr TEXT NOT NULL,
    name_es TEXT NOT NULL,
    name_el TEXT NOT NULL,
    name_en TEXT NOT NULL,
    role_summary_fr TEXT NOT NULL,
    spoken_verse_count INTEGER NOT NULL,
    authored_verse_count INTEGER NOT NULL,
    propos_verse_count INTEGER NOT NULL,
    mentioned_verse_count INTEGER NOT NULL
);

CREATE TABLE verse_personas (
    persona_id TEXT NOT NULL,
    role TEXT NOT NULL,
    verse_id INTEGER NOT NULL,
    quote_type TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (persona_id, role, verse_id)
) WITHOUT ROWID;
CREATE INDEX idx_vp_verse ON verse_personas(verse_id, persona_id, role);
"""
)


def _compute_tr_score(verse_map: dict[int, tuple[str, int]], verse_index: VerseIndex, scope: str) -> str:
    """Évalue la présence des 16 versets diagnostiques du Textus Receptus."""
    if scope == "OT":
        return "AT-seul (MT)"
    present = 0
    for ref in TR_DIAGNOSTIC_REFS:
        vid = verse_index.usfm_to_vid.get(ref)
        if vid is not None and vid in verse_map and verse_map[vid][0].strip():
            present += 1
    return f"{present}/{len(TR_DIAGNOSTIC_REFS)}"


def _load_agent_curation() -> tuple[
    set[str],
    dict[str, dict[str, str]],
    dict[tuple[str, str], tuple[str, str]],
]:
    """Charge les enrichissements produits par l'agent custom bible-topic-curator."""
    curated_dir = PACKAGE_DIR / "data_curated"
    excluded: set[str] = set()
    overrides: dict[str, dict[str, str]] = {}
    typed_edges: dict[tuple[str, str], tuple[str, str]] = {}

    topics_path = curated_dir / "agent_curated_topics.json"
    if topics_path.exists():
        for item in json.loads(topics_path.read_text(encoding="utf-8")):
            tkey = str(item.get("topic_key") or "").strip().lower()
            if not tkey:
                continue
            if item.get("exclude"):
                excluded.add(tkey)
            else:
                overrides[tkey] = item

    edges_path = curated_dir / "agent_typed_edges.json"
    if edges_path.exists():
        for item in json.loads(edges_path.read_text(encoding="utf-8")):
            ka = str(item.get("topic_key_a") or "").strip().lower()
            kb = str(item.get("topic_key_b") or "").strip().lower()
            rel = str(item.get("relation_type") or "").strip()
            rat = str(item.get("rationale_fr") or "").strip()
            if ka and kb and ka != kb and (rel or rat):
                pair = (ka, kb) if ka < kb else (kb, ka)
                typed_edges[pair] = (rel, rat)

    return excluded, overrides, typed_edges


def _prepare_topics_and_domains(
    parsed_topics: list[ParsedTopic],
    signatures: dict[int, dict[str, list[str]]],
    verse_index: VerseIndex,
    curated_overrides: dict[str, dict[str, str]],
) -> tuple[
    list[tuple[object, ...]],
    list[tuple[object, ...]],
    list[tuple[int, int, int]],
    dict[int, int],
    dict[int, str],
]:
    """Classe les sujets en 16 macro-domaines, fusionne les curations et prépare les lots SQL."""
    verse_to_domains: dict[int, list[str]] = defaultdict(list)
    initial_domains: dict[int, str] = {}
    for t in parsed_topics:
        ov = curated_overrides.get(t.topic_key)
        if ov and str(ov.get("domain_id") or "") in MACRO_DOMAINS_BY_ID:
            dom = str(ov["domain_id"])
        else:
            dom = classify_domain(t.topic_key, t.topic_en)
        initial_domains[t.topic_id] = dom
        for vid in t.verse_weights:
            verse_to_domains[vid].append(dom)

    final_domains: dict[int, str] = {}
    for t in parsed_topics:
        dom = initial_domains[t.topic_id]
        if dom == "wisdom_ethics" and t.topic_key not in curated_overrides:
            neighbor_doms = []
            for vid in list(t.verse_weights.keys())[:25]:
                neighbor_doms.extend(d for d in verse_to_domains[vid] if d != "wisdom_ethics")
            dom = classify_domain(t.topic_key, t.topic_en, neighbor_doms or None)
        final_domains[t.topic_id] = dom
    del verse_to_domains

    nt_start_vid = verse_index.book_bounds[40][0]
    topic_rows: list[tuple[object, ...]] = []
    topic_fts_rows: list[tuple[object, ...]] = []
    vt_rows: list[tuple[int, int, int]] = []
    topic_verse_count: dict[int, int] = {}
    topic_key_by_id: dict[int, str] = {}

    for t in parsed_topics:
        sig = signatures.get(t.topic_id, {})
        labels = translate_topic_labels(t.topic_key, t.topic_en, sig)
        ov = curated_overrides.get(t.topic_key)
        summary_fr = ""
        if ov:
            for lc in ("fr", "es", "el"):
                val = str(ov.get(f"label_{lc}") or "").strip()
                if val:
                    labels[lc] = val
            summary_fr = str(ov.get("summary_fr") or "").strip()

        vc = len(t.verse_weights)
        ot_vc = sum(1 for vid in t.verse_weights if vid < nt_start_vid)
        nt_vc = vc - ot_vc
        tot_w = sum(t.verse_weights.values())
        topic_verse_count[t.topic_id] = vc
        topic_key_by_id[t.topic_id] = t.topic_key

        kw_fr = ", ".join(sig.get("fr", []))
        kw_es = ", ".join(sig.get("es", []))
        kw_el = ", ".join(sig.get("el", []))
        kw_grc = ", ".join(sig.get("grc", []))
        kw_en = ", ".join(sig.get("en", []))

        topic_rows.append((
            t.topic_id,
            t.topic_key,
            final_domains[t.topic_id],
            labels["fr"],
            labels["es"],
            labels["el"],
            labels["en"],
            kw_fr,
            kw_es,
            kw_el,
            kw_grc,
            kw_en,
            t.nave_summary,
            summary_fr,
            vc,
            ot_vc,
            nt_vc,
            tot_w,
        ))
        topic_fts_rows.append((
            t.topic_id,
            t.topic_key,
            labels["fr"],
            labels["es"],
            labels["el"],
            labels["en"],
            kw_fr,
            kw_es,
            kw_el,
            summary_fr,
        ))
        for vid, w in t.verse_weights.items():
            vt_rows.append((t.topic_id, vid, w))

    return topic_rows, topic_fts_rows, vt_rows, topic_verse_count, topic_key_by_id


def _insert_divergences(conn: sqlite3.Connection) -> dict[str, int]:
    """Construit les tables translation_divergences / langextract_spans et exporte JSONL + HTML."""
    curated_dir = PACKAGE_DIR / "data_curated"
    agent_json = curated_dir / "agent_philology_divergences.json"
    jsonl_path = curated_dir / "langextract_divergences.jsonl"
    html_path = curated_dir / "langextract_audit_viz.html"

    records, verified_spans, lx_stats = build_all_divergences(
        conn,
        agent_json_path=agent_json,
        jsonl_path=jsonl_path,
        html_path=html_path,
    )
    div_rows = []
    for idx, rec in enumerate(records, start=1):
        div_rows.append((
            idx,
            int(rec["verse_id"]),
            str(rec["usfm_ref"]),
            str(rec["category"]),
            str(rec["severity"]),
            str(rec["source_lang"]),
            str(rec["source_term"]),
            str(rec["source_gloss"]),
            str(rec["title_fr"]),
            str(rec["analysis_fr"]),
            str(rec.get("related_usfm") or ""),
            ",".join(str(x) for x in rec.get("prism_tags", ["translation_critical"])),
            str(rec.get("source") or "agent_curator"),
        ))
    conn.executemany(
        "INSERT INTO translation_divergences VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        div_rows,
    )
    span_rows = []
    for sp in verified_spans:
        span_rows.append((
            int(sp["divergence_idx"]) + 1,
            int(sp["verse_id"]),
            str(sp["lang_code"]),
            str(sp["extraction_class"]),
            str(sp["extraction_text"]),
            int(sp["start_pos"]),
            int(sp["end_pos"]),
            str(sp["alignment_status"]),
            str(sp["note_fr"]),
        ))
    conn.executemany(
        "INSERT INTO langextract_spans(divergence_id, verse_id, lang_code, extraction_class, extraction_text, start_pos, end_pos, alignment_status, note_fr) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        span_rows,
    )
    return {
        "divergences": len(div_rows),
        "spans_grounded": len(span_rows),
        "spans_rejected": lx_stats.get("rejected", 0),
        "docs": lx_stats.get("docs", 0),
    }


def _build_global_edges(
    conn: sqlite3.Connection,
    total_verses: int,
    topic_verse_count: dict[int, int],
    topic_key_by_id: dict[int, str],
    typed_edges: dict[tuple[str, str], tuple[str, str]],
) -> int:
    """Calcule et insère topic_edges_global avec les types sémantiques curés."""
    edge_cur = conn.execute(
        """
        SELECT vt1.topic_id, vt2.topic_id, COUNT(*) AS shared
        FROM verse_topics vt1
        JOIN verse_topics vt2
          ON vt1.verse_id = vt2.verse_id
         AND vt1.topic_id < vt2.topic_id
        GROUP BY vt1.topic_id, vt2.topic_id
        HAVING shared >= 2
        """
    )
    edge_batch: list[tuple[int, int, int, float, float, str, str]] = []
    inserted = 0
    for ta, tb, shared in edge_cur:
        ca = topic_verse_count[ta]
        cb = topic_verse_count[tb]
        denom = ca + cb - shared
        jacc = (shared / denom) if denom > 0 else 0.0
        pmi = math.log((shared * total_verses) / max(1, ca * cb))
        ka = topic_key_by_id[ta]
        kb = topic_key_by_id[tb]
        pair_key = (ka, kb) if ka < kb else (kb, ka)
        rel_type, rationale_fr = typed_edges.get(pair_key, ("", ""))
        edge_batch.append((ta, tb, shared, round(jacc, 6), round(pmi, 6), rel_type, rationale_fr))
        if len(edge_batch) >= 20000:
            conn.executemany("INSERT INTO topic_edges_global VALUES (?, ?, ?, ?, ?, ?, ?)", edge_batch)
            inserted += len(edge_batch)
            edge_batch.clear()
    if edge_batch:
        conn.executemany("INSERT INTO topic_edges_global VALUES (?, ?, ?, ?, ?, ?, ?)", edge_batch)
        inserted += len(edge_batch)

    conn.execute("CREATE INDEX idx_teg_a ON topic_edges_global(topic_a, shared_verses DESC)")
    conn.execute("CREATE INDEX idx_teg_b ON topic_edges_global(topic_b, shared_verses DESC)")
    return inserted


def run_ingest(
    data_dir: Path,
    db_path: Path,
    tier: str = "full",
    force_download: bool = False,
) -> Path:
    """Exécute le pipeline ETL complet et construit atomiquement bible_analysis.db."""
    t0 = time.monotonic()
    raw_dir = data_dir / "raw"
    print(f"[1/6] Téléchargement / vérification des datasets dans {raw_dir} (palier={tier})...")
    paths = download_all(raw_dir, tier=tier, force=force_download)

    print("[2/6] Construction de l'index canonique MT-TR-66 (31 102 versets)...")
    verse_index, canonical_verses = build_canonical_verse_index(paths["bible:en"])
    vref_lines = paths["aux:vref"].read_text(encoding="utf-8-sig").splitlines()

    print("[3/6] Alignement des 5 langues principales pour modélisation PMI...", flush=True)
    editions = select_editions(tier)
    sig_texts: dict[str, dict[int, str]] = {}

    for ed in editions:
        if ed.lang_code in ("fr", "es", "el", "grc", "en"):
            vmap = parse_edition(ed, paths[f"bible:{ed.lang_code}"], vref_lines, verse_index)
            sig_texts[ed.lang_code] = {vid: txt for vid, (txt, _) in vmap.items()}
            print(f"  - {ed.lang_code:4s} ({ed.edition_code:11s}): {len(vmap):5d} versets chargés pour PMI", flush=True)

    print("[4/6] Ingestion des sujets topiques (OpenBible + Nave + Curation) et des personnages...", flush=True)
    excluded_keys, curated_overrides, typed_edges = _load_agent_curation()
    naves_summaries, naves_verses = parse_naves_dictionary(
        paths["aux:naves_topical"], verse_index=verse_index
    )
    parsed_topics, topic_stats = parse_topical_bible(
        paths["aux:topical_bible"],
        verse_index,
        naves_summaries=naves_summaries,
        naves_verses=naves_verses,
        excluded_keys=excluded_keys,
    )
    print(
        f"  - Sujets: {len(parsed_topics)} uniques, "
        f"{topic_stats['expanded_links']} liens OpenBible, "
        f"{topic_stats['nave_merged_links']} liens Nave (+{topic_stats['nave_added_topics']} sujets Nave)",
        flush=True,
    )

    persona_rows, persona_stats = parse_personas(
        paths["aux:speaker_projections"],
        paths["aux:person_verse"],
        verse_index,
    )
    print(
        f"  - Personnages: {persona_stats['spoken_links']} spoken, "
        f"{persona_stats['authored_links']} authored, "
        f"{persona_stats['mentioned_links']} mentioned",
        flush=True,
    )

    print("[5/6] Modélisation lexicale multilingue (PMI FR/ES/EL/GRC/EN) et taxonomie...", flush=True)
    topic_verses_for_sig: dict[int, list[tuple[int, int]]] = {
        t.topic_id: list(t.verse_weights.items()) for t in parsed_topics
    }
    signatures = compute_multilingual_signatures(sig_texts, topic_verses_for_sig, top_k=5)
    del sig_texts, topic_verses_for_sig

    topic_rows, topic_fts_rows, vt_rows, topic_verse_count, topic_key_by_id = _prepare_topics_and_domains(
        parsed_topics, signatures, verse_index, curated_overrides
    )

    print(f"[6/6] Écriture atomique de {db_path} (flux par édition pour économie RAM)...", flush=True)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_db = db_path.with_name(db_path.name + ".tmp")
    for sidecar in (tmp_db, Path(str(tmp_db) + "-wal"), Path(str(tmp_db) + "-shm")):
        if sidecar.exists():
            sidecar.unlink()

    conn = sqlite3.connect(str(tmp_db))
    try:
        conn.executescript(SCHEMA_SQL)
        book_rows = []
        for b in BOOKS:
            start_vid, end_vid = verse_index.book_bounds[b.book_id]
            book_rows.append((
                b.book_id, b.testament, b.category_key, b.usfm_code, b.osis_code,
                b.chapter_count, end_vid - start_vid + 1, start_vid, end_vid,
                b.name_fr, b.name_es, b.name_el, b.name_en,
                b.abbrev_fr, b.abbrev_es, b.abbrev_el, b.abbrev_en,
            ))
        conn.executemany(
            "INSERT INTO books VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            book_rows,
        )
        conn.executemany("INSERT INTO verses VALUES (?, ?, ?, ?, ?, ?)", canonical_verses)

        lang_rows: list[tuple[object, ...]] = []
        for ed in editions:
            vmap = parse_edition(ed, paths[f"bible:{ed.lang_code}"], vref_lines, verse_index)
            tr_score = _compute_tr_score(vmap, verse_index, ed.scope)
            lang_rows.append((
                ed.lang_code,
                ed.name_native,
                ed.name_fr,
                ed.edition_code,
                ed.edition_title,
                ed.source_tradition,
                ed.priority_tier,
                ed.direction,
                ed.scope,
                len(vmap),
                tr_score,
            ))
            vt_batch = [(ed.lang_code, vid, txt, is_rng) for vid, (txt, is_rng) in vmap.items()]
            conn.executemany("INSERT INTO verse_texts VALUES (?, ?, ?, ?)", vt_batch)
            if ed.fts_indexed:
                fts_batch = [(ed.lang_code, vid, txt) for vid, (txt, _) in vmap.items()]
                conn.executemany("INSERT INTO verses_fts(lang_code, verse_id, text) VALUES (?, ?, ?)", fts_batch)
            print(f"  - {ed.lang_code:4s} ({ed.edition_code:11s}): {len(vmap):5d} versets | TR={tr_score}", flush=True)
            del vmap, vt_batch

        conn.executemany(
            "INSERT INTO languages VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            lang_rows,
        )

        conn.executemany(
            "INSERT INTO macro_domains VALUES (?, ?, ?, ?, ?, ?, ?)",
            [(d.domain_id, d.sort_order, d.color_hex, d.name_fr, d.name_es, d.name_el, d.name_en) for d in MACRO_DOMAINS],
        )
        conn.executemany(
            "INSERT INTO topics VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            topic_rows,
        )
        conn.executemany(
            "INSERT INTO topics_fts(topic_id, topic_key, label_fr, label_es, label_el, label_en, keywords_fr, keywords_es, keywords_el, summary_fr) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            topic_fts_rows,
        )
        conn.executemany("INSERT INTO verse_topics VALUES (?, ?, ?)", vt_rows)
        conn.execute(
            """
            INSERT INTO book_topics
            SELECT v.book_id, vt.topic_id, COUNT(*), SUM(vt.weight)
            FROM verse_topics vt
            JOIN verses v ON v.verse_id = vt.verse_id
            GROUP BY v.book_id, vt.topic_id
            """
        )

        # Compteurs par personnage (propos = union des versets spoken et authored)
        spoken_sets: dict[str, set[int]] = defaultdict(set)
        authored_sets: dict[str, set[int]] = defaultdict(set)
        mentioned_sets: dict[str, set[int]] = defaultdict(set)
        for pid, role, vid, _ in persona_rows:
            if role == "spoken":
                spoken_sets[pid].add(vid)
            elif role == "authored":
                authored_sets[pid].add(vid)
            elif role == "mentioned":
                mentioned_sets[pid].add(vid)

        persona_meta_rows = []
        for p in FEATURED_AND_CORE_PERSONAS:
            sp_c = len(spoken_sets[p.persona_id])
            au_c = len(authored_sets[p.persona_id])
            pr_c = len(spoken_sets[p.persona_id] | authored_sets[p.persona_id])
            me_c = len(mentioned_sets[p.persona_id])
            persona_meta_rows.append((
                p.persona_id, 1 if p.is_featured else 0, p.sort_order,
                p.name_fr, p.name_es, p.name_el, p.name_en, p.role_summary_fr,
                sp_c, au_c, pr_c, me_c,
            ))
        conn.executemany(
            "INSERT INTO personas VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            persona_meta_rows,
        )
        conn.executemany("INSERT INTO verse_personas VALUES (?, ?, ?, ?)", persona_rows)

        _build_global_edges(
            conn,
            total_verses=len(canonical_verses),
            topic_verse_count=topic_verse_count,
            topic_key_by_id=topic_key_by_id,
            typed_edges=typed_edges,
        )
        _insert_divergences(conn)
        conn.execute("ANALYZE")
        conn.commit()
    finally:
        conn.close()

    # Supprime éventuels sidecars WAL/SHM avant remplacement atomique
    for ext in ("-wal", "-shm"):
        p = Path(str(tmp_db) + ext)
        if p.exists():
            p.unlink()
        old_p = Path(str(db_path) + ext)
        if old_p.exists():
            old_p.unlink()
    os.replace(tmp_db, db_path)

    elapsed = time.monotonic() - t0
    size_mb = db_path.stat().st_size / (1024 * 1024)
    print(f"[OK] Base construite en {elapsed:.1f}s -> {db_path} ({size_mb:.1f} Mo)")
    return db_path


def run_refresh_topics(data_dir: Path, db_path: Path) -> Path:
    """Re-calcule topics, verse_topics, FTS et co-occurrences curées sans re-parser les 14 Bibles."""
    if not db_path.exists():
        raise FileNotFoundError(f"Base introuvable: {db_path}. Lancer d'abord 'ingest'.")

    t0 = time.monotonic()
    raw_aux = data_dir / "raw" / "aux"
    topical_csv = raw_aux / "topical-bible.csv"
    naves_csv = raw_aux / "NavesTopicalDictionary.csv"
    if not topical_csv.exists():
        raise FileNotFoundError(f"Source topique manquante: {topical_csv}")

    work_db = Path("/tmp/bible_refresh.db")
    for sidecar in (work_db, Path(str(work_db) + "-wal"), Path(str(work_db) + "-shm")):
        if sidecar.exists():
            sidecar.unlink()

    print(f"[1/4] Copie de travail vers {work_db}...", flush=True)
    shutil.copyfile(db_path, work_db)

    conn = sqlite3.connect(str(work_db))
    try:
        conn.execute("PRAGMA journal_mode = DELETE")
        conn.execute("PRAGMA synchronous = OFF")
        conn.execute("PRAGMA temp_store = MEMORY")
        conn.execute("PRAGMA cache_size = -24000")

        vrows = conn.execute("SELECT verse_id, book_id, chapter, verse FROM verses ORDER BY verse_id ASC").fetchall()
        verse_index = VerseIndex([(int(r[0]), int(r[1]), int(r[2]), int(r[3])) for r in vrows])
        total_verses = len(vrows)

        print("[2/4] Lecture des 5 langues PMI depuis la base et calcul OpenBible + Nave + Curation...", flush=True)
        sig_texts: dict[str, dict[int, str]] = {lc: {} for lc in ("fr", "es", "el", "grc", "en")}
        for lc, vid, txt in conn.execute(
            "SELECT lang_code, verse_id, text FROM verse_texts WHERE lang_code IN ('fr', 'es', 'el', 'grc', 'en')"
        ):
            sig_texts[lc][int(vid)] = str(txt)

        excluded_keys, curated_overrides, typed_edges = _load_agent_curation()
        naves_summaries, naves_verses = parse_naves_dictionary(naves_csv, verse_index=verse_index)
        parsed_topics, topic_stats = parse_topical_bible(
            topical_csv,
            verse_index,
            naves_summaries=naves_summaries,
            naves_verses=naves_verses,
            excluded_keys=excluded_keys,
        )
        print(
            f"  - Sujets retenus: {len(parsed_topics)} | exclus: {len(excluded_keys)} | "
            f"plages >28v filtrées: {topic_stats['skipped_mega_ranges']} | "
            f"liens Nave: {topic_stats['nave_merged_links']} (+{topic_stats['nave_added_topics']} sujets)",
            flush=True,
        )

        print("[3/4] Calcul des signatures PMI et reconstruction des tables topiques en RAM...", flush=True)
        topic_verses_for_sig = {t.topic_id: list(t.verse_weights.items()) for t in parsed_topics}
        signatures = compute_multilingual_signatures(sig_texts, topic_verses_for_sig, top_k=5)
        del sig_texts, topic_verses_for_sig

        topic_rows, topic_fts_rows, vt_rows, topic_verse_count, topic_key_by_id = _prepare_topics_and_domains(
            parsed_topics, signatures, verse_index, curated_overrides
        )

        conn.execute("PRAGMA foreign_keys = OFF")
        conn.execute("DROP TABLE IF EXISTS topic_edges_global")
        conn.execute("DROP TABLE IF EXISTS book_topics")
        conn.execute("DROP TABLE IF EXISTS verse_topics")
        conn.execute("DROP TABLE IF EXISTS topics_fts")
        conn.execute("DROP TABLE IF EXISTS topics")
        conn.executescript(TOPICS_SCHEMA_SQL)

        conn.executemany(
            "INSERT INTO topics VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            topic_rows,
        )
        conn.executemany(
            "INSERT INTO topics_fts(topic_id, topic_key, label_fr, label_es, label_el, label_en, keywords_fr, keywords_es, keywords_el, summary_fr) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            topic_fts_rows,
        )
        conn.executemany("INSERT INTO verse_topics VALUES (?, ?, ?)", vt_rows)
        conn.execute(
            """
            INSERT INTO book_topics
            SELECT v.book_id, vt.topic_id, COUNT(*), SUM(vt.weight)
            FROM verse_topics vt
            JOIN verses v ON v.verse_id = vt.verse_id
            GROUP BY v.book_id, vt.topic_id
            """
        )

        edges_cnt = _build_global_edges(
            conn,
            total_verses=total_verses,
            topic_verse_count=topic_verse_count,
            topic_key_by_id=topic_key_by_id,
            typed_edges=typed_edges,
        )
        conn.execute("ANALYZE")
        conn.commit()
        print(f"  - Table topic_edges_global reconstruite ({edges_cnt} arêtes)", flush=True)
    finally:
        conn.close()

    print(f"[4/4] Remplacement atomique de {db_path}...", flush=True)
    tmp_db = db_path.with_name(db_path.name + ".tmp")
    shutil.copyfile(work_db, tmp_db)
    work_db.unlink()
    for ext in ("-wal", "-shm"):
        old_p = Path(str(db_path) + ext)
        if old_p.exists():
            old_p.unlink()
    os.replace(tmp_db, db_path)

    elapsed = time.monotonic() - t0
    size_mb = db_path.stat().st_size / (1024 * 1024)
    print(f"[OK] Sujets rafraîchis en {elapsed:.1f}s -> {db_path} ({size_mb:.1f} Mo)")
    return db_path


def run_build_divergences(data_dir: Path, db_path: Path) -> Path:
    """Reconstruit les tables de divergences philologiques et exports langextract sans toucher aux Bibles/sujets."""
    if not db_path.exists():
        raise FileNotFoundError(f"Base introuvable: {db_path}. Lancer d'abord 'ingest'.")

    t0 = time.monotonic()
    work_db = Path("/tmp/bible_div.db")
    for sidecar in (work_db, Path(str(work_db) + "-wal"), Path(str(work_db) + "-shm")):
        if sidecar.exists():
            sidecar.unlink()

    shutil.copyfile(db_path, work_db)
    conn = sqlite3.connect(str(work_db))
    try:
        conn.execute("PRAGMA journal_mode = DELETE")
        conn.execute("PRAGMA synchronous = OFF")
        conn.execute("PRAGMA temp_store = MEMORY")
        conn.execute("PRAGMA cache_size = -16000")
        conn.execute("DROP TABLE IF EXISTS langextract_spans")
        conn.execute("DROP TABLE IF EXISTS translation_divergences")
        conn.executescript(DIVERGENCES_SCHEMA_SQL)
        div_stats = _insert_divergences(conn)
        conn.execute("ANALYZE")
        conn.commit()
        print(f"  - LangExtract + Scanner: {div_stats}", flush=True)
    finally:
        conn.close()

    tmp_db = db_path.with_name(db_path.name + ".tmp")
    shutil.copyfile(work_db, tmp_db)
    work_db.unlink()
    for ext in ("-wal", "-shm"):
        old_p = Path(str(db_path) + ext)
        if old_p.exists():
            old_p.unlink()
    os.replace(tmp_db, db_path)

    elapsed = time.monotonic() - t0
    print(f"[OK] Divergences & artefacts LangExtract mis à jour en {elapsed:.1f}s -> {db_path}")
    return db_path
