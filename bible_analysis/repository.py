"""Couche d'accès et de requêtes analytiques rapides SQLite pour Bible Analysis."""

from __future__ import annotations

import math
import re
import sqlite3
import threading
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path
from typing import Any

_FTS_TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)


@dataclass(frozen=True)
class FilterSpec:
    """Filtres transversaux appliqués simultanément à toutes les vues."""

    testament: str = "all"  # "all" | "OT" | "NT"
    category: str | None = None
    book_id: int | None = None
    persona_id: str | None = None
    persona_scope: str = "propos"  # "propos" | "spoken" | "authored" | "mentioned"
    domain_id: str | None = None

    def has_verse_filter(self) -> bool:
        """Indique si un sous-ensemble de versets est filtré."""
        return (
            self.testament in ("OT", "NT")
            or bool(self.category)
            or self.book_id is not None
            or bool(self.persona_id)
        )


def sanitize_fts_query(raw: str, prefix: bool = True) -> str:
    """Transforme une saisie libre multilingue en requête FTS5 sûre."""
    tokens = _FTS_TOKEN_RE.findall(raw.strip())
    if not tokens:
        return ""
    meaningful = [tok for tok in tokens if len(tok) >= 2] or tokens
    safe_tokens = [f'"{tok}"*' if prefix and len(tok) >= 2 else f'"{tok}"' for tok in meaningful[:8]]
    return " AND ".join(safe_tokens)


def _filtered_verse_sql(flt: FilterSpec) -> tuple[str, list[Any]]:
    """Construit la sous-requête SQL des verse_id correspondant aux filtres actifs."""
    if flt.testament not in ("OT", "NT") and not flt.category:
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

    if flt.testament in ("OT", "NT") or flt.category:
        joins.append("JOIN books b ON b.book_id = v.book_id")
    if flt.testament in ("OT", "NT"):
        wheres.append("b.testament = ?")
        params.append(flt.testament)
    if flt.category:
        wheres.append("b.category_key = ?")
        params.append(flt.category)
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

    def _conn(self) -> sqlite3.Connection:
        conn = getattr(self._local, "conn", None)
        if conn is None:
            conn = sqlite3.connect(f"file:{self.db_path}?mode=ro", uri=True, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA temp_store = MEMORY")
            conn.execute("PRAGMA cache_size = -16000")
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
        stats = {
            "total_verses": conn.execute("SELECT COUNT(*) FROM verses").fetchone()[0],
            "total_topics": conn.execute("SELECT COUNT(*) FROM topics").fetchone()[0],
            "total_verse_topics": conn.execute("SELECT COUNT(*) FROM verse_topics").fetchone()[0],
            "total_global_edges": conn.execute("SELECT COUNT(*) FROM topic_edges_global").fetchone()[0],
            "total_languages": len(languages),
            "canon_standard": "MT-TR-66",
        }
        payload = {
            "languages": languages,
            "books": books,
            "domains": domains,
            "personas": personas,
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

        # Versets actifs dans le périmètre (ensemble Python léger <= 31 102 entiers)
        fv_vids: set[int] | None
        if flt.has_verse_filter():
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
        elif fv_vids is None:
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
        if fv_vids is None:
            for tid, vid in conn.execute(
                f"SELECT topic_id, verse_id FROM verse_topics WHERE topic_id IN ({ph}) ORDER BY topic_id ASC",
                sorted_nids,
            ):
                verse_to_tids[int(vid)].append(int(tid))
        else:
            for tid, vid in conn.execute(
                f"SELECT topic_id, verse_id FROM verse_topics WHERE topic_id IN ({ph}) ORDER BY topic_id ASC",
                sorted_nids,
            ):
                ivid = int(vid)
                if ivid in fv_vids:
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
        edges = [
            {
                "source": ta,
                "target": tb,
                "shared_verses": shared,
                "jaccard": round(jacc, 4),
                "pmi": round(pmi, 4),
            }
            for shared, pmi, jacc, ta, tb in scored_edges[: max_nodes * 5]
        ]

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

        books_rows = conn.execute("SELECT * FROM books ORDER BY book_id ASC").fetchall()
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

        # Matrice thermique : Top 16 sujets dans le périmètre × 66 livres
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
                matrix_values.append([raw_cells.get((tid, bid), 0) for bid in range(1, 67)])

        # Arcs inter-livres : calculés soit sur les sujets épinglés, soit sur le Top 16 actif
        arc_topic_ids = pinned if pinned else [t["topic_id"] for t in top_matrix_topics]
        cross_book_arcs: list[dict[str, Any]] = []
        if arc_topic_ids:
            aph = ",".join("?" for _ in arc_topic_ids)
            book_topic_presence: dict[int, set[int]] = {bid: set() for bid in range(1, 67)}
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
                book_topic_presence[int(r["book_id"])].add(int(r["topic_id"]))

            # Privilégie les ponts entre livres distincts (notamment AT <-> NT)
            topic_lookup = {
                t["topic_id"]: t for t in (pinned_topics if pinned else top_matrix_topics)
            }
            active_books = [bid for bid in range(1, 67) if len(book_topic_presence[bid]) > 0]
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

    def get_passage(
        self,
        flt: FilterSpec,
        langs: list[str],
        book_id: int | None = None,
        chapter: int | None = None,
        limit: int = 80,
        offset: int = 0,
    ) -> dict[str, Any]:
        """Retourne les versets parallèles annotés pour un chapitre ou un filtre personnage."""
        conn = self._conn()
        limit = max(1, min(180, int(limit)))
        offset = max(0, int(offset))

        effective_book = book_id if book_id is not None else flt.book_id
        effective_chapter = chapter

        # Si aucun filtre personnage/testament spécifique et aucun livre, ouvre Genèse 1 par défaut
        if effective_book is None and not flt.persona_id:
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

        return {
            "book_id": effective_book,
            "chapter": effective_chapter,
            "total": total,
            "verses": self._hydrate_verses(conn, verse_rows, langs),
        }

    def _side_to_filter(self, spec_str: str, persona_scope: str) -> tuple[str, FilterSpec]:
        """Convertit 'persona:jesus', 'testament:OT', 'book:43', 'category:gospels_acts' en FilterSpec."""
        kind, _, val = spec_str.partition(":")
        kind = kind.strip().lower()
        val = val.strip()
        if kind == "persona":
            return spec_str, FilterSpec(persona_id=val, persona_scope=persona_scope)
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
        """Compare les profils thématiques de deux sous-corpus (personnages, testaments, livres)."""
        conn = self._conn()
        _, flt_l = self._side_to_filter(left_spec, persona_scope)
        _, flt_r = self._side_to_filter(right_spec, persona_scope)

        def summarize_side(flt: FilterSpec) -> dict[str, Any]:
            fv_sql, fv_params = _filtered_verse_sql(flt)
            vc = conn.execute(f"SELECT COUNT(*) FROM ({fv_sql})", fv_params).fetchone()[0]
            topic_rows = conn.execute(
                f"""
                WITH fv AS ({fv_sql})
                SELECT t.topic_id, t.topic_key, t.domain_id, t.label_fr, t.label_es, t.label_el, t.label_en,
                       COUNT(*) AS cnt
                FROM fv
                JOIN verse_topics vt ON vt.verse_id = fv.verse_id
                JOIN topics t ON t.topic_id = vt.topic_id
                GROUP BY t.topic_id
                """,
                fv_params,
            ).fetchall()
            dom_counts: dict[str, int] = defaultdict(int)
            topics_dict: dict[int, dict[str, Any]] = {}
            for r in topic_rows:
                d = dict(r)
                topics_dict[int(d["topic_id"])] = d
                dom_counts[str(d["domain_id"])] += int(d["cnt"])
            return {
                "verse_count": vc,
                "dom_counts": dom_counts,
                "topics": topics_dict,
            }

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

        return {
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
