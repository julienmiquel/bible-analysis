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
from bible_analysis.morphology import unpack_verse_tokens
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

    def has_verse_filter(self) -> bool:
        """Indique si un sous-ensemble de versets est filtré."""
        return (
            (self.testament not in ("", "all"))
            or bool(self.category)
            or self.book_id is not None
            or bool(self.persona_id)
            or (self.tradition not in ("", "all"))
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
    if not has_trad and not has_testament and not flt.category:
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
        if flt.persona_id or not flt.has_verse_filter():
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
        payload = {
            "languages": languages,
            "books": books,
            "domains": domains,
            "personas": personas,
            "traditions": traditions,
            "book_traditions": book_traditions,
            "book_categories": {**BOOK_CATEGORIES, **EXTENDED_BOOK_CATEGORIES},
            "stats": stats,
        }
        with self._lock:
            self._meta_cache = payload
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

        prism = get_prism(prism_id, custom_prism)
        if prism is not None:
            self._apply_prism_to_verses(conn, hydrated, prism)

        return {
            "book_id": effective_book,
            "chapter": effective_chapter,
            "total": total,
            "prism": prism_to_dict(prism) if prism is not None else None,
            "verses": hydrated,
        }

    def _side_to_filter(self, spec_str: str, persona_scope: str) -> tuple[str, FilterSpec]:
        """Convertit 'persona:jesus', 'tradition:catholic', 'testament:OT', 'book:43', 'category:...' en FilterSpec."""
        kind, _, val = spec_str.partition(":")
        kind = kind.strip().lower()
        val = val.strip()
        if kind == "persona":
            return spec_str, FilterSpec(persona_id=val, persona_scope=persona_scope)
        if kind == "tradition" and val:
            return spec_str, FilterSpec(tradition=val)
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
        dom_idx_flt = store["dom_id_to_idx"].get(flt.domain_id) if flt.domain_id else None

        bf = self._resolve_book_only_filter(conn, flt)
        if not flt.has_verse_filter() and dom_idx_flt is None:
            active_rows = all_rows
        elif bf is not None:
            bid_set = set(bf[0])
            if dom_idx_flt is not None:
                active_rows = [r for r in all_rows if r[1] in bid_set and r[4] == dom_idx_flt]
            else:
                active_rows = [r for r in all_rows if r[1] in bid_set]
        elif not flt.has_verse_filter() and dom_idx_flt is not None:
            active_rows = [r for r in all_rows if r[4] == dom_idx_flt]
        else:
            fv_sql, fv_params = _filtered_verse_sql(flt)
            allowed_vids = {int(r[0]) for r in conn.execute(fv_sql, fv_params)}
            if dom_idx_flt is not None:
                active_rows = [r for r in all_rows if r[0] in allowed_vids and r[4] == dom_idx_flt]
            else:
                active_rows = [r for r in all_rows if r[0] in allowed_vids]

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

    def get_verse_umap_neighbors(
        self,
        verse_id: int,
        langs: list[str],
        flt: FilterSpec | None = None,
        top_k: int = 12,
    ) -> dict[str, Any] | None:
        """Retourne le verset ciblé hydraté et ses plus proches voisins cosinus 64D dans tout le corpus."""
        conn = self._conn()
        store = self._load_verse_umap_store(conn)
        if store is None:
            return None
        row_idx = store["row_by_vid"].get(int(verse_id))
        if row_idx is None:
            return None

        all_rows = store["rows"]
        src_r = all_rows[row_idx]
        src_mv = src_r[9]
        src_unit = [float(x) * src_r[10] for x in src_mv]

        top_cands = heapq.nlargest(
            48,
            ((sum(map(mul, src_unit, r[9])) * r[10], r) for r in all_rows if r[0] != src_r[0]),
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
        target_v = hydrated[0] if hydrated else {"verse_id": src_r[0], "book_id": src_r[1], "chapter": src_r[2], "verse": src_r[3], "texts": {}, "topics": [], "divergences": []}
        target_v["x"] = round(src_r[6] / 32767.0, 5)
        target_v["y"] = round(src_r[7] / 32767.0, 5)
        target_v["z"] = round(src_r[8] / 32767.0, 5)
        target_v["cluster_id"] = src_r[5]

        nb_vids = [r[0] for _sc, r in chosen]
        similar_verses: list[dict[str, Any]] = []
        if nb_vids:
            nph = ",".join("?" for _ in nb_vids)
            usfm_map = {
                int(vr[0]): str(vr[1])
                for vr in conn.execute(f"SELECT verse_id, usfm_ref FROM verses WHERE verse_id IN ({nph})", nb_vids)
            }
            prev_map: dict[int, str] = {}
            for vr in conn.execute(
                f"SELECT verse_id, lang_code, text FROM verse_texts WHERE verse_id IN ({nph}) AND lang_code IN ('fr', 'en')",
                nb_vids,
            ):
                iv = int(vr[0])
                if str(vr[1]) == "fr" or iv not in prev_map:
                    prev_map[iv] = str(vr[2])[:200]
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

        return {"verse": target_v, "similar_verses": similar_verses}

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
        )
        book_row = conn.execute("SELECT * FROM books WHERE book_id = ?", [int(book_id)]).fetchone()
        book_name = str(book_row["name_fr"]) if book_row else f"Livre {book_id}"
        usfm_code = str(book_row["usfm_code"]) if book_row else f"B{book_id}"
        safe_slug = re.sub(r"[^A-Za-z0-9_-]+", "_", usfm_code)
        filename = f"{safe_slug}_ch{chapter}_etude.md"

        inter = self.get_interlinear(book_id=book_id, chapter=chapter)
        verses = passage.get("verses", [])
        prism_info = passage.get("prism")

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
