"""Génération d'embeddings 256-D (Vertex AI gemini-embedding-001 ou repli SVD) et projection 3D."""

from __future__ import annotations

import json
import math
import os
import re
import shutil
import sqlite3
import subprocess
import time
import zlib
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from bible_analysis.config import PACKAGE_DIR, resolve_data_dir, resolve_db_path
from bible_analysis.etl.build_db import EMBEDDINGS_SCHEMA_SQL
from bible_analysis.traditions import BOOK_TRADITION_IDS

try:
    import numpy as np  # type: ignore[import-untyped]

    HAS_NUMPY = True
except ImportError:
    np = None  # type: ignore[assignment]
    HAS_NUMPY = False

EMBED_DIM = 256
_TOKEN_RE = re.compile(r"[^\W_]{2,}", re.UNICODE)


def _primary_tradition_for_book(book_id: int) -> str:
    if 1 <= book_id <= 66:
        return "protestant"
    if 101 <= book_id <= 107:
        return "catholic"
    if 108 <= book_id <= 112:
        return "orthodox"
    trads = BOOK_TRADITION_IDS.get(book_id)
    if trads:
        return str(trads[0])
    return "all"


def _fetch_gcloud_token() -> str:
    gcloud_bin = shutil.which("gcloud") or str(Path.home() / ".local/google-cloud-sdk/bin/gcloud")
    env = {**os.environ, "CLOUDSDK_PYTHON": os.environ.get("CLOUDSDK_PYTHON", "python3")}
    return subprocess.check_output([gcloud_bin, "auth", "print-access-token"], env=env, text=True).strip()


def _embed_vertex_ai(
    texts: list[str],
    project_id: str,
    location: str,
    model_name: str = "gemini-embedding-001",
    batch_size: int = 100,
) -> list[list[float]]:
    import google.auth.credentials  # type: ignore[import-untyped]
    from google import genai  # type: ignore[import-untyped]
    from google.genai import types  # type: ignore[import-untyped]

    class _GcloudTokenCreds(google.auth.credentials.Credentials):
        def __init__(self) -> None:
            super().__init__()
            self.token = _fetch_gcloud_token()
            self._fetched_at = time.monotonic()

        def refresh(self, _request: Any) -> None:
            self.token = _fetch_gcloud_token()
            self._fetched_at = time.monotonic()

        @property
        def valid(self) -> bool:
            return bool(self.token) and (time.monotonic() - self._fetched_at) < 2400

    creds = _GcloudTokenCreds()
    client = genai.Client(vertexai=True, project=project_id, location=location, credentials=creds)
    out: list[list[float]] = []
    total = len(texts)

    for start in range(0, total, batch_size):
        batch = texts[start : start + batch_size]
        if not creds.valid:
            creds.refresh(None)
        last_exc: Exception | None = None
        for attempt in range(3):
            try:
                resp = client.models.embed_content(
                    model=model_name,
                    contents=batch,
                    config=types.EmbedContentConfig(output_dimensionality=EMBED_DIM),
                )
                for emb in resp.embeddings:
                    vals = list(emb.values)
                    norm = math.sqrt(sum(v * v for v in vals)) or 1.0
                    out.append([v / norm for v in vals[:EMBED_DIM]])
                break
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                if attempt < 2:
                    if "401" in str(exc) or "UNAUTHENTICATED" in str(exc):
                        creds.refresh(None)
                    time.sleep(2 ** (attempt + 1))
        else:
            raise RuntimeError(f"Échec Vertex AI batch {start}: {last_exc}") from last_exc

        done = min(start + batch_size, total)
        if done % 500 == 0 or done == total:
            print(f"    -> Vertex AI {done}/{total} embeddings générés...", flush=True)
    return out


def _embed_svd_offline(texts: list[str]) -> list[list[float]]:
    """Fallback déterministe hors ligne : n-grammes + TF-IDF hachés -> 256-D (SVD numpy ou projection stdlib)."""
    n_docs = len(texts)
    if n_docs == 0:
        return []
    bins = 2048
    doc_tf: list[dict[int, float]] = []
    df = [0] * bins

    for raw in texts:
        low = raw.lower()
        counts: Counter[int] = Counter()
        for tok in _TOKEN_RE.findall(low):
            counts[zlib.crc32(tok.encode("utf-8")) % bins] += 1
            if len(tok) >= 4:
                for i in range(len(tok) - 2):
                    counts[zlib.crc32(tok[i : i + 3].encode("utf-8")) % bins] += 1
        doc_tf.append(dict(counts))
        for b in counts:
            df[b] += 1

    idf = [math.log((1.0 + n_docs) / (1.0 + df[b])) + 1.0 for b in range(bins)]

    if HAS_NUMPY and n_docs >= 4:
        mat = np.zeros((n_docs, bins), dtype=np.float32)
        for row_i, tf_map in enumerate(doc_tf):
            for b, cnt in tf_map.items():
                mat[row_i, b] = math.log1p(cnt) * idf[b]
        norms = np.linalg.norm(mat, axis=1, keepdims=True)
        norms[norms == 0.0] = 1.0
        mat /= norms

        # Projection aléatoire orthogonale rapide -> SVD 256D
        rng = np.random.default_rng(42)
        q_dim = min(bins, max(EMBED_DIM, min(384, n_docs)))
        proj = rng.normal(0.0, 1.0 / math.sqrt(q_dim), size=(bins, q_dim)).astype(np.float32)
        sub = mat @ proj
        u, s, _ = np.linalg.svd(sub, full_matrices=False)
        k = min(EMBED_DIM, u.shape[1])
        coords = u[:, :k] * np.sqrt(np.maximum(s[:k], 1e-6))
        if k < EMBED_DIM:
            coords = np.pad(coords, ((0, 0), (0, EMBED_DIM - k)))
        cn = np.linalg.norm(coords, axis=1, keepdims=True)
        cn[cn == 0.0] = 1.0
        coords = (coords / cn).astype(np.float32)
        return coords.tolist()

    # Fallback 100% pure stdlib si numpy absent
    out: list[list[float]] = []
    for tf_map in doc_tf:
        vec = [0.0] * EMBED_DIM
        for b, cnt in tf_map.items():
            w = math.log1p(cnt) * idf[b]
            h1 = (b * 2654435761) & 0xFFFFFFFF
            vec[h1 % EMBED_DIM] += w
            vec[(h1 >> 8) % EMBED_DIM] += w if ((h1 >> 16) & 1) else -w
        norm = math.sqrt(sum(x * x for x in vec)) or 1.0
        out.append([x / norm for x in vec])
    return out


def _project_3d_numpy(anchor_mat: Any) -> Any:
    """Projette les vecteurs ancres R^256 -> R^3 via Laplacien spectral k-NN + PCA + raffinement de forces."""
    n = int(anchor_mat.shape[0])
    if n <= 3:
        out = np.zeros((n, 3), dtype=np.float32)
        for i in range(n):
            out[i, i % 3] = 0.6 if i == 0 else -0.6
        return out

    # 1. PCA 3D globale via SVD centrée
    centered = anchor_mat - anchor_mat.mean(axis=0, keepdims=True)
    u, s, _ = np.linalg.svd(centered, full_matrices=False)
    k_pca = min(3, u.shape[1])
    pca_3d = np.zeros((n, 3), dtype=np.float32)
    pca_3d[:, :k_pca] = u[:, :k_pca] * s[:k_pca]
    pca_std = float(np.std(pca_3d)) or 1.0
    pca_3d /= pca_std

    # 2. Graphe d'affinité k-NN symétrique & Laplacien normalisé (top 3 vecteurs non triviaux)
    sim = anchor_mat @ anchor_mat.T
    np.fill_diagonal(sim, -2.0)
    knn = min(16, n - 1)
    top_idx = np.argpartition(sim, -knn, axis=1)[:, -knn:]
    rows_idx = np.repeat(np.arange(n), knn)
    cols_idx = top_idx.reshape(-1)
    edge_sims = np.maximum(0.0, sim[rows_idx, cols_idx]).astype(np.float32) ** 2

    w_mat = np.zeros((n, n), dtype=np.float32)
    w_mat[rows_idx, cols_idx] = edge_sims
    w_mat = np.maximum(w_mat, w_mat.T)
    deg = w_mat.sum(axis=1)
    inv_sqrt_deg = np.where(deg > 1e-8, 1.0 / np.sqrt(np.maximum(deg, 1e-8)), 0.0).astype(np.float32)
    m_mat = (inv_sqrt_deg[:, None] * w_mat) * inv_sqrt_deg[None, :]

    # Itération de sous-espace pour extraire les 4 plus grands vecteurs propres sans coût O(n^3)
    rng = np.random.default_rng(7)
    sub_k = min(12, n)
    q, _ = np.linalg.qr(rng.normal(size=(n, sub_k)).astype(np.float32))
    for _ in range(10):
        q, _ = np.linalg.qr(m_mat @ q)
    small_h = q.T @ (m_mat @ q)
    evals, evecs = np.linalg.eigh(small_h)
    order = np.argsort(evals)[::-1]
    eig_full = q @ evecs[:, order]
    spec_start = 1 if eig_full.shape[1] >= 4 else 0
    spec_3d = np.zeros((n, 3), dtype=np.float32)
    take = min(3, eig_full.shape[1] - spec_start)
    if take > 0:
        spec_3d[:, :take] = eig_full[:, spec_start : spec_start + take]
    spec_std = float(np.std(spec_3d)) or 1.0
    spec_3d /= spec_std

    pos = (0.55 * spec_3d + 0.45 * pca_3d).astype(np.float32)

    # 3. 100 itérations de forces vectorisées (attraction k-NN + répulsion 32 négatifs/nœud)
    w_norm = edge_sims / (float(np.mean(edge_sims)) + 1e-6)
    neg_count = min(32, max(4, n - 1))
    for step in range(100):
        lr = 0.045 * (1.0 - step / 115.0)
        disp = np.zeros_like(pos)

        diff_att = pos[cols_idx] - pos[rows_idx]
        pull = (diff_att * w_norm[:, None]).reshape(n, knn, 3).sum(axis=1)
        disp += pull * 0.16

        neg_idx = rng.integers(0, n, size=(n, neg_count))
        diff_rep = pos[:, None, :] - pos[neg_idx]
        dist_sq = (diff_rep * diff_rep).sum(axis=2, keepdims=True)
        push = (diff_rep / (0.12 + dist_sq)).sum(axis=1)
        disp += push * (0.38 / neg_count)

        disp_norm = np.linalg.norm(disp, axis=1, keepdims=True)
        disp = np.where(disp_norm > 0.25, disp * (0.25 / np.maximum(disp_norm, 1e-6)), disp)
        pos += lr * disp
        pos -= pos.mean(axis=0, keepdims=True)

    # Normalisation sphérique douce : 98e percentile à r=1.0, tassement tanh au-delà de 1.15
    radii = np.linalg.norm(pos, axis=1)
    scale = float(np.percentile(radii, 98)) if n >= 10 else (float(np.max(radii)) or 1.0)
    if scale <= 1e-6:
        scale = 1.0
    pos /= scale
    radii = np.linalg.norm(pos, axis=1, keepdims=True)
    too_far = radii > 1.15
    clamped_r = 1.15 + 0.25 * np.tanh((radii - 1.15) / 0.25)
    pos = np.where(too_far, pos * (clamped_r / np.maximum(radii, 1e-6)), pos)
    return pos.astype(np.float32)


def _spherical_kmeans_numpy(vecs: Any, anchor_indices: Any, k: int = 16, iters: int = 25) -> list[int]:
    n = int(vecs.shape[0])
    if n == 0:
        return []
    k_eff = min(k, len(anchor_indices))
    step = max(1, len(anchor_indices) // k_eff)
    centers = vecs[anchor_indices[::step][:k_eff]].copy()

    labels = np.zeros(n, dtype=np.int32)
    chunk = 2048
    for _ in range(iters):
        for s in range(0, n, chunk):
            e = min(n, s + chunk)
            labels[s:e] = np.argmax(vecs[s:e] @ centers.T, axis=1)
        new_centers = np.zeros_like(centers)
        for cid in range(k_eff):
            mask = labels == cid
            if np.any(mask):
                c = vecs[mask].sum(axis=0)
                cn = float(np.linalg.norm(c)) or 1.0
                new_centers[cid] = c / cn
            else:
                new_centers[cid] = centers[cid]
        centers = new_centers
    return [int(x) for x in labels]


def _quantize_q8_bytes(vec: list[float]) -> bytes:
    arr = [max(-127, min(127, int(round(float(v) * 127.0)))) for v in vec]
    return bytes((x & 0xFF) for x in arr)


def _norm_vec(vec: list[float]) -> list[float]:
    n = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / n for v in vec]


def _load_curated_topic_keys() -> set[str]:
    p = PACKAGE_DIR / "data_curated" / "agent_curated_topics.json"
    if not p.is_file():
        return set()
    raw = json.loads(p.read_text(encoding="utf-8"))
    if isinstance(raw, dict):
        return {str(k).strip().lower() for k in raw}
    if isinstance(raw, list):
        out: set[str] = set()
        for item in raw:
            if isinstance(item, dict) and item.get("topic_key"):
                out.add(str(item["topic_key"]).strip().lower())
            elif isinstance(item, str):
                out.add(item.strip().lower())
        return out
    return set()


def run_build_embeddings(
    db_path: Path | None = None,
    backend: str = "auto",
    project_id: str = "",
    location: str = "us-central1",
) -> dict[str, Any]:
    """Construit atomiquement concept_embeddings, embedding_neighbors et embedding_meta."""
    eff_db = db_path if db_path is not None else resolve_db_path(data_dir=resolve_data_dir())
    if not eff_db.exists():
        raise FileNotFoundError(f"Base introuvable: {eff_db}")

    t0 = time.monotonic()
    work_db = Path("/tmp/bible_emb.db")
    for sidecar in (work_db, Path(str(work_db) + "-wal"), Path(str(work_db) + "-shm")):
        if sidecar.exists():
            sidecar.unlink()

    print(f"[1/5] Copie de travail vers {work_db}...", flush=True)
    shutil.copyfile(eff_db, work_db)

    conn = sqlite3.connect(str(work_db))
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA journal_mode = DELETE")
        conn.execute("PRAGMA synchronous = OFF")
        conn.execute("PRAGMA temp_store = MEMORY")
        conn.execute("PRAGMA cache_size = -24000")

        print("[2/5] Extraction des cartes textuelles (chapitres, sujets, personnages)...", flush=True)
        books_meta = {int(r["book_id"]): dict(r) for r in conn.execute("SELECT * FROM books ORDER BY book_id ASC")}
        domains_meta = {str(r["domain_id"]): dict(r) for r in conn.execute("SELECT * FROM macro_domains")}

        # Textes de référence par verset (fr prioritaire, en/grc fallback)
        v_texts: dict[int, str] = {}
        for vid, lc, txt in conn.execute(
            "SELECT verse_id, lang_code, text FROM verse_texts WHERE lang_code IN ('fr', 'en', 'grc', 'es')"
        ):
            iv = int(vid)
            if lc == "fr" or iv not in v_texts:
                v_texts[iv] = str(txt)

        # Chapitres
        chap_vids: dict[tuple[int, int], list[int]] = defaultdict(list)
        vid_to_bc: dict[int, tuple[int, int]] = {}
        for vid, bid, ch in conn.execute("SELECT verse_id, book_id, chapter FROM verses ORDER BY verse_id ASC"):
            iv, ib, ic = int(vid), int(bid), int(ch)
            chap_vids[(ib, ic)].append(iv)
            vid_to_bc[iv] = (ib, ic)

        # Top 5 sujets par chapitre
        chap_topic_scores: dict[tuple[int, int], Counter[int]] = defaultdict(Counter)
        for tid, vid, w in conn.execute("SELECT topic_id, verse_id, weight FROM verse_topics"):
            bc = vid_to_bc.get(int(vid))
            if bc is not None:
                chap_topic_scores[bc][int(tid)] += int(w)

        all_topics = {
            int(r["topic_id"]): dict(r)
            for r in conn.execute("SELECT * FROM topics ORDER BY verse_count DESC, topic_id ASC").fetchall()
        }

        chapter_keys = sorted(chap_vids.keys())
        chapter_cards: list[str] = []
        for (bid, ch) in chapter_keys:
            b = books_meta[bid]
            trad = _primary_tradition_for_book(bid)
            top_lbls = [
                all_topics[tid]["label_fr"]
                for tid, _ in chap_topic_scores[(bid, ch)].most_common(5)
                if tid in all_topics
            ]
            body = " ".join(v_texts.get(v, "") for v in chap_vids[(bid, ch)] if v_texts.get(v))
            card = f"{b['name_fr']} ({b['usfm_code']} ch.{ch}, {trad}) | Sujets: {', '.join(top_lbls)} | {body}"
            chapter_cards.append(card[:2400])

        # Sélection des ~900 sujets ancres
        curated_keys = _load_curated_topic_keys()
        anchor_topic_ids: list[int] = []
        seen_tids: set[int] = set()

        def _add_tid(tid: int) -> None:
            if tid in all_topics and tid not in seen_tids:
                seen_tids.add(tid)
                anchor_topic_ids.append(tid)

        for tid, row in all_topics.items():
            if str(row["topic_key"]).lower() in curated_keys:
                _add_tid(tid)

        per_dom: dict[str, int] = defaultdict(int)
        for tid, row in all_topics.items():
            dom = str(row["domain_id"])
            if per_dom[dom] < 35:
                _add_tid(tid)
                per_dom[dom] += 1

        try:
            for (tid_raw,) in conn.execute(
                "SELECT topic_id FROM book_topics WHERE book_id >= 101 GROUP BY topic_id ORDER BY SUM(verse_count) DESC LIMIT 220"
            ):
                _add_tid(int(tid_raw))
        except sqlite3.OperationalError:
            pass

        for tid in all_topics:
            if len(anchor_topic_ids) >= 900:
                break
            _add_tid(tid)
        anchor_topic_ids = anchor_topic_ids[:900]

        # Excerpts pour les sujets ancres (1 passe SQL ciblée)
        topic_excerpts: dict[int, list[str]] = defaultdict(list)
        if anchor_topic_ids:
            ph = ",".join("?" for _ in anchor_topic_ids)
            for tid, vid in conn.execute(
                f"SELECT topic_id, verse_id FROM verse_topics WHERE topic_id IN ({ph}) ORDER BY topic_id ASC, weight DESC, verse_id ASC",
                anchor_topic_ids,
            ):
                it = int(tid)
                if len(topic_excerpts[it]) < 3:
                    txt = v_texts.get(int(vid), "")
                    if txt:
                        topic_excerpts[it].append(txt[:160])

        core_topic_cards: list[str] = []
        for tid in anchor_topic_ids:
            tr = all_topics[tid]
            dom_fr = domains_meta.get(str(tr["domain_id"]), {}).get("name_fr", tr["domain_id"])
            card = (
                f"Concept: {tr['label_fr']} | ES: {tr['label_es']} | EL: {tr['label_el']} | EN: {tr['label_en']} | "
                f"Domaine: {dom_fr} | Mots-clés: {tr['keywords_fr']}, {tr['keywords_en']}, {tr['keywords_grc']} | "
                f"{tr['summary_fr']} | Extraits: {' / '.join(topic_excerpts[tid])}"
            )
            core_topic_cards.append(card[:2200])

        # Personnages
        personas_rows = [
            dict(r) for r in conn.execute("SELECT * FROM personas ORDER BY is_featured DESC, sort_order ASC").fetchall()
        ]
        persona_excerpts: dict[str, list[str]] = defaultdict(list)
        persona_chaps: dict[str, Counter[tuple[int, int]]] = defaultdict(Counter)
        for pid, vid in conn.execute(
            "SELECT persona_id, verse_id FROM verse_personas WHERE role IN ('spoken', 'authored') ORDER BY persona_id ASC, verse_id ASC"
        ):
            spid = str(pid)
            iv = int(vid)
            bc = vid_to_bc.get(iv)
            if bc is not None:
                persona_chaps[spid][bc] += 1
            if len(persona_excerpts[spid]) < 4:
                txt = v_texts.get(iv, "")
                if txt:
                    persona_excerpts[spid].append(txt[:160])

        persona_cards: list[str] = []
        for pr in personas_rows:
            spid = str(pr["persona_id"])
            card = (
                f"Personnage / Penseur: {pr['name_fr']} ({pr['name_en']}) | "
                f"Rôle: {pr['role_summary_fr']} | Extraits: {' / '.join(persona_excerpts[spid])}"
            )
            persona_cards.append(card[:2200])

        # Génération des embeddings ancres
        all_cards = chapter_cards + core_topic_cards + persona_cards
        print(
            f"[3/5] Génération de {len(all_cards)} embeddings {EMBED_DIM}D "
            f"(chapitres={len(chapter_cards)}, sujets={len(core_topic_cards)}, personnages={len(persona_cards)}, backend={backend})...",
            flush=True,
        )
        model_used = "tfidf-svd-256"
        raw_vecs: list[list[float]]
        if backend == "svd":
            raw_vecs = _embed_svd_offline(all_cards)
        else:
            eff_project = (
                project_id
                or os.environ.get("GOOGLE_CLOUD_PROJECT")
                or os.environ.get("GCP_PROJECT_ID")
                or ""
            )
            if not eff_project:
                if backend == "vertex":
                    raise ValueError("Spécifier --project ou GOOGLE_CLOUD_PROJECT pour --backend vertex")
                print("  [!] Projet GCP non défini, repli SVD hors ligne.", flush=True)
                raw_vecs = _embed_svd_offline(all_cards)
            else:
                try:
                    raw_vecs = _embed_vertex_ai(all_cards, project_id=eff_project, location=location)
                    model_used = "gemini-embedding-001"
                except Exception as exc:  # noqa: BLE001
                    if backend == "vertex":
                        raise
                    print(f"  [!] Vertex AI indisponible ({exc}), repli SVD hors ligne.", flush=True)
                    raw_vecs = _embed_svd_offline(all_cards)

        n_ch = len(chapter_cards)
        n_ct = len(core_topic_cards)
        ch_vecs = raw_vecs[:n_ch]
        ct_vecs = raw_vecs[n_ch : n_ch + n_ct]
        pe_vecs = raw_vecs[n_ch + n_ct :]

        chap_idx_by_key = {k: idx for idx, k in enumerate(chapter_keys)}
        ch_mat = (
            np.array(ch_vecs, dtype=np.float32) if HAS_NUMPY else None
        )

        # Centroides chapitres pour tous les sujets (en une passe mémoire légère sur verse_topics)
        print("[4/5] Synthèse vectorielle corpus complet, projection 3D & voisins...", flush=True)
        topic_ids_sorted = sorted(all_topics.keys())
        tid_to_row = {tid: idx for idx, tid in enumerate(topic_ids_sorted)}

        if HAS_NUMPY and n_ch > 0:
            topic_centroids = np.zeros((len(topic_ids_sorted), EMBED_DIM), dtype=np.float32)
            vid_to_cidx = {vid: chap_idx_by_key[bc] for vid, bc in vid_to_bc.items() if bc in chap_idx_by_key}
            buf_t: list[int] = []
            buf_c: list[int] = []
            buf_w: list[float] = []
            for tid_r, vid_r, w_r in conn.execute("SELECT topic_id, verse_id, weight FROM verse_topics"):
                trow = tid_to_row.get(int(tid_r))
                crow = vid_to_cidx.get(int(vid_r))
                if trow is not None and crow is not None:
                    buf_t.append(trow)
                    buf_c.append(crow)
                    buf_w.append(float(w_r))
                    if len(buf_t) >= 40000:
                        np.add.at(
                            topic_centroids,
                            np.array(buf_t, dtype=np.int32),
                            ch_mat[np.array(buf_c, dtype=np.int32)] * np.array(buf_w, dtype=np.float32)[:, None],
                        )
                        buf_t.clear()
                        buf_c.clear()
                        buf_w.clear()
            if buf_t:
                np.add.at(
                    topic_centroids,
                    np.array(buf_t, dtype=np.int32),
                    ch_mat[np.array(buf_c, dtype=np.int32)] * np.array(buf_w, dtype=np.float32)[:, None],
                )
        else:
            acc_vecs: list[list[float]] = [[0.0] * EMBED_DIM for _ in topic_ids_sorted]
            for tid_r, vid_r, w_r in conn.execute("SELECT topic_id, verse_id, weight FROM verse_topics"):
                trow = tid_to_row.get(int(tid_r))
                bc = vid_to_bc.get(int(vid_r))
                if trow is not None and bc in chap_idx_by_key:
                    cv = ch_vecs[chap_idx_by_key[bc]]
                    fw = float(w_r)
                    tgt = acc_vecs[trow]
                    for j in range(EMBED_DIM):
                        tgt[j] += cv[j] * fw

        def _get_topic_cent(trow: int) -> list[float]:
            if HAS_NUMPY and n_ch > 0:
                v = topic_centroids[trow].tolist()
            else:
                v = acc_vecs[trow]
            if not any(v):
                return list(ch_vecs[0]) if ch_vecs else [1.0] + [0.0] * (EMBED_DIM - 1)
            return _norm_vec(v)

        core_pos_map = {tid: idx for idx, tid in enumerate(anchor_topic_ids)}
        core_final_vecs: dict[int, list[float]] = {}
        domain_accum: dict[str, list[float]] = defaultdict(lambda: [0.0] * EMBED_DIM)
        for tid in anchor_topic_ids:
            dvec = ct_vecs[core_pos_map[tid]]
            cvec = _get_topic_cent(tid_to_row[tid])
            blended = _norm_vec([0.65 * dvec[j] + 0.35 * cvec[j] for j in range(EMBED_DIM)])
            core_final_vecs[tid] = blended
            dom = str(all_topics[tid]["domain_id"])
            for j in range(EMBED_DIM):
                domain_accum[dom][j] += blended[j]

        global_mean = _norm_vec(
            [sum(v[j] for v in core_final_vecs.values()) for j in range(EMBED_DIM)]
            if core_final_vecs
            else [1.0] + [0.0] * (EMBED_DIM - 1)
        )
        domain_means = {
            dom: (_norm_vec(acc) if any(acc) else global_mean) for dom, acc in domain_accum.items()
        }

        all_topic_vecs: dict[int, list[float]] = {}
        minor_tids: list[int] = []
        for tid in topic_ids_sorted:
            if tid in core_final_vecs:
                all_topic_vecs[tid] = core_final_vecs[tid]
            else:
                minor_tids.append(tid)
                cvec = _get_topic_cent(tid_to_row[tid])
                dmean = domain_means.get(str(all_topics[tid]["domain_id"]), global_mean)
                all_topic_vecs[tid] = _norm_vec([0.85 * cvec[j] + 0.15 * dmean[j] for j in range(EMBED_DIM)])

        # Livres (96) & Personnages (48)
        book_vecs: dict[int, list[float]] = {}
        sorted_bids = sorted(books_meta.keys())
        for bid in sorted_bids:
            acc = [0.0] * EMBED_DIM
            has_any = False
            for (cbid, ch), cidx in chap_idx_by_key.items():
                if cbid == bid:
                    has_any = True
                    w = float(len(chap_vids[(cbid, ch)]))
                    cv = ch_vecs[cidx]
                    for j in range(EMBED_DIM):
                        acc[j] += cv[j] * w
            book_vecs[bid] = _norm_vec(acc) if has_any else global_mean

        persona_vecs: dict[str, list[float]] = {}
        for p_idx, pr in enumerate(personas_rows):
            spid = str(pr["persona_id"])
            dvec = pe_vecs[p_idx]
            ch_counts = persona_chaps.get(spid)
            if ch_counts:
                acc = [0.0] * EMBED_DIM
                for bc, cnt in ch_counts.items():
                    cidx = chap_idx_by_key.get(bc)
                    if cidx is not None:
                        cv = ch_vecs[cidx]
                        for j in range(EMBED_DIM):
                            acc[j] += cv[j] * float(cnt)
                cvec = _norm_vec(acc) if any(acc) else dvec
                persona_vecs[spid] = _norm_vec([0.55 * dvec[j] + 0.45 * cvec[j] for j in range(EMBED_DIM)])
            else:
                persona_vecs[spid] = list(dvec)

        # Liste ordonnée des ancres pour projection 3D
        entities: list[dict[str, Any]] = []
        anchor_vecs_list: list[list[float]] = []

        for idx, (bid, ch) in enumerate(chapter_keys):
            b = books_meta[bid]
            dom = str(
                all_topics[chap_topic_scores[(bid, ch)].most_common(1)[0][0]]["domain_id"]
                if chap_topic_scores[(bid, ch)]
                else ""
            )
            entities.append({
                "entity_type": "chapter",
                "entity_id": f"{bid}:{ch}",
                "label_fr": f"{b['name_fr']} {ch}",
                "label_es": f"{b['name_es']} {ch}",
                "label_el": f"{b['name_el']} {ch}",
                "label_en": f"{b['name_en']} {ch}",
                "domain_id": dom,
                "tradition_id": _primary_tradition_for_book(bid),
                "book_id": bid,
                "chapter": ch,
                "weight": len(chap_vids[(bid, ch)]),
                "vec": ch_vecs[idx],
                "is_anchor": True,
            })
            anchor_vecs_list.append(ch_vecs[idx])

        for tid in anchor_topic_ids:
            tr = all_topics[tid]
            entities.append({
                "entity_type": "topic",
                "entity_id": str(tid),
                "label_fr": tr["label_fr"],
                "label_es": tr["label_es"],
                "label_el": tr["label_el"],
                "label_en": tr["label_en"],
                "domain_id": tr["domain_id"],
                "tradition_id": "",
                "book_id": 0,
                "chapter": 0,
                "weight": int(tr["verse_count"]),
                "vec": all_topic_vecs[tid],
                "is_anchor": True,
            })
            anchor_vecs_list.append(all_topic_vecs[tid])

        for bid in sorted_bids:
            b = books_meta[bid]
            entities.append({
                "entity_type": "book",
                "entity_id": str(bid),
                "label_fr": b["name_fr"],
                "label_es": b["name_es"],
                "label_el": b["name_el"],
                "label_en": b["name_en"],
                "domain_id": b["category_key"],
                "tradition_id": _primary_tradition_for_book(bid),
                "book_id": bid,
                "chapter": 0,
                "weight": int(b["verse_count"]),
                "vec": book_vecs[bid],
                "is_anchor": True,
            })
            anchor_vecs_list.append(book_vecs[bid])

        for pr in personas_rows:
            spid = str(pr["persona_id"])
            entities.append({
                "entity_type": "persona",
                "entity_id": spid,
                "label_fr": pr["name_fr"],
                "label_es": pr["name_es"],
                "label_el": pr["name_el"],
                "label_en": pr["name_en"],
                "domain_id": "",
                "tradition_id": "",
                "book_id": 0,
                "chapter": 0,
                "weight": max(1, int(pr["propos_verse_count"] or pr["mentioned_verse_count"] or 1)),
                "vec": persona_vecs[spid],
                "is_anchor": True,
            })
            anchor_vecs_list.append(persona_vecs[spid])

        # Projection 3D ancres + interpolation minor topics
        n_anchors = len(entities)
        core_anchor_start = n_ch
        core_anchor_end = n_ch + len(anchor_topic_ids)

        if HAS_NUMPY:
            anchor_mat = np.array(anchor_vecs_list, dtype=np.float32)
            anchor_xyz = _project_3d_numpy(anchor_mat)
        else:
            anchor_xyz_list: list[list[float]] = []
            for v in anchor_vecs_list:
                x, y, z = sum(v[0:85]), sum(v[85:170]), sum(v[170:256])
                rm = math.sqrt(x * x + y * y + z * z) or 1.0
                anchor_xyz_list.append([x / rm, y / rm, z / rm])
            anchor_xyz = anchor_xyz_list

        for idx, ent in enumerate(entities):
            xyz = anchor_xyz[idx]
            ent["x"], ent["y"], ent["z"] = round(float(xyz[0]), 5), round(float(xyz[1]), 5), round(float(xyz[2]), 5)

        if minor_tids:
            if HAS_NUMPY and len(anchor_topic_ids) > 0:
                core_mat = anchor_mat[core_anchor_start:core_anchor_end]
                core_xyz = anchor_xyz[core_anchor_start:core_anchor_end]
                minor_mat = np.array([all_topic_vecs[tid] for tid in minor_tids], dtype=np.float32)
                k_interp = min(8, len(anchor_topic_ids))
                for start in range(0, len(minor_tids), 1000):
                    end = min(len(minor_tids), start + 1000)
                    sims = minor_mat[start:end] @ core_mat.T
                    top_k = np.argpartition(sims, -k_interp, axis=1)[:, -k_interp:]
                    r_idx = np.arange(end - start)[:, None]
                    w_top = np.maximum(0.05, sims[r_idx, top_k])
                    w_top /= w_top.sum(axis=1, keepdims=True)
                    interp = (core_xyz[top_k] * w_top[:, :, None]).sum(axis=1)
                    for loc_i, tid in enumerate(minor_tids[start:end]):
                        tr = all_topics[tid]
                        h = zlib.crc32(str(tid).encode("utf-8"))
                        jx = (((h & 0xFF) / 127.5) - 1.0) * 0.03
                        jy = ((((h >> 8) & 0xFF) / 127.5) - 1.0) * 0.03
                        jz = ((((h >> 16) & 0xFF) / 127.5) - 1.0) * 0.03
                        entities.append({
                            "entity_type": "topic",
                            "entity_id": str(tid),
                            "label_fr": tr["label_fr"],
                            "label_es": tr["label_es"],
                            "label_el": tr["label_el"],
                            "label_en": tr["label_en"],
                            "domain_id": tr["domain_id"],
                            "tradition_id": "",
                            "book_id": 0,
                            "chapter": 0,
                            "weight": int(tr["verse_count"]),
                            "x": round(float(interp[loc_i, 0]) + jx, 5),
                            "y": round(float(interp[loc_i, 1]) + jy, 5),
                            "z": round(float(interp[loc_i, 2]) + jz, 5),
                            "vec": all_topic_vecs[tid],
                            "is_anchor": False,
                        })
            else:
                for tid in minor_tids:
                    tr = all_topics[tid]
                    v = all_topic_vecs[tid]
                    x, y, z = sum(v[0:85]), sum(v[85:170]), sum(v[170:256])
                    rm = math.sqrt(x * x + y * y + z * z) or 1.0
                    entities.append({
                        "entity_type": "topic",
                        "entity_id": str(tid),
                        "label_fr": tr["label_fr"],
                        "label_es": tr["label_es"],
                        "label_el": tr["label_el"],
                        "label_en": tr["label_en"],
                        "domain_id": tr["domain_id"],
                        "tradition_id": "",
                        "book_id": 0,
                        "chapter": 0,
                        "weight": int(tr["verse_count"]),
                        "x": round(x / rm, 5),
                        "y": round(y / rm, 5),
                        "z": round(z / rm, 5),
                        "vec": v,
                        "is_anchor": False,
                    })

        # Clusters Sphériques K-Means (0..15)
        if HAS_NUMPY:
            all_mat = np.array([e["vec"] for e in entities], dtype=np.float32)
            cluster_ids = _spherical_kmeans_numpy(all_mat, np.arange(n_anchors, dtype=np.int32), k=16, iters=25)
        else:
            cluster_ids = [idx % 16 for idx in range(len(entities))]

        ce_rows: list[tuple[Any, ...]] = []
        for idx, ent in enumerate(entities):
            ce_rows.append((
                ent["entity_type"],
                ent["entity_id"],
                ent["label_fr"],
                ent["label_es"],
                ent["label_el"],
                ent["label_en"],
                ent["domain_id"],
                ent["tradition_id"],
                int(ent["book_id"]),
                int(ent["chapter"]),
                int(ent["weight"]),
                int(cluster_ids[idx]),
                float(ent["x"]),
                float(ent["y"]),
                float(ent["z"]),
                _quantize_q8_bytes(ent["vec"]),
            ))

        # Précalcul des voisins cosinus (embedding_neighbors)
        neighbor_rows: list[tuple[str, str, str, str, int, float]] = []
        topic_pool_indices = [
            i for i, e in enumerate(entities) if e["entity_type"] == "topic"
        ][:1500]
        # S'assure d'inclure les sujets ancres dans le pool cible
        tp_set = set(topic_pool_indices)
        for i, e in enumerate(entities):
            if e["entity_type"] == "topic" and e["is_anchor"] and i not in tp_set:
                topic_pool_indices.append(i)
                tp_set.add(i)

        chap_pool_indices = [i for i, e in enumerate(entities) if e["entity_type"] == "chapter"]
        book_pool_indices = [i for i, e in enumerate(entities) if e["entity_type"] == "book"]
        pers_pool_indices = [i for i, e in enumerate(entities) if e["entity_type"] == "persona"]

        if HAS_NUMPY:
            def _emit_neighbors(src_indices: list[int], pool_indices: list[int], n_type: str, top_k: int, prefer_cross_book: bool = False) -> None:
                if not src_indices or not pool_indices:
                    return
                pool_mat = all_mat[np.array(pool_indices, dtype=np.int32)]
                for b_start in range(0, len(src_indices), 1000):
                    b_idx = src_indices[b_start : b_start + 1000]
                    sims = all_mat[np.array(b_idx, dtype=np.int32)] @ pool_mat.T
                    for row_i, src_pos in enumerate(b_idx):
                        src_e = entities[src_pos]
                        s_row = sims[row_i]
                        # Récupère assez de candidats pour exclure self et favoriser d'autres livres
                        cand_k = min(len(pool_indices), top_k + (18 if prefer_cross_book else 4))
                        top_cand = np.argpartition(s_row, -cand_k)[-cand_k:] if cand_k < len(pool_indices) else np.arange(len(pool_indices))
                        ordered = sorted(top_cand, key=lambda c: float(s_row[c]), reverse=True)
                        picked: list[tuple[int, float]] = []
                        same_book_fallback: list[tuple[int, float]] = []
                        for c_pos in ordered:
                            tgt_pos = pool_indices[int(c_pos)]
                            if tgt_pos == src_pos:
                                continue
                            score = float(s_row[c_pos])
                            tgt_e = entities[tgt_pos]
                            if prefer_cross_book and src_e["book_id"] and tgt_e["book_id"] == src_e["book_id"]:
                                same_book_fallback.append((tgt_pos, score))
                                continue
                            picked.append((tgt_pos, score))
                            if len(picked) >= top_k:
                                break
                        if len(picked) < top_k and same_book_fallback:
                            for tp, sc in same_book_fallback:
                                picked.append((tp, sc))
                                if len(picked) >= top_k:
                                    break
                        for rnk, (tgt_pos, score) in enumerate(picked, start=1):
                            tgt_e = entities[tgt_pos]
                            neighbor_rows.append((
                                src_e["entity_type"],
                                src_e["entity_id"],
                                n_type,
                                tgt_e["entity_id"],
                                rnk,
                                round(score, 5),
                            ))

            anchor_indices = list(range(n_anchors))
            minor_indices = list(range(n_anchors, len(entities)))
            _emit_neighbors(anchor_indices, topic_pool_indices, "topic", 10)
            _emit_neighbors(anchor_indices, chap_pool_indices, "chapter", 8, prefer_cross_book=True)
            _emit_neighbors(anchor_indices, book_pool_indices, "book", 5)
            _emit_neighbors(anchor_indices, pers_pool_indices, "persona", 5)
            _emit_neighbors(minor_indices, topic_pool_indices, "topic", 6)
            _emit_neighbors(minor_indices, chap_pool_indices, "chapter", 4)
        else:
            # Calcul pur Python exact sur petit corpus fixture sans numpy
            def _cos(a: list[float], b: list[float]) -> float:
                return sum(x * y for x, y in zip(a, b))

            for i, src_e in enumerate(entities):
                for pool, n_type, top_k in (
                    (topic_pool_indices, "topic", 10 if src_e["is_anchor"] else 6),
                    (chap_pool_indices, "chapter", 8 if src_e["is_anchor"] else 4),
                    (book_pool_indices, "book", 5),
                    (pers_pool_indices, "persona", 5),
                ):
                    if not src_e["is_anchor"] and n_type in ("book", "persona"):
                        continue
                    scored = [
                        (_cos(src_e["vec"], entities[j]["vec"]), j)
                        for j in pool
                        if j != i
                    ]
                    scored.sort(reverse=True)
                    for rnk, (sc, j) in enumerate(scored[:top_k], start=1):
                        neighbor_rows.append((src_e["entity_type"], src_e["entity_id"], n_type, entities[j]["entity_id"], rnk, round(sc, 5)))

        print("[5/5] Écriture SQLite & ANALYZE...", flush=True)
        conn.execute("DROP TABLE IF EXISTS embedding_neighbors")
        conn.execute("DROP TABLE IF EXISTS concept_embeddings")
        conn.execute("DROP TABLE IF EXISTS embedding_meta")
        conn.executescript(EMBEDDINGS_SCHEMA_SQL)

        conn.executemany(
            "INSERT INTO concept_embeddings VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ce_rows,
        )
        conn.executemany(
            "INSERT INTO embedding_neighbors VALUES (?, ?, ?, ?, ?, ?)",
            neighbor_rows,
        )

        meta_items = {
            "model_name": model_used,
            "dimensions": str(EMBED_DIM),
            "total_entities": str(len(entities)),
            "chapter_count": str(n_ch),
            "topic_count": str(len(topic_ids_sorted)),
            "book_count": str(len(sorted_bids)),
            "persona_count": str(len(personas_rows)),
            "neighbor_links": str(len(neighbor_rows)),
            "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        conn.executemany("INSERT INTO embedding_meta VALUES (?, ?)", list(meta_items.items()))
        conn.execute("ANALYZE concept_embeddings")
        conn.execute("ANALYZE embedding_neighbors")
        conn.commit()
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
    print(
        f"[OK] Embeddings ({model_used}, {EMBED_DIM}D) construits en {elapsed:.1f}s : "
        f"{len(entities)} entités, {len(neighbor_rows)} liens sémantiques -> {eff_db}",
        flush=True,
    )
    return {**meta_items, "elapsed_s": round(elapsed, 2)}
