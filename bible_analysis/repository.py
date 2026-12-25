"""Couche d'accès et de requêtes analytiques rapides SQLite pour Bible Analysis."""

from __future__ import annotations

import base64
import heapq
import math
import os
import re
import sqlite3
import struct
import threading
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import combinations
from operator import mul
from pathlib import Path
from typing import Any

from bible_analysis.canon import BOOK_CATEGORIES
from bible_analysis.context_transposer import transpose_verse_to_2026
from bible_analysis.historical_data import (
    ERAS,
    ERAS_BY_SLUG,
    HISTORICAL_CONTEXT_SPECS,
    MODERN_PROFILES_2026,
    MODERN_PROFILES_BY_ID,
    POLAR_AXES,
    REGIONS,
    REGIONS_BY_SLUG,
    find_context_spec_for,
)
from bible_analysis.morphology import unpack_verse_tokens
from bible_analysis.parables import (
    PARABLE_CATEGORIES,
    PARABLE_CATEGORIES_BY_ID,
    PARABLES,
    PARABLES_BY_ID,
    find_parables_in_chapter,
    resolve_parable_reading_2026,
)
from bible_analysis.personas_journeys import APP_VERSION, serialize_personas_navigation
from bible_analysis.prisms import (
    PRISMS,
    PrismSpec,
    find_prism_char_intervals,
    get_prism,
    prism_to_dict,
    strip_diacritics_with_map,
)
from bible_analysis.traditions import EXTENDED_BOOK_CATEGORIES

_FTS_TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)
_CLUSTER_PALETTE: tuple[str, ...] = (
    "#2563eb", "#7c3aed", "#db2777", "#dc2626",
    "#ea580c", "#d97706", "#16a34a", "#0d9488",
    "#0284c7", "#4f46e5", "#9333ea", "#be123c",
    "#059669", "#65a30d", "#0891b2", "#b45309",
)


def _q8_cosine(blob_a: bytes, blob_b: bytes) -> float:
    if not blob_a or not blob_b or len(blob_a) != len(blob_b):
        return 0.0
    fmt = f"{len(blob_a)}b"
    va = struct.unpack(fmt, blob_a)
    vb = struct.unpack(fmt, blob_b)
    dot = 0
    na = 0
    nb = 0
    for a, b in zip(va, vb):
        dot += a * b
        na += a * a
        nb += b * b
    if na <= 0 or nb <= 0:
        return 0.0
    return dot / math.sqrt(na * nb)


_LATIN_FOLD_TABLE = str.maketrans({
    "à": "a", "á": "a", "â": "a", "ä": "a", "ã": "a", "å": "a",
    "é": "e", "è": "e", "ê": "e", "ë": "e",
    "í": "i", "ì": "i", "î": "i", "ï": "i",
    "ó": "o", "ò": "o", "ô": "o", "ö": "o", "õ": "o",
    "ú": "u", "ù": "u", "û": "u", "ü": "u",
    "ç": "c", "ñ": "n", "ý": "y", "ÿ": "y",
    "œ": "oe", "æ": "ae",
})


@dataclass(frozen=True)
class FilterSpec:
    """Filtres transversaux appliqués simultanément à toutes les vues."""

    testament: str = "all"  # "all" | "OT" | "NT"
    category: str | None = None
    book_id: int | None = None
    persona_id: str | None = None
    persona_scope: str = "propos"  # "propos" | "spoken" | "authored" | "mentioned"
    domain_id: str | None = None
    tradition: str = "all"
    era_slug: str | None = None
    region_slug: str | None = None

    def has_verse_filter(self) -> bool:
        """Indique si un sous-ensemble de versets est filtré."""
        return (
            (self.testament not in ("", "all"))
            or bool(self.category)
            or self.book_id is not None
            or bool(self.persona_id)
            or (self.tradition not in ("", "all"))
            or bool(self.era_slug)
            or bool(self.region_slug)
        )


def sanitize_fts_query(raw: str, prefix: bool = True) -> str:
    """Transforme une saisie libre multilingue en requête FTS5 sûre."""
    tokens = _FTS_TOKEN_RE.findall(raw.strip())
    if not tokens:
        return ""
    meaningful = [tok for tok in tokens if len(tok) >= 2] or tokens
    safe_tokens = [f'"{tok}"*' if prefix and len(tok) >= 2 else f'"{tok}"' for tok in meaningful[:8]]
    return " AND ".join(safe_tokens)


def _regex_pattern_to_fts(pat_str: str) -> str:
    """Convertit un motif regex de prisme en requête FTS5 OR (préfixes/termes exacts)."""
    body = pat_str.removeprefix(r"\b(?:").removesuffix(r")\b")
    clauses: list[str] = []
    for raw in body.split("|"):
        raw = raw.replace(r"\b", "").strip()
        if not raw:
            continue
        is_prefix = raw.endswith(r"\w*")
        stem = raw[:-3] if is_prefix else raw
        m = re.search(r"\[([^\]]+)\]", stem)
        stems = (
            [stem[: m.start()] + ch + stem[m.end() :] for ch in m.group(1)]
            if m
            else [stem]
        )
        for s in stems:
            s = s.replace("\\", "").replace('"', "").strip()
            if not s:
                continue
            clauses.append(f'"{s}"*' if (is_prefix and " " not in s) else f'"{s}"')
    return " OR ".join(clauses)


def _filtered_verse_sql(flt: FilterSpec) -> tuple[str, list[Any]]:
    """Construit la sous-requête SQL des verse_id correspondant aux filtres actifs."""
    has_trad = flt.tradition not in ("", "all")
    has_testament = flt.testament not in ("", "all")
    has_ctx = bool(flt.era_slug) or bool(flt.region_slug)
    if not has_trad and not has_testament and not flt.category and not has_ctx:
        if flt.book_id is None and not flt.persona_id:
            return "SELECT verse_id FROM verses", []
        if flt.book_id is None and flt.persona_id:
            if flt.persona_scope == "propos":
                return (
                    "SELECT DISTINCT verse_id FROM verse_personas "
                    "WHERE persona_id = ? AND role IN ('spoken', 'authored')",
                    [flt.persona_id],
                )
            role = flt.persona_scope if flt.persona_scope in ("spoken", "authored", "mentioned") else "spoken"
            return (
                "SELECT verse_id FROM verse_personas WHERE persona_id = ? AND role = ?",
                [flt.persona_id, role],
            )
        if flt.book_id is not None and not flt.persona_id:
            return "SELECT verse_id FROM verses WHERE book_id = ?", [int(flt.book_id)]

    joins: list[str] = ["FROM verses v"]
    wheres: list[str] = []
    params: list[Any] = []

    if has_testament or flt.category:
        joins.append("JOIN books b ON b.book_id = v.book_id")
    if has_testament:
        wheres.append("b.testament = ?")
        params.append(flt.testament)
    if flt.category:
        wheres.append("b.category_key = ?")
        params.append(flt.category)
    if has_trad:
        joins.append("JOIN book_traditions bt ON bt.book_id = v.book_id")
        wheres.append("bt.tradition_id = ?")
        params.append(flt.tradition)
    if flt.book_id is not None:
        wheres.append("v.book_id = ?")
        params.append(int(flt.book_id))
    if has_ctx:
        matching_specs = [
            s
            for s in HISTORICAL_CONTEXT_SPECS
            if (not flt.era_slug or s.era_slug == flt.era_slug)
            and (not flt.region_slug or s.region_slug == flt.region_slug)
        ]
        if not matching_specs:
            wheres.append("1 = 0")
        else:
            clauses: list[str] = []
            for s in matching_specs:
                clauses.append("(v.book_id = ? AND v.chapter BETWEEN ? AND ?)")
                params.extend([s.book_id, s.chapter_start, s.chapter_end])
            wheres.append(f"({' OR '.join(clauses)})")

    if flt.persona_id:
        if flt.persona_scope == "propos":
            joins.append(
                "JOIN (SELECT DISTINCT verse_id FROM verse_personas "
                "WHERE persona_id = ? AND role IN ('spoken', 'authored')) vp ON vp.verse_id = v.verse_id"
            )
            params.append(flt.persona_id)
        else:
            role = flt.persona_scope if flt.persona_scope in ("spoken", "authored", "mentioned") else "spoken"
            joins.append(
                "JOIN verse_personas vp ON vp.verse_id = v.verse_id AND vp.persona_id = ? AND vp.role = ?"
            )
            params.extend([flt.persona_id, role])

    where_sql = f"WHERE {' AND '.join(wheres)}" if wheres else ""
    return f"SELECT v.verse_id {' '.join(joins)} {where_sql}", params


class BibleRepository:
    """Moteur d'interrogation analytique lecture seule sur bible_analysis.db."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self._local = threading.local()
        self._lock = threading.Lock()
        self._all_conns: list[sqlite3.Connection] = []
        self._meta_cache: dict[str, Any] | None = None
        self._network_cache: dict[tuple[Any, ...], dict[str, Any]] = {}
        self._typed_edges_cache: dict[tuple[int, int], tuple[str, str]] | None = None
        self._prism_scan_cache: dict[tuple[Any, ...], dict[str, Any]] = {}
        self._verse_bc_cache: tuple[dict[int, tuple[int, int]], dict[int, dict[str, Any]]] | None = None
        self._has_book_topics: bool | None = None
        self._topic_labels_cache: dict[int, dict[str, Any]] | None = None
        self._compare_cache: dict[tuple[str, str, str], dict[str, Any]] = {}
        self._prism_page_cache: dict[tuple[Any, ...], dict[str, Any]] = {}
        self._embedding_space_cache: dict[tuple[Any, ...], dict[str, Any]] = {}
        self._verse_umap_cache: dict[str, Any] | None = None
        self._verses_umap_resp_cache: dict[tuple[Any, ...], dict[str, Any]] = {}
        self._verse_pure_cache: dict[str, Any] | None = None
        self._verses_pure_resp_cache: dict[tuple[Any, ...], dict[str, Any]] = {}
        self._modern_vecs_cache: dict[str, tuple[list[float], list[float]]] | None = None
        self._polar_axes_cache: list[dict[str, Any]] | None = None
        self._parables_analytics_cache: dict[str, Any] | None = None

    def _get_verse_bc_and_books(
        self,
        conn: sqlite3.Connection,
    ) -> tuple[dict[int, tuple[int, int]], dict[int, dict[str, Any]]]:
        """Charge et met en cache la table légère (verse_id -> (book_id, chapter)) et books."""
        with self._lock:
            if self._verse_bc_cache is not None:
                return self._verse_bc_cache
        vid_to_bc = {
            int(r[0]): (int(r[1]), int(r[2]))
            for r in conn.execute("SELECT verse_id, book_id, chapter FROM verses")
        }
        books_meta = {
            int(r["book_id"]): dict(r)
            for r in conn.execute("SELECT * FROM books ORDER BY book_id ASC").fetchall()
        }
        pair = (vid_to_bc, books_meta)
        with self._lock:
            self._verse_bc_cache = pair
        return pair

    def _tradition_book_ids(self, conn: sqlite3.Connection, tradition: str) -> set[int] | None:
        """Retourne l'ensemble des book_id appartenant à une tradition, ou None si toutes."""
        if tradition in ("", "all"):
            return None
        try:
            return {
                int(r[0])
                for r in conn.execute(
                    "SELECT book_id FROM book_traditions WHERE tradition_id = ?",
                    [tradition],
                )
            }
        except sqlite3.OperationalError:
            return None

    def _check_has_book_topics(self, conn: sqlite3.Connection) -> bool:
        """Vérifie si la table matérialisée book_topics est présente et peuplée."""
        with self._lock:
            if self._has_book_topics is not None:
                return self._has_book_topics
        has_bt = False
        try:
            row = conn.execute("SELECT 1 FROM book_topics LIMIT 1").fetchone()
            has_bt = row is not None
        except sqlite3.OperationalError:
            has_bt = False
        with self._lock:
            self._has_book_topics = has_bt
        return has_bt

    def _get_topic_labels(self, conn: sqlite3.Connection) -> dict[int, dict[str, Any]]:
        """Charge et met en cache les libellés multilingues des sujets."""
        with self._lock:
            if self._topic_labels_cache is not None:
                return self._topic_labels_cache
        labels = {
            int(r["topic_id"]): dict(r)
            for r in conn.execute(
                "SELECT topic_id, topic_key, domain_id, label_fr, label_es, label_el, label_en, verse_count FROM topics"
            ).fetchall()
        }
        with self._lock:
            self._topic_labels_cache = labels
        return labels

    def _resolve_book_only_filter(
        self,
        conn: sqlite3.Connection,
        flt: FilterSpec,
    ) -> tuple[list[int], int, list[tuple[int, int]]] | None:
        """Résout un filtre portant uniquement sur les livres en (book_ids, verse_count, intervalles verse_id)."""
        if flt.persona_id or flt.era_slug or flt.region_slug or not flt.has_verse_filter():
            return None
        joins = ["FROM books b"]
        wheres: list[str] = []
        params: list[Any] = []
        if flt.tradition not in ("", "all"):
            joins.append("JOIN book_traditions bt ON bt.book_id = b.book_id")
            wheres.append("bt.tradition_id = ?")
            params.append(flt.tradition)
        if flt.testament not in ("", "all"):
            wheres.append("b.testament = ?")
            params.append(flt.testament)
        if flt.category:
            wheres.append("b.category_key = ?")
            params.append(flt.category)
        if flt.book_id is not None:
            wheres.append("b.book_id = ?")
            params.append(int(flt.book_id))
        where_sql = f"WHERE {' AND '.join(wheres)}" if wheres else ""
        try:
            rows = conn.execute(
                f"SELECT b.book_id, b.verse_count, b.start_verse_id, b.end_verse_id "
                f"{' '.join(joins)} {where_sql} ORDER BY b.book_id ASC",
                params,
            ).fetchall()
        except sqlite3.OperationalError:
            return None
        book_ids: list[int] = []
        total_vc = 0
        raw_intervals: list[tuple[int, int]] = []
        for r in rows:
            bid = int(r[0])
            vc = int(r[1])
            s_vid = int(r[2])
            e_vid = int(r[3])
            if vc > 0:
                if (e_vid - s_vid + 1) != vc:
                    return None
                raw_intervals.append((s_vid, e_vid))
            book_ids.append(bid)
            total_vc += vc
        raw_intervals.sort()
        merged: list[tuple[int, int]] = []
        for lo, hi in raw_intervals:
            if merged and lo <= merged[-1][1] + 1:
                merged[-1] = (merged[-1][0], max(merged[-1][1], hi))
            else:
                merged.append((lo, hi))
        return book_ids, total_vc, merged

    def _get_typed_edges_map(self, conn: sqlite3.Connection) -> dict[tuple[int, int], tuple[str, str]]:
        """Charge une seule fois les relations typées depuis topic_edges_global."""
        with self._lock:
            if self._typed_edges_cache is not None:
                return self._typed_edges_cache
        mapping: dict[tuple[int, int], tuple[str, str]] = {}
        try:
            for r in conn.execute(
                "SELECT topic_a, topic_b, relation_type, rationale_fr "
                "FROM topic_edges_global WHERE relation_type != '' OR rationale_fr != ''"
            ):
                mapping[(int(r[0]), int(r[1]))] = (str(r[2]), str(r[3]))
        except sqlite3.OperationalError:
            pass
        with self._lock:
            self._typed_edges_cache = mapping
        return mapping

    def _conn(self) -> sqlite3.Connection:
        conn = getattr(self._local, "conn", None)
        if conn is None:
            imm = "&immutable=1" if os.environ.get("BIBLE_DB_IMMUTABLE") == "1" else ""
            conn = sqlite3.connect(f"file:{self.db_path}?mode=ro{imm}", uri=True, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA temp_store = MEMORY")
            conn.execute("PRAGMA cache_size = -6000")
            self._local.conn = conn
            with self._lock:
                self._all_conns.append(conn)
        return conn

    def close(self) -> None:
        """Ferme la connexion SQLite du thread courant."""
        conn = getattr(self._local, "conn", None)
        if conn is not None:
            with self._lock:
                if conn in self._all_conns:
                    self._all_conns.remove(conn)
            conn.close()
            self._local.conn = None

    def close_all(self) -> None:
        """Ferme toutes les connexions SQLite ouvertes par le repository."""
        with self._lock:
            conns = list(self._all_conns)
            self._all_conns.clear()
        for c in conns:
            try:
                c.close()
            except sqlite3.Error:
                pass
        self._local.conn = None

    def _hydrate_verses(
        self,
        conn: sqlite3.Connection,
        verse_rows: list[sqlite3.Row],
        langs: list[str],
    ) -> list[dict[str, Any]]:
        """Enrichit une liste de versets avec leurs traductions, sujets et locuteurs."""
        if not verse_rows:
            return []

        vids = [int(r["verse_id"]) for r in verse_rows]
        placeholders = ",".join("?" for _ in vids)
        clean_langs = [lc for lc in langs if lc] or ["fr", "es", "el", "grc"]
        lang_placeholders = ",".join("?" for _ in clean_langs)

        texts_map: dict[int, dict[str, str]] = {vid: {} for vid in vids}
        for r in conn.execute(
            f"SELECT verse_id, lang_code, text FROM verse_texts "
            f"WHERE verse_id IN ({placeholders}) AND lang_code IN ({lang_placeholders})",
            [*vids, *clean_langs],
        ):
            texts_map[int(r["verse_id"])][r["lang_code"]] = r["text"]

        topics_map: dict[int, list[dict[str, Any]]] = {vid: [] for vid in vids}
        for r in conn.execute(
            f"""
            SELECT vt.verse_id, vt.weight, t.topic_id, t.topic_key, t.domain_id,
                   t.label_fr, t.label_es, t.label_el, t.label_en
            FROM verse_topics vt
            JOIN topics t ON t.topic_id = vt.topic_id
            WHERE vt.verse_id IN ({placeholders})
            ORDER BY vt.verse_id, vt.weight DESC, t.verse_count DESC
            """,
            vids,
        ):
            lst = topics_map[int(r["verse_id"])]
            if len(lst) < 8:
                lst.append({
                    "topic_id": r["topic_id"],
                    "topic_key": r["topic_key"],
                    "domain_id": r["domain_id"],
                    "weight": r["weight"],
                    "label_fr": r["label_fr"],
                    "label_es": r["label_es"],
                    "label_el": r["label_el"],
                    "label_en": r["label_en"],
                })

        personas_map: dict[int, list[dict[str, Any]]] = {vid: [] for vid in vids}
        for r in conn.execute(
            f"""
            SELECT vp.verse_id, vp.role, vp.quote_type, p.persona_id,
                   p.name_fr, p.name_es, p.name_el, p.name_en, p.is_featured
            FROM verse_personas vp
            JOIN personas p ON p.persona_id = vp.persona_id
            WHERE vp.verse_id IN ({placeholders}) AND vp.role IN ('spoken', 'authored')
            ORDER BY p.sort_order ASC, vp.role ASC
            """,
            vids,
        ):
            personas_map[int(r["verse_id"])].append({
                "persona_id": r["persona_id"],
                "role": r["role"],
                "quote_type": r["quote_type"],
                "name_fr": r["name_fr"],
                "name_es": r["name_es"],
                "name_el": r["name_el"],
                "name_en": r["name_en"],
            })

        out: list[dict[str, Any]] = []
        for r in verse_rows:
            vid = int(r["verse_id"])
            out.append({
                "verse_id": vid,
                "book_id": r["book_id"],
                "chapter": r["chapter"],
                "verse": r["verse"],
                "usfm_ref": r["usfm_ref"],
                "osis_ref": r["osis_ref"],
                "texts": texts_map[vid],
                "topics": topics_map[vid],
                "personas": personas_map[vid],
            })
        return out

    def get_meta(self) -> dict[str, Any]:
        """Retourne toutes les métadonnées structurelles (langues, 66 livres, domaines, personnages)."""
        with self._lock:
            if self._meta_cache is not None:
                return self._meta_cache

        conn = self._conn()
        languages = [
            dict(r)
            for r in conn.execute("SELECT * FROM languages ORDER BY priority_tier ASC, lang_code ASC").fetchall()
        ]
        books = [
            dict(r)
            for r in conn.execute("SELECT * FROM books ORDER BY book_id ASC").fetchall()
        ]
        domains = [
            dict(r)
            for r in conn.execute("SELECT * FROM macro_domains ORDER BY sort_order ASC").fetchall()
        ]
        personas = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM personas ORDER BY is_featured DESC, sort_order ASC"
            ).fetchall()
        ]
        traditions: list[dict[str, Any]] = []
        book_traditions: dict[str, list[int]] = {}
        try:
            traditions = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT t.*, COUNT(bt.book_id) AS book_count,
                           COALESCE(SUM(b.verse_count), 0) AS verse_count
                    FROM traditions t
                    LEFT JOIN book_traditions bt ON bt.tradition_id = t.tradition_id
                    LEFT JOIN books b ON b.book_id = bt.book_id
                    GROUP BY t.tradition_id
                    ORDER BY t.sort_order ASC
                    """
                ).fetchall()
            ]
            for tr_id, bid in conn.execute(
                "SELECT tradition_id, book_id FROM book_traditions ORDER BY tradition_id ASC, book_id ASC"
            ):
                book_traditions.setdefault(str(tr_id), []).append(int(bid))
        except sqlite3.OperationalError:
            traditions = []
            book_traditions = {}

        stats = {
            "total_books": len(books),
            "total_verses": conn.execute("SELECT COUNT(*) FROM verses").fetchone()[0],
            "total_topics": conn.execute("SELECT COUNT(*) FROM topics").fetchone()[0],
            "total_verse_topics": conn.execute("SELECT COUNT(*) FROM verse_topics").fetchone()[0],
            "total_global_edges": conn.execute("SELECT COUNT(*) FROM topic_edges_global").fetchone()[0],
            "total_languages": len(languages),
            "total_traditions": len(traditions),
            "canon_standard": "MT-TR-66",
        }
        modern_profiles_2026: list[dict[str, Any]] = []
        try:
            modern_profiles_2026 = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT profile_id, sort_order, flag_emoji, label_fr, label_es, label_el, label_en,
                           society_summary_fr, key_tensions_fr, institutions_fr
                    FROM modern_contexts_2026
                    ORDER BY sort_order ASC
                    """
                ).fetchall()
            ]
        except sqlite3.OperationalError:
            modern_profiles_2026 = []
        if not modern_profiles_2026:
            modern_profiles_2026 = [
                {
                    "profile_id": m.profile_id,
                    "sort_order": m.sort_order,
                    "flag_emoji": m.flag_emoji,
                    "label_fr": m.label_fr,
                    "label_es": m.label_es,
                    "label_el": m.label_el,
                    "label_en": m.label_en,
                    "society_summary_fr": m.society_summary_fr,
                    "key_tensions_fr": m.key_tensions_fr,
                    "institutions_fr": m.institutions_fr,
                }
                for m in MODERN_PROFILES_2026
            ]

        eras_payload = [
            {
                "era_slug": e.era_slug,
                "era_idx": e.era_idx,
                "color_hex": e.color_hex,
                "date_range_str": e.date_range_str,
                "label_fr": e.label_fr,
                "label_es": e.label_es,
                "label_el": e.label_el,
                "label_en": e.label_en,
            }
            for e in ERAS
        ]
        regions_payload = [
            {
                "region_slug": r.region_slug,
                "region_idx": r.region_idx,
                "color_hex": r.color_hex,
                "center_lat": r.center_lat,
                "center_lon": r.center_lon,
                "label_fr": r.label_fr,
                "label_es": r.label_es,
                "label_el": r.label_el,
                "label_en": r.label_en,
            }
            for r in REGIONS
        ]
        polar_axes_payload = [
            {
                "axis_key": a.axis_key,
                "sort_order": a.sort_order,
                "label_fr": a.label_fr,
                "label_es": a.label_es,
                "label_el": a.label_el,
                "label_en": a.label_en,
                "pole_neg_fr": a.pole_neg_fr,
                "pole_pos_fr": a.pole_pos_fr,
            }
            for a in POLAR_AXES
        ]

        payload = {
            "app_version": APP_VERSION,
            "languages": languages,
            "books": books,
            "domains": domains,
            "personas": personas,
            "traditions": traditions,
            "book_traditions": book_traditions,
            "book_categories": {**BOOK_CATEGORIES, **EXTENDED_BOOK_CATEGORIES},
            "eras": eras_payload,
            "regions": regions_payload,
            "modern_profiles_2026": modern_profiles_2026,
            "polar_axes": polar_axes_payload,
            "stats": stats,
        }
        with self._lock:
            self._meta_cache = payload
        return payload

    def get_navigation_personas(self) -> dict[str, Any]:
        """Retourne les 4 pôles v2, 6 Personas, 18 User Journeys et 6 Portes avec topic_id résolus."""
        payload = serialize_personas_navigation()
        conn = self._conn()
        cache_tids: dict[str, int | None] = {}
        for persona in payload["personas"]:
            for journey in persona["journeys"]:
                for step in journey["steps"]:
                    ap = step.get("action_payload") or {}
                    tq = str(ap.get("topic_query") or "").strip()
                    if not tq:
                        continue
                    if tq not in cache_tids:
                        try:
                            row = conn.execute(
                                """
                                SELECT topic_id
                                FROM topics
                                WHERE lower(topic_key) = lower(?)
                                   OR lower(topic_key) LIKE lower(?)
                                   OR lower(label_fr) LIKE lower(?)
                                   OR lower(label_en) LIKE lower(?)
                                ORDER BY CASE WHEN lower(topic_key) = lower(?) THEN 0 ELSE 1 END,
                                         verse_count DESC
                                LIMIT 1
                                """,
                                [tq, f"%{tq}%", f"%{tq}%", f"%{tq}%", tq],
                            ).fetchone()
                            cache_tids[tq] = int(row[0]) if row else None
                        except sqlite3.OperationalError:
                            cache_tids[tq] = None
                    if cache_tids[tq] is not None:
                        ap["resolved_topic_id"] = cache_tids[tq]
        return payload

    def get_topics(
        self,
        flt: FilterSpec,
        query: str = "",
        limit: int = 80,
        offset: int = 0,
    ) -> dict[str, Any]:
        """Liste ou recherche des sujets classés par importance dans le périmètre filtré."""
        conn = self._conn()
        limit = max(1, min(300, int(limit)))
        offset = max(0, int(offset))
        fts_q = sanitize_fts_query(query, prefix=True) if query.strip() else ""

        if not flt.has_verse_filter():
            wheres: list[str] = []
            params: list[Any] = []
            joins = ""
            if fts_q:
                joins = "JOIN topics_fts fts ON fts.topic_id = t.topic_id"
                wheres.append("topics_fts MATCH ?")
                params.append(fts_q)
            if flt.domain_id:
                wheres.append("t.domain_id = ?")
                params.append(flt.domain_id)
            where_sql = f"WHERE {' AND '.join(wheres)}" if wheres else ""
            rows = conn.execute(
                f"""
                SELECT t.*, t.verse_count AS filtered_verse_count
                FROM topics t
                {joins}
                {where_sql}
                ORDER BY t.verse_count DESC, t.total_weight DESC
                LIMIT ? OFFSET ?
                """,
                [*params, limit, offset],
            ).fetchall()
            total = conn.execute(
                f"SELECT COUNT(*) FROM topics t {joins} {where_sql}",
                params,
            ).fetchone()[0]
            return {"topics": [dict(r) for r in rows], "total": total}

        fv_sql, fv_params = _filtered_verse_sql(flt)
        wheres = []
        params = list(fv_params)
        joins = ""
        if fts_q:
            joins = "JOIN topics_fts fts ON fts.topic_id = t.topic_id"
            wheres.append("topics_fts MATCH ?")
            params.append(fts_q)
        if flt.domain_id:
            wheres.append("t.domain_id = ?")
            params.append(flt.domain_id)
        where_sql = f"WHERE {' AND '.join(wheres)}" if wheres else ""

        rows = conn.execute(
            f"""
            WITH filtered_v AS ({fv_sql})
            SELECT t.*, COUNT(vt.verse_id) AS filtered_verse_count
            FROM filtered_v fv
            JOIN verse_topics vt ON vt.verse_id = fv.verse_id
            JOIN topics t ON t.topic_id = vt.topic_id
            {joins}
            {where_sql}
            GROUP BY t.topic_id
            ORDER BY filtered_verse_count DESC, SUM(vt.weight) DESC
            LIMIT ? OFFSET ?
            """,
            [*params, limit, offset],
        ).fetchall()

        total = conn.execute(
            f"""
            WITH filtered_v AS ({fv_sql})
            SELECT COUNT(DISTINCT vt.topic_id)
            FROM filtered_v fv
            JOIN verse_topics vt ON vt.verse_id = fv.verse_id
            JOIN topics t ON t.topic_id = vt.topic_id
            {joins}
            {where_sql}
            """,
            params,
        ).fetchone()[0]
        return {"topics": [dict(r) for r in rows], "total": total}

    def get_network(
        self,
        flt: FilterSpec,
        max_nodes: int = 75,
        min_edge_shared: int = 2,
        focus_topic_id: int | None = None,
    ) -> dict[str, Any]:
        """Calcule le graphe de co-occurrences entre sujets dans le filtre actif."""
        max_nodes = max(10, min(140, int(max_nodes)))
        min_edge_shared = max(1, int(min_edge_shared))
        cache_key = (flt, max_nodes, min_edge_shared, focus_topic_id)
        with self._lock:
            cached = self._network_cache.get(cache_key)
            if cached is not None:
                return cached

        conn = self._conn()
        domain_colors = {
            r["domain_id"]: r["color_hex"]
            for r in conn.execute("SELECT domain_id, color_hex FROM macro_domains").fetchall()
        }

        # Versets actifs dans le périmètre (ensemble Python léger <= 31 102 entiers, ou voie rapide book_topics)
        book_fast = (
            self._resolve_book_only_filter(conn, flt)
            if (focus_topic_id is None and self._check_has_book_topics(conn))
            else None
        )
        fv_vids: set[int] | None
        fast_bids: list[int] = []
        fast_intervals: list[tuple[int, int]] = []
        if book_fast is not None:
            fast_bids, filtered_verse_count, fast_intervals = book_fast
            fv_sql, fv_params = "", []
            fv_vids = None
        elif flt.has_verse_filter():
            fv_sql, fv_params = _filtered_verse_sql(flt)
            fv_vids = {int(r[0]) for r in conn.execute(fv_sql, fv_params)}
            filtered_verse_count = len(fv_vids)
        else:
            fv_sql, fv_params = "", []
            fv_vids = None
            filtered_verse_count = int(conn.execute("SELECT COUNT(*) FROM verses").fetchone()[0])

        if filtered_verse_count == 0:
            payload: dict[str, Any] = {
                "nodes": [],
                "edges": [],
                "filtered_verse_count": 0,
                "active_topic_count": 0,
            }
            with self._lock:
                if len(self._network_cache) >= 64:
                    self._network_cache.pop(next(iter(self._network_cache)))
                self._network_cache[cache_key] = payload
            return payload

        # Sélection des nœuds
        if focus_topic_id is not None:
            dom_where = "AND t.domain_id = ?" if flt.domain_id else ""
            if fv_vids is None:
                neighbor_rows = conn.execute(
                    f"""
                    SELECT t.*, t.verse_count AS filtered_verse_count, e.shared_verses AS focus_shared
                    FROM (
                        SELECT CASE WHEN topic_a = ? THEN topic_b ELSE topic_a END AS other_id, shared_verses
                        FROM topic_edges_global
                        WHERE topic_a = ? OR topic_b = ?
                    ) e
                    JOIN topics t ON t.topic_id = e.other_id
                    WHERE 1=1 {dom_where}
                    ORDER BY e.shared_verses DESC, t.verse_count DESC
                    LIMIT ?
                    """,
                    [focus_topic_id, focus_topic_id, focus_topic_id]
                    + ([flt.domain_id] if flt.domain_id else [])
                    + [max_nodes - 1],
                ).fetchall()
                focus_row = conn.execute(
                    "SELECT *, verse_count AS filtered_verse_count FROM topics WHERE topic_id = ?",
                    [focus_topic_id],
                ).fetchone()
                node_rows = [dict(r) for r in ([focus_row] if focus_row else []) + list(neighbor_rows)]
                active_topic_count = int(
                    conn.execute(
                        "SELECT COUNT(*) FROM topics" + (" WHERE domain_id = ?" if flt.domain_id else ""),
                        [flt.domain_id] if flt.domain_id else [],
                    ).fetchone()[0]
                )
            else:
                neighbor_rows = conn.execute(
                    f"""
                    WITH filtered_v AS ({fv_sql}),
                    focus_v AS (
                        SELECT fv.verse_id
                        FROM filtered_v fv
                        JOIN verse_topics vt ON vt.verse_id = fv.verse_id AND vt.topic_id = ?
                    )
                    SELECT t.*, COUNT(vt.verse_id) AS filtered_verse_count
                    FROM focus_v fcv
                    JOIN verse_topics vt ON vt.verse_id = fcv.verse_id
                    JOIN topics t ON t.topic_id = vt.topic_id
                    WHERE vt.topic_id != ? {dom_where}
                    GROUP BY t.topic_id
                    ORDER BY filtered_verse_count DESC, t.verse_count DESC
                    LIMIT ?
                    """,
                    [*fv_params, focus_topic_id, focus_topic_id]
                    + ([flt.domain_id] if flt.domain_id else [])
                    + [max_nodes - 1],
                ).fetchall()
                focus_row = conn.execute(
                    f"""
                    WITH filtered_v AS ({fv_sql})
                    SELECT t.*, COUNT(vt.verse_id) AS filtered_verse_count
                    FROM filtered_v fv
                    JOIN verse_topics vt ON vt.verse_id = fv.verse_id AND vt.topic_id = ?
                    JOIN topics t ON t.topic_id = vt.topic_id
                    GROUP BY t.topic_id
                    """,
                    [*fv_params, focus_topic_id],
                ).fetchone()
                raw_ids = [int(r["topic_id"]) for r in ([focus_row] if focus_row else []) + list(neighbor_rows)]
                if raw_ids:
                    ph = ",".join("?" for _ in raw_ids)
                    node_rows = [
                        dict(r)
                        for r in conn.execute(
                            f"""
                            WITH filtered_v AS ({fv_sql})
                            SELECT t.*, COUNT(vt.verse_id) AS filtered_verse_count
                            FROM filtered_v fv
                            JOIN verse_topics vt ON vt.verse_id = fv.verse_id
                            JOIN topics t ON t.topic_id = vt.topic_id
                            WHERE vt.topic_id IN ({ph})
                            GROUP BY t.topic_id
                            ORDER BY (t.topic_id = ?) DESC, filtered_verse_count DESC
                            """,
                            [*fv_params, *raw_ids, focus_topic_id],
                        ).fetchall()
                    ]
                else:
                    node_rows = []
                active_topic_count = len(node_rows)
        elif not flt.has_verse_filter():
            dom_where = "WHERE domain_id = ?" if flt.domain_id else ""
            dom_params = [flt.domain_id] if flt.domain_id else []
            node_rows = [
                dict(r)
                for r in conn.execute(
                    f"SELECT *, verse_count AS filtered_verse_count FROM topics {dom_where} "
                    "ORDER BY verse_count DESC, total_weight DESC LIMIT ?",
                    [*dom_params, max_nodes],
                ).fetchall()
            ]
            active_topic_count = int(
                conn.execute(
                    f"SELECT COUNT(*) FROM topics {dom_where}",
                    dom_params,
                ).fetchone()[0]
            )
        else:
            if book_fast is not None:
                if not fast_bids:
                    agg_rows = []
                else:
                    b_ph = ",".join("?" for _ in fast_bids)
                    dom_join = "JOIN topics t ON t.topic_id = bt.topic_id" if flt.domain_id else ""
                    dom_where = "AND t.domain_id = ?" if flt.domain_id else ""
                    dom_params = [flt.domain_id] if flt.domain_id else []
                    agg_rows = conn.execute(
                        f"""
                        SELECT bt.topic_id, SUM(bt.verse_count) AS cnt, SUM(bt.weight_sum) AS wsum
                        FROM book_topics bt
                        {dom_join}
                        WHERE bt.book_id IN ({b_ph}) {dom_where}
                        GROUP BY bt.topic_id
                        """,
                        [*fast_bids, *dom_params],
                    ).fetchall()
            else:
                dom_join = "JOIN topics t ON t.topic_id = vt.topic_id WHERE t.domain_id = ?" if flt.domain_id else ""
                dom_params = [flt.domain_id] if flt.domain_id else []
                agg_rows = conn.execute(
                    f"""
                    WITH filtered_v AS ({fv_sql})
                    SELECT vt.topic_id, COUNT(vt.verse_id) AS cnt, SUM(vt.weight) AS wsum
                    FROM filtered_v fv
                    JOIN verse_topics vt ON vt.verse_id = fv.verse_id
                    {dom_join}
                    GROUP BY vt.topic_id
                    """,
                    [*fv_params, *dom_params],
                ).fetchall()
            active_topic_count = len(agg_rows)
            if agg_rows:
                sorted_agg = sorted(
                    ((int(r[1]), int(r[2]), -int(r[0]), int(r[0])) for r in agg_rows),
                    reverse=True,
                )[:max_nodes]
                top_ids = [item[3] for item in sorted_agg]
                top_cnt_map = {item[3]: item[0] for item in sorted_agg}
                ph_t = ",".join("?" for _ in top_ids)
                topic_meta = {
                    int(r["topic_id"]): dict(r)
                    for r in conn.execute(f"SELECT * FROM topics WHERE topic_id IN ({ph_t})", top_ids).fetchall()
                }
                node_rows = []
                for tid in top_ids:
                    row_d = topic_meta[tid]
                    row_d["filtered_verse_count"] = top_cnt_map[tid]
                    node_rows.append(row_d)
            else:
                node_rows = []

        nodes: list[dict[str, Any]] = []
        node_counts: dict[int, int] = {}
        for r in node_rows:
            tid = int(r["topic_id"])
            vc = int(r["filtered_verse_count"])
            node_counts[tid] = vc
            nodes.append({
                "topic_id": tid,
                "topic_key": r["topic_key"],
                "domain_id": r["domain_id"],
                "color_hex": domain_colors.get(r["domain_id"], "#64748B"),
                "label_fr": r["label_fr"],
                "label_es": r["label_es"],
                "label_el": r["label_el"],
                "label_en": r["label_en"],
                "keywords_fr": r["keywords_fr"],
                "keywords_es": r["keywords_es"],
                "keywords_el": r["keywords_el"],
                "filtered_verse_count": vc,
                "global_verse_count": r["verse_count"],
                "ot_verse_count": r["ot_verse_count"],
                "nt_verse_count": r["nt_verse_count"],
                "is_focus": (tid == focus_topic_id),
            })

        if len(nodes) < 2:
            payload = {
                "nodes": nodes,
                "edges": [],
                "filtered_verse_count": filtered_verse_count,
                "active_topic_count": active_topic_count,
            }
            with self._lock:
                if len(self._network_cache) >= 64:
                    self._network_cache.pop(next(iter(self._network_cache)))
                self._network_cache[cache_key] = payload
            return payload

        # Calcul rapide des co-occurrences via PK (topic_id, verse_id) + intersection en mémoire
        sorted_nids = sorted(node_counts)
        ph = ",".join("?" for _ in sorted_nids)
        verse_to_tids: dict[int, list[int]] = defaultdict(list)
        if not flt.has_verse_filter():
            for tid, vid in conn.execute(
                f"SELECT topic_id, verse_id FROM verse_topics WHERE topic_id IN ({ph}) ORDER BY topic_id ASC",
                sorted_nids,
            ):
                verse_to_tids[int(vid)].append(int(tid))
        elif book_fast is not None:
            for tid, vid in conn.execute(
                f"SELECT topic_id, verse_id FROM verse_topics WHERE topic_id IN ({ph}) ORDER BY topic_id ASC",
                sorted_nids,
            ):
                ivid = int(vid)
                if any(lo <= ivid <= hi for lo, hi in fast_intervals):
                    verse_to_tids[ivid].append(int(tid))
        else:
            for tid, vid in conn.execute(
                f"SELECT topic_id, verse_id FROM verse_topics WHERE topic_id IN ({ph}) ORDER BY topic_id ASC",
                sorted_nids,
            ):
                ivid = int(vid)
                if fv_vids is not None and ivid in fv_vids:
                    verse_to_tids[ivid].append(int(tid))

        pair_counts: Counter[tuple[int, int]] = Counter()
        for tlist in verse_to_tids.values():
            if len(tlist) >= 2:
                pair_counts.update(combinations(tlist, 2))

        eff_min = 1 if (focus_topic_id is not None or filtered_verse_count < 350) else min_edge_shared
        scored_edges: list[tuple[int, float, float, int, int]] = []
        for (ta, tb), shared in pair_counts.items():
            if shared < eff_min:
                continue
            ca = node_counts.get(ta, shared)
            cb = node_counts.get(tb, shared)
            denom = ca + cb - shared
            jacc = (shared / denom) if denom > 0 else 0.0
            pmi = math.log((shared * filtered_verse_count) / max(1, ca * cb))
            scored_edges.append((shared, pmi, jacc, ta, tb))

        scored_edges.sort(key=lambda e: (e[0], e[1]), reverse=True)
        typed_map: dict[tuple[int, int], tuple[str, str]] = {}
        try:
            for r in conn.execute(
                f"SELECT topic_a, topic_b, relation_type, rationale_fr "
                f"FROM topic_edges_global "
                f"WHERE topic_a IN ({ph}) AND topic_b IN ({ph}) "
                f"AND (relation_type != '' OR rationale_fr != '')",
                [*sorted_nids, *sorted_nids],
            ):
                typed_map[(int(r[0]), int(r[1]))] = (str(r[2]), str(r[3]))
        except sqlite3.OperationalError:
            pass
        edges = []
        for shared, pmi, jacc, ta, tb in scored_edges[: max_nodes * 5]:
            pair = (ta, tb) if ta < tb else (tb, ta)
            rel_type, rationale_fr = typed_map.get(pair, ("", ""))
            edges.append({
                "source": ta,
                "target": tb,
                "shared_verses": shared,
                "jaccard": round(jacc, 4),
                "pmi": round(pmi, 4),
                "relation_type": rel_type,
                "rationale_fr": rationale_fr,
            })

        payload = {
            "nodes": nodes,
            "edges": edges,
            "filtered_verse_count": filtered_verse_count,
            "active_topic_count": active_topic_count,
        }
        with self._lock:
            if len(self._network_cache) >= 64:
                self._network_cache.pop(next(iter(self._network_cache)))
            self._network_cache[cache_key] = payload
        return payload

    def get_topic_detail(
        self,
        topic_id: int,
        flt: FilterSpec,
        langs: list[str],
        limit: int = 35,
        offset: int = 0,
    ) -> dict[str, Any] | None:
        """Retourne le dossier complet d'un sujet dans le périmètre filtré."""
        conn = self._conn()
        trow = conn.execute(
            """
            SELECT t.*, md.color_hex, md.name_fr AS domain_fr, md.name_es AS domain_es,
                   md.name_el AS domain_el, md.name_en AS domain_en
            FROM topics t
            JOIN macro_domains md ON md.domain_id = t.domain_id
            WHERE t.topic_id = ?
            """,
            [topic_id],
        ).fetchone()
        if trow is None:
            return None

        fv_sql, fv_params = _filtered_verse_sql(flt)
        total_in_filter = conn.execute(
            f"""
            WITH filtered_v AS ({fv_sql})
            SELECT COUNT(*)
            FROM filtered_v fv
            JOIN verse_topics vt ON vt.verse_id = fv.verse_id AND vt.topic_id = ?
            """,
            [*fv_params, topic_id],
        ).fetchone()[0]

        book_dist = [
            dict(r)
            for r in conn.execute(
                f"""
                WITH filtered_v AS ({fv_sql})
                SELECT b.book_id, b.usfm_code, b.testament, b.name_fr, b.name_es, b.name_el, b.name_en,
                       COUNT(*) AS verse_count
                FROM filtered_v fv
                JOIN verse_topics vt ON vt.verse_id = fv.verse_id AND vt.topic_id = ?
                JOIN verses v ON v.verse_id = fv.verse_id
                JOIN books b ON b.book_id = v.book_id
                GROUP BY b.book_id
                ORDER BY b.book_id ASC
                """,
                [*fv_params, topic_id],
            ).fetchall()
        ]

        related_topics = [
            dict(r)
            for r in conn.execute(
                f"""
                WITH filtered_v AS ({fv_sql}),
                topic_v AS (
                    SELECT fv.verse_id
                    FROM filtered_v fv
                    JOIN verse_topics vt ON vt.verse_id = fv.verse_id AND vt.topic_id = ?
                )
                SELECT t.topic_id, t.topic_key, t.domain_id, md.color_hex,
                       t.label_fr, t.label_es, t.label_el, t.label_en,
                       COUNT(*) AS shared_verses
                FROM topic_v tv
                JOIN verse_topics vt2 ON vt2.verse_id = tv.verse_id AND vt2.topic_id != ?
                JOIN topics t ON t.topic_id = vt2.topic_id
                JOIN macro_domains md ON md.domain_id = t.domain_id
                GROUP BY t.topic_id
                ORDER BY shared_verses DESC, t.verse_count DESC
                LIMIT 16
                """,
                [*fv_params, topic_id, topic_id],
            ).fetchall()
        ]

        top_personas = [
            dict(r)
            for r in conn.execute(
                f"""
                WITH filtered_v AS ({fv_sql}),
                topic_v AS (
                    SELECT fv.verse_id
                    FROM filtered_v fv
                    JOIN verse_topics vt ON vt.verse_id = fv.verse_id AND vt.topic_id = ?
                )
                SELECT p.persona_id, p.name_fr, p.name_es, p.name_el, p.name_en,
                       COUNT(DISTINCT tv.verse_id) AS verse_count
                FROM topic_v tv
                JOIN verse_personas vp ON vp.verse_id = tv.verse_id AND vp.role IN ('spoken', 'authored')
                JOIN personas p ON p.persona_id = vp.persona_id
                GROUP BY p.persona_id
                ORDER BY verse_count DESC, p.sort_order ASC
                LIMIT 12
                """,
                [*fv_params, topic_id],
            ).fetchall()
        ]

        verse_rows = conn.execute(
            f"""
            WITH filtered_v AS ({fv_sql})
            SELECT v.verse_id, v.book_id, v.chapter, v.verse, v.usfm_ref, v.osis_ref, vt.weight
            FROM filtered_v fv
            JOIN verse_topics vt ON vt.verse_id = fv.verse_id AND vt.topic_id = ?
            JOIN verses v ON v.verse_id = fv.verse_id
            ORDER BY vt.weight DESC, v.verse_id ASC
            LIMIT ? OFFSET ?
            """,
            [*fv_params, topic_id, max(1, min(100, int(limit))), max(0, int(offset))],
        ).fetchall()

        return {
            "topic": dict(trow),
            "filtered_verse_count": total_in_filter,
            "book_distribution": book_dist,
            "related_topics": related_topics,
            "top_personas": top_personas,
            "verses": self._hydrate_verses(conn, verse_rows, langs),
        }

    def _get_hist_ctx_row(self, conn: sqlite3.Connection, book_id: int, chapter: int = 1) -> dict[str, Any]:
        """Retourne la fiche de contexte historique/géographique (sans blobs binaires)."""
        row = None
        try:
            row = conn.execute(
                """
                SELECT context_id, book_id, chapter_start, chapter_end, era_slug,
                       era_label_fr, era_label_es, era_label_el, era_label_en,
                       date_start, date_end, region_slug, place_label_fr, place_label_en,
                       latitude, longitude, political_regime_fr, audience_fr,
                       historical_crisis_fr, wiki_title_fr, wiki_url_fr, wiki_extract_fr, license_note
                FROM historical_contexts
                WHERE book_id = ? AND chapter_start <= ? AND chapter_end >= ?
                ORDER BY (chapter_end - chapter_start) ASC
                LIMIT 1
                """,
                [int(book_id), int(chapter), int(chapter)],
            ).fetchone()
            if row is None:
                row = conn.execute(
                    """
                    SELECT context_id, book_id, chapter_start, chapter_end, era_slug,
                           era_label_fr, era_label_es, era_label_el, era_label_en,
                           date_start, date_end, region_slug, place_label_fr, place_label_en,
                           latitude, longitude, political_regime_fr, audience_fr,
                           historical_crisis_fr, wiki_title_fr, wiki_url_fr, wiki_extract_fr, license_note
                    FROM historical_contexts
                    WHERE book_id = ?
                    ORDER BY chapter_start ASC
                    LIMIT 1
                    """,
                    [int(book_id)],
                ).fetchone()
        except sqlite3.OperationalError:
            row = None

        if row is not None:
            d = dict(row)
        else:
            spec = find_context_spec_for(int(book_id), int(chapter))
            if spec is None:
                spec = HISTORICAL_CONTEXT_SPECS[0]
            era = ERAS_BY_SLUG[spec.era_slug]
            d = {
                "context_id": spec.context_id,
                "book_id": spec.book_id,
                "chapter_start": spec.chapter_start,
                "chapter_end": spec.chapter_end,
                "era_slug": spec.era_slug,
                "era_label_fr": era.label_fr,
                "era_label_es": era.label_es,
                "era_label_el": era.label_el,
                "era_label_en": era.label_en,
                "date_start": spec.date_start,
                "date_end": spec.date_end,
                "region_slug": spec.region_slug,
                "place_label_fr": spec.place_label_fr,
                "place_label_en": spec.place_label_en,
                "latitude": spec.latitude,
                "longitude": spec.longitude,
                "political_regime_fr": spec.political_regime_fr,
                "audience_fr": spec.audience_fr,
                "historical_crisis_fr": spec.historical_crisis_fr,
                "wiki_title_fr": spec.wiki_title_fr,
                "wiki_url_fr": f"https://fr.wikipedia.org/wiki/{spec.wiki_title_fr.replace(' ', '_')}",
                "wiki_extract_fr": spec.fallback_extract_fr,
                "license_note": "Synthèse historique curée · Référence Wikipédia (CC BY-SA 4.0)",
            }

        era_obj = ERAS_BY_SLUG.get(str(d.get("era_slug") or ""))
        reg_obj = REGIONS_BY_SLUG.get(str(d.get("region_slug") or ""))
        d["era_color"] = era_obj.color_hex if era_obj else "#475569"
        d["date_range_str"] = era_obj.date_range_str if era_obj else f"{d['date_start']}–{d['date_end']}"
        d["region_label_fr"] = reg_obj.label_fr if reg_obj else str(d.get("region_slug") or "")
        d["region_color"] = reg_obj.color_hex if reg_obj else "#0284c7"
        return d

    def _get_modern_profile_vecs(self, conn: sqlite3.Connection) -> dict[str, tuple[list[float], list[float]]]:
        """Charge les vecteurs 256D et 64D des profils 2026."""
        with self._lock:
            if self._modern_vecs_cache is not None:
                return self._modern_vecs_cache
        out: dict[str, tuple[list[float], list[float]]] = {}
        try:
            for r in conn.execute("SELECT profile_id, vec_256_q8, vec_64_q8 FROM modern_contexts_2026"):
                b256 = bytes(r["vec_256_q8"])
                b64 = bytes(r["vec_64_q8"])
                v256 = list(struct.unpack(f"{len(b256)}b", b256)) if b256 else []
                v64 = list(struct.unpack(f"{len(b64)}b", b64)) if b64 else []
                n256 = math.sqrt(sum(x * x for x in v256)) or 1.0
                n64 = math.sqrt(sum(x * x for x in v64)) or 1.0
                out[str(r["profile_id"])] = (
                    [x / n256 for x in v256],
                    [x / n64 for x in v64],
                )
        except sqlite3.OperationalError:
            out = {}
        with self._lock:
            self._modern_vecs_cache = out
        return out

    def _get_polar_axes_store(self, conn: sqlite3.Connection) -> list[dict[str, Any]]:
        """Charge et met en cache les 12 axes axiomatiques avec vecteurs unitaires."""
        with self._lock:
            if self._polar_axes_cache is not None:
                return self._polar_axes_cache
        axes_out: list[dict[str, Any]] = []
        try:
            for r in conn.execute("SELECT * FROM polar_axes_embeddings ORDER BY sort_order ASC"):
                b256 = bytes(r["vec_256_q8"])
                b64 = bytes(r["vec_64_q8"])
                v256 = list(struct.unpack(f"{len(b256)}b", b256)) if b256 else []
                v64 = list(struct.unpack(f"{len(b64)}b", b64)) if b64 else []
                n256 = math.sqrt(sum(x * x for x in v256)) or 1.0
                n64 = math.sqrt(sum(x * x for x in v64)) or 1.0
                axes_out.append({
                    "axis_key": str(r["axis_key"]),
                    "sort_order": int(r["sort_order"]),
                    "label_fr": str(r["label_fr"]),
                    "label_es": str(r["label_es"]),
                    "label_el": str(r["label_el"]),
                    "label_en": str(r["label_en"]),
                    "pole_neg_fr": str(r["pole_neg_fr"]),
                    "pole_pos_fr": str(r["pole_pos_fr"]),
                    "u256": [x / n256 for x in v256],
                    "u64": [x / n64 for x in v64],
                })
        except sqlite3.OperationalError:
            axes_out = []
        with self._lock:
            self._polar_axes_cache = axes_out
        return axes_out

    def _attach_context_and_2026(
        self,
        conn: sqlite3.Connection,
        verses_list: list[dict[str, Any]],
        modern_profile: str = "",
        hist_ctx_override: dict[str, Any] | None = None,
    ) -> None:
        """Attache ctx_load_pct et, si demandé, la lecture actualisée 2026 (transpose_verse_to_2026)."""
        if not verses_list:
            return
        vids = [int(v["verse_id"]) for v in verses_list]
        vph = ",".join("?" for _ in vids)
        pure_map: dict[int, tuple[int, bytes]] = {}
        try:
            for vid_r, load_u8, blob in conn.execute(
                f"SELECT verse_id, ctx_load_u8, vec_pure_q8 FROM verse_umap_pure WHERE verse_id IN ({vph})",
                vids,
            ):
                pure_map[int(vid_r)] = (int(load_u8), bytes(blob))
        except sqlite3.OperationalError:
            pure_map = {}

        m_vecs = self._get_modern_profile_vecs(conn) if modern_profile else {}
        m_u64 = m_vecs.get(modern_profile, ([], []))[1] if modern_profile else []
        eff_profile = modern_profile if modern_profile in MODERN_PROFILES_BY_ID else ""

        ctx_cache: dict[tuple[int, int], dict[str, Any]] = {}
        for v in verses_list:
            vid = int(v["verse_id"])
            load_u8, p_blob = pure_map.get(vid, (96, b""))
            ctx_load_pct = round(100.0 * load_u8 / 255.0, 1)
            v["ctx_load_pct"] = ctx_load_pct

            if eff_profile:
                res_pct = 62.0
                if p_blob and m_u64 and len(p_blob) == len(m_u64):
                    pv = struct.unpack(f"{len(p_blob)}b", p_blob)
                    p_norm = math.sqrt(sum(x * x for x in pv)) or 1.0
                    cos = sum((pv[i] / p_norm) * m_u64[i] for i in range(len(m_u64)))
                    res_pct = round(max(15.0, min(98.5, 56.0 + 78.0 * cos)), 1)
                elif eff_profile == "neutral_2026":
                    res_pct = round(max(20.0, min(98.5, 100.0 - ctx_load_pct * 0.55)), 1)

                bc = (int(v["book_id"]), int(v["chapter"]))
                if hist_ctx_override is not None and (hist_ctx_override.get("book_id") == bc[0]):
                    hctx = hist_ctx_override
                else:
                    if bc not in ctx_cache:
                        ctx_cache[bc] = self._get_hist_ctx_row(conn, bc[0], bc[1])
                    hctx = ctx_cache[bc]
                v["actualized"] = transpose_verse_to_2026(
                    usfm_ref=str(v.get("usfm_ref") or ""),
                    texts=v.get("texts") or {},
                    hist_ctx=hctx,
                    profile_id=eff_profile,
                    ctx_load_pct=ctx_load_pct,
                    resonance_2026_pct=res_pct,
                )

    def get_historical_context(self, book_id: int, chapter: int = 1) -> dict[str, Any]:
        """Retourne le contexte Wikipédia/historique complet + convergences & oppositions d'un chapitre."""
        conn = self._conn()
        ctx = self._get_hist_ctx_row(conn, book_id=book_id, chapter=chapter)
        book_row = conn.execute("SELECT * FROM books WHERE book_id = ?", [int(book_id)]).fetchone()
        book_dict = dict(book_row) if book_row else {"book_id": int(book_id), "name_fr": f"Livre {book_id}"}

        convergent_chapters: list[dict[str, Any]] = []
        opposing_targets: list[dict[str, Any]] = []
        axis_map = {a.axis_key: a.label_fr for a in POLAR_AXES}

        try:
            ce_src_id = f"{int(book_id)}:{int(chapter)}"
            rows = conn.execute(
                """
                SELECT dst_type, dst_id, relation_kind, rank, raw_sim, pure_sim, polarity, axis_key
                FROM cross_context_links
                WHERE src_type = 'chapter' AND src_id = ?
                ORDER BY relation_kind ASC, rank ASC
                """,
                [ce_src_id],
            ).fetchall()
            if not rows:
                rows = conn.execute(
                    """
                    SELECT dst_type, dst_id, relation_kind, rank, raw_sim, pure_sim, polarity, axis_key
                    FROM cross_context_links
                    WHERE src_type = 'book' AND src_id = ?
                    ORDER BY relation_kind ASC, rank ASC
                    """,
                    [str(int(book_id))],
                ).fetchall()

            for lr in rows:
                dt = str(lr["dst_type"])
                did = str(lr["dst_id"])
                ce = conn.execute(
                    "SELECT label_fr, label_en, book_id, chapter, domain_id FROM concept_embeddings WHERE entity_type = ? AND entity_id = ?",
                    [dt, did],
                ).fetchone()
                dbid = int(ce["book_id"]) if ce else (int(did.split(":")[0]) if ":" in did and did.split(":")[0].isdigit() else int(book_id))
                dch = int(ce["chapter"]) if ce else (int(did.split(":")[1]) if ":" in did and did.split(":")[1].isdigit() else 1)
                d_ctx = self._get_hist_ctx_row(conn, dbid, max(1, dch)) if dbid > 0 else None
                preview = ""
                if dt in ("chapter", "book") and dbid > 0:
                    pr = conn.execute(
                        "SELECT vt.text FROM verses v JOIN verse_texts vt ON vt.verse_id = v.verse_id "
                        "WHERE v.book_id = ? AND v.chapter = ? AND vt.lang_code IN ('fr','en') "
                        "ORDER BY v.verse ASC, (vt.lang_code='fr') DESC LIMIT 1",
                        [dbid, max(1, dch)],
                    ).fetchone()
                    if pr:
                        preview = str(pr[0])[:160]

                item = {
                    "entity_type": dt,
                    "entity_id": did,
                    "label_fr": str(ce["label_fr"]) if ce else did,
                    "book_id": dbid,
                    "chapter": dch,
                    "raw_sim": round(float(lr["raw_sim"]), 4),
                    "pure_sim": round(float(lr["pure_sim"]), 4),
                    "polarity": round(float(lr["polarity"]), 4),
                    "axis_key": str(lr["axis_key"]),
                    "axis_label_fr": axis_map.get(str(lr["axis_key"]), str(lr["axis_key"])),
                    "era_label_fr": d_ctx["era_label_fr"] if d_ctx else "",
                    "place_label_fr": d_ctx["place_label_fr"] if d_ctx else "",
                    "date_start": d_ctx["date_start"] if d_ctx else 0,
                    "date_end": d_ctx["date_end"] if d_ctx else 0,
                    "preview_fr": preview,
                }
                if lr["relation_kind"] == "convergence" and len(convergent_chapters) < 6:
                    convergent_chapters.append(item)
                elif lr["relation_kind"] == "opposition" and len(opposing_targets) < 5:
                    opposing_targets.append(item)
        except sqlite3.OperationalError:
            pass

        return {
            "book": book_dict,
            "chapter": int(chapter),
            "historical_context": ctx,
            "convergent_chapters": convergent_chapters,
            "opposing_targets": opposing_targets,
        }

    def get_topic_storyline(
        self,
        topic_id: int,
        flt: FilterSpec,
        langs: list[str],
        modern_profile: str = "",
    ) -> dict[str, Any] | None:
        """Décompose un concept en anatomie fonctionnelle, récit chrono-géographique et noyau invariant vs situé."""
        conn = self._conn()
        trow = conn.execute(
            """
            SELECT t.*, md.name_fr AS domain_name_fr, md.name_es AS domain_name_es,
                   md.name_el AS domain_name_el, md.name_en AS domain_name_en,
                   md.color_hex
            FROM topics t
            JOIN macro_domains md ON md.domain_id = t.domain_id
            WHERE t.topic_id = ?
            """,
            [int(topic_id)],
        ).fetchone()
        if trow is None:
            return None

        # 1. Anatomie fonctionnelle (fondation, pratique, accomplissement, tensions)
        anatomy: dict[str, list[dict[str, Any]]] = {
            "foundations": [],
            "practices": [],
            "fulfillments": [],
            "tensions": [],
        }
        edges = conn.execute(
            """
            SELECT
                CASE WHEN e.topic_a = ? THEN e.topic_b ELSE e.topic_a END AS other_id,
                e.shared_verses, e.jaccard, e.pmi, e.relation_type, e.rationale_fr,
                t.label_fr, t.label_es, t.label_el, t.label_en, t.domain_id, md.color_hex
            FROM topic_edges_global e
            JOIN topics t ON t.topic_id = CASE WHEN e.topic_a = ? THEN e.topic_b ELSE e.topic_a END
            JOIN macro_domains md ON md.domain_id = t.domain_id
            WHERE e.topic_a = ? OR e.topic_b = ?
            ORDER BY (e.relation_type != '') DESC, e.shared_verses DESC
            LIMIT 28
            """,
            [topic_id, topic_id, topic_id, topic_id],
        ).fetchall()

        seen_anat_ids: set[int] = set()
        for er in edges:
            oid = int(er["other_id"])
            if oid in seen_anat_ids:
                continue
            seen_anat_ids.add(oid)
            rtype = str(er["relation_type"] or "").lower()
            dom = str(er["domain_id"] or "").lower()
            entry = {
                "topic_id": oid,
                "label_fr": str(er["label_fr"]),
                "label_es": str(er["label_es"]),
                "label_el": str(er["label_el"]),
                "label_en": str(er["label_en"]),
                "domain_id": dom,
                "color_hex": str(er["color_hex"]),
                "relation_type": str(er["relation_type"] or "co-occurrence"),
                "rationale_fr": str(er["rationale_fr"] or ""),
                "shared_verse_count": int(er["shared_verses"]),
            }
            if any(k in rtype for k in ("oppos", "tension", "contrast", "paradox")):
                anatomy["tensions"].append(entry)
            elif any(k in rtype for k in ("pratiq", "ethiq", "implic", "discipl", "acte")):
                anatomy["practices"].append(entry)
            elif any(k in rtype for k in ("accompli", "synthes", "promess", "esper", "final", "consequ")):
                anatomy["fulfillments"].append(entry)
            elif any(k in rtype for k in ("fonde", "caus", "sourc", "prerequis", "orig")) or dom in ("alliance", "creation", "loi"):
                anatomy["foundations"].append(entry)
            else:
                # Répartit proprement les co-occurrences non typées sans doublon
                if len(anatomy["foundations"]) < 4:
                    anatomy["foundations"].append(entry)
                elif len(anatomy["practices"]) < 4:
                    anatomy["practices"].append(entry)
                else:
                    anatomy["fulfillments"].append(entry)

        # Oppositions vectorielles précalculées (cross_context_links)
        axis_map = {a.axis_key: a.label_fr for a in POLAR_AXES}
        try:
            for lr in conn.execute(
                """
                SELECT cc.dst_id, cc.raw_sim, cc.pure_sim, cc.polarity, cc.axis_key,
                       t.label_fr, t.label_es, t.label_el, t.label_en, t.domain_id, md.color_hex
                FROM cross_context_links cc
                JOIN topics t ON t.topic_id = CAST(cc.dst_id AS INTEGER)
                JOIN macro_domains md ON md.domain_id = t.domain_id
                WHERE cc.src_type = 'topic' AND cc.src_id = ? AND cc.dst_type = 'topic' AND cc.relation_kind = 'opposition'
                ORDER BY cc.rank ASC
                LIMIT 5
                """,
                [str(int(topic_id))],
            ):
                oid = int(lr["dst_id"])
                if oid not in seen_anat_ids:
                    seen_anat_ids.add(oid)
                    anatomy["tensions"].append({
                        "topic_id": oid,
                        "label_fr": str(lr["label_fr"]),
                        "label_es": str(lr["label_es"]),
                        "label_el": str(lr["label_el"]),
                        "label_en": str(lr["label_en"]),
                        "domain_id": str(lr["domain_id"]),
                        "color_hex": str(lr["color_hex"]),
                        "relation_type": "opposition vectorielle",
                        "rationale_fr": f"Tension sur l'axe « {axis_map.get(str(lr['axis_key']), str(lr['axis_key']))} » (polarité {round(float(lr['polarity']), 2)})",
                        "axis_key": str(lr["axis_key"]),
                        "polarity": round(float(lr["polarity"]), 4),
                        "shared_verse_count": 0,
                    })
        except sqlite3.OperationalError:
            pass

        for k_an in anatomy:
            anatomy[k_an] = anatomy[k_an][:6]

        # 2. Versets filtrés du concept -> groupement chrono-géographique + noyau invariant vs situé
        fv_sql, fv_params = _filtered_verse_sql(flt)
        cand_rows = conn.execute(
            f"""
            WITH fv AS ({fv_sql})
            SELECT v.verse_id, v.book_id, v.chapter, v.verse, v.usfm_ref, v.osis_ref, vt.weight
            FROM fv
            JOIN verse_topics vt ON vt.verse_id = fv.verse_id AND vt.topic_id = ?
            JOIN verses v ON v.verse_id = fv.verse_id
            ORDER BY vt.weight DESC, v.book_id ASC, v.chapter ASC, v.verse ASC
            LIMIT 360
            """,
            [*fv_params, int(topic_id)],
        ).fetchall()

        cand_vids = [int(r["verse_id"]) for r in cand_rows]
        ctx_load_map: dict[int, float] = {}
        if cand_vids:
            vph = ",".join("?" for _ in cand_vids)
            try:
                for vid_r, lu8 in conn.execute(
                    f"SELECT verse_id, ctx_load_u8 FROM verse_umap_pure WHERE verse_id IN ({vph})",
                    cand_vids,
                ):
                    ctx_load_map[int(vid_r)] = round(100.0 * int(lu8) / 255.0, 1)
            except sqlite3.OperationalError:
                pass

        # Regroupe par contexte historique (context_id)
        groups: dict[int, dict[str, Any]] = {}
        ctx_by_bc: dict[tuple[int, int], dict[str, Any]] = {}
        row_ctx_id: dict[int, int] = {}
        for r in cand_rows:
            vid = int(r["verse_id"])
            bc = (int(r["book_id"]), int(r["chapter"]))
            if bc not in ctx_by_bc:
                ctx_by_bc[bc] = self._get_hist_ctx_row(conn, bc[0], bc[1])
            hctx = ctx_by_bc[bc]
            cid = int(hctx["context_id"])
            row_ctx_id[vid] = cid
            g = groups.get(cid)
            if g is None:
                groups[cid] = {
                    "context": hctx,
                    "rows": [r],
                    "total_weight": int(r["weight"]),
                }
            else:
                g["rows"].append(r)
                g["total_weight"] += int(r["weight"])

        ordered_groups = sorted(
            groups.values(),
            key=lambda g: (int(g["context"]["date_start"]), int(g["context"]["date_end"]), int(g["context"]["book_id"])),
        )
        # Compacte à 14 étapes max si très nombreux contextes (garde chronologie & diversité régionale)
        if len(ordered_groups) > 14:
            # Préserve premier, dernier, et plus riches étapes intermédiaires
            head = ordered_groups[0]
            tail = ordered_groups[-1]
            mids = sorted(ordered_groups[1:-1], key=lambda g: g["total_weight"], reverse=True)[:12]
            mids.sort(key=lambda g: (int(g["context"]["date_start"]), int(g["context"]["book_id"])))
            ordered_groups = [head, *mids, tail]

        def _stage_role(era_slug: str, idx: int, total: int) -> str:
            if idx == 0:
                return f"Racine originelle du concept dans l'horizon {ERAS_BY_SLUG[era_slug].label_fr if era_slug in ERAS_BY_SLUG else era_slug}."
            if idx == total - 1:
                return f"Réappropriation et élargissement tardif / contemporain ({ERAS_BY_SLUG[era_slug].label_fr if era_slug in ERAS_BY_SLUG else era_slug})."
            if era_slug in ("babylonian_exile", "persian_postexilic"):
                return "Crise exilique et purification intérieure face à la perte du Temple."
            if era_slug in ("hellenistic_second_temple", "archaic_classical_greece", "axial_asia"):
                return "Dialogue sapientiel et philosophique confrontant le concept à l'universalisme rationnel."
            if era_slug == "apostolic_1st_century":
                return "Accomplissement kérygmatique et intériorisation fraternelle dans les premières assemblées."
            return f"Développement et mise à l'épreuve historique ({ERAS_BY_SLUG[era_slug].label_fr if era_slug in ERAS_BY_SLUG else era_slug})."

        sample_rows_to_hydrate: list[sqlite3.Row] = []
        stage_sample_ids: list[list[int]] = []
        for g in ordered_groups:
            top_r = g["rows"][:2]
            stage_sample_ids.append([int(x["verse_id"]) for x in top_r])
            sample_rows_to_hydrate.extend(top_r)

        # Sélection Noyau Invariant vs Versets Situés
        scored_cand = [
            (r, ctx_load_map.get(int(r["verse_id"]), 35.0), int(r["weight"]))
            for r in cand_rows
        ]
        inv_sorted = sorted(scored_cand, key=lambda x: (x[1] - x[2] * 1.2, x[1]))
        sit_sorted = sorted(scored_cand, key=lambda x: (x[1] + x[2] * 0.8, x[1]), reverse=True)
        inv_rows = [x[0] for x in inv_sorted[:5]]
        inv_vid_set = {int(x["verse_id"]) for x in inv_rows}
        sit_rows = [x[0] for x in sit_sorted if int(x[0]["verse_id"]) not in inv_vid_set][:5]

        all_to_hydrate_map: dict[int, sqlite3.Row] = {}
        for r in [*sample_rows_to_hydrate, *inv_rows, *sit_rows]:
            all_to_hydrate_map[int(r["verse_id"])] = r
        hydrated_list = self._hydrate_verses(conn, list(all_to_hydrate_map.values()), langs)
        self._attach_context_and_2026(conn, hydrated_list, modern_profile=modern_profile)
        hydrated_by_vid = {int(v["verse_id"]): v for v in hydrated_list}

        stages: list[dict[str, Any]] = []
        total_st = len(ordered_groups)
        for idx, g in enumerate(ordered_groups):
            hc = g["context"]
            stages.append({
                "stage_order": idx + 1,
                "context_id": hc["context_id"],
                "era_slug": hc["era_slug"],
                "era_label_fr": hc["era_label_fr"],
                "era_color": hc["era_color"],
                "date_start": hc["date_start"],
                "date_end": hc["date_end"],
                "region_slug": hc["region_slug"],
                "region_label_fr": hc["region_label_fr"],
                "place_label_fr": hc["place_label_fr"],
                "latitude": hc["latitude"],
                "longitude": hc["longitude"],
                "political_regime_fr": hc["political_regime_fr"],
                "historical_crisis_fr": hc["historical_crisis_fr"],
                "wiki_title_fr": hc["wiki_title_fr"],
                "wiki_url_fr": hc["wiki_url_fr"],
                "wiki_extract_fr": hc["wiki_extract_fr"],
                "license_note": hc["license_note"],
                "verse_count": len(g["rows"]),
                "role_in_story_fr": _stage_role(str(hc["era_slug"]), idx, total_st),
                "sample_verses": [hydrated_by_vid[vid] for vid in stage_sample_ids[idx] if vid in hydrated_by_vid],
            })

        # Profil sur les 12 axes polaires
        polar_profile: list[dict[str, Any]] = []
        try:
            prow = conn.execute(
                "SELECT ctx_load, vec_pure_q8 FROM concept_embeddings_pure WHERE entity_type = 'topic' AND entity_id = ?",
                [str(int(topic_id))],
            ).fetchone()
            if prow and bytes(prow["vec_pure_q8"]):
                pb = bytes(prow["vec_pure_q8"])
                pv = struct.unpack(f"{len(pb)}b", pb)
                pn = math.sqrt(sum(x * x for x in pv)) or 1.0
                pu = [x / pn for x in pv]
                for ax in self._get_polar_axes_store(conn):
                    sc = sum(pu[i] * ax["u256"][i] for i in range(min(len(pu), len(ax["u256"]))))
                    polar_profile.append({
                        "axis_key": ax["axis_key"],
                        "label_fr": ax["label_fr"],
                        "pole_neg_fr": ax["pole_neg_fr"],
                        "pole_pos_fr": ax["pole_pos_fr"],
                        "score": round(sc, 4),
                    })
                polar_profile.sort(key=lambda x: abs(x["score"]), reverse=True)
        except sqlite3.OperationalError:
            pass

        return {
            "topic": dict(trow),
            "total_filtered_verses": len(cand_rows),
            "modern_profile": modern_profile,
            "anatomy": anatomy,
            "stages": stages,
            "invariant_verses": [hydrated_by_vid[int(r["verse_id"])] for r in inv_rows if int(r["verse_id"]) in hydrated_by_vid],
            "situated_verses": [
                {
                    **hydrated_by_vid[int(r["verse_id"])],
                    "historical_context": ctx_by_bc[(int(r["book_id"]), int(r["chapter"]))],
                }
                for r in sit_rows
                if int(r["verse_id"]) in hydrated_by_vid
            ],
            "polar_profile": polar_profile[:8],
        }

    def get_cooccurrence(
        self,
        topic_a: int,
        topic_b: int,
        flt: FilterSpec,
        langs: list[str],
        limit: int = 40,
        offset: int = 0,
    ) -> dict[str, Any] | None:
        """Retourne l'intersection exacte entre deux thèmes dans le périmètre filtré."""
        conn = self._conn()
        ta = conn.execute("SELECT * FROM topics WHERE topic_id = ?", [topic_a]).fetchone()
        tb = conn.execute("SELECT * FROM topics WHERE topic_id = ?", [topic_b]).fetchone()
        if ta is None or tb is None:
            return None

        fv_sql, fv_params = _filtered_verse_sql(flt)
        total_f = conn.execute(f"SELECT COUNT(*) FROM ({fv_sql})", fv_params).fetchone()[0]
        cnt_a = conn.execute(
            f"WITH fv AS ({fv_sql}) SELECT COUNT(*) FROM fv JOIN verse_topics vt ON vt.verse_id=fv.verse_id AND vt.topic_id=?",
            [*fv_params, topic_a],
        ).fetchone()[0]
        cnt_b = conn.execute(
            f"WITH fv AS ({fv_sql}) SELECT COUNT(*) FROM fv JOIN verse_topics vt ON vt.verse_id=fv.verse_id AND vt.topic_id=?",
            [*fv_params, topic_b],
        ).fetchone()[0]

        shared_cnt = conn.execute(
            f"""
            WITH fv AS ({fv_sql})
            SELECT COUNT(*)
            FROM fv
            JOIN verse_topics va ON va.verse_id = fv.verse_id AND va.topic_id = ?
            JOIN verse_topics vb ON vb.verse_id = fv.verse_id AND vb.topic_id = ?
            """,
            [*fv_params, topic_a, topic_b],
        ).fetchone()[0]

        verse_rows = conn.execute(
            f"""
            WITH fv AS ({fv_sql})
            SELECT v.verse_id, v.book_id, v.chapter, v.verse, v.usfm_ref, v.osis_ref,
                   (va.weight + vb.weight) AS combined_weight
            FROM fv
            JOIN verse_topics va ON va.verse_id = fv.verse_id AND va.topic_id = ?
            JOIN verse_topics vb ON vb.verse_id = fv.verse_id AND vb.topic_id = ?
            JOIN verses v ON v.verse_id = fv.verse_id
            ORDER BY combined_weight DESC, v.verse_id ASC
            LIMIT ? OFFSET ?
            """,
            [*fv_params, topic_a, topic_b, max(1, min(100, int(limit))), max(0, int(offset))],
        ).fetchall()

        book_dist = [
            dict(r)
            for r in conn.execute(
                f"""
                WITH fv AS ({fv_sql})
                SELECT b.book_id, b.usfm_code, b.name_fr, b.name_es, b.name_el, b.name_en,
                       COUNT(*) AS shared_count
                FROM fv
                JOIN verse_topics va ON va.verse_id = fv.verse_id AND va.topic_id = ?
                JOIN verse_topics vb ON vb.verse_id = fv.verse_id AND vb.topic_id = ?
                JOIN verses v ON v.verse_id = fv.verse_id
                JOIN books b ON b.book_id = v.book_id
                GROUP BY b.book_id
                ORDER BY b.book_id ASC
                """,
                [*fv_params, topic_a, topic_b],
            ).fetchall()
        ]

        edge_row = conn.execute(
            "SELECT relation_type, rationale_fr FROM topic_edges_global WHERE topic_a = ? AND topic_b = ?",
            [min(int(topic_a), int(topic_b)), max(int(topic_a), int(topic_b))],
        ).fetchone()
        relation_type = str(edge_row["relation_type"]) if edge_row else ""
        rationale_fr = str(edge_row["rationale_fr"]) if edge_row else ""

        denom = cnt_a + cnt_b - shared_cnt
        jaccard = (shared_cnt / denom) if denom > 0 else 0.0
        pmi = math.log((shared_cnt * max(1, total_f)) / max(1, cnt_a * cnt_b)) if shared_cnt > 0 else 0.0

        return {
            "topic_a": dict(ta),
            "topic_b": dict(tb),
            "count_a": cnt_a,
            "count_b": cnt_b,
            "shared_count": shared_cnt,
            "jaccard": round(jaccard, 4),
            "pmi": round(pmi, 4),
            "relation_type": relation_type,
            "rationale_fr": rationale_fr,
            "book_distribution": book_dist,
            "verses": self._hydrate_verses(conn, verse_rows, langs),
        }

    def get_bible_map(self, flt: FilterSpec, topic_ids: list[int]) -> dict[str, Any]:
        """Produit la cartographie canonique des 66 livres, matrice thermique et arcs inter-livres."""
        conn = self._conn()
        pinned = [int(tid) for tid in topic_ids[:3] if tid]
        fv_sql, fv_params = _filtered_verse_sql(flt)

        # Comptage de versets actifs par livre
        active_by_book: dict[int, int] = {
            int(r["book_id"]): int(r["cnt"])
            for r in conn.execute(
                f"""
                WITH fv AS ({fv_sql})
                SELECT v.book_id, COUNT(*) AS cnt
                FROM fv
                JOIN verses v ON v.verse_id = fv.verse_id
                GROUP BY v.book_id
                """,
                fv_params,
            ).fetchall()
        }

        # Détails des sujets épinglés + répartition par livre
        pinned_topics: list[dict[str, Any]] = []
        pinned_book_counts: dict[int, dict[int, int]] = {}
        overlap_by_book: dict[int, int] = {}

        if pinned:
            ph = ",".join("?" for _ in pinned)
            pinned_topics = [
                dict(r)
                for r in conn.execute(
                    f"""
                    SELECT t.*, md.color_hex
                    FROM topics t
                    JOIN macro_domains md ON md.domain_id = t.domain_id
                    WHERE t.topic_id IN ({ph})
                    """,
                    pinned,
                ).fetchall()
            ]
            # Préserve l'ordre demandé
            order_map = {tid: idx for idx, tid in enumerate(pinned)}
            pinned_topics.sort(key=lambda d: order_map.get(d["topic_id"], 99))

            for tid in pinned:
                pinned_book_counts[tid] = {
                    int(r["book_id"]): int(r["cnt"])
                    for r in conn.execute(
                        f"""
                        WITH fv AS ({fv_sql})
                        SELECT v.book_id, COUNT(*) AS cnt
                        FROM fv
                        JOIN verse_topics vt ON vt.verse_id = fv.verse_id AND vt.topic_id = ?
                        JOIN verses v ON v.verse_id = fv.verse_id
                        GROUP BY v.book_id
                        """,
                        [*fv_params, tid],
                    ).fetchall()
                }

            if len(pinned) >= 2:
                # Versets où au moins 2 des sujets épinglés s'appliquent simultanément
                for r in conn.execute(
                    f"""
                    WITH fv AS ({fv_sql})
                    SELECT v.book_id, COUNT(*) AS overlap_cnt
                    FROM (
                        SELECT fv.verse_id
                        FROM fv
                        JOIN verse_topics vt ON vt.verse_id = fv.verse_id
                        WHERE vt.topic_id IN ({ph})
                        GROUP BY fv.verse_id
                        HAVING COUNT(DISTINCT vt.topic_id) >= 2
                    ) ov
                    JOIN verses v ON v.verse_id = ov.verse_id
                    GROUP BY v.book_id
                    """,
                    [*fv_params, *pinned],
                ).fetchall():
                    overlap_by_book[int(r["book_id"])] = int(r["overlap_cnt"])

        trad_bids = self._tradition_book_ids(conn, flt.tradition)
        all_books_rows = conn.execute("SELECT * FROM books ORDER BY book_id ASC").fetchall()
        books_rows = [
            b for b in all_books_rows if trad_bids is None or int(b["book_id"]) in trad_bids
        ]
        target_book_ids = [int(b["book_id"]) for b in books_rows]
        books_summary: list[dict[str, Any]] = []
        for b in books_rows:
            bid = int(b["book_id"])
            books_summary.append({
                "book_id": bid,
                "testament": b["testament"],
                "category_key": b["category_key"],
                "usfm_code": b["usfm_code"],
                "chapter_count": b["chapter_count"],
                "total_verses": b["verse_count"],
                "active_verses": active_by_book.get(bid, 0),
                "pinned_counts": {str(tid): pinned_book_counts[tid].get(bid, 0) for tid in pinned},
                "overlap_verses": overlap_by_book.get(bid, 0),
            })

        # Matrice thermique : Top 16 sujets dans le périmètre × livres actifs
        dom_where = "WHERE t.domain_id = ?" if flt.domain_id else ""
        dom_params = [flt.domain_id] if flt.domain_id else []
        top_matrix_topics = [
            dict(r)
            for r in conn.execute(
                f"""
                WITH fv AS ({fv_sql})
                SELECT t.topic_id, t.topic_key, t.domain_id, md.color_hex,
                       t.label_fr, t.label_es, t.label_el, t.label_en,
                       COUNT(*) AS cnt
                FROM fv
                JOIN verse_topics vt ON vt.verse_id = fv.verse_id
                JOIN topics t ON t.topic_id = vt.topic_id
                JOIN macro_domains md ON md.domain_id = t.domain_id
                {dom_where}
                GROUP BY t.topic_id
                ORDER BY cnt DESC, SUM(vt.weight) DESC
                LIMIT 16
                """,
                [*fv_params, *dom_params],
            ).fetchall()
        ]

        matrix_values: list[list[int]] = []
        if top_matrix_topics:
            m_ids = [t["topic_id"] for t in top_matrix_topics]
            mph = ",".join("?" for _ in m_ids)
            raw_cells: dict[tuple[int, int], int] = {}
            for r in conn.execute(
                f"""
                WITH fv AS ({fv_sql})
                SELECT vt.topic_id, v.book_id, COUNT(*) AS cnt
                FROM fv
                JOIN verse_topics vt ON vt.verse_id = fv.verse_id
                JOIN verses v ON v.verse_id = fv.verse_id
                WHERE vt.topic_id IN ({mph})
                GROUP BY vt.topic_id, v.book_id
                """,
                [*fv_params, *m_ids],
            ).fetchall():
                raw_cells[(int(r["topic_id"]), int(r["book_id"]))] = int(r["cnt"])
            for tid in m_ids:
                matrix_values.append([raw_cells.get((tid, bid), 0) for bid in target_book_ids])

        # Arcs inter-livres : calculés soit sur les sujets épinglés, soit sur le Top 16 actif
        arc_topic_ids = pinned if pinned else [t["topic_id"] for t in top_matrix_topics]
        cross_book_arcs: list[dict[str, Any]] = []
        if arc_topic_ids:
            aph = ",".join("?" for _ in arc_topic_ids)
            book_topic_presence: dict[int, set[int]] = {bid: set() for bid in target_book_ids}
            for r in conn.execute(
                f"""
                WITH fv AS ({fv_sql})
                SELECT v.book_id, vt.topic_id, COUNT(*) AS cnt
                FROM fv
                JOIN verse_topics vt ON vt.verse_id = fv.verse_id
                JOIN verses v ON v.verse_id = fv.verse_id
                WHERE vt.topic_id IN ({aph})
                GROUP BY v.book_id, vt.topic_id
                HAVING cnt >= 1
                """,
                [*fv_params, *arc_topic_ids],
            ).fetchall():
                bid = int(r["book_id"])
                if bid in book_topic_presence:
                    book_topic_presence[bid].add(int(r["topic_id"]))

            # Privilégie les ponts entre livres distincts (notamment AT <-> NT ou inter-ensembles)
            topic_lookup = {
                t["topic_id"]: t for t in (pinned_topics if pinned else top_matrix_topics)
            }
            active_books = [bid for bid in target_book_ids if len(book_topic_presence[bid]) > 0]
            candidates: list[tuple[float, int, int, list[int]]] = []
            for i, b1 in enumerate(active_books):
                s1 = book_topic_presence[b1]
                for b2 in active_books[i + 1:]:
                    shared_t = s1 & book_topic_presence[b2]
                    if not shared_t:
                        continue
                    is_cross_testament = (b1 <= 39 < b2)
                    score = len(shared_t) * (1.6 if is_cross_testament else 1.0)
                    candidates.append((score, b1, b2, sorted(shared_t)))
            candidates.sort(key=lambda x: x[0], reverse=True)
            for _, b1, b2, shared_t in candidates[:28]:
                cross_book_arcs.append({
                    "book_a": b1,
                    "book_b": b2,
                    "cross_testament": (b1 <= 39 < b2),
                    "shared_topic_count": len(shared_t),
                    "shared_topics": [
                        {
                            "topic_id": tid,
                            "label_fr": topic_lookup[tid]["label_fr"],
                            "label_es": topic_lookup[tid]["label_es"],
                            "label_el": topic_lookup[tid]["label_el"],
                            "label_en": topic_lookup[tid]["label_en"],
                            "color_hex": topic_lookup[tid]["color_hex"],
                        }
                        for tid in shared_t[:4]
                        if tid in topic_lookup
                    ],
                })

        return {
            "books": books_summary,
            "pinned_topics": pinned_topics,
            "heatmap": {
                "topics": top_matrix_topics,
                "matrix": matrix_values,
            },
            "cross_book_arcs": cross_book_arcs,
        }

    def _attach_divergences(self, conn: sqlite3.Connection, verses_list: list[dict[str, Any]]) -> None:
        """Enrichit une liste de versets avec leurs fiches de divergence et CharIntervals langextract."""
        if not verses_list:
            return
        vids = [int(v["verse_id"]) for v in verses_list]
        ph = ",".join("?" for _ in vids)
        div_map: dict[int, list[dict[str, Any]]] = defaultdict(list)
        spans_map: dict[int, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
        try:
            for r in conn.execute(
                f"""
                SELECT divergence_id, verse_id, usfm_ref, category, severity, source_lang,
                       source_term, source_gloss, title_fr, analysis_fr, related_usfm, prism_tags, source
                FROM translation_divergences
                WHERE verse_id IN ({ph})
                ORDER BY CASE severity WHEN 'major' THEN 0 WHEN 'notable' THEN 1 ELSE 2 END, divergence_id ASC
                """,
                vids,
            ):
                div_map[int(r["verse_id"])].append(dict(r))

            for r in conn.execute(
                f"""
                SELECT divergence_id, verse_id, lang_code, extraction_class, extraction_text,
                       start_pos, end_pos, alignment_status, note_fr
                FROM langextract_spans
                WHERE verse_id IN ({ph})
                ORDER BY lang_code ASC, start_pos ASC
                """,
                vids,
            ):
                spans_map[int(r["verse_id"])][str(r["lang_code"])].append({
                    "divergence_id": int(r["divergence_id"]),
                    "extraction_class": str(r["extraction_class"]),
                    "text": str(r["extraction_text"]),
                    "start_pos": int(r["start_pos"]),
                    "end_pos": int(r["end_pos"]),
                    "alignment_status": str(r["alignment_status"]),
                    "note_fr": str(r["note_fr"]),
                })
        except sqlite3.OperationalError:
            pass

        for v in verses_list:
            vid = int(v["verse_id"])
            v["divergences"] = div_map.get(vid, [])
            v["lx_spans_by_lang"] = {lc: list(items) for lc, items in spans_map.get(vid, {}).items()}

    def _apply_prism_to_verses(
        self,
        conn: sqlite3.Connection,
        verses_list: list[dict[str, Any]],
        prism: PrismSpec,
    ) -> None:
        """Calcule les pôles et intervalles CharInterval d'un prisme sur chaque verset affiché."""
        if not verses_list:
            return
        vids = [int(v["verse_id"]) for v in verses_list]
        vph = ",".join("?" for _ in vids)

        topic_a_vids: set[int] = set()
        topic_b_vids: set[int] = set()
        if prism.topic_keys:
            kph = ",".join("?" for _ in prism.topic_keys)
            topic_a_vids = {
                int(r[0])
                for r in conn.execute(
                    f"SELECT DISTINCT vt.verse_id FROM verse_topics vt "
                    f"JOIN topics t ON t.topic_id = vt.topic_id "
                    f"WHERE vt.verse_id IN ({vph}) AND t.topic_key IN ({kph})",
                    [*vids, *prism.topic_keys],
                )
            }
        if prism.secondary_topic_keys:
            kph2 = ",".join("?" for _ in prism.secondary_topic_keys)
            topic_b_vids = {
                int(r[0])
                for r in conn.execute(
                    f"SELECT DISTINCT vt.verse_id FROM verse_topics vt "
                    f"JOIN topics t ON t.topic_id = vt.topic_id "
                    f"WHERE vt.verse_id IN ({vph}) AND t.topic_key IN ({kph2})",
                    [*vids, *prism.secondary_topic_keys],
                )
            }

        for v in verses_list:
            vid = int(v["verse_id"])
            spans_by_lang: dict[str, list[dict[str, Any]]] = {}
            poles: set[str] = set()
            if vid in topic_a_vids:
                poles.add("a")
            if vid in topic_b_vids:
                poles.add("b")

            if prism.use_divergences:
                lx_spans = v.get("lx_spans_by_lang") or {}
                if v.get("divergences"):
                    poles.add("a")
                for lc, items in lx_spans.items():
                    if lc not in v["texts"]:
                        continue
                    spans_by_lang[lc] = [
                        {
                            "start_pos": sp["start_pos"],
                            "end_pos": sp["end_pos"],
                            "text": sp["text"],
                            "pole": "a",
                            "label": sp["extraction_class"],
                            "note_fr": sp["note_fr"],
                            "color_hex": prism.color_hex,
                        }
                        for sp in items
                    ]
                    if items:
                        poles.add("a")
            else:
                for lc, txt in v["texts"].items():
                    found = find_prism_char_intervals(txt, lc, prism)
                    if found:
                        spans_by_lang[lc] = found
                        for item in found:
                            poles.add(str(item["pole"]))

            v["prism"] = {
                "matched": bool(poles),
                "poles": sorted(poles),
                "spans": spans_by_lang,
            }

    def get_passage(
        self,
        flt: FilterSpec,
        langs: list[str],
        book_id: int | None = None,
        chapter: int | None = None,
        limit: int = 80,
        offset: int = 0,
        prism_id: str | None = None,
        custom_prism: str = "",
        modern_profile: str = "",
        alpha: float = 0.0,
    ) -> dict[str, Any]:
        """Retourne les versets parallèles annotés pour un chapitre ou un filtre personnage/prisme."""
        conn = self._conn()
        limit = max(1, min(180, int(limit)))
        offset = max(0, int(offset))

        effective_book = book_id if book_id is not None else flt.book_id
        effective_chapter = chapter

        # Si aucun filtre personnage/testament spécifique et aucun livre, ouvre le livre par défaut de la tradition ou Genèse 1
        if effective_book is None and not flt.persona_id:
            if flt.tradition not in ("", "all"):
                try:
                    trow = conn.execute(
                        "SELECT default_book_id FROM traditions WHERE tradition_id = ?",
                        [flt.tradition],
                    ).fetchone()
                    effective_book = int(trow[0]) if trow else 1
                except sqlite3.OperationalError:
                    effective_book = 1
            else:
                effective_book = 40 if flt.testament == "NT" else 1
            effective_chapter = effective_chapter or 1

        if effective_book is not None and effective_chapter is None and not flt.persona_id:
            effective_chapter = 1

        eff_flt = FilterSpec(
            testament=flt.testament,
            category=flt.category,
            book_id=effective_book,
            persona_id=flt.persona_id,
            persona_scope=flt.persona_scope,
            domain_id=flt.domain_id,
            tradition=flt.tradition,
        )
        fv_sql, fv_params = _filtered_verse_sql(eff_flt)
        ch_where = "WHERE v.chapter = ?" if effective_chapter is not None else ""
        ch_params = [int(effective_chapter)] if effective_chapter is not None else []

        total = conn.execute(
            f"""
            WITH fv AS ({fv_sql})
            SELECT COUNT(*)
            FROM fv
            JOIN verses v ON v.verse_id = fv.verse_id
            {ch_where}
            """,
            [*fv_params, *ch_params],
        ).fetchone()[0]

        verse_rows = conn.execute(
            f"""
            WITH fv AS ({fv_sql})
            SELECT v.verse_id, v.book_id, v.chapter, v.verse, v.usfm_ref, v.osis_ref
            FROM fv
            JOIN verses v ON v.verse_id = fv.verse_id
            {ch_where}
            ORDER BY v.verse_id ASC
            LIMIT ? OFFSET ?
            """,
            [*fv_params, *ch_params, limit, offset],
        ).fetchall()

        hydrated = self._hydrate_verses(conn, verse_rows, langs)
        self._attach_divergences(conn, hydrated)

        hist_ctx: dict[str, Any] | None = None
        if effective_book is not None:
            hist_ctx = self._get_hist_ctx_row(conn, int(effective_book), int(effective_chapter or 1))
        self._attach_context_and_2026(
            conn,
            hydrated,
            modern_profile=modern_profile.strip(),
            hist_ctx_override=hist_ctx,
        )

        prism = get_prism(prism_id, custom_prism)
        if prism is not None:
            self._apply_prism_to_verses(conn, hydrated, prism)

        mp_spec = MODERN_PROFILES_BY_ID.get(modern_profile.strip())
        mp_dict = (
            {
                "profile_id": mp_spec.profile_id,
                "flag_emoji": mp_spec.flag_emoji,
                "label_fr": mp_spec.label_fr,
                "label_es": mp_spec.label_es,
                "label_el": mp_spec.label_el,
                "label_en": mp_spec.label_en,
                "society_summary_fr": mp_spec.society_summary_fr,
                "key_tensions_fr": mp_spec.key_tensions_fr,
            }
            if mp_spec is not None
            else None
        )

        chapter_parables: list[dict[str, Any]] = []
        if effective_book is not None and effective_chapter is not None:
            for hit in find_parables_in_chapter(int(effective_book), int(effective_chapter)):
                spec = hit["spec"]
                cat = PARABLE_CATEGORIES_BY_ID[spec.category_id]
                chapter_parables.append({
                    "parable_id": spec.parable_id,
                    "category_id": spec.category_id,
                    "emoji": cat.emoji,
                    "color_hex": cat.color_hex,
                    "title_fr": spec.title_fr,
                    "title_es": spec.title_es,
                    "title_el": spec.title_el,
                    "title_en": spec.title_en,
                    "usfm_span": spec.usfm_span,
                    "matched_span": str(hit["matched_span"]),
                    "verse_start": int(hit["verse_start"]),
                    "verse_end": int(hit["verse_end"]),
                    "is_parallel": bool(hit["is_parallel"]),
                    "source_term": spec.source_term,
                    "invariant_kernel_fr": spec.invariant_kernel_fr,
                    "reading_2026_fr": resolve_parable_reading_2026(
                        spec, modern_profile.strip() or "fr_2026"
                    ),
                })

        return {
            "book_id": effective_book,
            "chapter": effective_chapter,
            "total": total,
            "prism": prism_to_dict(prism) if prism is not None else None,
            "historical_context": hist_ctx,
            "modern_profile": mp_dict,
            "alpha": round(float(alpha), 3),
            "chapter_parables": chapter_parables,
            "verses": hydrated,
        }

    def _get_parables_analytics_store(self, conn: sqlite3.Connection) -> dict[str, Any]:
        """Prépare en une requête légère les centroïdes 64-D, axes polaires et similarités des 39 paraboles."""
        with self._lock:
            if self._parables_analytics_cache is not None:
                return self._parables_analytics_cache

        def _unit_centroid(blobs: list[bytes]) -> list[float]:
            if not blobs:
                return []
            dim = len(blobs[0])
            if dim <= 0:
                return []
            acc = [0.0] * dim
            for b in blobs:
                if len(b) != dim:
                    continue
                vec = struct.unpack(f"{dim}b", b)
                n = math.sqrt(sum(x * x for x in vec)) or 1.0
                for idx_v, val in enumerate(vec):
                    acc[idx_v] += val / n
            n_acc = math.sqrt(sum(x * x for x in acc)) or 1.0
            return [x / n_acc for x in acc]

        where_parts: list[str] = []
        where_params: list[int] = []
        for p in PARABLES:
            where_parts.append("(v.book_id = ? AND v.chapter = ? AND v.verse BETWEEN ? AND ?)")
            where_params.extend([p.book_id, p.chapter, p.verse_start, p.verse_end])
        where_sql = " OR ".join(where_parts)

        rows: list[Any] = []
        try:
            rows = conn.execute(
                f"""
                SELECT v.verse_id, v.book_id, v.chapter, v.verse,
                       vu.x_q16, vu.y_q16, vu.z_q16, vu.vec_q8,
                       vp.x_pure_q16, vp.y_pure_q16, vp.z_pure_q16, vp.ctx_load_u8, vp.vec_pure_q8
                FROM verses v
                LEFT JOIN verse_umap vu ON vu.verse_id = v.verse_id
                LEFT JOIN verse_umap_pure vp ON vp.verse_id = v.verse_id
                WHERE {where_sql}
                ORDER BY v.verse_id ASC
                """,
                where_params,
            ).fetchall()
        except sqlite3.OperationalError:
            try:
                rows = conn.execute(
                    f"""
                    SELECT v.verse_id, v.book_id, v.chapter, v.verse,
                           vu.x_q16, vu.y_q16, vu.z_q16, vu.vec_q8,
                           NULL, NULL, NULL, NULL, NULL
                    FROM verses v
                    LEFT JOIN verse_umap vu ON vu.verse_id = v.verse_id
                    WHERE {where_sql}
                    ORDER BY v.verse_id ASC
                    """,
                    where_params,
                ).fetchall()
            except sqlite3.OperationalError:
                rows = conn.execute(
                    f"""
                    SELECT v.verse_id, v.book_id, v.chapter, v.verse,
                           NULL, NULL, NULL, NULL,
                           NULL, NULL, NULL, NULL, NULL
                    FROM verses v
                    WHERE {where_sql}
                    ORDER BY v.verse_id ASC
                    """,
                    where_params,
                ).fetchall()

        bucket: dict[str, list[Any]] = {p.parable_id: [] for p in PARABLES}
        by_bc: dict[tuple[int, int], list[Any]] = defaultdict(list)
        for p in PARABLES:
            by_bc[(p.book_id, p.chapter)].append(p)
        for r in rows:
            bid, ch, vs = int(r[1]), int(r[2]), int(r[3])
            for p in by_bc.get((bid, ch), ()):
                if p.verse_start <= vs <= p.verse_end:
                    bucket[p.parable_id].append(r)

        axes_store = self._get_polar_axes_store(conn)
        mod_vecs = self._get_modern_profile_vecs(conn)
        by_id: dict[str, dict[str, Any]] = {}

        for p in PARABLES:
            p_rows = bucket[p.parable_id]
            vids = [int(r[0]) for r in p_rows]
            raw_blobs = [bytes(r[7]) for r in p_rows if r[7] is not None]
            pure_blobs = [bytes(r[12]) for r in p_rows if r[12] is not None]
            raw_u64 = _unit_centroid(raw_blobs)
            pure_u64 = _unit_centroid(pure_blobs) if pure_blobs else list(raw_u64)

            loads = [int(r[11]) for r in p_rows if r[11] is not None]
            ctx_load_pct = round(100.0 * (sum(loads) / len(loads)) / 255.0, 1) if loads else 38.0

            raw_xyz = [(int(r[4]), int(r[5]), int(r[6])) for r in p_rows if r[4] is not None]
            pure_xyz = [(int(r[8]), int(r[9]), int(r[10])) for r in p_rows if r[8] is not None]
            coords_raw = (
                {
                    "x": round(sum(t[0] for t in raw_xyz) / len(raw_xyz) / 32767.0, 5),
                    "y": round(sum(t[1] for t in raw_xyz) / len(raw_xyz) / 32767.0, 5),
                    "z": round(sum(t[2] for t in raw_xyz) / len(raw_xyz) / 32767.0, 5),
                }
                if raw_xyz
                else None
            )
            coords_pure = (
                {
                    "x": round(sum(t[0] for t in pure_xyz) / len(pure_xyz) / 32767.0, 5),
                    "y": round(sum(t[1] for t in pure_xyz) / len(pure_xyz) / 32767.0, 5),
                    "z": round(sum(t[2] for t in pure_xyz) / len(pure_xyz) / 32767.0, 5),
                }
                if pure_xyz
                else (dict(coords_raw) if coords_raw is not None else None)
            )

            polar_profile: list[dict[str, Any]] = []
            for ax in axes_store:
                ax_u64 = ax.get("u64") or []
                if pure_u64 and ax_u64 and len(pure_u64) == len(ax_u64):
                    dot = sum(a * b for a, b in zip(pure_u64, ax_u64))
                else:
                    dot = 0.0
                polar_profile.append({
                    "axis_key": ax["axis_key"],
                    "sort_order": ax["sort_order"],
                    "label_fr": ax["label_fr"],
                    "label_es": ax["label_es"],
                    "label_el": ax["label_el"],
                    "label_en": ax["label_en"],
                    "pole_neg_fr": ax["pole_neg_fr"],
                    "pole_pos_fr": ax["pole_pos_fr"],
                    "score": round(float(dot), 4),
                    "pct": round(max(0.0, min(100.0, 50.0 + 100.0 * dot)), 1),
                })

            resonance_by_profile: dict[str, float] = {}
            for pid_m in MODERN_PROFILES_BY_ID:
                m_u64 = mod_vecs.get(pid_m, ([], []))[1]
                if pure_u64 and m_u64 and len(pure_u64) == len(m_u64):
                    dot = sum(a * b for a, b in zip(pure_u64, m_u64))
                    resonance_by_profile[pid_m] = round(max(25.0, min(99.0, 58.0 + 55.0 * dot)), 1)
                elif pid_m == "neutral_2026":
                    resonance_by_profile[pid_m] = round(max(25.0, min(99.0, 92.0 - ctx_load_pct * 0.4)), 1)
                else:
                    resonance_by_profile[pid_m] = 62.0

            by_id[p.parable_id] = {
                "verse_ids": vids,
                "verse_count": len(vids),
                "raw_u64": raw_u64,
                "pure_u64": pure_u64,
                "ctx_load_pct": ctx_load_pct,
                "coords_raw": coords_raw,
                "coords_pure": coords_pure,
                "polar_profile": polar_profile,
                "resonance_by_profile": resonance_by_profile,
                "similar_parables": [],
            }

        # Matrice 39 x 39 -> Top 5 paraboles sœurs par parabole
        for p in PARABLES:
            p_ent = by_id[p.parable_id]
            p_raw = p_ent["raw_u64"]
            p_pure = p_ent["pure_u64"]
            candidates: list[tuple[float, dict[str, Any]]] = []
            for other in PARABLES:
                if other.parable_id == p.parable_id:
                    continue
                o_ent = by_id[other.parable_id]
                o_raw = o_ent["raw_u64"]
                o_pure = o_ent["pure_u64"]
                raw_sim = (
                    sum(a * b for a, b in zip(p_raw, o_raw))
                    if (p_raw and o_raw and len(p_raw) == len(o_raw))
                    else (0.12 if other.category_id == p.category_id else 0.0)
                )
                pure_sim = (
                    sum(a * b for a, b in zip(p_pure, o_pure))
                    if (p_pure and o_pure and len(p_pure) == len(o_pure))
                    else raw_sim
                )
                context_gain = pure_sim - raw_sim
                rank_score = pure_sim + (0.04 if other.book_id != p.book_id else 0.0) + (
                    0.02 if other.category_id == p.category_id and not (p_pure and o_pure) else 0.0
                )
                o_cat = PARABLE_CATEGORIES_BY_ID[other.category_id]
                candidates.append((
                    rank_score,
                    {
                        "parable_id": other.parable_id,
                        "category_id": other.category_id,
                        "emoji": o_cat.emoji,
                        "color_hex": o_cat.color_hex,
                        "title_fr": other.title_fr,
                        "title_es": other.title_es,
                        "title_el": other.title_el,
                        "title_en": other.title_en,
                        "usfm_span": other.usfm_span,
                        "book_id": other.book_id,
                        "chapter": other.chapter,
                        "raw_sim": round(float(raw_sim), 4),
                        "pure_sim": round(float(pure_sim), 4),
                        "context_gain": round(float(context_gain), 4),
                        "cross_book": other.book_id != p.book_id,
                    },
                ))
            candidates.sort(key=lambda pair: (-pair[0], pair[1]["usfm_span"]))
            p_ent["similar_parables"] = [pair[1] for pair in candidates[:5]]

        store = {"by_id": by_id}
        with self._lock:
            self._parables_analytics_cache = store
        return store

    def get_parables_catalog(
        self,
        flt: FilterSpec,
        category: str = "",
        query: str = "",
        modern_profile: str = "",
    ) -> dict[str, Any]:
        """Retourne le catalogue filtrable des 39 paraboles avec métriques 64-D et aperçu 2026."""
        conn = self._conn()
        store = self._get_parables_analytics_store(conn)
        by_id = store["by_id"]

        eff_profile = modern_profile.strip() if modern_profile.strip() in MODERN_PROFILES_BY_ID else "fr_2026"
        clean_cat = category.strip()
        q_folded = self._fold_query_token(query.strip()) if query.strip() else ""

        allowed_vids: set[int] | None = None
        if flt.has_verse_filter() or flt.tradition not in ("", "all"):
            fv_sql, fv_params = _filtered_verse_sql(flt)
            allowed_vids = {int(r[0]) for r in conn.execute(fv_sql, fv_params)}

        items: list[dict[str, Any]] = []
        cat_counts: Counter[str] = Counter()
        corpus_counts: Counter[str] = Counter()
        loads_acc: list[float] = []

        for spec in PARABLES:
            ent = by_id[spec.parable_id]
            vids = ent["verse_ids"]
            if allowed_vids is not None and not any(vid in allowed_vids for vid in vids):
                continue

            cat_spec = PARABLE_CATEGORIES_BY_ID[spec.category_id]
            cat_counts[spec.category_id] += 1

            if clean_cat and spec.category_id != clean_cat:
                continue

            if q_folded:
                haystack = self._fold_query_token(
                    " ".join([
                        spec.title_fr,
                        spec.title_es,
                        spec.title_el,
                        spec.title_en,
                        spec.usfm_span,
                        spec.source_term,
                        spec.material_image_fr,
                        spec.audience_shock_fr,
                        spec.invariant_kernel_fr,
                        " ".join(" ".join(t) for t in spec.key_metaphors),
                    ])
                )
                if q_folded not in haystack:
                    continue

            if spec.book_id < 40:
                corpus_counts["ot"] += 1
            elif spec.book_id in (40, 41, 42):
                corpus_counts["synoptic"] += 1
            elif spec.book_id == 43:
                corpus_counts["johannine"] += 1
            else:
                corpus_counts["world"] += 1

            loads_acc.append(float(ent["ctx_load_pct"]))
            polar_top = max(
                ent["polar_profile"],
                key=lambda ax: abs(float(ax["score"])),
            ) if ent["polar_profile"] else None

            items.append({
                "parable_id": spec.parable_id,
                "sort_order": spec.sort_order,
                "category_id": spec.category_id,
                "category_label_fr": cat_spec.label_fr,
                "emoji": cat_spec.emoji,
                "color_hex": cat_spec.color_hex,
                "book_id": spec.book_id,
                "chapter": spec.chapter,
                "verse_start": spec.verse_start,
                "verse_end": spec.verse_end,
                "usfm_span": spec.usfm_span,
                "source_term": spec.source_term,
                "title_fr": spec.title_fr,
                "title_es": spec.title_es,
                "title_el": spec.title_el,
                "title_en": spec.title_en,
                "verse_count": ent["verse_count"],
                "ctx_load_pct": ent["ctx_load_pct"],
                "resonance_2026_pct": ent["resonance_by_profile"].get(eff_profile, 62.0),
                "reading_2026": resolve_parable_reading_2026(spec, eff_profile),
                "invariant_kernel_fr": spec.invariant_kernel_fr,
                "dominant_polar_axis": (
                    {
                        "axis_key": polar_top["axis_key"],
                        "label_fr": polar_top["label_fr"],
                        "score": polar_top["score"],
                    }
                    if polar_top is not None
                    else None
                ),
                "top_sisters": ent["similar_parables"][:2],
                "synoptic_parallels": [
                    {"book_id": b, "chapter": c, "usfm_span": u}
                    for b, c, u in spec.synoptic_parallels
                ],
            })

        categories_out = [
            {
                "category_id": cat.category_id,
                "sort_order": cat.sort_order,
                "emoji": cat.emoji,
                "color_hex": cat.color_hex,
                "label_fr": cat.label_fr,
                "label_es": cat.label_es,
                "label_el": cat.label_el,
                "label_en": cat.label_en,
                "summary_fr": cat.summary_fr,
                "count": cat_counts.get(cat.category_id, 0),
            }
            for cat in PARABLE_CATEGORIES
        ]

        return {
            "modern_profile": eff_profile,
            "categories": categories_out,
            "stats": {
                "total_parables": len(PARABLES),
                "filtered_count": len(items),
                "avg_ctx_load_pct": round(sum(loads_acc) / len(loads_acc), 1) if loads_acc else 0.0,
                "by_corpus": {
                    "ot": corpus_counts["ot"],
                    "synoptic": corpus_counts["synoptic"],
                    "johannine": corpus_counts["johannine"],
                    "world": corpus_counts["world"],
                },
            },
            "items": items,
        }

    def get_parable_detail(
        self,
        parable_id: str,
        flt: FilterSpec,
        langs: list[str],
        modern_profile: str = "",
    ) -> dict[str, Any] | None:
        """Retourne l'analyse herméneutique, vectorielle 64-D, polaire et 2026 complète d'une parabole."""
        spec = PARABLES_BY_ID.get(parable_id.strip())
        if spec is None:
            return None

        conn = self._conn()
        store = self._get_parables_analytics_store(conn)
        ent = store["by_id"][spec.parable_id]
        cat = PARABLE_CATEGORIES_BY_ID[spec.category_id]
        eff_profile = modern_profile.strip() if modern_profile.strip() in MODERN_PROFILES_BY_ID else "fr_2026"

        verse_rows = conn.execute(
            """
            SELECT verse_id, book_id, chapter, verse, usfm_ref, osis_ref
            FROM verses
            WHERE book_id = ? AND chapter = ? AND verse BETWEEN ? AND ?
            ORDER BY verse_id ASC
            """,
            [spec.book_id, spec.chapter, spec.verse_start, spec.verse_end],
        ).fetchall()
        hydrated = self._hydrate_verses(conn, verse_rows, langs)
        self._attach_divergences(conn, hydrated)
        hist_ctx = self._get_hist_ctx_row(conn, spec.book_id, spec.chapter)
        self._attach_context_and_2026(
            conn,
            hydrated,
            modern_profile=eff_profile,
            hist_ctx_override=hist_ctx,
        )

        # Échos doctrinaux non-paraboliques dans d'autres livres
        teaching_echoes: list[dict[str, Any]] = []
        vids = [int(r["verse_id"]) for r in verse_rows] or list(ent["verse_ids"])
        dom_topics: list[tuple[int, str, float]] = []
        if vids:
            ph = ",".join("?" for _ in vids)
            try:
                dom_topics = [
                    (int(r[0]), str(r[1]), float(r[2]))
                    for r in conn.execute(
                        f"""
                        SELECT t.topic_id, t.label_fr, SUM(vt.weight) AS tw
                        FROM verse_topics vt
                        JOIN topics t ON t.topic_id = vt.topic_id
                        WHERE vt.verse_id IN ({ph})
                        GROUP BY t.topic_id
                        ORDER BY tw DESC
                        LIMIT 6
                        """,
                        vids,
                    ).fetchall()
                ]
            except sqlite3.OperationalError:
                dom_topics = []

        if dom_topics:
            tids = [t[0] for t in dom_topics]
            t_lbl_by_id = {t[0]: t[1] for t in dom_topics}
            tph = ",".join("?" for _ in tids)
            try:
                cand_rows = conn.execute(
                    f"""
                    SELECT v.verse_id, v.book_id, v.chapter, v.verse, v.usfm_ref,
                           b.name_fr, COUNT(DISTINCT vt.topic_id) AS match_cnt,
                           SUM(vt.weight) AS sum_w,
                           GROUP_CONCAT(DISTINCT vt.topic_id) AS tids_csv
                    FROM verse_topics vt
                    JOIN verses v ON v.verse_id = vt.verse_id
                    JOIN books b ON b.book_id = v.book_id
                    WHERE vt.topic_id IN ({tph})
                      AND NOT (v.book_id = ? AND v.chapter = ?)
                    GROUP BY v.verse_id
                    ORDER BY match_cnt DESC, sum_w DESC, v.verse_id ASC
                    LIMIT 45
                    """,
                    [*tids, spec.book_id, spec.chapter],
                ).fetchall()
            except sqlite3.OperationalError:
                cand_rows = []

            if cand_rows:
                # Privilégier la diversité entre livres (au plus 1 écho par livre en priorité)
                picked: list[Any] = []
                seen_books: set[int] = set()
                for cr in cand_rows:
                    if int(cr["book_id"]) not in seen_books:
                        seen_books.add(int(cr["book_id"]))
                        picked.append(cr)
                        if len(picked) >= 6:
                            break
                if len(picked) < 6:
                    picked_vids = {int(cr["verse_id"]) for cr in picked}
                    for cr in cand_rows:
                        if int(cr["verse_id"]) not in picked_vids:
                            picked.append(cr)
                            if len(picked) >= 6:
                                break

                echo_vids = [int(cr["verse_id"]) for cr in picked]
                eph = ",".join("?" for _ in echo_vids)
                prev_map: dict[int, str] = {}
                for vr in conn.execute(
                    f"SELECT verse_id, lang_code, text FROM verse_texts WHERE verse_id IN ({eph}) AND lang_code IN ('fr', 'en')",
                    echo_vids,
                ):
                    iv = int(vr[0])
                    if str(vr[1]) == "fr" or iv not in prev_map:
                        prev_map[iv] = str(vr[2])[:210]

                for cr in picked:
                    evid = int(cr["verse_id"])
                    csv_ids = [int(x) for x in str(cr["tids_csv"] or "").split(",") if x.isdigit()]
                    teaching_echoes.append({
                        "verse_id": evid,
                        "book_id": int(cr["book_id"]),
                        "chapter": int(cr["chapter"]),
                        "verse": int(cr["verse"]),
                        "usfm_ref": str(cr["usfm_ref"]),
                        "book_name_fr": str(cr["name_fr"]),
                        "shared_topics": [t_lbl_by_id[x] for x in csv_ids if x in t_lbl_by_id],
                        "match_count": int(cr["match_cnt"]),
                        "score": round(float(cr["sum_w"]), 3),
                        "preview_fr": prev_map.get(evid, ""),
                    })

        # Secours vectoriel pur 64-D si verse_topics était clairsemé (ex. textes comparés)
        if len(teaching_echoes) < 3 and ent["pure_u64"]:
            p_vec = ent["pure_u64"]
            used_vids = {e["verse_id"] for e in teaching_echoes}
            try:
                topic_cands: list[tuple[float, int, str]] = []
                for tr in conn.execute(
                    """
                    SELECT ce.entity_id, ce.vec_pure_q8, t.label_fr
                    FROM concept_embeddings_pure ce
                    JOIN topics t ON t.topic_id = CAST(ce.entity_id AS INTEGER)
                    WHERE ce.entity_type = 'topic'
                    """
                ):
                    b64 = bytes(tr[1])
                    if not b64 or len(b64) != len(p_vec):
                        continue
                    v64 = struct.unpack(f"{len(b64)}b", b64)
                    vn = math.sqrt(sum(x * x for x in v64)) or 1.0
                    sim = sum((v64[i] / vn) * p_vec[i] for i in range(len(p_vec)))
                    topic_cands.append((sim, int(tr[0]), str(tr[2])))
                topic_cands.sort(reverse=True)
                top_fallback_tids = [t[1] for t in topic_cands[:4]]
                top_fallback_lbl = {t[1]: t[2] for t in topic_cands[:4]}
                if top_fallback_tids:
                    ftph = ",".join("?" for _ in top_fallback_tids)
                    fb_rows = conn.execute(
                        f"""
                        SELECT v.verse_id, v.book_id, v.chapter, v.verse, v.usfm_ref,
                               b.name_fr, COUNT(DISTINCT vt.topic_id) AS match_cnt,
                               SUM(vt.weight) AS sum_w,
                               GROUP_CONCAT(DISTINCT vt.topic_id) AS tids_csv
                        FROM verse_topics vt
                        JOIN verses v ON v.verse_id = vt.verse_id
                        JOIN books b ON b.book_id = v.book_id
                        WHERE vt.topic_id IN ({ftph})
                          AND NOT (v.book_id = ? AND v.chapter = ?)
                        GROUP BY v.verse_id
                        ORDER BY match_cnt DESC, sum_w DESC, v.verse_id ASC
                        LIMIT 24
                        """,
                        [*top_fallback_tids, spec.book_id, spec.chapter],
                    ).fetchall()
                    fb_picks: list[Any] = []
                    seen_b: set[int] = {e["book_id"] for e in teaching_echoes}
                    for r_fb in fb_rows:
                        evid = int(r_fb["verse_id"])
                        bid_fb = int(r_fb["book_id"])
                        if evid in used_vids or bid_fb in seen_b:
                            continue
                        seen_b.add(bid_fb)
                        used_vids.add(evid)
                        fb_picks.append(r_fb)
                        if len(teaching_echoes) + len(fb_picks) >= 6:
                            break
                    if fb_picks:
                        fb_vids = [int(r["verse_id"]) for r in fb_picks]
                        fbph = ",".join("?" for _ in fb_vids)
                        fb_prev: dict[int, str] = {}
                        for vr in conn.execute(
                            f"SELECT verse_id, lang_code, text FROM verse_texts WHERE verse_id IN ({fbph}) AND lang_code IN ('fr', 'en')",
                            fb_vids,
                        ):
                            iv = int(vr[0])
                            if str(vr[1]) == "fr" or iv not in fb_prev:
                                fb_prev[iv] = str(vr[2])[:210]
                        for r_fb in fb_picks:
                            evid = int(r_fb["verse_id"])
                            csv_ids = [int(x) for x in str(r_fb["tids_csv"] or "").split(",") if x.isdigit()]
                            teaching_echoes.append({
                                "verse_id": evid,
                                "book_id": int(r_fb["book_id"]),
                                "chapter": int(r_fb["chapter"]),
                                "verse": int(r_fb["verse"]),
                                "usfm_ref": str(r_fb["usfm_ref"]),
                                "book_name_fr": str(r_fb["name_fr"]),
                                "shared_topics": [top_fallback_lbl[x] for x in csv_ids if x in top_fallback_lbl],
                                "match_count": int(r_fb["match_cnt"]),
                                "score": round(float(r_fb["sum_w"]), 3),
                                "preview_fr": fb_prev.get(evid, ""),
                            })
            except sqlite3.OperationalError:
                pass

        readings_matrix = {
            pid_m: {
                "profile_id": pid_m,
                "flag_emoji": mp.flag_emoji,
                "label_fr": mp.label_fr,
                "text": resolve_parable_reading_2026(spec, pid_m),
                "resonance_2026_pct": ent["resonance_by_profile"].get(pid_m, 62.0),
            }
            for pid_m, mp in MODERN_PROFILES_BY_ID.items()
        }

        return {
            "parable_id": spec.parable_id,
            "sort_order": spec.sort_order,
            "category_id": spec.category_id,
            "category_label_fr": cat.label_fr,
            "category_label_es": cat.label_es,
            "category_label_el": cat.label_el,
            "category_label_en": cat.label_en,
            "emoji": cat.emoji,
            "color_hex": cat.color_hex,
            "book_id": spec.book_id,
            "chapter": spec.chapter,
            "verse_start": spec.verse_start,
            "verse_end": spec.verse_end,
            "usfm_span": spec.usfm_span,
            "source_term": spec.source_term,
            "title_fr": spec.title_fr,
            "title_es": spec.title_es,
            "title_el": spec.title_el,
            "title_en": spec.title_en,
            "synoptic_parallels": [
                {"book_id": b, "chapter": c, "usfm_span": u}
                for b, c, u in spec.synoptic_parallels
            ],
            "material_image_fr": spec.material_image_fr,
            "audience_shock_fr": spec.audience_shock_fr,
            "invariant_kernel_fr": spec.invariant_kernel_fr,
            "key_metaphors": [
                {
                    "symbol": sym,
                    "ancient_reality": ant,
                    "modern_2026": mod,
                }
                for sym, ant, mod in spec.key_metaphors
            ],
            "modern_profile": eff_profile,
            "reading_2026": resolve_parable_reading_2026(spec, eff_profile),
            "readings_2026_matrix": readings_matrix,
            "historical_context": hist_ctx,
            "analytics": {
                "verse_count": ent["verse_count"],
                "ctx_load_pct": ent["ctx_load_pct"],
                "coords_raw": ent["coords_raw"],
                "coords_pure": ent["coords_pure"],
                "resonance_2026_pct": ent["resonance_by_profile"].get(eff_profile, 62.0),
                "polar_profile": ent["polar_profile"],
            },
            "similar_parables": ent["similar_parables"],
            "teaching_echoes": teaching_echoes,
            "verses": hydrated,
        }

    def _side_to_filter(self, spec_str: str, persona_scope: str) -> tuple[str, FilterSpec]:
        """Convertit 'persona:jesus', 'tradition:catholic', 'era:...', 'region:...', 'testament:OT', 'book:43', 'category:...' en FilterSpec."""
        kind, _, val = spec_str.partition(":")
        kind = kind.strip().lower()
        val = val.strip()
        if kind == "persona":
            return spec_str, FilterSpec(persona_id=val, persona_scope=persona_scope)
        if kind == "tradition" and val:
            return spec_str, FilterSpec(tradition=val)
        if kind == "era" and val:
            return spec_str, FilterSpec(era_slug=val)
        if kind == "region" and val:
            return spec_str, FilterSpec(region_slug=val)
        if kind == "testament" and val.upper() in ("OT", "NT"):
            return spec_str, FilterSpec(testament=val.upper())
        if kind == "book" and val.isdigit():
            return spec_str, FilterSpec(book_id=int(val))
        if kind == "category":
            return spec_str, FilterSpec(category=val)
        return "all", FilterSpec()

    def get_compare(
        self,
        left_spec: str,
        right_spec: str,
        persona_scope: str = "propos",
    ) -> dict[str, Any]:
        """Compare les profils thématiques de deux sous-corpus (personnages, testaments, livres, traditions)."""
        cache_key = (left_spec, right_spec, persona_scope)
        with self._lock:
            cached = self._compare_cache.get(cache_key)
            if cached is not None:
                return cached

        conn = self._conn()
        _, flt_l = self._side_to_filter(left_spec, persona_scope)
        _, flt_r = self._side_to_filter(right_spec, persona_scope)
        t_labels = self._get_topic_labels(conn)
        has_bt = self._check_has_book_topics(conn)

        def summarize_side(flt: FilterSpec) -> dict[str, Any]:
            dom_counts: dict[str, int] = defaultdict(int)
            topics_dict: dict[int, dict[str, Any]] = {}
            if not flt.has_verse_filter():
                vc = int(conn.execute("SELECT COUNT(*) FROM verses").fetchone()[0])
                for tid, meta in t_labels.items():
                    cnt = int(meta["verse_count"])
                    if cnt <= 0:
                        continue
                    topics_dict[tid] = {**meta, "cnt": cnt}
                    dom_counts[str(meta["domain_id"])] += cnt
                return {"verse_count": vc, "dom_counts": dom_counts, "topics": topics_dict}

            bf = self._resolve_book_only_filter(conn, flt) if has_bt else None
            if bf is not None:
                bids, vc, _ = bf
                if bids:
                    b_ph = ",".join("?" for _ in bids)
                    for tid_raw, cnt_raw in conn.execute(
                        f"SELECT topic_id, SUM(verse_count) FROM book_topics WHERE book_id IN ({b_ph}) GROUP BY topic_id",
                        bids,
                    ):
                        tid = int(tid_raw)
                        cnt = int(cnt_raw)
                        meta = t_labels.get(tid)
                        if meta is None or cnt <= 0:
                            continue
                        topics_dict[tid] = {**meta, "cnt": cnt}
                        dom_counts[str(meta["domain_id"])] += cnt
                return {"verse_count": vc, "dom_counts": dom_counts, "topics": topics_dict}

            fv_sql, fv_params = _filtered_verse_sql(flt)
            vc = int(conn.execute(f"SELECT COUNT(*) FROM ({fv_sql})", fv_params).fetchone()[0])
            for tid_raw, cnt_raw in conn.execute(
                f"""
                WITH fv AS ({fv_sql})
                SELECT vt.topic_id, COUNT(*)
                FROM fv
                JOIN verse_topics vt ON vt.verse_id = fv.verse_id
                GROUP BY vt.topic_id
                """,
                fv_params,
            ):
                tid = int(tid_raw)
                cnt = int(cnt_raw)
                meta = t_labels.get(tid)
                if meta is None or cnt <= 0:
                    continue
                topics_dict[tid] = {**meta, "cnt": cnt}
                dom_counts[str(meta["domain_id"])] += cnt
            return {"verse_count": vc, "dom_counts": dom_counts, "topics": topics_dict}

        left_data = summarize_side(flt_l)
        right_data = summarize_side(flt_r)

        l_topics = left_data["topics"]
        r_topics = right_data["topics"]
        l_total = max(1, left_data["verse_count"])
        r_total = max(1, right_data["verse_count"])

        all_ids = set(l_topics) | set(r_topics)
        left_distinct: list[dict[str, Any]] = []
        right_distinct: list[dict[str, Any]] = []
        shared_bridge: list[dict[str, Any]] = []

        for tid in all_ids:
            tl = l_topics.get(tid)
            tr = r_topics.get(tid)
            meta = tl or tr
            cl = tl["cnt"] if tl else 0
            cr = tr["cnt"] if tr else 0
            rate_l = (cl + 0.5) / (l_total + 5.0)
            rate_r = (cr + 0.5) / (r_total + 5.0)
            log_ratio = math.log(rate_l / rate_r)

            entry = {
                "topic_id": tid,
                "topic_key": meta["topic_key"],
                "domain_id": meta["domain_id"],
                "label_fr": meta["label_fr"],
                "label_es": meta["label_es"],
                "label_el": meta["label_el"],
                "label_en": meta["label_en"],
                "left_count": cl,
                "right_count": cr,
                "log_ratio": round(log_ratio, 3),
            }
            if cl > 0 and cr > 0:
                shared_bridge.append(entry)
            if cl >= 2 and log_ratio > 0.45:
                left_distinct.append(entry)
            elif cr >= 2 and log_ratio < -0.45:
                right_distinct.append(entry)

        left_distinct.sort(key=lambda x: (x["log_ratio"], x["left_count"]), reverse=True)
        right_distinct.sort(key=lambda x: (-x["log_ratio"], x["right_count"]), reverse=True)
        shared_bridge.sort(key=lambda x: min(x["left_count"], x["right_count"]) * (x["left_count"] + x["right_count"]), reverse=True)

        domains_meta = [dict(r) for r in conn.execute("SELECT * FROM macro_domains ORDER BY sort_order ASC").fetchall()]
        l_dom = left_data["dom_counts"]
        r_dom = right_data["dom_counts"]
        l_dom_sum = max(1, sum(l_dom.values()))
        r_dom_sum = max(1, sum(r_dom.values()))
        domain_comparison = [
            {
                **d,
                "left_count": l_dom.get(d["domain_id"], 0),
                "right_count": r_dom.get(d["domain_id"], 0),
                "left_pct": round(100.0 * l_dom.get(d["domain_id"], 0) / l_dom_sum, 2),
                "right_pct": round(100.0 * r_dom.get(d["domain_id"], 0) / r_dom_sum, 2),
            }
            for d in domains_meta
        ]

        res = {
            "left_spec": left_spec,
            "right_spec": right_spec,
            "left_verse_count": left_data["verse_count"],
            "right_verse_count": right_data["verse_count"],
            "left_topic_count": len(l_topics),
            "right_topic_count": len(r_topics),
            "shared_topic_count": len(shared_bridge),
            "domain_comparison": domain_comparison,
            "left_distinct": left_distinct[:18],
            "right_distinct": right_distinct[:18],
            "shared_bridge": shared_bridge[:18],
        }
        with self._lock:
            if len(self._compare_cache) >= 64:
                self._compare_cache.pop(next(iter(self._compare_cache)))
            self._compare_cache[cache_key] = res
        return res

    def _compute_side_vectors_256(
        self,
        conn: sqlite3.Connection,
        flt: FilterSpec,
    ) -> dict[str, Any]:
        """Calcule les centroïdes 256D brut/pur, la charge contextuelle et les sujets dominants d'un sous-corpus."""
        fv_sql, fv_params = _filtered_verse_sql(flt)
        chap_weights = [
            (int(r[0]), int(r[1]), int(r[2]))
            for r in conn.execute(
                f"WITH fv AS ({fv_sql}) SELECT v.book_id, v.chapter, COUNT(*) AS cnt "
                f"FROM fv JOIN verses v ON v.verse_id = fv.verse_id GROUP BY v.book_id, v.chapter",
                fv_params,
            )
        ]
        verse_count = sum(c for _b, _ch, c in chap_weights)
        if not chap_weights:
            return {
                "verse_count": 0,
                "raw_u": [],
                "pure_u": [],
                "ctx_load_pct": 0.0,
                "contexts": [],
                "topics": {},
            }

        raw_map: dict[tuple[int, int], bytes] = {}
        pure_map: dict[tuple[int, int], tuple[bytes, float]] = {}
        try:
            for r in conn.execute(
                "SELECT book_id, chapter, vec_q8 FROM concept_embeddings WHERE entity_type = 'chapter'"
            ):
                raw_map[(int(r[0]), int(r[1]))] = bytes(r[2])
            for r in conn.execute(
                "SELECT entity_id, ctx_load, vec_pure_q8 FROM concept_embeddings_pure WHERE entity_type = 'chapter'"
            ):
                parts = str(r[0]).split(":")
                if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
                    pure_map[(int(parts[0]), int(parts[1]))] = (bytes(r[2]), float(r[1]))
        except sqlite3.OperationalError:
            pass

        dim = 256
        acc_raw = [0.0] * dim
        acc_pure = [0.0] * dim
        w_sum = 0.0
        load_sum = 0.0
        seen_ctx_ids: set[int] = set()
        contexts_summary: list[dict[str, Any]] = []

        for bid, ch, cnt in chap_weights:
            hctx = self._get_hist_ctx_row(conn, bid, ch)
            cid = int(hctx["context_id"])
            if cid not in seen_ctx_ids and len(contexts_summary) < 6:
                seen_ctx_ids.add(cid)
                contexts_summary.append({
                    "era_label_fr": hctx["era_label_fr"],
                    "place_label_fr": hctx["place_label_fr"],
                    "date_start": hctx["date_start"],
                    "date_end": hctx["date_end"],
                })
            rb = raw_map.get((bid, ch))
            pb_pair = pure_map.get((bid, ch))
            if not rb:
                continue
            r_vals = struct.unpack(f"{len(rb)}b", rb)
            rn = math.sqrt(sum(x * x for x in r_vals)) or 1.0
            w = float(cnt)
            for j in range(min(dim, len(r_vals))):
                acc_raw[j] += w * (r_vals[j] / rn)
            if pb_pair and pb_pair[0]:
                p_vals = struct.unpack(f"{len(pb_pair[0])}b", pb_pair[0])
                pn = math.sqrt(sum(x * x for x in p_vals)) or 1.0
                for j in range(min(dim, len(p_vals))):
                    acc_pure[j] += w * (p_vals[j] / pn)
                load_sum += w * pb_pair[1]
            w_sum += w

        nr = math.sqrt(sum(x * x for x in acc_raw)) or 1.0
        npu = math.sqrt(sum(x * x for x in acc_pure)) or 1.0
        raw_u = [x / nr for x in acc_raw] if w_sum > 0 else []
        pure_u = [x / npu for x in acc_pure] if any(acc_pure) else list(raw_u)
        ctx_load_pct = round(100.0 * (load_sum / w_sum), 1) if w_sum > 0 else 0.0

        topics_cnt: dict[int, int] = {
            int(r[0]): int(r[1])
            for r in conn.execute(
                f"WITH fv AS ({fv_sql}) SELECT vt.topic_id, COUNT(*) FROM fv "
                f"JOIN verse_topics vt ON vt.verse_id = fv.verse_id GROUP BY vt.topic_id",
                fv_params,
            )
        }
        return {
            "verse_count": verse_count,
            "raw_u": raw_u,
            "pure_u": pure_u,
            "ctx_load_pct": ctx_load_pct,
            "contexts": contexts_summary,
            "topics": topics_cnt,
        }

    def get_compare_decontextualized(
        self,
        left_spec: str,
        right_spec: str,
        persona_scope: str = "propos",
        alpha: float = 1.0,
        modern_profile: str = "",
    ) -> dict[str, Any]:
        """Labo mathématique : compare deux corpus en retirant le décor historique (α) + axes polaires + mode 2026."""
        conn = self._conn()
        eff_alpha = max(0.0, min(1.0, float(alpha)))
        _, flt_l = self._side_to_filter(left_spec, persona_scope)
        _, flt_r = self._side_to_filter(right_spec, persona_scope)

        sl = self._compute_side_vectors_256(conn, flt_l)
        sr = self._compute_side_vectors_256(conn, flt_r)

        def _vec_dot(a: list[float], b: list[float]) -> float:
            if not a or not b:
                return 0.0
            n = min(len(a), len(b))
            return sum(a[i] * b[i] for i in range(n))

        raw_sim = round(_vec_dot(sl["raw_u"], sr["raw_u"]), 4)
        pure_sim = round(_vec_dot(sl["pure_u"], sr["pure_u"]), 4)

        def _mix(raw_u: list[float], pure_u: list[float]) -> list[float]:
            if not raw_u:
                return []
            if not pure_u:
                return raw_u
            vec = [(1.0 - eff_alpha) * raw_u[i] + eff_alpha * pure_u[i] for i in range(len(raw_u))]
            n = math.sqrt(sum(x * x for x in vec)) or 1.0
            return [x / n for x in vec]

        mix_l = _mix(sl["raw_u"], sl["pure_u"])
        mix_r = _mix(sr["raw_u"], sr["pure_u"])
        blended_sim = round(_vec_dot(mix_l, mix_r), 4)

        # Projection sur les 12 axes polaires
        axes_store = self._get_polar_axes_store(conn)
        polar_profile: list[dict[str, Any]] = []
        for ax in axes_store:
            ls = round(_vec_dot(mix_l, ax["u256"]), 4)
            rs = round(_vec_dot(mix_r, ax["u256"]), 4)
            polar_profile.append({
                "axis_key": ax["axis_key"],
                "label_fr": ax["label_fr"],
                "label_es": ax["label_es"],
                "label_el": ax["label_el"],
                "label_en": ax["label_en"],
                "pole_neg_fr": ax["pole_neg_fr"],
                "pole_pos_fr": ax["pole_pos_fr"],
                "left_score": ls,
                "right_score": rs,
                "delta": round(ls - rs, 4),
            })

        # Concepts convergents purs & concepts en tension entre les deux bords
        t_labels = self._get_topic_labels(conn)
        l_tot = max(1, sl["verse_count"])
        r_tot = max(1, sr["verse_count"])

        topic_pure_vecs: dict[str, bytes] = {}
        topic_raw_vecs: dict[str, bytes] = {}
        try:
            for r in conn.execute("SELECT entity_id, vec_pure_q8 FROM concept_embeddings_pure WHERE entity_type = 'topic'"):
                topic_pure_vecs[str(r[0])] = bytes(r[1])
            for r in conn.execute("SELECT entity_id, vec_q8 FROM concept_embeddings WHERE entity_type = 'topic'"):
                topic_raw_vecs[str(r[0])] = bytes(r[1])
        except sqlite3.OperationalError:
            pass

        shared_tids = set(sl["topics"]) & set(sr["topics"])
        convergences: list[dict[str, Any]] = []
        for tid in shared_tids:
            meta = t_labels.get(tid)
            if not meta:
                continue
            cl, cr = sl["topics"][tid], sr["topics"][tid]
            sl_rate = cl / l_tot
            sr_rate = cr / r_tot
            p_sc = 0.0
            pb = topic_pure_vecs.get(str(tid))
            if pb and mix_l and mix_r:
                pv = struct.unpack(f"{len(pb)}b", pb)
                pn = math.sqrt(sum(x * x for x in pv)) or 1.0
                pu = [x / pn for x in pv]
                p_sc = 0.5 * (_vec_dot(pu, mix_l) + _vec_dot(pu, mix_r))
            score = p_sc + 0.15 * math.log1p(min(cl, cr)) + 2.5 * min(sl_rate, sr_rate)
            convergences.append({
                "topic_id": tid,
                "label_fr": meta["label_fr"],
                "label_es": meta["label_es"],
                "label_el": meta["label_el"],
                "label_en": meta["label_en"],
                "domain_id": meta["domain_id"],
                "left_count": cl,
                "right_count": cr,
                "pure_alignment": round(p_sc, 4),
                "_sort": score,
            })
        convergences.sort(key=lambda x: x["_sort"], reverse=True)
        for c in convergences:
            c.pop("_sort", None)

        # Oppositions vectorielles entre concepts caractéristiques de Gauche et Droite
        oppositions: list[dict[str, Any]] = []
        axis_map = {a.axis_key: a.label_fr for a in POLAR_AXES}
        l_top = {str(tid) for tid, _c in sorted(sl["topics"].items(), key=lambda kv: kv[1] / l_tot, reverse=True)[:90]}
        r_top = {str(tid) for tid, _c in sorted(sr["topics"].items(), key=lambda kv: kv[1] / r_tot, reverse=True)[:90]}
        if l_top and r_top:
            try:
                placeholders = ",".join("?" for _ in l_top)
                for lr in conn.execute(
                    f"""
                    SELECT src_id, dst_id, raw_sim, pure_sim, polarity, axis_key
                    FROM cross_context_links
                    WHERE src_type = 'topic' AND dst_type = 'topic' AND relation_kind = 'opposition'
                      AND src_id IN ({placeholders})
                    ORDER BY ABS(polarity) DESC
                    LIMIT 60
                    """,
                    list(l_top),
                ):
                    sid, did = str(lr["src_id"]), str(lr["dst_id"])
                    if did not in r_top or sid == did:
                        continue
                    tm_l = t_labels.get(int(sid))
                    tm_r = t_labels.get(int(did))
                    if not tm_l or not tm_r:
                        continue
                    oppositions.append({
                        "left_topic_id": int(sid),
                        "left_label_fr": tm_l["label_fr"],
                        "right_topic_id": int(did),
                        "right_label_fr": tm_r["label_fr"],
                        "axis_key": str(lr["axis_key"]),
                        "axis_label_fr": axis_map.get(str(lr["axis_key"]), str(lr["axis_key"])),
                        "raw_sim": round(float(lr["raw_sim"]), 4),
                        "pure_sim": round(float(lr["pure_sim"]), 4),
                        "polarity": round(float(lr["polarity"]), 4),
                    })
                    if len(oppositions) >= 8:
                        break
            except sqlite3.OperationalError:
                pass

        # Repli sur oppositions des axes polaires dominants si peu de paires exactes
        if len(oppositions) < 4:
            ranked_axes = sorted(polar_profile, key=lambda x: abs(x["delta"]), reverse=True)
            for ax in ranked_axes[: 4 - len(oppositions)]:
                oppositions.append({
                    "left_topic_id": 0,
                    "left_label_fr": f"Tendance Gauche ({ax['pole_pos_fr'] if ax['left_score'] >= ax['right_score'] else ax['pole_neg_fr']})",
                    "right_topic_id": 0,
                    "right_label_fr": f"Tendance Droite ({ax['pole_neg_fr'] if ax['left_score'] >= ax['right_score'] else ax['pole_pos_fr']})",
                    "axis_key": ax["axis_key"],
                    "axis_label_fr": ax["label_fr"],
                    "raw_sim": raw_sim,
                    "pure_sim": pure_sim,
                    "polarity": round(-abs(ax["delta"]), 4),
                })

        # Optionnel : échantillons actualisés 2026 pour Gauche et Droite
        samples_2026: dict[str, Any] = {}
        eff_mp = modern_profile.strip()
        if eff_mp in MODERN_PROFILES_BY_ID:
            for side_k, flt_side in (("left", flt_l), ("right", flt_r)):
                pas = self.get_passage(flt_side, langs=["fr", "en"], limit=3, modern_profile=eff_mp)
                samples_2026[side_k] = pas.get("verses", [])[:3]

        return {
            "left_spec": left_spec,
            "right_spec": right_spec,
            "alpha": round(eff_alpha, 3),
            "left_verse_count": sl["verse_count"],
            "right_verse_count": sr["verse_count"],
            "left_ctx_load_pct": sl["ctx_load_pct"],
            "right_ctx_load_pct": sr["ctx_load_pct"],
            "left_contexts": sl["contexts"],
            "right_contexts": sr["contexts"],
            "raw_similarity": raw_sim,
            "pure_similarity": pure_sim,
            "blended_similarity": blended_sim,
            "context_gain": round(pure_sim - raw_sim, 4),
            "polar_profile": polar_profile,
            "convergences": convergences[:12],
            "oppositions": oppositions[:10],
            "modern_profile": eff_mp,
            "samples_2026": samples_2026,
        }

    def search_corpus(
        self,
        query: str,
        search_lang: str,
        flt: FilterSpec,
        langs: list[str],
        limit: int = 25,
    ) -> dict[str, Any]:
        """Recherche plein texte FTS5 multilingue sur les sujets et les versets filtrés."""
        conn = self._conn()
        fts_q = sanitize_fts_query(query, prefix=True)
        if not fts_q:
            return {"topics": [], "verses": []}

        topics_found = self.get_topics(flt, query=query, limit=15, offset=0)["topics"]

        # Vérifie que search_lang est indexé dans verses_fts, sinon bascule sur 'fr'
        indexed = {
            r["lang_code"]
            for r in conn.execute(
                "SELECT lang_code FROM languages WHERE lang_code IN ('fr','es','el','grc','en')"
            ).fetchall()
        }
        eff_lang = search_lang if search_lang in indexed else "fr"

        fv_sql, fv_params = _filtered_verse_sql(flt)
        verse_rows = conn.execute(
            f"""
            WITH fv AS ({fv_sql})
            SELECT v.verse_id, v.book_id, v.chapter, v.verse, v.usfm_ref, v.osis_ref
            FROM verses_fts fts
            JOIN fv ON fv.verse_id = fts.verse_id
            JOIN verses v ON v.verse_id = fv.verse_id
            WHERE fts.lang_code = ? AND verses_fts MATCH ?
            ORDER BY bm25(verses_fts), v.verse_id ASC
            LIMIT ?
            """,
            [*fv_params, eff_lang, fts_q, max(1, min(60, int(limit)))],
        ).fetchall()

        return {
            "search_lang": eff_lang,
            "topics": topics_found,
            "verses": self._hydrate_verses(conn, verse_rows, langs),
        }

    def get_prisms(self) -> dict[str, Any]:
        """Retourne la liste des prismes de lecture et les statistiques de divergences."""
        conn = self._conn()
        div_cnt = 0
        span_cnt = 0
        try:
            div_cnt = int(conn.execute("SELECT COUNT(*) FROM translation_divergences").fetchone()[0])
            span_cnt = int(conn.execute("SELECT COUNT(*) FROM langextract_spans").fetchone()[0])
        except sqlite3.OperationalError:
            pass
        return {
            "prisms": [prism_to_dict(p) for p in PRISMS],
            "divergence_count": div_cnt,
            "span_count": span_cnt,
        }

    def scan_prism(
        self,
        flt: FilterSpec,
        prism_id: str | None,
        custom_q: str = "",
        langs: list[str] | None = None,
        mode: str = "all",
        limit: int = 35,
        offset: int = 0,
    ) -> dict[str, Any]:
        """Analyse toute la Bible (ou le filtre actif) à travers un prisme thématique ou dual."""
        conn = self._conn()
        prism = get_prism(prism_id, custom_q)
        eff_langs = langs or ["fr", "es", "el", "grc"]
        if prism is None:
            return {
                "prism": None,
                "total_matched": 0,
                "pole_a_total": 0,
                "pole_b_total": 0,
                "both_total": 0,
                "books": [],
                "top_chapters": [],
                "verses": [],
            }

        limit = max(1, min(80, int(limit)))
        offset = max(0, int(offset))
        cache_key = (flt, prism.prism_id)
        page_cache_key = (flt, prism.prism_id, tuple(eff_langs), mode, limit, offset)

        with self._lock:
            cached_page = self._prism_page_cache.get(page_cache_key)
            if cached_page is not None:
                return cached_page
            cached = self._prism_scan_cache.get(cache_key)

        vid_to_bc, books_meta = self._get_verse_bc_and_books(conn)
        total_corpus_verses = len(vid_to_bc)

        if cached is None:
            fv_vids: set[int] | None = None
            if flt.has_verse_filter():
                fv_sql, fv_params = _filtered_verse_sql(flt)
                fv_vids = {int(r[0]) for r in conn.execute(fv_sql, fv_params)}

            pole_a_vids: set[int] = set()
            pole_b_vids: set[int] = set()
            score_map: dict[int, int] = defaultdict(int)

            if prism.use_divergences:
                try:
                    for r in conn.execute(
                        "SELECT verse_id, severity FROM translation_divergences"
                    ):
                        vid = int(r[0])
                        if fv_vids is not None and vid not in fv_vids:
                            continue
                        pole_a_vids.add(vid)
                        sev_w = 6 if r[1] == "major" else (4 if r[1] == "notable" else 2)
                        score_map[vid] = max(score_map[vid], sev_w)
                except sqlite3.OperationalError:
                    pass
            else:
                if prism.topic_keys:
                    kph = ",".join("?" for _ in prism.topic_keys)
                    for r in conn.execute(
                        f"SELECT vt.verse_id, vt.weight FROM verse_topics vt "
                        f"JOIN topics t ON t.topic_id = vt.topic_id WHERE t.topic_key IN ({kph})",
                        prism.topic_keys,
                    ):
                        vid = int(r[0])
                        if fv_vids is not None and vid not in fv_vids:
                            continue
                        pole_a_vids.add(vid)
                        score_map[vid] += min(4, max(1, int(r[1]) // 2))

                if prism.secondary_topic_keys:
                    kph2 = ",".join("?" for _ in prism.secondary_topic_keys)
                    for r in conn.execute(
                        f"SELECT vt.verse_id, vt.weight FROM verse_topics vt "
                        f"JOIN topics t ON t.topic_id = vt.topic_id WHERE t.topic_key IN ({kph2})",
                        prism.secondary_topic_keys,
                    ):
                        vid = int(r[0])
                        if fv_vids is not None and vid not in fv_vids:
                            continue
                        pole_b_vids.add(vid)
                        score_map[vid] += min(4, max(1, int(r[1]) // 2))

                # Scan lexical rapide (FTS5 natif en C sur corpus complet, regex en mémoire sur petits fixtures)
                has_non_latin = any(ord(ch) > 0x036F for ch in custom_q)
                scan_langs: list[str] = ["fr"]
                if has_non_latin:
                    scan_langs = ["grc", "el", "he"]
                elif not prism.topic_keys and "en" in eff_langs:
                    scan_langs = ["fr", "en"]

                for slc in scan_langs:
                    raw_a = prism.patterns.get(slc, ())
                    raw_b = prism.secondary_patterns.get(slc, ()) if prism.is_dual else ()
                    if not raw_a and not raw_b:
                        continue
                    if total_corpus_verses >= 500 and slc in ("fr", "es", "el", "grc", "en"):
                        for pat_str in raw_a:
                            fts_q = _regex_pattern_to_fts(pat_str)
                            if not fts_q:
                                continue
                            for r in conn.execute(
                                "SELECT verse_id FROM verses_fts WHERE lang_code = ? AND verses_fts MATCH ?",
                                [slc, fts_q],
                            ):
                                vid = int(r[0])
                                if fv_vids is not None and vid not in fv_vids:
                                    continue
                                pole_a_vids.add(vid)
                                score_map[vid] += 3
                        for pat_str in raw_b:
                            fts_q = _regex_pattern_to_fts(pat_str)
                            if not fts_q:
                                continue
                            for r in conn.execute(
                                "SELECT verse_id FROM verses_fts WHERE lang_code = ? AND verses_fts MATCH ?",
                                [slc, fts_q],
                            ):
                                vid = int(r[0])
                                if fv_vids is not None and vid not in fv_vids:
                                    continue
                                pole_b_vids.add(vid)
                                score_map[vid] += 3
                    else:
                        pats_a = [re.compile(p, re.UNICODE) for p in raw_a]
                        pats_b = [re.compile(p, re.UNICODE) for p in raw_b]
                        use_c_fold = slc in ("fr", "es", "en")
                        for vid_raw, txt_raw in conn.execute(
                            "SELECT verse_id, text FROM verse_texts WHERE lang_code = ?",
                            [slc],
                        ):
                            vid = int(vid_raw)
                            if fv_vids is not None and vid not in fv_vids:
                                continue
                            norm_txt = (
                                str(txt_raw).lower().translate(_LATIN_FOLD_TABLE)
                                if use_c_fold
                                else strip_diacritics_with_map(str(txt_raw))[0]
                            )
                            for p in pats_a:
                                hits = len(p.findall(norm_txt))
                                if hits > 0:
                                    pole_a_vids.add(vid)
                                    score_map[vid] += hits * 3
                            for p in pats_b:
                                hits = len(p.findall(norm_txt))
                                if hits > 0:
                                    pole_b_vids.add(vid)
                                    score_map[vid] += hits * 3

            both_vids = pole_a_vids & pole_b_vids
            all_vids = pole_a_vids | pole_b_vids
            for vid in both_vids:
                score_map[vid] += 12

            # Agrégation sur les livres canoniques et top chapitres
            book_a: Counter[int] = Counter()
            book_b: Counter[int] = Counter()
            book_both: Counter[int] = Counter()
            book_all: Counter[int] = Counter()
            chap_a: Counter[tuple[int, int]] = Counter()
            chap_b: Counter[tuple[int, int]] = Counter()
            chap_both: Counter[tuple[int, int]] = Counter()
            chap_all: Counter[tuple[int, int]] = Counter()

            for vid in all_vids:
                bid, ch = vid_to_bc[vid]
                in_a = vid in pole_a_vids
                in_b = vid in pole_b_vids
                book_all[bid] += 1
                chap_all[(bid, ch)] += 1
                if in_a:
                    book_a[bid] += 1
                    chap_a[(bid, ch)] += 1
                if in_b:
                    book_b[bid] += 1
                    chap_b[(bid, ch)] += 1
                if in_a and in_b:
                    book_both[bid] += 1
                    chap_both[(bid, ch)] += 1

            trad_bids = self._tradition_book_ids(conn, flt.tradition)
            target_bids = [
                bid for bid in sorted(books_meta) if trad_bids is None or bid in trad_bids
            ]
            books_summary = [
                {
                    "book_id": bid,
                    "testament": books_meta[bid]["testament"],
                    "usfm_code": books_meta[bid]["usfm_code"],
                    "name_fr": books_meta[bid]["name_fr"],
                    "name_es": books_meta[bid]["name_es"],
                    "name_el": books_meta[bid]["name_el"],
                    "name_en": books_meta[bid]["name_en"],
                    "total_verses": int(books_meta[bid]["verse_count"]),
                    "total_hits": book_all.get(bid, 0),
                    "pole_a": book_a.get(bid, 0),
                    "pole_b": book_b.get(bid, 0),
                    "both": book_both.get(bid, 0),
                }
                for bid in target_bids
            ]

            chap_ranked = []
            for (bid, ch), tot_c in chap_all.items():
                ca = chap_a.get((bid, ch), 0)
                cb = chap_b.get((bid, ch), 0)
                cboth = chap_both.get((bid, ch), 0)
                cscore = (cboth * 5 + min(ca, cb) * 3 + tot_c) if prism.is_dual else tot_c
                chap_ranked.append((cscore, cboth, tot_c, bid, ch, ca, cb))
            chap_ranked.sort(reverse=True)

            top_chapters = [
                {
                    "book_id": bid,
                    "chapter": ch,
                    "usfm_code": books_meta[bid]["usfm_code"],
                    "name_fr": books_meta[bid]["name_fr"],
                    "name_es": books_meta[bid]["name_es"],
                    "name_el": books_meta[bid]["name_el"],
                    "name_en": books_meta[bid]["name_en"],
                    "total_hits": tot_c,
                    "pole_a": ca,
                    "pole_b": cb,
                    "both": cboth,
                }
                for _, cboth, tot_c, bid, ch, ca, cb in chap_ranked[:12]
            ]

            ranked_all = sorted(all_vids, key=lambda v: (-score_map.get(v, 1), v))
            ranked_both = sorted(both_vids, key=lambda v: (-score_map.get(v, 1), v))
            cached = {
                "pole_a_total": len(pole_a_vids),
                "pole_b_total": len(pole_b_vids),
                "both_total": len(both_vids),
                "all_total": len(all_vids),
                "books": books_summary,
                "top_chapters": top_chapters,
                "ranked_all": ranked_all,
                "ranked_both": ranked_both,
            }
            with self._lock:
                if len(self._prism_scan_cache) >= 32:
                    self._prism_scan_cache.pop(next(iter(self._prism_scan_cache)))
                self._prism_scan_cache[cache_key] = cached

        target_list = (
            cached["ranked_both"]
            if (prism.is_dual and mode == "both" and cached["ranked_both"])
            else cached["ranked_all"]
        )
        page_vids = target_list[offset : offset + limit]
        hydrated: list[dict[str, Any]] = []
        if page_vids:
            ph = ",".join("?" for _ in page_vids)
            row_map = {
                int(r["verse_id"]): r
                for r in conn.execute(
                    f"SELECT verse_id, book_id, chapter, verse, usfm_ref, osis_ref FROM verses WHERE verse_id IN ({ph})",
                    page_vids,
                ).fetchall()
            }
            ordered_rows = [row_map[v] for v in page_vids if v in row_map]
            hydrated = self._hydrate_verses(conn, ordered_rows, eff_langs)
            self._attach_divergences(conn, hydrated)
            self._apply_prism_to_verses(conn, hydrated, prism)

        res = {
            "prism": prism_to_dict(prism),
            "total_matched": len(target_list),
            "all_total": cached["all_total"],
            "pole_a_total": cached["pole_a_total"],
            "pole_b_total": cached["pole_b_total"],
            "both_total": cached["both_total"],
            "books": cached["books"],
            "top_chapters": cached["top_chapters"],
            "verses": hydrated,
        }
        with self._lock:
            if len(self._prism_page_cache) >= 48:
                self._prism_page_cache.pop(next(iter(self._prism_page_cache)))
            self._prism_page_cache[page_cache_key] = res
        return res

    def get_divergences(
        self,
        flt: FilterSpec,
        category: str = "",
        severity: str = "",
        query: str = "",
        langs: list[str] | None = None,
        limit: int = 30,
        offset: int = 0,
    ) -> dict[str, Any]:
        """Liste les divergences de traduction et tensions ancrées par CharInterval."""
        conn = self._conn()
        limit = max(1, min(100, int(limit)))
        offset = max(0, int(offset))
        req_langs = list(dict.fromkeys(["grc", "he", *(langs or ["fr", "es", "el", "en"])]))

        try:
            conn.execute("SELECT 1 FROM translation_divergences LIMIT 1").fetchone()
        except sqlite3.OperationalError:
            return {"total": 0, "by_category": {}, "by_severity": {}, "items": []}

        wheres: list[str] = []
        params: list[Any] = []
        joins = "JOIN verses v ON v.verse_id = td.verse_id"
        cte = ""
        if flt.has_verse_filter():
            fv_sql, fv_params = _filtered_verse_sql(flt)
            cte = f"WITH fv AS ({fv_sql})"
            joins += " JOIN fv ON fv.verse_id = td.verse_id"
            params.extend(fv_params)

        if category.strip():
            wheres.append("td.category = ?")
            params.append(category.strip())
        if severity.strip():
            wheres.append("td.severity = ?")
            params.append(severity.strip())
        if query.strip():
            q_like = f"%{query.strip()}%"
            wheres.append(
                "(td.title_fr LIKE ? OR td.source_term LIKE ? OR td.source_gloss LIKE ? OR td.analysis_fr LIKE ? OR td.usfm_ref LIKE ?)"
            )
            params.extend([q_like, q_like, q_like, q_like, q_like])

        where_sql = f"WHERE {' AND '.join(wheres)}" if wheres else ""

        # Comptages dans le filtre verset courant (sans restriction cat/sev)
        base_cte = ""
        base_joins = ""
        base_params: list[Any] = []
        if flt.has_verse_filter():
            fv_sql, fv_params = _filtered_verse_sql(flt)
            base_cte = f"WITH fv AS ({fv_sql})"
            base_joins = "JOIN fv ON fv.verse_id = td.verse_id"
            base_params.extend(fv_params)

        by_category = {
            str(r[0]): int(r[1])
            for r in conn.execute(
                f"{base_cte} SELECT td.category, COUNT(*) FROM translation_divergences td {base_joins} GROUP BY td.category",
                base_params,
            )
        }
        by_severity = {
            str(r[0]): int(r[1])
            for r in conn.execute(
                f"{base_cte} SELECT td.severity, COUNT(*) FROM translation_divergences td {base_joins} GROUP BY td.severity",
                base_params,
            )
        }

        total = int(
            conn.execute(
                f"{cte} SELECT COUNT(*) FROM translation_divergences td {joins} {where_sql}",
                params,
            ).fetchone()[0]
        )

        rows = conn.execute(
            f"""
            {cte}
            SELECT td.*, v.book_id, v.chapter, v.verse, v.osis_ref
            FROM translation_divergences td
            {joins}
            {where_sql}
            ORDER BY CASE td.severity WHEN 'major' THEN 0 WHEN 'notable' THEN 1 ELSE 2 END,
                     CASE td.source WHEN 'agent_curator' THEN 0 ELSE 1 END,
                     td.verse_id ASC
            LIMIT ? OFFSET ?
            """,
            [*params, limit, offset],
        ).fetchall()

        if not rows:
            return {"total": total, "by_category": by_category, "by_severity": by_severity, "items": []}

        div_ids = [int(r["divergence_id"]) for r in rows]
        vids = list({int(r["verse_id"]) for r in rows})
        dph = ",".join("?" for _ in div_ids)
        vph = ",".join("?" for _ in vids)
        lph = ",".join("?" for _ in req_langs)

        texts_map: dict[int, dict[str, str]] = {vid: {} for vid in vids}
        for r in conn.execute(
            f"SELECT verse_id, lang_code, text FROM verse_texts WHERE verse_id IN ({vph}) AND lang_code IN ({lph})",
            [*vids, *req_langs],
        ):
            texts_map[int(r["verse_id"])][str(r["lang_code"])] = str(r["text"])

        spans_by_div: dict[int, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
        for r in conn.execute(
            f"""
            SELECT divergence_id, lang_code, extraction_class, extraction_text,
                   start_pos, end_pos, alignment_status, note_fr
            FROM langextract_spans
            WHERE divergence_id IN ({dph})
            ORDER BY lang_code ASC, start_pos ASC
            """,
            div_ids,
        ):
            spans_by_div[int(r["divergence_id"])][str(r["lang_code"])].append({
                "extraction_class": str(r["extraction_class"]),
                "text": str(r["extraction_text"]),
                "start_pos": int(r["start_pos"]),
                "end_pos": int(r["end_pos"]),
                "alignment_status": str(r["alignment_status"]),
                "note_fr": str(r["note_fr"]),
            })

        # Résolution des versets liés pour navigation directe
        rel_refs = list({str(r["related_usfm"]) for r in rows if r["related_usfm"]})
        rel_lookup: dict[str, dict[str, Any]] = {}
        if rel_refs:
            rph = ",".join("?" for _ in rel_refs)
            for rr in conn.execute(
                f"SELECT usfm_ref, book_id, chapter, verse FROM verses WHERE usfm_ref IN ({rph})",
                rel_refs,
            ):
                rel_lookup[str(rr["usfm_ref"])] = {
                    "book_id": int(rr["book_id"]),
                    "chapter": int(rr["chapter"]),
                    "verse": int(rr["verse"]),
                }

        items = []
        for r in rows:
            did = int(r["divergence_id"])
            vid = int(r["verse_id"])
            rel_ref = str(r["related_usfm"] or "")
            items.append({
                "divergence_id": did,
                "verse_id": vid,
                "book_id": int(r["book_id"]),
                "chapter": int(r["chapter"]),
                "verse": int(r["verse"]),
                "usfm_ref": str(r["usfm_ref"]),
                "category": str(r["category"]),
                "severity": str(r["severity"]),
                "source_lang": str(r["source_lang"]),
                "source_term": str(r["source_term"]),
                "source_gloss": str(r["source_gloss"]),
                "title_fr": str(r["title_fr"]),
                "analysis_fr": str(r["analysis_fr"]),
                "related_usfm": rel_ref,
                "related_loc": rel_lookup.get(rel_ref),
                "prism_tags": [t for t in str(r["prism_tags"] or "").split(",") if t],
                "source": str(r["source"]),
                "texts": texts_map.get(vid, {}),
                "spans_by_lang": {lc: list(v) for lc, v in spans_by_div.get(did, {}).items()},
            })

        return {
            "total": total,
            "by_category": by_category,
            "by_severity": by_severity,
            "items": items,
        }

    def get_embedding_space(
        self,
        flt: FilterSpec,
        mode: str = "topics",
        limit: int = 320,
        min_sim: float = 0.58,
        query: str = "",
    ) -> dict[str, Any]:
        """Retourne les coordonnées 3D (x, y, z) des concepts/chapitres/livres/penseurs et leurs ponts sémantiques."""
        eff_mode = mode if mode in ("topics", "chapters", "books_personas", "mixed") else "topics"
        limit = max(50, min(800, int(limit)))
        min_sim = max(0.25, min(0.95, float(min_sim)))
        clean_q = query.strip()

        cache_key = (flt, eff_mode, limit, round(min_sim, 2), clean_q)
        with self._lock:
            cached = self._embedding_space_cache.get(cache_key)
            if cached is not None:
                return cached

        conn = self._conn()
        try:
            meta_rows = conn.execute("SELECT key, value FROM embedding_meta").fetchall()
            has_row = conn.execute("SELECT 1 FROM concept_embeddings LIMIT 1").fetchone()
        except sqlite3.OperationalError:
            return {"meta": {}, "points": [], "edges": [], "clusters": []}

        if not has_row:
            return {"meta": {}, "points": [], "edges": [], "clusters": []}

        emb_meta = {str(r[0]): str(r[1]) for r in meta_rows}
        domain_colors = {
            str(r["domain_id"]): str(r["color_hex"])
            for r in conn.execute("SELECT domain_id, color_hex FROM macro_domains").fetchall()
        }
        trad_colors: dict[str, str] = {}
        try:
            trad_colors = {
                str(r["tradition_id"]): str(r["color_hex"])
                for r in conn.execute("SELECT tradition_id, color_hex FROM traditions").fetchall()
            }
        except sqlite3.OperationalError:
            pass

        bf = self._resolve_book_only_filter(conn, flt)
        active_bids: list[int] | None = None
        fv_vids: set[int] | None = None
        if bf is not None:
            active_bids = bf[0]
        elif flt.has_verse_filter():
            fv_sql, fv_params = _filtered_verse_sql(flt)
            fv_vids = {int(r[0]) for r in conn.execute(fv_sql, fv_params)}

        def _fetch_topic_rows(max_rows: int) -> list[tuple[sqlite3.Row, int]]:
            out_pairs: list[tuple[sqlite3.Row, int]] = []
            if not flt.has_verse_filter():
                dom_w = "AND domain_id = ?" if flt.domain_id else ""
                dom_p = [flt.domain_id] if flt.domain_id else []
                for r in conn.execute(
                    f"""
                    SELECT entity_type, entity_id, label_fr, label_es, label_el, label_en,
                           domain_id, tradition_id, book_id, chapter, weight, cluster_id, x, y, z, vec_q8
                    FROM concept_embeddings
                    WHERE entity_type = 'topic' {dom_w}
                    ORDER BY weight DESC
                    LIMIT ?
                    """,
                    [*dom_p, max_rows],
                ):
                    out_pairs.append((r, int(r["weight"])))
                return out_pairs

            counts_by_tid: dict[int, int] = {}
            if bf is not None and self._check_has_book_topics(conn):
                if active_bids:
                    b_ph = ",".join("?" for _ in active_bids)
                    dom_j = "JOIN topics t ON t.topic_id = bt.topic_id" if flt.domain_id else ""
                    dom_w = "AND t.domain_id = ?" if flt.domain_id else ""
                    dom_p = [flt.domain_id] if flt.domain_id else []
                    for tid_r, vc_r in conn.execute(
                        f"SELECT bt.topic_id, SUM(bt.verse_count) AS vc FROM book_topics bt {dom_j} "
                        f"WHERE bt.book_id IN ({b_ph}) {dom_w} GROUP BY bt.topic_id ORDER BY vc DESC LIMIT ?",
                        [*active_bids, *dom_p, max_rows],
                    ):
                        counts_by_tid[int(tid_r)] = int(vc_r)
            else:
                fv_sql_l, fv_params_l = _filtered_verse_sql(flt)
                dom_j = "JOIN topics t ON t.topic_id = vt.topic_id" if flt.domain_id else ""
                dom_w = "WHERE t.domain_id = ?" if flt.domain_id else ""
                dom_p = [flt.domain_id] if flt.domain_id else []
                for tid_r, vc_r in conn.execute(
                    f"WITH fv AS ({fv_sql_l}) SELECT vt.topic_id, COUNT(*) AS vc "
                    f"FROM fv JOIN verse_topics vt ON vt.verse_id = fv.verse_id {dom_j} {dom_w} "
                    f"GROUP BY vt.topic_id ORDER BY vc DESC LIMIT ?",
                    [*fv_params_l, *dom_p, max_rows],
                ):
                    counts_by_tid[int(tid_r)] = int(vc_r)

            if not counts_by_tid:
                return []
            ordered_ids = list(counts_by_tid.keys())
            id_strs = [str(x) for x in ordered_ids]
            sph = ",".join("?" for _ in id_strs)
            ce_map = {
                str(r["entity_id"]): r
                for r in conn.execute(
                    f"""
                    SELECT entity_type, entity_id, label_fr, label_es, label_el, label_en,
                           domain_id, tradition_id, book_id, chapter, weight, cluster_id, x, y, z, vec_q8
                    FROM concept_embeddings
                    WHERE entity_type = 'topic' AND entity_id IN ({sph})
                    """,
                    id_strs,
                )
            }
            for tid in ordered_ids:
                r = ce_map.get(str(tid))
                if r is not None:
                    out_pairs.append((r, counts_by_tid[tid]))
            return out_pairs

        def _fetch_chapter_rows() -> list[tuple[sqlite3.Row, int]]:
            if active_bids is not None:
                if not active_bids:
                    return []
                b_ph = ",".join("?" for _ in active_bids)
                dom_w = "AND domain_id = ?" if flt.domain_id else ""
                dom_p = [flt.domain_id] if flt.domain_id else []
                return [
                    (r, int(r["weight"]))
                    for r in conn.execute(
                        f"""
                        SELECT entity_type, entity_id, label_fr, label_es, label_el, label_en,
                               domain_id, tradition_id, book_id, chapter, weight, cluster_id, x, y, z, vec_q8
                        FROM concept_embeddings
                        WHERE entity_type = 'chapter' AND book_id IN ({b_ph}) {dom_w}
                        ORDER BY book_id ASC, chapter ASC
                        """,
                        [*active_bids, *dom_p],
                    )
                ]
            if fv_vids is not None:
                if not fv_vids:
                    return []
                fv_sql_l, fv_params_l = _filtered_verse_sql(flt)
                allowed_bc = {
                    (int(r[0]), int(r[1])): int(r[2])
                    for r in conn.execute(
                        f"WITH fv AS ({fv_sql_l}) SELECT v.book_id, v.chapter, COUNT(*) "
                        f"FROM fv JOIN verses v ON v.verse_id = fv.verse_id GROUP BY v.book_id, v.chapter",
                        fv_params_l,
                    )
                }
                dom_w = "AND domain_id = ?" if flt.domain_id else ""
                dom_p = [flt.domain_id] if flt.domain_id else []
                out: list[tuple[sqlite3.Row, int]] = []
                for r in conn.execute(
                    f"""
                    SELECT entity_type, entity_id, label_fr, label_es, label_el, label_en,
                           domain_id, tradition_id, book_id, chapter, weight, cluster_id, x, y, z, vec_q8
                    FROM concept_embeddings
                    WHERE entity_type = 'chapter' {dom_w}
                    ORDER BY book_id ASC, chapter ASC
                    """,
                    dom_p,
                ):
                    cnt = allowed_bc.get((int(r["book_id"]), int(r["chapter"])))
                    if cnt:
                        out.append((r, cnt))
                return out

            dom_w = "AND domain_id = ?" if flt.domain_id else ""
            dom_p = [flt.domain_id] if flt.domain_id else []
            return [
                (r, int(r["weight"]))
                for r in conn.execute(
                    f"""
                    SELECT entity_type, entity_id, label_fr, label_es, label_el, label_en,
                           domain_id, tradition_id, book_id, chapter, weight, cluster_id, x, y, z, vec_q8
                    FROM concept_embeddings
                    WHERE entity_type = 'chapter' {dom_w}
                    ORDER BY book_id ASC, chapter ASC
                    """,
                    dom_p,
                )
            ]

        def _fetch_book_rows() -> list[tuple[sqlite3.Row, int]]:
            if active_bids is not None:
                if not active_bids:
                    return []
                b_ph = ",".join("?" for _ in active_bids)
                return [
                    (r, int(r["weight"]))
                    for r in conn.execute(
                        f"""
                        SELECT entity_type, entity_id, label_fr, label_es, label_el, label_en,
                               domain_id, tradition_id, book_id, chapter, weight, cluster_id, x, y, z, vec_q8
                        FROM concept_embeddings
                        WHERE entity_type = 'book' AND book_id IN ({b_ph})
                        ORDER BY book_id ASC
                        """,
                        active_bids,
                    )
                ]
            return [
                (r, int(r["weight"]))
                for r in conn.execute(
                    """
                    SELECT entity_type, entity_id, label_fr, label_es, label_el, label_en,
                           domain_id, tradition_id, book_id, chapter, weight, cluster_id, x, y, z, vec_q8
                    FROM concept_embeddings
                    WHERE entity_type = 'book'
                    ORDER BY book_id ASC
                    """
                )
            ]

        def _fetch_persona_rows() -> list[tuple[sqlite3.Row, int]]:
            if flt.persona_id:
                return [
                    (r, int(r["weight"]))
                    for r in conn.execute(
                        """
                        SELECT entity_type, entity_id, label_fr, label_es, label_el, label_en,
                               domain_id, tradition_id, book_id, chapter, weight, cluster_id, x, y, z, vec_q8
                        FROM concept_embeddings
                        WHERE entity_type = 'persona' AND entity_id = ?
                        """,
                        [flt.persona_id],
                    )
                ]
            return [
                (r, int(r["weight"]))
                for r in conn.execute(
                    """
                    SELECT entity_type, entity_id, label_fr, label_es, label_el, label_en,
                           domain_id, tradition_id, book_id, chapter, weight, cluster_id, x, y, z, vec_q8
                    FROM concept_embeddings
                    WHERE entity_type = 'persona'
                    ORDER BY weight DESC
                    """
                )
            ]

        raw_selected: list[tuple[sqlite3.Row, int]] = []
        if eff_mode == "topics":
            raw_selected = _fetch_topic_rows(limit)
        elif eff_mode == "chapters":
            raw_selected = _fetch_chapter_rows()
        elif eff_mode == "books_personas":
            raw_selected = _fetch_book_rows() + _fetch_persona_rows()
        elif eff_mode == "mixed":
            raw_selected = _fetch_book_rows() + _fetch_topic_rows(min(limit, 240))

        # Requête de similarité live : injecte l'entité correspondante + ses plus proches voisins si hors top-limit
        seed_blob: bytes | None = None
        seed_key: tuple[str, str] | None = None
        if clean_q:
            q_low = clean_q.lower()
            like_pat = f"%{clean_q}%"
            present_keys = {(str(r["entity_type"]), str(r["entity_id"])) for r, _ in raw_selected}
            cand_rows = conn.execute(
                """
                SELECT entity_type, entity_id, label_fr, label_es, label_el, label_en,
                       domain_id, tradition_id, book_id, chapter, weight, cluster_id, x, y, z, vec_q8
                FROM concept_embeddings
                WHERE (label_fr LIKE ? OR label_es LIKE ? OR label_el LIKE ? OR label_en LIKE ?)
                ORDER BY weight DESC
                LIMIT 25
                """,
                [like_pat, like_pat, like_pat, like_pat],
            ).fetchall()
            if not cand_rows:
                # Tentative sur topics_fts
                fts_q = sanitize_fts_query(clean_q, prefix=True)
                if fts_q:
                    fts_tids = [
                        str(r[0])
                        for r in conn.execute(
                            "SELECT topic_id FROM topics_fts WHERE topics_fts MATCH ? LIMIT 10",
                            [fts_q],
                        )
                    ]
                    if fts_tids:
                        fph = ",".join("?" for _ in fts_tids)
                        cand_rows = conn.execute(
                            f"""
                            SELECT entity_type, entity_id, label_fr, label_es, label_el, label_en,
                                   domain_id, tradition_id, book_id, chapter, weight, cluster_id, x, y, z, vec_q8
                            FROM concept_embeddings
                            WHERE entity_type = 'topic' AND entity_id IN ({fph})
                            ORDER BY weight DESC
                            """,
                            fts_tids,
                        ).fetchall()

            def _match_rank(row: sqlite3.Row) -> tuple[int, int]:
                lbls = [str(row[c] or "").lower() for c in ("label_fr", "label_es", "label_el", "label_en")]
                exact = 2 if any(l == q_low for l in lbls) else (1 if any(l.startswith(q_low) for l in lbls) else 0)
                return (exact, int(row["weight"]))

            if cand_rows:
                best_row = max(cand_rows, key=_match_rank)
                seed_blob = bytes(best_row["vec_q8"])
                seed_key = (str(best_row["entity_type"]), str(best_row["entity_id"]))
                if seed_key not in present_keys:
                    raw_selected.insert(0, (best_row, int(best_row["weight"])))
                    present_keys.add(seed_key)
                # Injecte ses voisins sémantiques dans la vue 3D pour contextualiser
                for nr in conn.execute(
                    """
                    SELECT ce.entity_type, ce.entity_id, ce.label_fr, ce.label_es, ce.label_el, ce.label_en,
                           ce.domain_id, ce.tradition_id, ce.book_id, ce.chapter, ce.weight, ce.cluster_id,
                           ce.x, ce.y, ce.z, ce.vec_q8
                    FROM embedding_neighbors en
                    JOIN concept_embeddings ce ON ce.entity_type = en.neighbor_type AND ce.entity_id = en.neighbor_id
                    WHERE en.entity_type = ? AND en.entity_id = ?
                    ORDER BY en.cosine_sim DESC
                    LIMIT 16
                    """,
                    [seed_key[0], seed_key[1]],
                ):
                    nk = (str(nr["entity_type"]), str(nr["entity_id"]))
                    if nk not in present_keys:
                        raw_selected.append((nr, int(nr["weight"])))
                        present_keys.add(nk)

        points: list[dict[str, Any]] = []
        blobs_by_key: dict[tuple[str, str], bytes] = {}
        active_by_type: dict[str, list[str]] = defaultdict(list)
        cluster_acc: dict[int, list[dict[str, Any]]] = defaultdict(list)

        dom_idx_by_id: dict[str, int] = {}
        try:
            for idx_d, dr in enumerate(conn.execute("SELECT domain_id FROM macro_domains ORDER BY sort_order ASC")):
                dom_idx_by_id[str(dr[0])] = idx_d
        except sqlite3.OperationalError:
            pass

        ce_pure_map: dict[tuple[str, str], tuple[float, float, float, float, str, str, int]] = {}
        try:
            for pr in conn.execute(
                "SELECT entity_type, entity_id, x_pure, y_pure, z_pure, ctx_load, era_slug, region_slug, date_mid FROM concept_embeddings_pure"
            ):
                ce_pure_map[(str(pr[0]), str(pr[1]))] = (
                    float(pr[2]), float(pr[3]), float(pr[4]), float(pr[5]),
                    str(pr[6]), str(pr[7]), int(pr[8]),
                )
        except sqlite3.OperationalError:
            ce_pure_map = {}

        for r, eff_w in raw_selected:
            etype = str(r["entity_type"])
            eid = str(r["entity_id"])
            dom = str(r["domain_id"] or "")
            trad = str(r["tradition_id"] or "")
            cid = int(r["cluster_id"])
            dom_color = (
                domain_colors.get(dom)
                or trad_colors.get(trad)
                or ("#eab308" if etype == "persona" else _CLUSTER_PALETTE[cid % len(_CLUSTER_PALETTE)])
            )
            trad_color = trad_colors.get(trad) or dom_color
            clust_color = _CLUSTER_PALETTE[cid % len(_CLUSTER_PALETTE)]

            blob = bytes(r["vec_q8"])
            q_sim = 0.0
            if seed_blob is not None:
                if seed_key == (etype, eid):
                    q_sim = 1.0
                else:
                    q_sim = round(max(0.0, _q8_cosine(seed_blob, blob)), 4)

            p_info = ce_pure_map.get((etype, eid))
            if p_info is not None:
                xp, yp, zp, cload, eslug, rslug, dmid = p_info
            else:
                xp, yp, zp, cload, eslug, rslug, dmid = float(r["x"]), float(r["y"]), float(r["z"]), 0.0, "", "", 0
            era_obj = ERAS_BY_SLUG.get(eslug)
            reg_obj = REGIONS_BY_SLUG.get(rslug)

            pt = {
                "entity_type": etype,
                "id": eid,
                "label_fr": str(r["label_fr"]),
                "label_es": str(r["label_es"]),
                "label_el": str(r["label_el"]),
                "label_en": str(r["label_en"]),
                "domain_id": dom,
                "tradition_id": trad,
                "book_id": int(r["book_id"]),
                "chapter": int(r["chapter"]),
                "weight": int(eff_w),
                "cluster_id": cid,
                "x": float(r["x"]),
                "y": float(r["y"]),
                "z": float(r["z"]),
                "x_pure": xp,
                "y_pure": yp,
                "z_pure": zp,
                "ctx_load": round(cload, 4),
                "era_slug": eslug,
                "region_slug": rslug,
                "date_mid": dmid,
                "era_color": era_obj.color_hex if era_obj else dom_color,
                "region_color": reg_obj.color_hex if reg_obj else dom_color,
                "color_hex": dom_color,
                "tradition_color": trad_color,
                "cluster_color": clust_color,
                "query_sim": q_sim,
            }
            points.append(pt)
            blobs_by_key[(etype, eid)] = blob
            active_by_type[etype].append(eid)
            cluster_acc[cid].append(pt)

        # Récupération rapide des arêtes 3D parmi les points visibles via PK (entity_type, entity_id)
        active_set = set(blobs_by_key.keys())
        pair_best: dict[tuple[tuple[str, str], tuple[str, str]], float] = {}
        for etype, eids in active_by_type.items():
            for chunk_start in range(0, len(eids), 250):
                chunk = eids[chunk_start : chunk_start + 250]
                cph = ",".join("?" for _ in chunk)
                for sr_id, nt, ni, sim_val in conn.execute(
                    f"""
                    SELECT entity_id, neighbor_type, neighbor_id, cosine_sim
                    FROM embedding_neighbors
                    WHERE entity_type = ? AND entity_id IN ({cph}) AND cosine_sim >= ?
                    """,
                    [etype, *chunk, min_sim],
                ):
                    ka = (etype, str(sr_id))
                    kb = (str(nt), str(ni))
                    if kb not in active_set or ka == kb:
                        continue
                    pk = (ka, kb) if ka < kb else (kb, ka)
                    fsim = float(sim_val)
                    if fsim > pair_best.get(pk, -1.0):
                        pair_best[pk] = fsim

        # Plafonne à 3 arêtes par nœud et 750 arêtes au total pour la fluidité 60 FPS
        deg_cnt: Counter[tuple[str, str]] = Counter()
        edges: list[dict[str, Any]] = []
        for (ka, kb), sim_val in sorted(pair_best.items(), key=lambda x: x[1], reverse=True):
            if deg_cnt[ka] >= 3 and deg_cnt[kb] >= 3:
                continue
            deg_cnt[ka] += 1
            deg_cnt[kb] += 1
            edges.append({
                "source_type": ka[0],
                "source_id": ka[1],
                "target_type": kb[0],
                "target_id": kb[1],
                "cosine_sim": round(sim_val, 4),
            })
            if len(edges) >= 750:
                break

        clusters: list[dict[str, Any]] = []
        for cid, items in sorted(cluster_acc.items()):
            top_items = sorted(items, key=lambda p: p["weight"], reverse=True)[:2]
            cx = sum(p["x"] for p in items) / len(items)
            cy = sum(p["y"] for p in items) / len(items)
            cz = sum(p["z"] for p in items) / len(items)
            clusters.append({
                "cluster_id": cid,
                "count": len(items),
                "color_hex": _CLUSTER_PALETTE[cid % len(_CLUSTER_PALETTE)],
                "label_fr": " · ".join(p["label_fr"] for p in top_items),
                "label_es": " · ".join(p["label_es"] or p["label_fr"] for p in top_items),
                "label_el": " · ".join(p["label_el"] or p["label_fr"] for p in top_items),
                "label_en": " · ".join(p["label_en"] or p["label_fr"] for p in top_items),
                "x": round(cx, 4),
                "y": round(cy, 4),
                "z": round(cz, 4),
            })

        res = {
            "meta": emb_meta,
            "mode": eff_mode,
            "point_count": len(points),
            "edge_count": len(edges),
            "points": points,
            "edges": edges,
            "clusters": clusters,
            "eras": [
                {"era_slug": e.era_slug, "era_idx": e.era_idx, "color_hex": e.color_hex, "label_fr": e.label_fr, "label_en": e.label_en}
                for e in ERAS
            ],
            "regions": [
                {"region_slug": reg.region_slug, "region_idx": reg.region_idx, "color_hex": reg.color_hex, "label_fr": reg.label_fr, "label_en": reg.label_en}
                for reg in REGIONS
            ],
            "query_seed": {"entity_type": seed_key[0], "id": seed_key[1]} if seed_key else None,
        }
        with self._lock:
            if len(self._embedding_space_cache) >= 48:
                self._embedding_space_cache.pop(next(iter(self._embedding_space_cache)))
            self._embedding_space_cache[cache_key] = res
        return res

    def get_embedding_neighbors(
        self,
        entity_type: str,
        entity_id: str,
        flt: FilterSpec | None = None,
    ) -> dict[str, Any] | None:
        """Retourne l'entité ciblée et ses voisins sémantiques les plus proches (concepts, chapitres, livres, penseurs)."""
        conn = self._conn()
        try:
            row = conn.execute(
                """
                SELECT entity_type, entity_id, label_fr, label_es, label_el, label_en,
                       domain_id, tradition_id, book_id, chapter, weight, cluster_id, x, y, z
                FROM concept_embeddings
                WHERE entity_type = ? AND entity_id = ?
                """,
                [entity_type, entity_id],
            ).fetchone()
        except sqlite3.OperationalError:
            return None

        if row is None:
            return None

        allowed_bids: set[int] | None = None
        if flt is not None and flt.has_verse_filter():
            bf = self._resolve_book_only_filter(conn, flt)
            if bf is not None:
                allowed_bids = set(bf[0])
            elif flt.tradition not in ("", "all"):
                allowed_bids = self._tradition_book_ids(conn, flt.tradition)

        n_rows = conn.execute(
            """
            SELECT en.neighbor_type, en.neighbor_id, en.rank, en.cosine_sim,
                   ce.label_fr, ce.label_es, ce.label_el, ce.label_en,
                   ce.domain_id, ce.tradition_id, ce.book_id, ce.chapter, ce.weight, ce.cluster_id
            FROM embedding_neighbors en
            JOIN concept_embeddings ce
              ON ce.entity_type = en.neighbor_type AND ce.entity_id = en.neighbor_id
            WHERE en.entity_type = ? AND en.entity_id = ?
            ORDER BY en.neighbor_type ASC, en.rank ASC
            """,
            [entity_type, entity_id],
        ).fetchall()

        chaps_to_preview = [
            (int(nr["book_id"]), int(nr["chapter"]))
            for nr in n_rows
            if nr["neighbor_type"] == "chapter"
        ]
        preview_map: dict[tuple[int, int], str] = {}
        for bid, ch in chaps_to_preview:
            vr = conn.execute(
                """
                SELECT vt.text
                FROM verses v
                JOIN verse_texts vt ON vt.verse_id = v.verse_id
                WHERE v.book_id = ? AND v.chapter = ? AND vt.lang_code IN ('fr', 'en')
                ORDER BY v.verse ASC, (vt.lang_code = 'fr') DESC
                LIMIT 1
                """,
                [bid, ch],
            ).fetchone()
            if vr:
                preview_map[(bid, ch)] = str(vr[0])[:180]

        grouped: dict[str, list[dict[str, Any]]] = {
            "similar_topics": [],
            "similar_chapters": [],
            "similar_books": [],
            "similar_personas": [],
        }
        group_key_map = {
            "topic": "similar_topics",
            "chapter": "similar_chapters",
            "book": "similar_books",
            "persona": "similar_personas",
        }
        for nr in n_rows:
            nt = str(nr["neighbor_type"])
            gk = group_key_map.get(nt)
            if not gk:
                continue
            nbid = int(nr["book_id"])
            nch = int(nr["chapter"])
            in_filter = True if (allowed_bids is None or nbid == 0 or nbid in allowed_bids) else False
            grouped[gk].append({
                "entity_type": nt,
                "id": str(nr["neighbor_id"]),
                "rank": int(nr["rank"]),
                "cosine_sim": round(float(nr["cosine_sim"]), 4),
                "label_fr": str(nr["label_fr"]),
                "label_es": str(nr["label_es"]),
                "label_el": str(nr["label_el"]),
                "label_en": str(nr["label_en"]),
                "domain_id": str(nr["domain_id"] or ""),
                "tradition_id": str(nr["tradition_id"] or ""),
                "book_id": nbid,
                "chapter": nch,
                "weight": int(nr["weight"]),
                "cluster_id": int(nr["cluster_id"]),
                "in_active_filter": in_filter,
                "preview_fr": preview_map.get((nbid, nch), ""),
            })

        convergent_cross_era: list[dict[str, Any]] = []
        opposing_targets: list[dict[str, Any]] = []
        axis_map = {a.axis_key: a.label_fr for a in POLAR_AXES}
        try:
            for cc in conn.execute(
                """
                SELECT cc.dst_type, cc.dst_id, cc.relation_kind, cc.raw_sim, cc.pure_sim, cc.polarity, cc.axis_key,
                       ce.label_fr, ce.label_en, ce.book_id, ce.chapter, ce.domain_id
                FROM cross_context_links cc
                JOIN concept_embeddings ce ON ce.entity_type = cc.dst_type AND ce.entity_id = cc.dst_id
                WHERE cc.src_type = ? AND cc.src_id = ?
                ORDER BY cc.relation_kind ASC, cc.rank ASC
                """,
                [entity_type, entity_id],
            ):
                item = {
                    "entity_type": str(cc["dst_type"]),
                    "id": str(cc["dst_id"]),
                    "label_fr": str(cc["label_fr"]),
                    "label_en": str(cc["label_en"]),
                    "book_id": int(cc["book_id"]),
                    "chapter": int(cc["chapter"]),
                    "domain_id": str(cc["domain_id"] or ""),
                    "raw_sim": round(float(cc["raw_sim"]), 4),
                    "pure_sim": round(float(cc["pure_sim"]), 4),
                    "polarity": round(float(cc["polarity"]), 4),
                    "axis_key": str(cc["axis_key"]),
                    "axis_label_fr": axis_map.get(str(cc["axis_key"]), str(cc["axis_key"])),
                }
                if cc["relation_kind"] == "convergence":
                    convergent_cross_era.append(item)
                else:
                    opposing_targets.append(item)
        except sqlite3.OperationalError:
            pass

        hist_ctx = (
            self._get_hist_ctx_row(conn, int(row["book_id"]), max(1, int(row["chapter"] or 1)))
            if int(row["book_id"] or 0) > 0
            else None
        )

        return {
            "entity": {
                "entity_type": str(row["entity_type"]),
                "id": str(row["entity_id"]),
                "label_fr": str(row["label_fr"]),
                "label_es": str(row["label_es"]),
                "label_el": str(row["label_el"]),
                "label_en": str(row["label_en"]),
                "domain_id": str(row["domain_id"] or ""),
                "tradition_id": str(row["tradition_id"] or ""),
                "book_id": int(row["book_id"]),
                "chapter": int(row["chapter"]),
                "weight": int(row["weight"]),
                "cluster_id": int(row["cluster_id"]),
                "x": float(row["x"]),
                "y": float(row["y"]),
                "z": float(row["z"]),
            },
            "historical_context": hist_ctx,
            "convergent_cross_era": convergent_cross_era,
            "opposing_targets": opposing_targets,
            **grouped,
        }

    def _fold_query_token(self, tok: str) -> str:
        nfd = unicodedata.normalize("NFD", tok.lower())
        stripped = "".join("σ" if c == "ς" else c for c in nfd if unicodedata.category(c) != "Mn")
        return stripped.translate(_LATIN_FOLD_TABLE)

    def _load_verse_umap_store(self, conn: sqlite3.Connection) -> dict[str, Any] | None:
        """Charge et met en cache les 36 812 coordonnées UMAP 3D + vecteurs q8 64D (~5,5 Mo RAM)."""
        with self._lock:
            if self._verse_umap_cache is not None:
                return self._verse_umap_cache

        try:
            has_row = conn.execute("SELECT 1 FROM verse_umap LIMIT 1").fetchone()
        except sqlite3.OperationalError:
            return None
        if not has_row:
            return None

        emb_meta = {
            str(r[0]): str(r[1])
            for r in conn.execute("SELECT key, value FROM embedding_meta").fetchall()
        }
        domains = [
            {
                "domain_idx": idx,
                "domain_id": str(r["domain_id"]),
                "color_hex": str(r["color_hex"]),
                "name_fr": str(r["name_fr"]),
                "name_es": str(r["name_es"]),
                "name_el": str(r["name_el"]),
                "name_en": str(r["name_en"]),
            }
            for idx, r in enumerate(
                conn.execute("SELECT * FROM macro_domains ORDER BY sort_order ASC").fetchall()
            )
        ]
        dom_id_to_idx = {d["domain_id"]: d["domain_idx"] for d in domains}

        trad_colors: dict[str, str] = {}
        try:
            trad_colors = {
                str(r[0]): str(r[1])
                for r in conn.execute("SELECT tradition_id, color_hex FROM traditions").fetchall()
            }
        except sqlite3.OperationalError:
            pass

        books_palette: dict[str, dict[str, Any]] = {}
        for r in conn.execute("SELECT book_id, testament, category_key, usfm_code, name_fr, name_es, name_el, name_en FROM books"):
            bid = int(r["book_id"])
            if 1 <= bid <= 66:
                tr_id = "protestant"
            elif 101 <= bid <= 107:
                tr_id = "catholic"
            elif 108 <= bid <= 112:
                tr_id = "orthodox"
            else:
                tr_id = ""
            books_palette[str(bid)] = {
                "testament": str(r["testament"]),
                "tradition_id": tr_id,
                "color_hex": trad_colors.get(tr_id) or "#475569",
                "usfm_code": str(r["usfm_code"]),
                "name_fr": str(r["name_fr"]),
                "name_es": str(r["name_es"]),
                "name_el": str(r["name_el"]),
                "name_en": str(r["name_en"]),
            }

        try:
            for bid_r, tr_id_r in conn.execute(
                "SELECT book_id, tradition_id FROM book_traditions WHERE tradition_id NOT IN ('christianity') ORDER BY book_id ASC"
            ):
                sb = str(bid_r)
                if sb in books_palette and not books_palette[sb]["tradition_id"]:
                    tid = str(tr_id_r)
                    books_palette[sb]["tradition_id"] = tid
                    if tid in trad_colors:
                        books_palette[sb]["color_hex"] = trad_colors[tid]
        except sqlite3.OperationalError:
            pass

        clusters = [
            dict(r)
            for r in conn.execute("SELECT * FROM verse_umap_clusters ORDER BY cluster_id ASC").fetchall()
        ]

        rows_list: list[tuple[int, int, int, int, int, int, int, int, int, memoryview, float]] = []
        row_by_vid: dict[int, int] = {}
        for idx, r in enumerate(
            conn.execute(
                "SELECT verse_id, book_id, chapter, verse, domain_idx, cluster_id, x_q16, y_q16, z_q16, vec_q8 "
                "FROM verse_umap ORDER BY verse_id ASC"
            )
        ):
            vid = int(r[0])
            blob = bytes(r[9])
            mv = memoryview(blob).cast("b")
            nrm = math.sqrt(sum(x * x for x in mv)) or 1.0
            rows_list.append((
                vid, int(r[1]), int(r[2]), int(r[3]), int(r[4]), int(r[5]),
                int(r[6]), int(r[7]), int(r[8]), mv, 1.0 / nrm,
            ))
            row_by_vid[vid] = idx

        store = {
            "meta": emb_meta,
            "domains": domains,
            "dom_id_to_idx": dom_id_to_idx,
            "books_palette": books_palette,
            "clusters": clusters,
            "rows": rows_list,
            "row_by_vid": row_by_vid,
        }
        with self._lock:
            self._verse_umap_cache = store
        return store

    def _embed_free_query(self, conn: sqlite3.Connection, query: str, dim: int = 64) -> list[float] | None:
        raw_toks = [self._fold_query_token(t) for t in _FTS_TOKEN_RE.findall(query)]
        toks = [t for t in raw_toks if len(t) >= 3]
        if not toks:
            return None
        ph = ",".join("?" for _ in toks)
        try:
            vrows = conn.execute(
                f"SELECT token, idf, vec_q8 FROM vocab_embeddings WHERE token IN ({ph})",
                toks,
            ).fetchall()
        except sqlite3.OperationalError:
            return None
        if not vrows:
            return None
        acc = [0.0] * dim
        for _tok, idf_val, blob in vrows:
            mv = memoryview(bytes(blob)).cast("b")
            w = float(idf_val) / (math.sqrt(sum(x * x for x in mv)) or 1.0)
            for j in range(min(dim, len(mv))):
                acc[j] += float(mv[j]) * w
        norm = math.sqrt(sum(x * x for x in acc))
        if norm <= 1e-8:
            return None
        return [x / norm for x in acc]

    def _filter_umap_rows(
        self,
        conn: sqlite3.Connection,
        store: dict[str, Any],
        flt: FilterSpec,
    ) -> list[tuple[Any, ...]]:
        """Filtre les lignes verse_umap dans l'ordre strict verse_id ASC."""
        all_rows = store["rows"]
        dom_idx_flt = store["dom_id_to_idx"].get(flt.domain_id) if flt.domain_id else None
        bf = self._resolve_book_only_filter(conn, flt)
        if not flt.has_verse_filter() and dom_idx_flt is None:
            return all_rows
        if bf is not None:
            bid_set = set(bf[0])
            if dom_idx_flt is not None:
                return [r for r in all_rows if r[1] in bid_set and r[4] == dom_idx_flt]
            return [r for r in all_rows if r[1] in bid_set]
        if not flt.has_verse_filter() and dom_idx_flt is not None:
            return [r for r in all_rows if r[4] == dom_idx_flt]
        fv_sql, fv_params = _filtered_verse_sql(flt)
        allowed_vids = {int(r[0]) for r in conn.execute(fv_sql, fv_params)}
        if dom_idx_flt is not None:
            return [r for r in all_rows if r[0] in allowed_vids and r[4] == dom_idx_flt]
        return [r for r in all_rows if r[0] in allowed_vids]

    def _load_verse_pure_store(self, conn: sqlite3.Connection) -> dict[str, Any] | None:
        """Charge et met en cache les coordonnées UMAP pures + vecteurs 64D décontextualisés (~3,8 Mo)."""
        with self._lock:
            if self._verse_pure_cache is not None:
                return self._verse_pure_cache
        try:
            has_row = conn.execute("SELECT 1 FROM verse_umap_pure LIMIT 1").fetchone()
        except sqlite3.OperationalError:
            return None
        if not has_row:
            return None

        rows_list: list[tuple[int, int, int, int, int, int, int, memoryview, float]] = []
        by_vid: dict[int, tuple[int, int, int, int, int, int, int, memoryview, float]] = {}
        for r in conn.execute(
            "SELECT verse_id, x_pure_q16, y_pure_q16, z_pure_q16, ctx_load_u8, era_idx, region_idx, vec_pure_q8 "
            "FROM verse_umap_pure ORDER BY verse_id ASC"
        ):
            vid = int(r[0])
            blob = bytes(r[7])
            mv = memoryview(blob).cast("b")
            nrm = math.sqrt(sum(x * x for x in mv)) or 1.0
            rec = (vid, int(r[1]), int(r[2]), int(r[3]), int(r[4]), int(r[5]), int(r[6]), mv, 1.0 / nrm)
            rows_list.append(rec)
            by_vid[vid] = rec

        pstore = {"rows": rows_list, "by_vid": by_vid}
        with self._lock:
            self._verse_pure_cache = pstore
        return pstore

    def get_verses_umap_space(self, flt: FilterSpec, query: str = "") -> dict[str, Any]:
        """Retourne les 36 812 versets UMAP encodés en binaire base64 (16 o/verset) + recherche sémantique libre."""
        conn = self._conn()
        store = self._load_verse_umap_store(conn)
        if store is None:
            return {
                "meta": {},
                "point_count": 0,
                "packed_b64": "",
                "clusters": [],
                "domains": [],
                "books_palette": {},
                "semantic_hits": [],
                "query_focus": None,
            }

        clean_q = query.strip()
        all_rows = store["rows"]
        active_rows = self._filter_umap_rows(conn, store, flt)

        with self._lock:
            base_cached = self._verses_umap_resp_cache.get(flt)
        if base_cached is None:
            buf = bytearray(len(active_rows) * 16)
            for i, r in enumerate(active_rows):
                struct.pack_into(
                    "<IhhhHBBBB",
                    buf,
                    i * 16,
                    r[0],
                    r[6],
                    r[7],
                    r[8],
                    r[1],
                    min(255, r[2]),
                    min(255, r[3]),
                    r[4],
                    r[5],
                )
            base_cached = {
                "meta": store["meta"],
                "point_count": len(active_rows),
                "packed_b64": base64.b64encode(buf).decode("ascii"),
                "clusters": store["clusters"],
                "domains": store["domains"],
                "books_palette": store["books_palette"],
            }
            with self._lock:
                if len(self._verses_umap_resp_cache) >= 24:
                    self._verses_umap_resp_cache.pop(next(iter(self._verses_umap_resp_cache)))
                self._verses_umap_resp_cache[flt] = base_cached

        semantic_hits: list[dict[str, Any]] = []
        query_focus: dict[str, float] | None = None
        if clean_q:
            q_vec = self._embed_free_query(conn, clean_q)
            top_scored: list[tuple[float, tuple[Any, ...]]] = []
            if q_vec is not None and active_rows:
                scored_iter = ((sum(map(mul, q_vec, r[9])) * r[10], r) for r in active_rows)
                top_scored = heapq.nlargest(25, scored_iter, key=lambda x: x[0])
            else:
                fts_q = sanitize_fts_query(clean_q, prefix=True)
                if fts_q:
                    active_vid_set = {r[0] for r in active_rows}
                    row_by_vid = store["row_by_vid"]
                    matched_vids: list[int] = []
                    for vr in conn.execute(
                        "SELECT verse_id FROM verses_fts WHERE lang_code IN ('fr', 'en') AND verses_fts MATCH ? LIMIT 80",
                        [fts_q],
                    ):
                        iv = int(vr[0])
                        if iv in active_vid_set and iv in row_by_vid and iv not in matched_vids:
                            matched_vids.append(iv)
                            if len(matched_vids) >= 25:
                                break
                    for idx_m, iv in enumerate(matched_vids):
                        top_scored.append((max(0.4, 0.96 - idx_m * 0.02), all_rows[row_by_vid[iv]]))

            if top_scored:
                hit_vids = [r[0] for _sc, r in top_scored]
                hph = ",".join("?" for _ in hit_vids)
                usfm_map = {
                    int(vr[0]): str(vr[1])
                    for vr in conn.execute(f"SELECT verse_id, usfm_ref FROM verses WHERE verse_id IN ({hph})", hit_vids)
                }
                prev_map: dict[int, str] = {}
                for vr in conn.execute(
                    f"SELECT verse_id, lang_code, text FROM verse_texts WHERE verse_id IN ({hph}) AND lang_code IN ('fr', 'en')",
                    hit_vids,
                ):
                    iv = int(vr[0])
                    if str(vr[1]) == "fr" or iv not in prev_map:
                        prev_map[iv] = str(vr[2])[:180]

                for sc, r in top_scored:
                    vid = r[0]
                    semantic_hits.append({
                        "verse_id": vid,
                        "book_id": r[1],
                        "chapter": r[2],
                        "verse": r[3],
                        "usfm_ref": usfm_map.get(vid, f"{r[1]} {r[2]}:{r[3]}"),
                        "cosine_sim": round(float(sc), 4),
                        "x": round(r[6] / 32767.0, 5),
                        "y": round(r[7] / 32767.0, 5),
                        "z": round(r[8] / 32767.0, 5),
                        "preview": prev_map.get(vid, ""),
                    })
                top0 = semantic_hits[0]
                query_focus = {"x": top0["x"], "y": top0["y"], "z": top0["z"]}

        return {
            **base_cached,
            "semantic_hits": semantic_hits,
            "query_focus": query_focus,
        }

    def get_verses_umap_pure(
        self,
        flt: FilterSpec,
        query: str = "",
        alpha: float = 1.0,
        modern_profile: str = "",
    ) -> dict[str, Any]:
        """Retourne les positions UMAP pures (<hhhBB, 8 o/verset) alignées 1-pour-1 + recherche décontextualisée."""
        conn = self._conn()
        store = self._load_verse_umap_store(conn)
        pstore = self._load_verse_pure_store(conn)
        eras_list = [
            {"era_idx": e.era_idx, "era_slug": e.era_slug, "color_hex": e.color_hex, "label_fr": e.label_fr, "label_en": e.label_en}
            for e in ERAS
        ]
        regions_list = [
            {"region_idx": reg.region_idx, "region_slug": reg.region_slug, "color_hex": reg.color_hex, "label_fr": reg.label_fr, "label_en": reg.label_en}
            for reg in REGIONS
        ]
        if store is None or pstore is None:
            return {
                "point_count": 0,
                "packed_pure_b64": "",
                "eras": eras_list,
                "regions": regions_list,
                "semantic_hits": [],
                "query_focus": None,
            }

        active_raw = self._filter_umap_rows(conn, store, flt)
        by_vid = pstore["by_vid"]

        with self._lock:
            base_cached = self._verses_pure_resp_cache.get(flt)
        if base_cached is None:
            buf = bytearray(len(active_raw) * 8)
            for i, raw_r in enumerate(active_raw):
                vid = int(raw_r[0])
                pr = by_vid.get(vid)
                if pr is not None:
                    xp, yp, zp, load_u8, e_idx, r_idx = pr[1], pr[2], pr[3], pr[4], pr[5], pr[6]
                else:
                    xp, yp, zp, load_u8, e_idx, r_idx = raw_r[6], raw_r[7], raw_r[8], 0, 0, 0
                packed_meta = ((e_idx & 0x0F) << 4) | (r_idx & 0x0F)
                struct.pack_into("<hhhBB", buf, i * 8, xp, yp, zp, load_u8, packed_meta)

            base_cached = {
                "point_count": len(active_raw),
                "packed_pure_b64": base64.b64encode(buf).decode("ascii"),
                "eras": eras_list,
                "regions": regions_list,
            }
            with self._lock:
                if len(self._verses_pure_resp_cache) >= 24:
                    self._verses_pure_resp_cache.pop(next(iter(self._verses_pure_resp_cache)))
                self._verses_pure_resp_cache[flt] = base_cached

        eff_alpha = max(0.0, min(1.0, float(alpha)))
        clean_q = query.strip()
        semantic_hits: list[dict[str, Any]] = []
        query_focus: dict[str, float] | None = None

        if clean_q and active_raw:
            q_vec = self._embed_free_query(conn, clean_q)
            m_vecs = self._get_modern_profile_vecs(conn) if modern_profile else {}
            m_u64 = m_vecs.get(modern_profile.strip(), ([], []))[1] if modern_profile else []
            top_scored: list[tuple[float, tuple[Any, ...], Any]] = []
            if q_vec is not None:
                scored_rows = []
                for rr in active_raw:
                    vid = int(rr[0])
                    pr = by_vid.get(vid)
                    raw_dot = sum(map(mul, q_vec, rr[9])) * rr[10]
                    if pr is not None:
                        pure_dot = sum(map(mul, q_vec, pr[7])) * pr[8]
                        sc = (1.0 - eff_alpha) * raw_dot + eff_alpha * pure_dot
                        if m_u64 and len(m_u64) == len(pr[7]):
                            mod_dot = sum(map(mul, m_u64, pr[7])) * pr[8]
                            sc += 0.16 * mod_dot
                    else:
                        sc = raw_dot
                    scored_rows.append((sc, rr, pr))
                top_scored = heapq.nlargest(25, scored_rows, key=lambda x: x[0])

            if top_scored:
                hit_vids = [int(rr[0]) for _sc, rr, _pr in top_scored]
                hph = ",".join("?" for _ in hit_vids)
                usfm_map = {
                    int(vr[0]): str(vr[1])
                    for vr in conn.execute(f"SELECT verse_id, usfm_ref FROM verses WHERE verse_id IN ({hph})", hit_vids)
                }
                prev_map: dict[int, str] = {}
                for vr in conn.execute(
                    f"SELECT verse_id, lang_code, text FROM verse_texts WHERE verse_id IN ({hph}) AND lang_code IN ('fr', 'en')",
                    hit_vids,
                ):
                    iv = int(vr[0])
                    if str(vr[1]) == "fr" or iv not in prev_map:
                        prev_map[iv] = str(vr[2])[:180]
                for sc, rr, pr in top_scored:
                    vid = int(rr[0])
                    xr = rr[6] / 32767.0
                    yr = rr[7] / 32767.0
                    zr = rr[8] / 32767.0
                    if pr is not None:
                        xp, yp, zp = pr[1] / 32767.0, pr[2] / 32767.0, pr[3] / 32767.0
                    else:
                        xp, yp, zp = xr, yr, zr
                    xi = (1.0 - eff_alpha) * xr + eff_alpha * xp
                    yi = (1.0 - eff_alpha) * yr + eff_alpha * yp
                    zi = (1.0 - eff_alpha) * zr + eff_alpha * zp
                    semantic_hits.append({
                        "verse_id": vid,
                        "book_id": rr[1],
                        "chapter": rr[2],
                        "verse": rr[3],
                        "usfm_ref": usfm_map.get(vid, f"{rr[1]} {rr[2]}:{rr[3]}"),
                        "cosine_sim": round(float(sc), 4),
                        "x": round(xi, 5),
                        "y": round(yi, 5),
                        "z": round(zi, 5),
                        "ctx_load_pct": round(100.0 * pr[4] / 255.0, 1) if pr is not None else 0.0,
                        "preview": prev_map.get(vid, ""),
                    })
                top0 = semantic_hits[0]
                query_focus = {"x": top0["x"], "y": top0["y"], "z": top0["z"]}

        return {
            **base_cached,
            "alpha": round(eff_alpha, 3),
            "semantic_hits": semantic_hits,
            "query_focus": query_focus,
        }

    def get_verse_umap_neighbors(
        self,
        verse_id: int,
        langs: list[str],
        flt: FilterSpec | None = None,
        top_k: int = 12,
        alpha: float = 0.0,
        modern_profile: str = "",
    ) -> dict[str, Any] | None:
        """Retourne le verset ciblé hydraté, voisins (brut/pur selon α), convergences trans-époques & oppositions."""
        conn = self._conn()
        store = self._load_verse_umap_store(conn)
        if store is None:
            return None
        row_idx = store["row_by_vid"].get(int(verse_id))
        if row_idx is None:
            return None

        pstore = self._load_verse_pure_store(conn)
        p_by_vid = pstore["by_vid"] if pstore is not None else {}
        eff_alpha = max(0.0, min(1.0, float(alpha)))

        all_rows = store["rows"]
        src_r = all_rows[row_idx]
        src_p = p_by_vid.get(int(src_r[0]))
        src_raw_u = [float(x) * src_r[10] for x in src_r[9]]
        src_pure_u = [float(x) * src_p[8] for x in src_p[7]] if src_p is not None else src_raw_u

        if eff_alpha > 0.05 and src_p is not None and p_by_vid:
            def _score_row(r: tuple[Any, ...]) -> tuple[float, tuple[Any, ...]]:
                r_dot = sum(map(mul, src_raw_u, r[9])) * r[10]
                pr = p_by_vid.get(int(r[0]))
                p_dot = (sum(map(mul, src_pure_u, pr[7])) * pr[8]) if pr is not None else r_dot
                return ((1.0 - eff_alpha) * r_dot + eff_alpha * p_dot, r)
            top_cands = heapq.nlargest(
                48,
                (_score_row(r) for r in all_rows if r[0] != src_r[0]),
                key=lambda x: x[0],
            )
        else:
            top_cands = heapq.nlargest(
                48,
                ((sum(map(mul, src_raw_u, r[9])) * r[10], r) for r in all_rows if r[0] != src_r[0]),
                key=lambda x: x[0],
            )

        cross_ch: list[tuple[float, tuple[Any, ...]]] = []
        same_ch: list[tuple[float, tuple[Any, ...]]] = []
        for sc, r in top_cands:
            if r[1] == src_r[1] and r[2] == src_r[2]:
                same_ch.append((sc, r))
            else:
                cross_ch.append((sc, r))

        chosen = cross_ch[:8] + same_ch[: max(0, top_k - len(cross_ch[:8]))]
        if len(chosen) < top_k:
            seen_vids = {r[0] for _s, r in chosen}
            for sc, r in top_cands:
                if r[0] not in seen_vids:
                    chosen.append((sc, r))
                    seen_vids.add(r[0])
                    if len(chosen) >= top_k:
                        break
        chosen.sort(key=lambda x: x[0], reverse=True)

        vrow = conn.execute(
            "SELECT verse_id, book_id, chapter, verse, usfm_ref, osis_ref FROM verses WHERE verse_id = ?",
            [src_r[0]],
        ).fetchall()
        hydrated = self._hydrate_verses(conn, vrow, langs)
        self._attach_divergences(conn, hydrated)
        hist_ctx = self._get_hist_ctx_row(conn, src_r[1], src_r[2])
        self._attach_context_and_2026(conn, hydrated, modern_profile=modern_profile.strip(), hist_ctx_override=hist_ctx)
        target_v = hydrated[0] if hydrated else {"verse_id": src_r[0], "book_id": src_r[1], "chapter": src_r[2], "verse": src_r[3], "texts": {}, "topics": [], "divergences": []}
        target_v["x"] = round(src_r[6] / 32767.0, 5)
        target_v["y"] = round(src_r[7] / 32767.0, 5)
        target_v["z"] = round(src_r[8] / 32767.0, 5)
        target_v["x_pure"] = round(src_p[1] / 32767.0, 5) if src_p is not None else target_v["x"]
        target_v["y_pure"] = round(src_p[2] / 32767.0, 5) if src_p is not None else target_v["y"]
        target_v["z_pure"] = round(src_p[3] / 32767.0, 5) if src_p is not None else target_v["z"]
        target_v["cluster_id"] = src_r[5]

        # Convergences trans-époques pures
        convergent_cross_era: list[dict[str, Any]] = []
        opposing_verses: list[dict[str, Any]] = []
        raw_by_vid = {int(r[0]): r for r in all_rows}
        if src_p is not None and pstore is not None:
            src_era_idx = src_p[5]
            src_bid = src_r[1]
            p_cands = heapq.nlargest(
                18,
                (
                    (sum(map(mul, src_pure_u, pr[7])) * pr[8], pr)
                    for pr in pstore["rows"]
                    if pr[5] != src_era_idx and raw_by_vid.get(pr[0], src_r)[1] != src_bid
                ),
                key=lambda x: x[0],
            )
            conv_picked = []
            for p_sim, pr in p_cands:
                rr = raw_by_vid.get(pr[0])
                if rr is None:
                    continue
                r_sim = sum(map(mul, src_raw_u, rr[9])) * rr[10]
                conv_picked.append((p_sim + 0.25 * max(0.0, p_sim - r_sim), p_sim, r_sim, rr, pr))
            conv_picked.sort(key=lambda x: x[0], reverse=True)
            conv_picked = conv_picked[:5]

            # Oppositions via chapitres opposés précalculés dans cross_context_links
            axes_store = self._get_polar_axes_store(conn)
            dom_axis = None
            src_ax_score = 0.0
            if axes_store:
                for ax in axes_store:
                    sc_a = sum(src_pure_u[i] * ax["u64"][i] for i in range(min(len(src_pure_u), len(ax["u64"]))))
                    if dom_axis is None or abs(sc_a) > abs(src_ax_score):
                        dom_axis = ax
                        src_ax_score = sc_a

            opp_chaps: list[tuple[int, int, str, float]] = []
            try:
                for lr in conn.execute(
                    """
                    SELECT ce.book_id, ce.chapter, cc.axis_key, cc.polarity
                    FROM cross_context_links cc
                    JOIN concept_embeddings ce ON ce.entity_type = cc.dst_type AND ce.entity_id = cc.dst_id
                    WHERE cc.src_type = 'chapter' AND cc.src_id = ? AND cc.relation_kind = 'opposition'
                    ORDER BY cc.rank ASC
                    LIMIT 4
                    """,
                    [f"{src_r[1]}:{src_r[2]}"],
                ):
                    if int(lr["book_id"]) > 0:
                        opp_chaps.append((int(lr["book_id"]), int(lr["chapter"]), str(lr["axis_key"]), float(lr["polarity"])))
            except sqlite3.OperationalError:
                opp_chaps = []

            opp_vids_picked: list[tuple[float, str, tuple[Any, ...], Any]] = []
            if opp_chaps:
                opp_where = " OR ".join("(book_id = ? AND chapter = ?)" for _ in opp_chaps)
                opp_params: list[int] = []
                for obid, och, _ak, _pol in opp_chaps:
                    opp_params.extend([obid, och])
                chap_axis_lookup = {(obid, och): ak for obid, och, ak, _p in opp_chaps}
                axes_by_key = {ax["axis_key"]: ax for ax in axes_store}
                for ov_r in conn.execute(
                    f"SELECT verse_id, book_id, chapter FROM verses WHERE {opp_where} LIMIT 120",
                    opp_params,
                ):
                    ovid = int(ov_r[0])
                    pr_o = p_by_vid.get(ovid)
                    rr_o = raw_by_vid.get(ovid)
                    if pr_o is None or rr_o is None:
                        continue
                    ak = chap_axis_lookup.get((int(ov_r[1]), int(ov_r[2])), dom_axis["axis_key"] if dom_axis else "")
                    ax_obj = axes_by_key.get(ak, dom_axis)
                    pol_score = 0.0
                    if ax_obj is not None:
                        u64 = ax_obj["u64"]
                        s_proj = sum(src_pure_u[i] * u64[i] for i in range(len(u64)))
                        d_proj = sum((pr_o[7][i] * pr_o[8]) * u64[i] for i in range(len(u64)))
                        pol_score = (s_proj - d_proj) if s_proj >= 0 else (d_proj - s_proj)
                    opp_vids_picked.append((pol_score, ax_obj["label_fr"] if ax_obj else ak, rr_o, pr_o))
                opp_vids_picked.sort(key=lambda x: x[0], reverse=True)
                opp_vids_picked = opp_vids_picked[:5]
        else:
            conv_picked = []
            opp_vids_picked = []

        nb_vids = [r[0] for _sc, r in chosen]
        extra_vids = [rr[0] for *_rest, rr, _pr in conv_picked] + [rr[0] for *_rest, rr, _pr in opp_vids_picked]
        all_fetch_vids = list(dict.fromkeys([*nb_vids, *extra_vids]))
        usfm_map: dict[int, str] = {}
        prev_map: dict[int, str] = {}
        if all_fetch_vids:
            nph = ",".join("?" for _ in all_fetch_vids)
            usfm_map = {
                int(vr[0]): str(vr[1])
                for vr in conn.execute(f"SELECT verse_id, usfm_ref FROM verses WHERE verse_id IN ({nph})", all_fetch_vids)
            }
            for vr in conn.execute(
                f"SELECT verse_id, lang_code, text FROM verse_texts WHERE verse_id IN ({nph}) AND lang_code IN ('fr', 'en')",
                all_fetch_vids,
            ):
                iv = int(vr[0])
                if str(vr[1]) == "fr" or iv not in prev_map:
                    prev_map[iv] = str(vr[2])[:200]

        similar_verses: list[dict[str, Any]] = []
        b_pal = store["books_palette"]
        for sc, r in chosen:
            vid = r[0]
            bmeta = b_pal.get(str(r[1]), {})
            similar_verses.append({
                "verse_id": vid,
                "book_id": r[1],
                "chapter": r[2],
                "verse": r[3],
                "usfm_ref": usfm_map.get(vid, f"{r[1]} {r[2]}:{r[3]}"),
                "tradition_id": bmeta.get("tradition_id", ""),
                "book_name_fr": bmeta.get("name_fr", ""),
                "cosine_sim": round(float(sc), 4),
                "x": round(r[6] / 32767.0, 5),
                "y": round(r[7] / 32767.0, 5),
                "z": round(r[8] / 32767.0, 5),
                "preview_fr": prev_map.get(vid, ""),
            })

        for _boost, p_sim, r_sim, rr, _pr in conv_picked:
            vid = int(rr[0])
            cctx = self._get_hist_ctx_row(conn, rr[1], rr[2])
            convergent_cross_era.append({
                "verse_id": vid,
                "book_id": rr[1],
                "chapter": rr[2],
                "verse": rr[3],
                "usfm_ref": usfm_map.get(vid, f"{rr[1]} {rr[2]}:{rr[3]}"),
                "raw_sim": round(float(r_sim), 4),
                "pure_sim": round(float(p_sim), 4),
                "era_label_fr": cctx["era_label_fr"],
                "place_label_fr": cctx["place_label_fr"],
                "date_start": cctx["date_start"],
                "preview_fr": prev_map.get(vid, ""),
            })

        for p_sc, ax_lbl, rr, _pr in opp_vids_picked:
            vid = int(rr[0])
            cctx = self._get_hist_ctx_row(conn, rr[1], rr[2])
            opposing_verses.append({
                "verse_id": vid,
                "book_id": rr[1],
                "chapter": rr[2],
                "verse": rr[3],
                "usfm_ref": usfm_map.get(vid, f"{rr[1]} {rr[2]}:{rr[3]}"),
                "axis_label_fr": ax_lbl,
                "tension_score": round(float(p_sc), 4),
                "era_label_fr": cctx["era_label_fr"],
                "preview_fr": prev_map.get(vid, ""),
            })

        return {
            "verse": target_v,
            "historical_context": hist_ctx,
            "similar_verses": similar_verses,
            "convergent_cross_era": convergent_cross_era,
            "opposing_verses": opposing_verses,
        }

    def get_interlinear(
        self,
        verse_id: int | None = None,
        book_id: int | None = None,
        chapter: int | None = None,
    ) -> dict[str, Any]:
        """Retourne l'analyse interlinéaire mot à mot Strong + MorphHB/MorphGNT + écarts TR ↔ SBLGNT."""
        conn = self._conn()
        try:
            if verse_id is not None:
                m_rows = conn.execute(
                    """
                    SELECT v.verse_id, v.book_id, v.chapter, v.verse, v.usfm_ref,
                           vm.src_lang, vm.tokens_tsv, vm.sblgnt_text, vm.tr_sbl_diff
                    FROM verse_morphology vm
                    JOIN verses v ON v.verse_id = vm.verse_id
                    WHERE vm.verse_id = ?
                    """,
                    [int(verse_id)],
                ).fetchall()
            elif book_id is not None and chapter is not None:
                m_rows = conn.execute(
                    """
                    SELECT v.verse_id, v.book_id, v.chapter, v.verse, v.usfm_ref,
                           vm.src_lang, vm.tokens_tsv, vm.sblgnt_text, vm.tr_sbl_diff
                    FROM verse_morphology vm
                    JOIN verses v ON v.verse_id = vm.verse_id
                    WHERE v.book_id = ? AND v.chapter = ?
                    ORDER BY v.verse ASC
                    """,
                    [int(book_id), int(chapter)],
                ).fetchall()
            else:
                return {"verses": [], "lexicon": {}}
        except sqlite3.OperationalError:
            return {"verses": [], "lexicon": {}}

        if not m_rows:
            return {"verses": [], "lexicon": {}}

        vids = [int(r["verse_id"]) for r in m_rows]
        vph = ",".join("?" for _ in vids)
        src_texts: dict[tuple[int, str], str] = {}
        for vid_r, lc_r, txt_r in conn.execute(
            f"SELECT verse_id, lang_code, text FROM verse_texts WHERE verse_id IN ({vph}) AND lang_code IN ('he', 'grc')",
            vids,
        ):
            src_texts[(int(vid_r), str(lc_r))] = str(txt_r)

        unpacked: list[dict[str, Any]] = []
        strong_ids: set[str] = set()
        for r in m_rows:
            vid = int(r["verse_id"])
            sl = str(r["src_lang"])
            toks = unpack_verse_tokens(str(r["tokens_tsv"]), sl)
            for tk in toks:
                if tk["strong_id"]:
                    strong_ids.add(tk["strong_id"])
            unpacked.append({
                "verse_id": vid,
                "book_id": int(r["book_id"]),
                "chapter": int(r["chapter"]),
                "verse": int(r["verse"]),
                "usfm_ref": str(r["usfm_ref"]),
                "src_lang": sl,
                "source_text": src_texts.get((vid, sl), ""),
                "sblgnt_text": str(r["sblgnt_text"] or ""),
                "tr_sbl_diff": str(r["tr_sbl_diff"] or ""),
                "tokens": toks,
            })

        lexicon: dict[str, dict[str, Any]] = {}
        if strong_ids:
            sid_list = sorted(strong_ids)
            for s in range(0, len(sid_list), 400):
                chunk = sid_list[s : s + 400]
                sph = ",".join("?" for _ in chunk)
                for lr in conn.execute(
                    f"SELECT * FROM strongs_lexicon WHERE strong_id IN ({sph})",
                    chunk,
                ):
                    lexicon[str(lr["strong_id"])] = dict(lr)

        return {"verses": unpacked, "lexicon": lexicon}

    def get_strongs_entry(self, strong_id: str) -> dict[str, Any] | None:
        """Retourne la fiche lexicale Strong's complète et des versets exemples d'occurrence."""
        sid = strong_id.strip().upper()
        if not sid:
            return None
        conn = self._conn()
        try:
            row = conn.execute("SELECT * FROM strongs_lexicon WHERE strong_id = ?", [sid]).fetchone()
        except sqlite3.OperationalError:
            return None
        if row is None:
            return None

        pat = f"%\t{sid}\t%"
        sample_rows = conn.execute(
            """
            SELECT v.verse_id, v.book_id, v.chapter, v.verse, v.usfm_ref
            FROM verse_morphology vm
            JOIN verses v ON v.verse_id = vm.verse_id
            WHERE vm.tokens_tsv LIKE ?
            ORDER BY v.verse_id ASC
            LIMIT 10
            """,
            [pat],
        ).fetchall()

        samples: list[dict[str, Any]] = []
        if sample_rows:
            svids = [int(r["verse_id"]) for r in sample_rows]
            sph = ",".join("?" for _ in svids)
            txt_map: dict[int, str] = {}
            for vid_r, lc_r, txt_r in conn.execute(
                f"SELECT verse_id, lang_code, text FROM verse_texts WHERE verse_id IN ({sph}) AND lang_code IN ('fr', 'en')",
                svids,
            ):
                iv = int(vid_r)
                if str(lc_r) == "fr" or iv not in txt_map:
                    txt_map[iv] = str(txt_r)
            for sr in sample_rows:
                iv = int(sr["verse_id"])
                samples.append({
                    "verse_id": iv,
                    "book_id": int(sr["book_id"]),
                    "chapter": int(sr["chapter"]),
                    "verse": int(sr["verse"]),
                    "usfm_ref": str(sr["usfm_ref"]),
                    "preview": txt_map.get(iv, ""),
                })

        return {**dict(row), "occurrences_sample": samples}

    def export_study_markdown(
        self,
        flt: FilterSpec,
        book_id: int,
        chapter: int,
        langs: list[str],
        prism_id: str | None = None,
        custom_prism: str = "",
        modern_profile: str = "",
    ) -> tuple[str, str]:
        """Génère une fiche d'étude théologique & pastorale complète en Markdown UTF-8."""
        conn = self._conn()
        passage = self.get_passage(
            flt,
            langs=langs,
            book_id=book_id,
            chapter=chapter,
            limit=180,
            offset=0,
            prism_id=prism_id,
            custom_prism=custom_prism,
            modern_profile=modern_profile,
        )
        book_row = conn.execute("SELECT * FROM books WHERE book_id = ?", [int(book_id)]).fetchone()
        book_name = str(book_row["name_fr"]) if book_row else f"Livre {book_id}"
        usfm_code = str(book_row["usfm_code"]) if book_row else f"B{book_id}"
        safe_slug = re.sub(r"[^A-Za-z0-9_-]+", "_", usfm_code)
        filename = f"{safe_slug}_ch{chapter}_etude.md"

        inter = self.get_interlinear(book_id=book_id, chapter=chapter)
        verses = passage.get("verses", [])
        prism_info = passage.get("prism")
        hist_ctx = passage.get("historical_context")
        mp_info = passage.get("modern_profile")

        lines: list[str] = [
            f"# {book_name} — Chapitre {chapter} ({usfm_code} {chapter})",
            "",
            f"- **Corpus** : `bible-analysis` (MT-TR-66 & Multi-Traditions)",
            f"- **Traductions affichées** : {', '.join(lc.upper() for lc in langs)}",
        ]
        if flt.tradition not in ("", "all"):
            lines.append(f"- **Filtre Tradition** : `{flt.tradition}`")
        if flt.persona_id:
            lines.append(f"- **Filtre Personnage** : `{flt.persona_id}` (`{flt.persona_scope}`)")
        if prism_info:
            lines.append(f"- **Prisme actif** : **{prism_info['name_fr']}** — _{prism_info['description_fr']}_")
        if mp_info:
            lines.append(f"- **Horizon d'actualisation 2026** : {mp_info['flag_emoji']} **{mp_info['label_fr']}**")
        lines.append("")

        if hist_ctx:
            lines.append("## 0. Contexte historique et géographique")
            lines.append("")
            lines.append(f"- **Époque** : {hist_ctx['era_label_fr']} (`{hist_ctx['date_start']} → {hist_ctx['date_end']}`)")
            lines.append(f"- **Lieu** : {hist_ctx['place_label_fr']} ({hist_ctx['latitude']}, {hist_ctx['longitude']})")
            lines.append(f"- **Régime / Milieu** : {hist_ctx['political_regime_fr']}")
            lines.append(f"- **Auditoire visé** : {hist_ctx['audience_fr']}")
            lines.append(f"- **Enjeu / Crise historique** : {hist_ctx['historical_crisis_fr']}")
            if hist_ctx.get("wiki_extract_fr"):
                lines.append(f"- **Synthèse ({hist_ctx.get('license_note', 'Wikipédia CC BY-SA 4.0')})** : {hist_ctx['wiki_extract_fr']} — {hist_ctx.get('wiki_url_fr', '')}")
            lines.append("")

        chap_parables = passage.get("chapter_parables") or []
        if chap_parables:
            lines.append("## Analyse herméneutique des paraboles du chapitre")
            lines.append("")
            eff_mp_export = modern_profile.strip() or "fr_2026"
            for cp in chap_parables:
                pspec = PARABLES_BY_ID.get(str(cp["parable_id"]))
                if pspec is None:
                    continue
                p_lbl = " _(parallèle synoptique)_" if cp.get("is_parallel") else ""
                lines.append(f"### {cp['emoji']} {pspec.title_fr} — `{cp['matched_span']}`{p_lbl}")
                lines.append(f"- **Terme source** : `{pspec.source_term}`")
                lines.append(f"- **Image matérielle antique** : {pspec.material_image_fr}")
                lines.append(f"- **Choc d'auditoire / Renversement** : {pspec.audience_shock_fr}")
                lines.append(f"- **Noyau invariant (hors-contexte)** : {pspec.invariant_kernel_fr}")
                lines.append(f"- **Lecture actualisée 2026 (`{eff_mp_export}`)** : {resolve_parable_reading_2026(pspec, eff_mp_export)}")
                if pspec.key_metaphors:
                    lines.append("- **Décodage des métaphores** :")
                    for sym, ant, mod in pspec.key_metaphors:
                        lines.append(f"  - **{sym}** : _{ant}_ -> **{mod}**")
                lines.append("")

        lines.append("## 1. Texte parallèle et repères thématiques")
        lines.append("")
        divs_collected: list[dict[str, Any]] = []
        for v in verses:
            p_tag = " `[PRISME]`" if (v.get("prism") and v["prism"].get("matched")) else ""
            lines.append(f"### {v['usfm_ref']}{p_tag}")
            for lc in langs:
                txt = (v.get("texts") or {}).get(lc)
                if txt:
                    lines.append(f"- **{lc.upper()}** : {txt}")
            act = v.get("actualized")
            if act:
                lines.append(
                    f"- **{act['flag_emoji']} Actualisation 2026** _(contexte antique {act['ctx_load_pct']} % · résonance {act['resonance_2026_pct']} %)_ : "
                    f"**Principe invariant** — {act['invariant_principle_fr']} | **En 2026** — {act['actualized_text_fr']}"
                )
            if (v.get("topics") or []):
                t_lbls = ", ".join(str(tp["label_fr"]) for tp in v["topics"][:6])
                lines.append(f"- _Thèmes_ : {t_lbls}")
            for d in v.get("divergences") or []:
                divs_collected.append(d)
            lines.append("")

        # Lexique Strong's clé du chapitre (classé par fréquence puis ordre d'apparition)
        lex = inter.get("lexicon") or {}
        if lex:
            sid_freq: Counter[str] = Counter()
            first_seen: dict[str, int] = {}
            is_content: dict[str, bool] = {}
            seq = 0
            for mv in inter.get("verses", []):
                for tk in mv.get("tokens") or []:
                    sid = str(tk.get("strong_id") or "")
                    if sid and sid in lex:
                        sid_freq[sid] += 1
                        if sid not in first_seen:
                            first_seen[sid] = seq
                        mlbl = str(tk.get("morph_label_fr") or "")
                        if sid not in ("G1510", "H1961") and any(k in mlbl for k in ("Nom", "Verbe", "Adj.")):
                            is_content[sid] = True
                        seq += 1
            ordered_sids = sorted(
                lex.keys(),
                key=lambda s: (0 if is_content.get(s) else 1, -sid_freq.get(s, 0), first_seen.get(s, 999999), s),
            )
            lines.append("## 2. Mots clés hébreux / grecs (Strong's & Morphologie)")
            lines.append("")
            lines.append("| Strong | Lemme | Translittération | Occ. | Définition |")
            lines.append("|---|---|---|---:|---|")
            for sid in ordered_sids[:35]:
                item = lex[sid]
                defn = str(item.get("strongs_def") or item.get("kjv_def") or "").replace("|", "/").replace("\n", " ")[:120]
                lem = str(item.get("lemma") or "").replace("|", "/")
                xlit = str(item.get("translit") or "").replace("|", "/")
                lines.append(f"| `{sid}` | {lem} | _{xlit}_ | {sid_freq.get(sid, 0)} | {defn} |")
            lines.append("")

        # Divergences & Apparat critique TR vs SBLGNT
        tr_diffs = [
            f"- **{mv['usfm_ref']}** : {mv['tr_sbl_diff']}"
            for mv in inter.get("verses", [])
            if mv.get("tr_sbl_diff")
        ]
        if divs_collected or tr_diffs:
            lines.append("## 3. Audit philologique (`CharInterval`) & Apparat critique (`TR ↔ SBLGNT`)")
            lines.append("")
            seen_d: set[int] = set()
            for d in divs_collected:
                did = int(d["divergence_id"])
                if did in seen_d:
                    continue
                seen_d.add(did)
                lines.append(f"- **[{d['severity']}] {d['usfm_ref']} — {d['title_fr']}** (`{d['source_term']}`) : {d['analysis_fr']}")
            for td in tr_diffs[:15]:
                lines.append(td)
            lines.append("")

        # Échos sémantiques UMAP 3D sur les 2 premiers versets du chapitre
        if verses:
            nb_res = self.get_verse_umap_neighbors(int(verses[0]["verse_id"]), langs=["fr", "en"], top_k=6)
            if nb_res and nb_res.get("similar_verses"):
                lines.append(f"## 4. Échos sémantiques UMAP 3D depuis {verses[0]['usfm_ref']}")
                lines.append("")
                for sv in nb_res["similar_verses"]:
                    pct = round(sv["cosine_sim"] * 100)
                    lines.append(f"- **{sv['usfm_ref']}** ({pct}%) : _{sv['preview_fr']}_")
                lines.append("")

        return filename, "\n".join(lines)
