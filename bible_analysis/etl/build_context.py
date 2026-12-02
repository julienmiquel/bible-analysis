"""ETL Wikipédia, décontextualisation mathématique (SVD + Gram-Schmidt), UMAP pur & polarités."""

from __future__ import annotations

import gc
import json
import math
import os
import shutil
import sqlite3
import time
import unicodedata
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any
from urllib.parse import quote

from bible_analysis.config import PACKAGE_DIR, resolve_data_dir, resolve_db_path
from bible_analysis.etl.build_db import CONTEXT_SCHEMA_SQL
from bible_analysis.etl.build_embeddings import (
    EMBED_DIM,
    HAS_NUMPY,
    VERSE_DIM,
    _atomic_replace_db,
    _dequantize_q8,
    _embed_svd_offline,
    _embed_vertex_ai,
    _fold_vocab_token,
    _norm_vec,
    _project_3d_numpy,
    _project_umap_3d,
    _quantize_q8_bytes,
    _TOKEN_RE,
)
from bible_analysis.historical_data import (
    ERAS_BY_SLUG,
    HISTORICAL_CONTEXT_SPECS,
    HistoricalContextSpec,
    MODERN_PROFILES_2026,
    POLAR_AXES,
    REGIONS_BY_SLUG,
    find_context_spec_for,
)

if HAS_NUMPY:
    import numpy as np  # type: ignore[import-untyped]


_WIKI_USER_AGENT = "BibleAnalysis/1.0 (https://github.com/Jean-Marc-Bernardi/bible-analysis; theology-research)"


def _wiki_url(title: str) -> str:
    return f"https://fr.wikipedia.org/wiki/{quote(title.replace(' ', '_'))}"


def _fetch_one_wikipedia_summary(
    spec: HistoricalContextSpec,
    cache_dir: Path,
    curated_snapshot: dict[str, dict[str, Any]],
    offline_only: bool,
) -> tuple[int, dict[str, Any], bool]:
    """Récupère le résumé Wikipédia FR depuis le cache, l'API REST v1, ou le instantané curé."""
    cache_path = cache_dir / f"ctx_{spec.context_id:03d}.json"
    default_url = _wiki_url(spec.wiki_title_fr)

    if cache_path.is_file():
        try:
            cached = json.loads(cache_path.read_text(encoding="utf-8"))
            if cached.get("extract"):
                return spec.context_id, {
                    "wiki_url_fr": str(cached.get("url") or default_url),
                    "wiki_extract_fr": str(cached["extract"])[:900],
                    "license_note": str(cached.get("license_note") or "Wikipédia (CC BY-SA 4.0)"),
                }, False
        except Exception:  # noqa: BLE001
            pass

    if not offline_only and spec.wiki_title_fr:
        api_url = f"https://fr.wikipedia.org/api/rest_v1/page/summary/{quote(spec.wiki_title_fr.replace(' ', '_'))}"
        req = urllib.request.Request(
            api_url,
            headers={"User-Agent": _WIKI_USER_AGENT, "Accept": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=5.0) as resp:
                if resp.status == 200:
                    payload = json.loads(resp.read().decode("utf-8"))
                    extract = str(payload.get("extract") or "").strip()
                    page_url = (
                        payload.get("content_urls", {}).get("desktop", {}).get("page")
                        or default_url
                    )
                    if extract and payload.get("type") != "disambiguation":
                        rec = {
                            "wiki_title_fr": spec.wiki_title_fr,
                            "url": str(page_url),
                            "extract": extract[:900],
                            "license_note": "Wikipédia (CC BY-SA 4.0)",
                        }
                        cache_dir.mkdir(parents=True, exist_ok=True)
                        cache_path.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
                        return spec.context_id, {
                            "wiki_url_fr": rec["url"],
                            "wiki_extract_fr": rec["extract"],
                            "license_note": rec["license_note"],
                        }, True
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError):
            pass

    snap_entry = curated_snapshot.get(str(spec.context_id))
    if isinstance(snap_entry, dict) and snap_entry.get("extract"):
        return spec.context_id, {
            "wiki_url_fr": str(snap_entry.get("url") or default_url),
            "wiki_extract_fr": str(snap_entry["extract"])[:900],
            "license_note": str(snap_entry.get("license_note") or "Wikipédia (CC BY-SA 4.0)"),
        }, False

    return spec.context_id, {
        "wiki_url_fr": default_url,
        "wiki_extract_fr": spec.fallback_extract_fr,
        "license_note": "Synthèse historique curée · Référence Wikipédia (CC BY-SA 4.0)",
    }, False


def _load_or_fetch_wikipedia_summaries(
    eff_data: Path,
    offline_only: bool,
) -> dict[int, dict[str, Any]]:
    cache_dir = eff_data / "raw" / "wikipedia"
    snapshot_path = PACKAGE_DIR / "data_curated" / "historical_contexts.json"
    curated_snapshot: dict[str, dict[str, Any]] = {}
    if snapshot_path.is_file():
        try:
            raw_snap = json.loads(snapshot_path.read_text(encoding="utf-8"))
            if isinstance(raw_snap, dict):
                curated_snapshot = raw_snap
        except Exception:  # noqa: BLE001
            curated_snapshot = {}

    results: dict[int, dict[str, Any]] = {}
    newly_fetched = 0
    max_workers = 1 if offline_only else 6

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futs = [
            pool.submit(_fetch_one_wikipedia_summary, spec, cache_dir, curated_snapshot, offline_only)
            for spec in HISTORICAL_CONTEXT_SPECS
        ]
        for fut in as_completed(futs):
            cid, data, fetched_live = fut.result()
            results[cid] = data
            if fetched_live:
                newly_fetched += 1

    if not offline_only and (newly_fetched > 0 or not snapshot_path.is_file()):
        try:
            merged_snap = dict(curated_snapshot)
            for spec in HISTORICAL_CONTEXT_SPECS:
                info = results.get(spec.context_id)
                if info and info.get("wiki_extract_fr"):
                    merged_snap[str(spec.context_id)] = {
                        "book_id": spec.book_id,
                        "chapter_start": spec.chapter_start,
                        "chapter_end": spec.chapter_end,
                        "wiki_title_fr": spec.wiki_title_fr,
                        "url": info["wiki_url_fr"],
                        "extract": info["wiki_extract_fr"],
                        "license_note": info["license_note"],
                    }
            snapshot_path.parent.mkdir(parents=True, exist_ok=True)
            snapshot_path.write_text(json.dumps(merged_snap, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError:
            pass

    return results


def _embed_cards_aligned(
    conn: sqlite3.Connection,
    cards: list[str],
    book_ids_for_cards: list[int | None],
    backend: str,
    eff_project: str,
    location: str,
) -> tuple[list[list[float]], list[list[float]], str]:
    """Encode les cartes contexte/2026/axes polaires en 256D et 64D alignés sur les versets."""
    try:
        meta = {str(r[0]): str(r[1]) for r in conn.execute("SELECT key, value FROM embedding_meta")}
    except sqlite3.OperationalError:
        meta = {}
    corpus_model = meta.get("model_name", "")

    use_vertex = False
    if backend == "vertex":
        use_vertex = bool(eff_project)
    elif backend == "auto":
        use_vertex = bool(eff_project) and (corpus_model in ("gemini-embedding-001", ""))

    if use_vertex:
        try:
            vecs_256 = _embed_vertex_ai(
                cards,
                project_id=eff_project,
                location=location,
                batch_size=100,
                out_dim=EMBED_DIM,
                max_workers=2,
                checkpoint_dir=None,
            )
            vecs_64 = [_norm_vec(v[:VERSE_DIM]) for v in vecs_256]
            return vecs_256, vecs_64, "gemini-embedding-001"
        except Exception as exc:  # noqa: BLE001
            if backend == "vertex":
                raise
            print(f"  [!] Vertex AI indisponible pour build-context ({exc}), projection alignée hors ligne.", flush=True)

    # Projection hors ligne alignée sur vocab_embeddings (64D) et concept_embeddings (256D)
    vocab_map: dict[str, tuple[float, list[float]]] = {}
    try:
        for tok, idf, blob in conn.execute("SELECT token, idf, vec_q8 FROM vocab_embeddings"):
            vocab_map[str(tok)] = (float(idf), _dequantize_q8(bytes(blob), VERSE_DIM))
    except sqlite3.OperationalError:
        vocab_map = {}

    book_vec_256: dict[int, list[float]] = {}
    try:
        for eid, blob in conn.execute(
            "SELECT entity_id, vec_q8 FROM concept_embeddings WHERE entity_type = 'book'"
        ):
            try:
                book_vec_256[int(eid)] = _dequantize_q8(bytes(blob), EMBED_DIM)
            except ValueError:
                pass
    except sqlite3.OperationalError:
        book_vec_256 = {}

    svd_256 = _embed_svd_offline(cards, out_dim=EMBED_DIM)
    vecs_256_out: list[list[float]] = []
    vecs_64_out: list[list[float]] = []

    for idx, card in enumerate(cards):
        acc64 = [0.0] * VERSE_DIM
        hits = 0
        for raw_t in _TOKEN_RE.findall(card):
            ft = _fold_vocab_token(raw_t)
            item = vocab_map.get(ft)
            if item is not None:
                idf, tv = item
                for j in range(VERSE_DIM):
                    acc64[j] += idf * tv[j]
                hits += 1

        bid = book_ids_for_cards[idx] if idx < len(book_ids_for_cards) else None
        bv256 = book_vec_256.get(bid) if bid is not None else None
        sv = svd_256[idx]

        if hits > 0 and any(acc64):
            v64_tok = _norm_vec(acc64)
            v64 = _norm_vec([0.75 * v64_tok[j] + 0.25 * sv[j] for j in range(VERSE_DIM)])
            v256_base = [0.0] * EMBED_DIM
            for j in range(VERSE_DIM):
                v256_base[j] = 0.65 * v64[j] + 0.35 * sv[j]
            for j in range(VERSE_DIM, EMBED_DIM):
                v256_base[j] = sv[j]
            if bv256 is not None:
                v256 = _norm_vec([0.68 * v256_base[j] + 0.32 * bv256[j] for j in range(EMBED_DIM)])
                v64 = _norm_vec([0.72 * v64[j] + 0.28 * bv256[j] for j in range(VERSE_DIM)])
            else:
                v256 = _norm_vec(v256_base)
        elif bv256 is not None:
            v256 = _norm_vec([0.55 * sv[j] + 0.45 * bv256[j] for j in range(EMBED_DIM)])
            v64 = _norm_vec([0.45 * sv[j] + 0.55 * bv256[j] for j in range(VERSE_DIM)])
        else:
            v256 = _norm_vec(sv)
            v64 = _norm_vec(sv[:VERSE_DIM])

        vecs_256_out.append(v256)
        vecs_64_out.append(v64)

    return vecs_256_out, vecs_64_out, "svd-context-aligned"


def _orthogonal_procrustes_align(source_xyz: Any, target_xyz: Any) -> Any:
    """Aligne source_xyz sur target_xyz par rotation propre SO(3) sans retournement miroir."""
    n = int(source_xyz.shape[0])
    if n < 3 or target_xyz.shape[0] != n:
        return source_xyz
    src_c = source_xyz - source_xyz.mean(axis=0, keepdims=True)
    tgt_c = target_xyz - target_xyz.mean(axis=0, keepdims=True)
    h_mat = src_c.T @ tgt_c
    u_mat, _, vt_mat = np.linalg.svd(h_mat, full_matrices=False)
    rot = u_mat @ vt_mat
    if float(np.linalg.det(rot)) < 0.0:
        vt_fix = vt_mat.copy()
        vt_fix[-1, :] *= -1.0
        rot = u_mat @ vt_fix
    aligned = src_c @ rot

    # Harmonise l'échelle RMS sur le nuage cible et borne doucement dans [-1.0, 1.0]
    src_rms = float(np.sqrt(np.mean(aligned * aligned))) or 1.0
    tgt_rms = float(np.sqrt(np.mean(tgt_c * tgt_c))) or 1.0
    aligned = aligned * (tgt_rms / src_rms)
    max_abs = float(np.max(np.abs(aligned))) if n > 0 else 1.0
    if max_abs > 1.0:
        aligned = np.where(
            np.abs(aligned) > 0.90,
            np.sign(aligned) * (0.90 + 0.09 * np.tanh((np.abs(aligned) - 0.90) / 0.25)),
            aligned,
        )
    return np.clip(aligned, -1.0, 1.0).astype(np.float32)


def _subtract_context_numpy(
    vec_mat: Any,
    ctx_vecs: Any,
    ctx_subspace: Any,
    alpha: float = 1.0,
) -> tuple[Any, Any]:
    """Soustrait le contexte spécifique + sous-espace SVD avec ré-orthogonalisation locale."""
    n = int(vec_mat.shape[0])
    dot_local = (vec_mat * ctx_vecs).sum(axis=1, keepdims=True)
    sub_coeff = vec_mat @ ctx_subspace
    sub_proj = sub_coeff @ ctx_subspace.T
    v_proj = 0.65 * (dot_local * ctx_vecs) + 0.35 * sub_proj
    ctx_load = np.clip(np.linalg.norm(v_proj, axis=1), 0.0, 1.0).astype(np.float32)

    u = vec_mat - float(alpha) * v_proj
    # Gram-Schmidt local strict contre c_k : garantit |v_pure · c_k| < 1e-4
    rem = (u * ctx_vecs).sum(axis=1, keepdims=True)
    u = u - rem * ctx_vecs

    norms = np.linalg.norm(u, axis=1, keepdims=True)
    safe_mask = (norms[:, 0] > 1e-4)
    out = np.zeros_like(u, dtype=np.float32)
    out[safe_mask] = u[safe_mask] / norms[safe_mask]

    if not bool(np.all(safe_mask)):
        bad_idx = np.where(~safe_mask)[0]
        dim = vec_mat.shape[1]
        for bi in bad_idx:
            cand = np.zeros(dim, dtype=np.float32)
            cand[(int(bi) + 1) % dim] = 1.0
            cand = cand - float(np.dot(cand, ctx_vecs[bi])) * ctx_vecs[bi]
            cn = float(np.linalg.norm(cand)) or 1.0
            out[int(bi)] = cand / cn

    return out.astype(np.float32), ctx_load


def _subtract_context_python(
    vec: list[float],
    ctx_vec: list[float],
    basis: list[list[float]],
) -> tuple[list[float], float]:
    dim = len(vec)
    d_loc = sum(vec[j] * ctx_vec[j] for j in range(dim))
    sub_proj = [0.0] * dim
    for bvec in basis:
        coeff = sum(vec[j] * bvec[j] for j in range(dim))
        for j in range(dim):
            sub_proj[j] += coeff * bvec[j]
    v_proj = [0.65 * d_loc * ctx_vec[j] + 0.35 * sub_proj[j] for j in range(dim)]
    load = min(1.0, math.sqrt(sum(x * x for x in v_proj)))
    u = [vec[j] - v_proj[j] for j in range(dim)]
    rem = sum(u[j] * ctx_vec[j] for j in range(dim))
    u = [u[j] - rem * ctx_vec[j] for j in range(dim)]
    norm_u = math.sqrt(sum(x * x for x in u))
    if norm_u <= 1e-4:
        u = [0.0] * dim
        u[1 % dim] = 1.0
        rem2 = sum(u[j] * ctx_vec[j] for j in range(dim))
        u = [u[j] - rem2 * ctx_vec[j] for j in range(dim)]
        norm_u = math.sqrt(sum(x * x for x in u)) or 1.0
    return [x / norm_u for x in u], load


def run_build_context(
    db_path: Path | None = None,
    data_dir: Path | None = None,
    offline_only: bool = False,
    backend: str = "auto",
    project_id: str = "",
    location: str = "us-central1",
) -> dict[str, Any]:
    """Construit la couche contexte historique, les vecteurs décontextualisés et les liens croisés."""
    eff_data = data_dir if data_dir is not None else resolve_data_dir()
    eff_db = db_path if db_path is not None else resolve_db_path(data_dir=eff_data)
    if not eff_db.exists():
        raise FileNotFoundError(f"Base introuvable: {eff_db}")

    eff_project = (
        project_id
        or os.environ.get("GOOGLE_CLOUD_PROJECT")
        or os.environ.get("GCP_PROJECT_ID")
        or ""
    )

    t0 = time.monotonic()
    print(f"[1/6] Récupération des fiches Wikipédia FR & contextes ({len(HISTORICAL_CONTEXT_SPECS)} segments)...", flush=True)
    wiki_data = _load_or_fetch_wikipedia_summaries(eff_data=eff_data, offline_only=offline_only)

    work_db = eff_db.with_name(eff_db.name + ".work")
    for sidecar in (work_db, Path(str(work_db) + "-wal"), Path(str(work_db) + "-shm")):
        if sidecar.exists():
            sidecar.unlink()
    shutil.copyfile(eff_db, work_db)

    conn = sqlite3.connect(str(work_db))
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA journal_mode = DELETE")
        conn.execute("PRAGMA synchronous = OFF")
        conn.execute("PRAGMA temp_store = MEMORY")
        conn.execute("PRAGMA cache_size = -16000")

        for tbl in (
            "cross_context_links",
            "polar_axes_embeddings",
            "concept_embeddings_pure",
            "verse_umap_pure",
            "modern_contexts_2026",
            "historical_contexts",
        ):
            conn.execute(f"DROP TABLE IF EXISTS {tbl}")
        conn.executescript(CONTEXT_SCHEMA_SQL)

        print("[2/6] Encodage sémantique des contextes historiques, horizons 2026 et axes polaires...", flush=True)
        cards: list[str] = []
        card_books: list[int | None] = []

        for spec in HISTORICAL_CONTEXT_SPECS:
            era = ERAS_BY_SLUG[spec.era_slug]
            info = wiki_data[spec.context_id]
            d_str = f"{spec.date_start} à {spec.date_end}"
            card = (
                f"Contexte historique et socioculturel : {era.label_fr} ({d_str}), {spec.place_label_fr}. "
                f"Régime et institutions : {spec.political_regime_fr}. Auditoire : {spec.audience_fr}. "
                f"Situation et crise : {spec.historical_crisis_fr}. {info['wiki_extract_fr'][:350]}"
            )
            cards.append(card[:1200])
            card_books.append(spec.book_id)

        n_hc = len(HISTORICAL_CONTEXT_SPECS)
        for mp in MODERN_PROFILES_2026:
            card = (
                f"Horizon contemporain 2026 : {mp.label_fr}. Société : {mp.society_summary_fr}. "
                f"Institutions : {mp.institutions_fr}. Tensions actuelles : {mp.key_tensions_fr}"
            )
            cards.append(card[:1000])
            card_books.append(None)

        n_mp = len(MODERN_PROFILES_2026)
        for ax in POLAR_AXES:
            cards.append(f"Pôle axiomatique : {ax.label_fr} — {ax.pole_neg_fr}")
            card_books.append(None)
        for ax in POLAR_AXES:
            cards.append(f"Pôle axiomatique : {ax.label_fr} — {ax.pole_pos_fr}")
            card_books.append(None)

        n_ax = len(POLAR_AXES)
        vecs_256, vecs_64, ctx_model_used = _embed_cards_aligned(
            conn=conn,
            cards=cards,
            book_ids_for_cards=card_books,
            backend=backend,
            eff_project=eff_project,
            location=location,
        )

        hc_256 = vecs_256[:n_hc]
        hc_64 = vecs_64[:n_hc]
        mp_256 = vecs_256[n_hc : n_hc + n_mp]
        mp_64 = vecs_64[n_hc : n_hc + n_mp]
        neg_256 = vecs_256[n_hc + n_mp : n_hc + n_mp + n_ax]
        pos_256 = vecs_256[n_hc + n_mp + n_ax :]
        neg_64 = vecs_64[n_hc + n_mp : n_hc + n_mp + n_ax]
        pos_64 = vecs_64[n_hc + n_mp + n_ax :]

        ax_256 = [_norm_vec([pos_256[i][j] - neg_256[i][j] for j in range(EMBED_DIM)]) for i in range(n_ax)]
        ax_64 = [_norm_vec([pos_64[i][j] - neg_64[i][j] for j in range(VERSE_DIM)]) for i in range(n_ax)]

        hc_rows: list[tuple[Any, ...]] = []
        hc_spec_to_idx: dict[int, int] = {}
        for i, spec in enumerate(HISTORICAL_CONTEXT_SPECS):
            hc_spec_to_idx[spec.context_id] = i
            era = ERAS_BY_SLUG[spec.era_slug]
            info = wiki_data[spec.context_id]
            hc_rows.append((
                spec.context_id,
                spec.book_id,
                spec.chapter_start,
                spec.chapter_end,
                spec.era_slug,
                era.label_fr,
                era.label_es,
                era.label_el,
                era.label_en,
                spec.date_start,
                spec.date_end,
                spec.region_slug,
                spec.place_label_fr,
                spec.place_label_en,
                spec.latitude,
                spec.longitude,
                spec.political_regime_fr,
                spec.audience_fr,
                spec.historical_crisis_fr,
                spec.wiki_title_fr,
                info["wiki_url_fr"],
                info["wiki_extract_fr"],
                info["license_note"],
                _quantize_q8_bytes(hc_256[i]),
                _quantize_q8_bytes(hc_64[i]),
            ))
        conn.executemany(
            "INSERT INTO historical_contexts VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            hc_rows,
        )

        mp_rows = [
            (
                mp.profile_id,
                mp.sort_order,
                mp.flag_emoji,
                mp.label_fr,
                mp.label_es,
                mp.label_el,
                mp.label_en,
                mp.society_summary_fr,
                mp.key_tensions_fr,
                mp.institutions_fr,
                _quantize_q8_bytes(mp_256[i]),
                _quantize_q8_bytes(mp_64[i]),
            )
            for i, mp in enumerate(MODERN_PROFILES_2026)
        ]
        conn.executemany(
            "INSERT INTO modern_contexts_2026 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            mp_rows,
        )

        ax_rows = [
            (
                ax.axis_key,
                ax.sort_order,
                ax.label_fr,
                ax.label_es,
                ax.label_el,
                ax.label_en,
                ax.pole_neg_fr,
                ax.pole_pos_fr,
                _quantize_q8_bytes(ax_256[i]),
                _quantize_q8_bytes(ax_64[i]),
            )
            for i, ax in enumerate(POLAR_AXES)
        ]
        conn.executemany(
            "INSERT INTO polar_axes_embeddings VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ax_rows,
        )

        # Lookup rapide (book_id, chapter) -> idx dans hc_256 / hc_64 + HistoricalContextSpec
        spec_cache: dict[tuple[int, int], int] = {}

        def _hc_idx_for(book_id: int, chapter: int) -> int:
            key = (book_id, chapter)
            if key in spec_cache:
                return spec_cache[key]
            spec = find_context_spec_for(book_id, chapter)
            idx_val = hc_spec_to_idx[spec.context_id] if spec is not None else 0
            spec_cache[key] = idx_val
            return idx_val

        # --- 3. Versets UMAP décontextualisés (64-D) ---
        print("[3/6] Soustraction orthogonale & Gram-Schmidt sur les versets (64D)...", flush=True)
        vu_rows = conn.execute(
            "SELECT verse_id, book_id, chapter, x_q16, y_q16, z_q16, vec_q8 FROM verse_umap ORDER BY verse_id ASC"
        ).fetchall()
        n_v = len(vu_rows)

        if n_v > 0:
            if HAS_NUMPY:
                hc_64_mat = np.array(hc_64, dtype=np.float32)
                hc_64_centered = hc_64_mat - 0.35 * hc_64_mat.mean(axis=0, keepdims=True)
                _, _, vt_64 = np.linalg.svd(hc_64_centered, full_matrices=False)
                k_sub_64 = min(10, int(vt_64.shape[0]))
                u_ctx_64 = vt_64[:k_sub_64].T.astype(np.float32)

                v_raw_64 = np.empty((n_v, VERSE_DIM), dtype=np.float32)
                raw_xyz = np.empty((n_v, 3), dtype=np.float32)
                v_ctx_idx = np.empty(n_v, dtype=np.int32)

                for i, r in enumerate(vu_rows):
                    arr = np.frombuffer(r["vec_q8"], dtype=np.int8, count=VERSE_DIM).astype(np.float32)
                    norm_a = float(np.linalg.norm(arr)) or 1.0
                    v_raw_64[i] = arr / norm_a
                    raw_xyz[i, 0] = float(r["x_q16"]) / 32767.0
                    raw_xyz[i, 1] = float(r["y_q16"]) / 32767.0
                    raw_xyz[i, 2] = float(r["z_q16"]) / 32767.0
                    v_ctx_idx[i] = _hc_idx_for(int(r["book_id"]), int(r["chapter"]))

                v_pure_64, v_ctx_load = _subtract_context_numpy(v_raw_64, hc_64_mat[v_ctx_idx], u_ctx_64, alpha=1.0)
                print(f"[4/6] Projection UMAP pure ({n_v} versets) & alignement Procrustes SO(3)...", flush=True)
                pure_xyz_raw = _project_umap_3d(v_pure_64, n_neighbors=12, n_epochs=65)
                pure_xyz = _orthogonal_procrustes_align(pure_xyz_raw, raw_xyz)
                v_pure_q8 = np.clip(np.rint(v_pure_64 * 127.0), -127, 127).astype(np.int8)

                pure_v_rows: list[tuple[Any, ...]] = []
                for i, r in enumerate(vu_rows):
                    spec = HISTORICAL_CONTEXT_SPECS[int(v_ctx_idx[i])]
                    era_i = ERAS_BY_SLUG[spec.era_slug].era_idx
                    reg_i = REGIONS_BY_SLUG[spec.region_slug].region_idx
                    xp = max(-32767, min(32767, int(round(float(pure_xyz[i, 0]) * 32767.0))))
                    yp = max(-32767, min(32767, int(round(float(pure_xyz[i, 1]) * 32767.0))))
                    zp = max(-32767, min(32767, int(round(float(pure_xyz[i, 2]) * 32767.0))))
                    load_u8 = max(0, min(255, int(round(float(v_ctx_load[i]) * 255.0))))
                    pure_v_rows.append((
                        int(r["verse_id"]),
                        xp,
                        yp,
                        zp,
                        load_u8,
                        era_i,
                        reg_i,
                        v_pure_q8[i].tobytes(),
                    ))
                del v_raw_64, raw_xyz, pure_xyz_raw, pure_xyz, v_pure_64, v_pure_q8
                gc.collect()
            else:
                basis_64 = hc_64[: min(8, len(hc_64))]
                pure_v_rows = []
                for r in vu_rows:
                    ci = _hc_idx_for(int(r["book_id"]), int(r["chapter"]))
                    spec = HISTORICAL_CONTEXT_SPECS[ci]
                    era_i = ERAS_BY_SLUG[spec.era_slug].era_idx
                    reg_i = REGIONS_BY_SLUG[spec.region_slug].region_idx
                    dv = _dequantize_q8(bytes(r["vec_q8"]), VERSE_DIM)
                    pv, load = _subtract_context_python(dv, hc_64[ci], basis_64)
                    xp = max(-32767, min(32767, int(round(pv[0] * 32767.0))))
                    yp = max(-32767, min(32767, int(round(pv[1] * 32767.0))))
                    zp = max(-32767, min(32767, int(round(pv[2] * 32767.0))))
                    load_u8 = max(0, min(255, int(round(load * 255.0))))
                    pure_v_rows.append((int(r["verse_id"]), xp, yp, zp, load_u8, era_i, reg_i, _quantize_q8_bytes(pv)))

            conn.executemany(
                "INSERT INTO verse_umap_pure VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                pure_v_rows,
            )
            del pure_v_rows
        del vu_rows
        gc.collect()

        # --- 5. Entités concept_embeddings_pure (256-D) ---
        print("[5/6] Décontextualisation des entités (chapitres, sujets, livres, personnages)...", flush=True)
        ce_rows = conn.execute(
            """
            SELECT entity_type, entity_id, domain_id, tradition_id, book_id, chapter, weight, x, y, z, vec_q8
            FROM concept_embeddings
            ORDER BY entity_type ASC, entity_id ASC
            """
        ).fetchall()
        n_ce = len(ce_rows)

        # Contexte pondéré par topic & par persona
        vid_to_ci: dict[int, int] = {
            int(r[0]): _hc_idx_for(int(r[1]), int(r[2]))
            for r in conn.execute("SELECT verse_id, book_id, chapter FROM verses")
        }
        topic_ci_counts: dict[str, dict[int, float]] = {}
        for tid_r, vid_r, w_r in conn.execute("SELECT topic_id, verse_id, weight FROM verse_topics"):
            ci = vid_to_ci.get(int(vid_r))
            if ci is not None:
                bucket = topic_ci_counts.setdefault(str(tid_r), {})
                bucket[ci] = bucket.get(ci, 0.0) + float(w_r)

        persona_ci_counts: dict[str, dict[int, float]] = {}
        for pid_r, vid_r in conn.execute("SELECT persona_id, verse_id FROM verse_personas"):
            ci = vid_to_ci.get(int(vid_r))
            if ci is not None:
                bucket = persona_ci_counts.setdefault(str(pid_r), {})
                bucket[ci] = bucket.get(ci, 0.0) + 1.0

        def _weighted_ctx_256(counts: dict[int, float]) -> tuple[list[float], int]:
            if not counts:
                return hc_256[0], 0
            acc = [0.0] * EMBED_DIM
            best_ci = max(counts.items(), key=lambda kv: kv[1])[0]
            for ci, wt in counts.items():
                cv = hc_256[ci]
                for j in range(EMBED_DIM):
                    acc[j] += wt * cv[j]
            return _norm_vec(acc), best_ci

        topic_ctx_cache: dict[str, tuple[list[float], int]] = {}
        persona_ctx_cache: dict[str, tuple[list[float], int]] = {}

        ce_pure_rows: list[tuple[Any, ...]] = []
        if n_ce > 0 and HAS_NUMPY:
            hc_256_mat = np.array(hc_256, dtype=np.float32)
            hc_256_c = hc_256_mat - 0.35 * hc_256_mat.mean(axis=0, keepdims=True)
            _, _, vt_256 = np.linalg.svd(hc_256_c, full_matrices=False)
            k_sub_256 = min(10, int(vt_256.shape[0]))
            u_ctx_256 = vt_256[:k_sub_256].T.astype(np.float32)

            ce_raw = np.empty((n_ce, EMBED_DIM), dtype=np.float32)
            ce_ctx = np.empty((n_ce, EMBED_DIM), dtype=np.float32)
            ce_raw_xyz = np.empty((n_ce, 3), dtype=np.float32)
            ce_dom_idx: list[int] = []

            for i, r in enumerate(ce_rows):
                arr = np.frombuffer(r["vec_q8"], dtype=np.int8, count=EMBED_DIM).astype(np.float32)
                na = float(np.linalg.norm(arr)) or 1.0
                ce_raw[i] = arr / na
                ce_raw_xyz[i, 0] = float(r["x"])
                ce_raw_xyz[i, 1] = float(r["y"])
                ce_raw_xyz[i, 2] = float(r["z"])

                et = str(r["entity_type"])
                eid = str(r["entity_id"])
                if et in ("chapter", "book"):
                    ci = _hc_idx_for(int(r["book_id"] or 1), int(r["chapter"] or 1))
                    ce_ctx[i] = hc_256_mat[ci]
                    ce_dom_idx.append(ci)
                elif et == "topic":
                    if eid not in topic_ctx_cache:
                        topic_ctx_cache[eid] = _weighted_ctx_256(topic_ci_counts.get(eid, {}))
                    cvec, best_ci = topic_ctx_cache[eid]
                    ce_ctx[i] = np.array(cvec, dtype=np.float32)
                    ce_dom_idx.append(best_ci)
                else:
                    if eid not in persona_ctx_cache:
                        persona_ctx_cache[eid] = _weighted_ctx_256(persona_ci_counts.get(eid, {}))
                    cvec, best_ci = persona_ctx_cache[eid]
                    ce_ctx[i] = np.array(cvec, dtype=np.float32)
                    ce_dom_idx.append(best_ci)

            ce_pure, ce_load = _subtract_context_numpy(ce_raw, ce_ctx, u_ctx_256, alpha=1.0)
            ce_pure_q8 = np.clip(np.rint(ce_pure * 127.0), -127, 127).astype(np.int8)

            # Projection 3D ancres (chapitres + livres + personnages + top 900 sujets par poids)
            topic_weights = [
                (int(r["weight"]), idx)
                for idx, r in enumerate(ce_rows)
                if str(r["entity_type"]) == "topic"
            ]
            topic_weights.sort(reverse=True)
            top_topic_indices = {idx for _, idx in topic_weights[:900]}
            anchor_indices = [
                idx
                for idx, r in enumerate(ce_rows)
                if str(r["entity_type"]) != "topic" or idx in top_topic_indices
            ]
            anchor_pure_xyz_raw = _project_3d_numpy(ce_pure[anchor_indices])
            anchor_pure_xyz = _orthogonal_procrustes_align(anchor_pure_xyz_raw, ce_raw_xyz[anchor_indices])

            ce_pure_xyz = np.zeros((n_ce, 3), dtype=np.float32)
            ce_pure_xyz[anchor_indices] = anchor_pure_xyz

            minor_indices = [
                idx for idx, r in enumerate(ce_rows)
                if str(r["entity_type"]) == "topic" and idx not in top_topic_indices
            ]
            core_topic_idxs = [idx for idx in anchor_indices if str(ce_rows[idx]["entity_type"]) == "topic"]
            if minor_indices and core_topic_idxs:
                core_mat = ce_pure[core_topic_idxs]
                core_xyz = ce_pure_xyz[core_topic_idxs]
                k_int = min(8, len(core_topic_idxs))
                for start in range(0, len(minor_indices), 1000):
                    batch_idx = minor_indices[start : start + 1000]
                    sims = ce_pure[batch_idx] @ core_mat.T
                    tk = np.argpartition(sims, -k_int, axis=1)[:, -k_int:]
                    rows_range = np.arange(len(batch_idx))[:, None]
                    w_top = np.maximum(0.05, sims[rows_range, tk])
                    w_top /= w_top.sum(axis=1, keepdims=True)
                    ce_pure_xyz[batch_idx] = (core_xyz[tk] * w_top[:, :, None]).sum(axis=1)

            for i, r in enumerate(ce_rows):
                spec = HISTORICAL_CONTEXT_SPECS[ce_dom_idx[i]]
                date_mid = int(round((spec.date_start + spec.date_end) / 2.0))
                ce_pure_rows.append((
                    str(r["entity_type"]),
                    str(r["entity_id"]),
                    round(float(ce_pure_xyz[i, 0]), 5),
                    round(float(ce_pure_xyz[i, 1]), 5),
                    round(float(ce_pure_xyz[i, 2]), 5),
                    round(float(ce_load[i]), 5),
                    spec.era_slug,
                    spec.region_slug,
                    date_mid,
                    ce_pure_q8[i].tobytes(),
                ))
        elif n_ce > 0:
            basis_256 = hc_256[: min(8, len(hc_256))]
            ce_raw_list: list[list[float]] = []
            ce_pure_list: list[list[float]] = []
            ce_dom_idx = []
            for r in ce_rows:
                dv = _dequantize_q8(bytes(r["vec_q8"]), EMBED_DIM)
                et = str(r["entity_type"])
                eid = str(r["entity_id"])
                if et in ("chapter", "book"):
                    ci = _hc_idx_for(int(r["book_id"] or 1), int(r["chapter"] or 1))
                    cvec = hc_256[ci]
                elif et == "topic":
                    cvec, ci = _weighted_ctx_256(topic_ci_counts.get(eid, {}))
                else:
                    cvec, ci = _weighted_ctx_256(persona_ci_counts.get(eid, {}))
                pv, load = _subtract_context_python(dv, cvec, basis_256)
                spec = HISTORICAL_CONTEXT_SPECS[ci]
                date_mid = int(round((spec.date_start + spec.date_end) / 2.0))
                ce_raw_list.append(dv)
                ce_pure_list.append(pv)
                ce_dom_idx.append(ci)
                ce_pure_rows.append((
                    et, eid, round(pv[0], 5), round(pv[1], 5), round(pv[2], 5),
                    round(load, 5), spec.era_slug, spec.region_slug, date_mid, _quantize_q8_bytes(pv),
                ))

        if ce_pure_rows:
            conn.executemany(
                "INSERT INTO concept_embeddings_pure VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                ce_pure_rows,
            )

        # --- 6. Précalcul des convergences trans-époques et oppositions axiomatiques ---
        print("[6/6] Calcul des convergences trans-époques et oppositions axiomatiques...", flush=True)
        link_rows: list[tuple[Any, ...]] = []
        if n_ce > 0 and HAS_NUMPY:
            ax_256_mat = np.array(ax_256, dtype=np.float32)
            polar_proj = ce_pure @ ax_256_mat.T
            polar_centered = polar_proj - polar_proj.mean(axis=0, keepdims=True)

            # Vecteurs centrés pour mesurer l'opposition intra-corpus
            mean_pure = ce_pure.mean(axis=0, keepdims=True)
            ce_centered = ce_pure - 0.85 * (ce_pure @ mean_pure.T) * mean_pure
            cn = np.linalg.norm(ce_centered, axis=1, keepdims=True)
            ce_centered = ce_centered / np.maximum(cn, 1e-6)

            idx_by_type: dict[str, list[int]] = {"chapter": [], "book": [], "topic": [], "persona": []}
            for i, r in enumerate(ce_rows):
                idx_by_type.setdefault(str(r["entity_type"]), []).append(i)

            era_by_idx = [HISTORICAL_CONTEXT_SPECS[ci].era_slug for ci in ce_dom_idx]
            book_by_idx = [int(r["book_id"] or 0) for r in ce_rows]
            dom_by_idx = [str(r["domain_id"] or "") for r in ce_rows]

            # Convergences & oppositions pour Livres et Chapitres
            for src_type, k_conv, k_opp in (("book", 6, 5), ("chapter", 6, 5)):
                pool = idx_by_type.get(src_type, [])
                if len(pool) < 2:
                    continue
                pool_arr = np.array(pool, dtype=np.int32)
                raw_mat = ce_raw[pool_arr] @ ce_raw[pool_arr].T
                pure_mat = ce_pure[pool_arr] @ ce_pure[pool_arr].T
                cent_mat = ce_centered[pool_arr] @ ce_centered[pool_arr].T
                pol_sub = polar_centered[pool_arr]

                for loc_i, src_i in enumerate(pool):
                    src_era = era_by_idx[src_i]
                    src_bid = book_by_idx[src_i]
                    src_eid = str(ce_rows[src_i]["entity_id"])

                    conv_cands: list[tuple[float, int, float, float]] = []
                    opp_cands: list[tuple[float, int, float, float, str]] = []

                    for loc_j, dst_i in enumerate(pool):
                        if loc_j == loc_i or book_by_idx[dst_i] == src_bid:
                            continue
                        p_sim = float(pure_mat[loc_i, loc_j])
                        r_sim = float(raw_mat[loc_i, loc_j])
                        c_sim = float(cent_mat[loc_i, loc_j])

                        if era_by_idx[dst_i] != src_era and p_sim >= 0.30:
                            boost = p_sim + 0.35 * max(0.0, p_sim - r_sim)
                            conv_cands.append((boost, dst_i, r_sim, p_sim))

                        # Produit polarisé négatif sur les 12 axes
                        axis_prod = pol_sub[loc_i] * pol_sub[loc_j]
                        best_ax_i = int(np.argmin(axis_prod))
                        min_prod = float(axis_prod[best_ax_i])
                        if c_sim < -0.10 or min_prod < -0.008:
                            opp_score = (-c_sim) * 0.65 + max(0.0, -min_prod) * 4.5
                            pol_val = round(min(-0.05, c_sim if c_sim < 0 else -math.sqrt(max(0.0, -min_prod))), 5)
                            opp_cands.append((opp_score, dst_i, r_sim, p_sim, f"{POLAR_AXES[best_ax_i].axis_key}:{pol_val:.4f}"))

                    conv_cands.sort(reverse=True)
                    for rnk, (_, dst_i, r_sim, p_sim) in enumerate(conv_cands[:k_conv], start=1):
                        ax_top = POLAR_AXES[int(np.argmax(pol_sub[loc_i] * polar_centered[dst_i]))].axis_key
                        link_rows.append((
                            src_type, src_eid, src_type, str(ce_rows[dst_i]["entity_id"]),
                            "convergence", rnk, round(r_sim, 5), round(p_sim, 5), round(p_sim, 5), ax_top,
                        ))

                    opp_cands.sort(reverse=True)
                    for rnk, (_, dst_i, r_sim, p_sim, ax_meta) in enumerate(opp_cands[:k_opp], start=1):
                        ax_k, pol_s = ax_meta.split(":", 1)
                        link_rows.append((
                            src_type, src_eid, src_type, str(ce_rows[dst_i]["entity_id"]),
                            "opposition", rnk, round(r_sim, 5), round(p_sim, 5), float(pol_s), ax_k,
                        ))

            # Convergences (topic -> chapters trans-époques) & oppositions (topic <-> topic) pour top 1000 topics
            topic_pool = sorted(
                idx_by_type.get("topic", []),
                key=lambda idx: int(ce_rows[idx]["weight"]),
                reverse=True,
            )[:1000]
            chap_pool = idx_by_type.get("chapter", [])
            if topic_pool and chap_pool:
                tp_arr = np.array(topic_pool, dtype=np.int32)
                ch_arr = np.array(chap_pool, dtype=np.int32)
                tp_ch_raw = ce_raw[tp_arr] @ ce_raw[ch_arr].T
                tp_ch_pure = ce_pure[tp_arr] @ ce_pure[ch_arr].T
                tp_tp_cent = ce_centered[tp_arr] @ ce_centered[tp_arr].T
                tp_tp_raw = ce_raw[tp_arr] @ ce_raw[tp_arr].T
                tp_tp_pure = ce_pure[tp_arr] @ ce_pure[tp_arr].T
                pol_tp = polar_centered[tp_arr]

                for loc_i, src_i in enumerate(topic_pool):
                    src_eid = str(ce_rows[src_i]["entity_id"])
                    src_dom = dom_by_idx[src_i]

                    # Top chapitres d'époques diverses convergeant sur ce thème décontextualisé
                    best_ch_order = np.argsort(tp_ch_pure[loc_i])[::-1]
                    seen_eras: set[str] = set()
                    picked_ch: list[tuple[int, float, float]] = []
                    for loc_j in best_ch_order:
                        dst_i = chap_pool[int(loc_j)]
                        era_d = era_by_idx[dst_i]
                        if era_d in seen_eras and len(picked_ch) < 4:
                            continue
                        seen_eras.add(era_d)
                        picked_ch.append((dst_i, float(tp_ch_raw[loc_i, int(loc_j)]), float(tp_ch_pure[loc_i, int(loc_j)])))
                        if len(picked_ch) >= 6:
                            break
                    for rnk, (dst_i, r_sim, p_sim) in enumerate(picked_ch, start=1):
                        ax_top = POLAR_AXES[int(np.argmax(np.abs(pol_tp[loc_i])))].axis_key
                        link_rows.append((
                            "topic", src_eid, "chapter", str(ce_rows[dst_i]["entity_id"]),
                            "convergence", rnk, round(r_sim, 5), round(p_sim, 5), round(p_sim, 5), ax_top,
                        ))

                    # Topics en opposition axiomatique
                    opp_tp: list[tuple[float, int, float, float, float, str]] = []
                    for loc_j, dst_i in enumerate(topic_pool):
                        if loc_j == loc_i:
                            continue
                        c_sim = float(tp_tp_cent[loc_i, loc_j])
                        axis_prod = pol_tp[loc_i] * pol_tp[loc_j]
                        best_ax_i = int(np.argmin(axis_prod))
                        min_prod = float(axis_prod[best_ax_i])
                        if c_sim < -0.14 or min_prod < -0.010:
                            same_dom_bonus = 0.25 if dom_by_idx[dst_i] == src_dom else 0.0
                            score = (-c_sim) * 0.6 + max(0.0, -min_prod) * 4.0 + same_dom_bonus
                            pol_val = round(min(-0.08, c_sim if c_sim < 0 else -math.sqrt(max(0.0, -min_prod))), 5)
                            opp_tp.append((
                                score, dst_i, float(tp_tp_raw[loc_i, loc_j]),
                                float(tp_tp_pure[loc_i, loc_j]), pol_val, POLAR_AXES[best_ax_i].axis_key,
                            ))
                    opp_tp.sort(reverse=True)
                    for rnk, (_, dst_i, r_sim, p_sim, pol_val, ax_k) in enumerate(opp_tp[:6], start=1):
                        link_rows.append((
                            "topic", src_eid, "topic", str(ce_rows[dst_i]["entity_id"]),
                            "opposition", rnk, round(r_sim, 5), round(p_sim, 5), pol_val, ax_k,
                        ))

        if link_rows:
            conn.executemany(
                "INSERT OR REPLACE INTO cross_context_links VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                link_rows,
            )

        meta_updates = [
            ("context_model_name", ctx_model_used),
            ("context_count", str(n_hc)),
            ("modern_profile_count", str(n_mp)),
            ("polar_axis_count", str(n_ax)),
            ("cross_context_link_count", str(len(link_rows))),
        ]
        try:
            conn.executemany("INSERT OR REPLACE INTO embedding_meta VALUES (?, ?)", meta_updates)
        except sqlite3.OperationalError:
            pass

        conn.execute("ANALYZE historical_contexts")
        conn.execute("ANALYZE verse_umap_pure")
        conn.execute("ANALYZE concept_embeddings_pure")
        conn.execute("ANALYZE cross_context_links")
        conn.commit()

        summary = {
            "context_count": n_hc,
            "modern_profile_count": n_mp,
            "polar_axis_count": n_ax,
            "verse_pure_count": n_v,
            "entity_pure_count": n_ce,
            "cross_context_links": len(link_rows),
            "context_model": ctx_model_used,
            "elapsed_s": round(time.monotonic() - t0, 2),
        }
    finally:
        conn.close()

    _atomic_replace_db(work_db, eff_db)
    print(
        f"[OK] Couche contexte historique, décontextualisation & 2026 construite en {summary['elapsed_s']}s : "
        f"{summary['context_count']} fiches, {summary['verse_pure_count']} versets purs, "
        f"{summary['cross_context_links']} liens croisés -> {eff_db}",
        flush=True,
    )
    return summary
