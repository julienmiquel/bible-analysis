"""Construction transactionnelle de la base SQLite analytique bible_analysis.db."""

from __future__ import annotations

import math
import os
import sqlite3
import time
from collections import defaultdict
from pathlib import Path

from bible_analysis.canon import BOOKS, VerseIndex
from bible_analysis.config import TR_DIAGNOSTIC_REFS
from bible_analysis.etl.download import download_all, select_editions
from bible_analysis.etl.parse_bibles import build_canonical_verse_index, parse_edition
from bible_analysis.etl.parse_personas import parse_personas
from bible_analysis.etl.parse_topics import parse_naves_summaries, parse_topical_bible
from bible_analysis.multilingual_topics import (
    classify_domain,
    compute_multilingual_signatures,
    translate_topic_labels,
)
from bible_analysis.personas import FEATURED_AND_CORE_PERSONAS
from bible_analysis.topic_lexicon import MACRO_DOMAINS

SCHEMA_SQL = """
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
    tokenize = 'unicode61 remove_diacritics 2'
);

CREATE TABLE verse_topics (
    topic_id INTEGER NOT NULL,
    verse_id INTEGER NOT NULL,
    weight INTEGER NOT NULL,
    PRIMARY KEY (topic_id, verse_id)
) WITHOUT ROWID;
CREATE INDEX idx_vt_verse_topic ON verse_topics(verse_id, topic_id, weight);

CREATE TABLE topic_edges_global (
    topic_a INTEGER NOT NULL,
    topic_b INTEGER NOT NULL,
    shared_verses INTEGER NOT NULL,
    jaccard REAL NOT NULL,
    pmi REAL NOT NULL,
    PRIMARY KEY (topic_a, topic_b)
) WITHOUT ROWID;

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

    print("[4/6] Ingestion des sujets topiques (OpenBible + Nave) et des personnages...", flush=True)
    naves_summaries = parse_naves_summaries(paths["aux:naves_topical"])
    parsed_topics, topic_stats = parse_topical_bible(
        paths["aux:topical_bible"], verse_index, naves_summaries
    )
    print(
        f"  - Sujets: {len(parsed_topics)} uniques, "
        f"{topic_stats['expanded_links']} liens étendus (non résolus={topic_stats['unresolved_osis']})",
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

    # Classification initiale en 16 domaines, puis propagation sur les voisins co-occurrents
    verse_to_domains: dict[int, list[str]] = defaultdict(list)
    initial_domains: dict[int, str] = {}
    for t in parsed_topics:
        dom = classify_domain(t.topic_key, t.topic_en)
        initial_domains[t.topic_id] = dom
        for vid in t.verse_weights:
            verse_to_domains[vid].append(dom)

    # Second passage optionnel pour affiner les sujets sans mot-clé évident
    final_domains: dict[int, str] = {}
    for t in parsed_topics:
        dom = initial_domains[t.topic_id]
        if dom == "wisdom_ethics":
            neighbor_doms = []
            for vid in list(t.verse_weights.keys())[:25]:
                neighbor_doms.extend(d for d in verse_to_domains[vid] if d != "wisdom_ethics")
            dom = classify_domain(t.topic_key, t.topic_en, neighbor_doms or None)
        final_domains[t.topic_id] = dom
    del verse_to_domains

    # Préparation de la table topics & verse_topics
    nt_start_vid = verse_index.book_bounds[40][0]
    topic_rows: list[tuple[object, ...]] = []
    topic_fts_rows: list[tuple[object, ...]] = []
    vt_rows: list[tuple[int, int, int]] = []
    topic_verse_count: dict[int, int] = {}

    for t in parsed_topics:
        sig = signatures.get(t.topic_id, {})
        labels = translate_topic_labels(t.topic_key, t.topic_en, sig)
        vc = len(t.verse_weights)
        ot_vc = sum(1 for vid in t.verse_weights if vid < nt_start_vid)
        nt_vc = vc - ot_vc
        tot_w = sum(t.verse_weights.values())
        topic_verse_count[t.topic_id] = vc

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
        ))
        for vid, w in t.verse_weights.items():
            vt_rows.append((t.topic_id, vid, w))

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
            "INSERT INTO topics VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            topic_rows,
        )
        conn.executemany(
            "INSERT INTO topics_fts(topic_id, topic_key, label_fr, label_es, label_el, label_en, keywords_fr, keywords_es, keywords_el) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            topic_fts_rows,
        )
        conn.executemany("INSERT INTO verse_topics VALUES (?, ?, ?)", vt_rows)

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

        # Pré-calcul du graphe global des co-occurrences (shared >= 2)
        total_verses = len(canonical_verses)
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
        edge_batch: list[tuple[int, int, int, float, float]] = []
        for ta, tb, shared in edge_cur:
            ca = topic_verse_count[ta]
            cb = topic_verse_count[tb]
            denom = ca + cb - shared
            jacc = (shared / denom) if denom > 0 else 0.0
            pmi = math.log((shared * total_verses) / max(1, ca * cb))
            edge_batch.append((ta, tb, shared, round(jacc, 6), round(pmi, 6)))
            if len(edge_batch) >= 20000:
                conn.executemany("INSERT INTO topic_edges_global VALUES (?, ?, ?, ?, ?)", edge_batch)
                edge_batch.clear()
        if edge_batch:
            conn.executemany("INSERT INTO topic_edges_global VALUES (?, ?, ?, ?, ?)", edge_batch)

        conn.execute("CREATE INDEX idx_teg_a ON topic_edges_global(topic_a, shared_verses DESC)")
        conn.execute("CREATE INDEX idx_teg_b ON topic_edges_global(topic_b, shared_verses DESC)")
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
