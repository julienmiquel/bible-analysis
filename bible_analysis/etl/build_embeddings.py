"""Génération d'embeddings 256-D (Vertex AI gemini-embedding-001 ou repli SVD) et projection 3D."""

from __future__ import annotations

import gc
import json
import math
import os
import re
import shutil
import sqlite3
import struct
import subprocess
import threading
import time
import unicodedata
import zlib
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from bible_analysis.config import PACKAGE_DIR, resolve_data_dir, resolve_db_path
from bible_analysis.etl.build_db import EMBEDDINGS_SCHEMA_SQL
from bible_analysis.topic_lexicon import MACRO_DOMAINS_BY_ID
from bible_analysis.traditions import BOOK_TRADITION_IDS

try:
    import numpy as np  # type: ignore[import-untyped]

    HAS_NUMPY = True
except ImportError:
    np = None  # type: ignore[assignment]
    HAS_NUMPY = False

EMBED_DIM = 256
VERSE_DIM = 64
_TOKEN_RE = re.compile(r"[^\W_]{2,}", re.UNICODE)
_FOLD_TR = str.maketrans({
    "à": "a", "á": "a", "â": "a", "ä": "a", "ã": "a", "å": "a",
    "é": "e", "è": "e", "ê": "e", "ë": "e",
    "í": "i", "ì": "i", "î": "i", "ï": "i",
    "ó": "o", "ò": "o", "ô": "o", "ö": "o", "õ": "o",
    "ú": "u", "ù": "u", "û": "u", "ü": "u",
    "ç": "c", "ñ": "n", "ý": "y", "ÿ": "y",
    "œ": "oe", "æ": "ae",
})


def _fold_vocab_token(tok: str) -> str:
    nfd = unicodedata.normalize("NFD", tok.lower())
    stripped = "".join("σ" if c == "ς" else c for c in nfd if unicodedata.category(c) != "Mn")
    return stripped.translate(_FOLD_TR)


def _dequantize_q8(blob: bytes, out_dim: int = EMBED_DIM) -> list[float]:
    n = min(len(blob), out_dim)
    if n <= 0:
        return [1.0] + [0.0] * (out_dim - 1)
    vals = [float(x) for x in struct.unpack(f"{len(blob)}b", blob)[:n]]
    if len(vals) < out_dim:
        vals.extend([0.0] * (out_dim - len(vals)))
    return _norm_vec(vals)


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


def _embed_batch_resilient(
    client: Any,
    creds: Any,
    creds_lock: threading.Lock,
    types_mod: Any,
    model_name: str,
    batch: list[str],
    out_dim: int,
) -> list[list[float]]:
    last_exc: Exception | None = None
    for attempt in range(5):
        with creds_lock:
            if not creds.valid:
                creds.refresh(None)
        try:
            resp = client.models.embed_content(
                model=model_name,
                contents=batch,
                config=types_mod.EmbedContentConfig(output_dimensionality=out_dim),
            )
            res: list[list[float]] = []
            for emb in resp.embeddings:
                vals = list(emb.values)
                norm = math.sqrt(sum(v * v for v in vals)) or 1.0
                res.append([v / norm for v in vals[:out_dim]])
            return res
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            msg = str(exc)
            if ("INVALID_ARGUMENT" in msg or "400" in msg) and len(batch) > 1:
                mid = len(batch) // 2
                return _embed_batch_resilient(
                    client, creds, creds_lock, types_mod, model_name, batch[:mid], out_dim
                ) + _embed_batch_resilient(
                    client, creds, creds_lock, types_mod, model_name, batch[mid:], out_dim
                )
            if "401" in msg or "UNAUTHENTICATED" in msg:
                with creds_lock:
                    creds.refresh(None)
            if attempt < 4:
                time.sleep(min(20.0, (1.8 ** (attempt + 1))))
    raise RuntimeError(f"Échec Vertex AI (batch={len(batch)}): {last_exc}") from last_exc


def _embed_vertex_ai(
    texts: list[str],
    project_id: str,
    location: str,
    model_name: str = "gemini-embedding-001",
    batch_size: int = 100,
    out_dim: int = EMBED_DIM,
    max_workers: int = 1,
    checkpoint_dir: Path | None = None,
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
    creds_lock = threading.Lock()
    client = genai.Client(vertexai=True, project=project_id, location=location, credentials=creds)
    total = len(texts)
    batches: list[tuple[int, list[str]]] = [
        (b_idx, texts[s : s + batch_size])
        for b_idx, s in enumerate(range(0, total, batch_size))
    ]
    if checkpoint_dir is not None:
        checkpoint_dir.mkdir(parents=True, exist_ok=True)

    results_by_batch: dict[int, list[list[float]]] = {}
    pending: list[tuple[int, list[str]]] = []
    for b_idx, batch in batches:
        if checkpoint_dir is not None:
            ckpt = checkpoint_dir / f"b_{b_idx:05d}.bin"
            expected_bytes = len(batch) * out_dim * 4
            if ckpt.is_file() and ckpt.stat().st_size == expected_bytes:
                raw_b = ckpt.read_bytes()
                flat = struct.unpack(f"{len(batch) * out_dim}f", raw_b)
                results_by_batch[b_idx] = [
                    list(flat[i * out_dim : (i + 1) * out_dim]) for i in range(len(batch))
                ]
                continue
        pending.append((b_idx, batch))

    if checkpoint_dir is not None and results_by_batch:
        reused_cnt = sum(len(v) for v in results_by_batch.values())
        print(f"    -> Reprise checkpoint Vertex AI: {reused_cnt}/{total} vecteurs déjà présents.", flush=True)

    done_lock = threading.Lock()
    done_cnt = sum(len(v) for v in results_by_batch.values())

    def _run_batch(b_idx: int, batch: list[str]) -> tuple[int, list[list[float]]]:
        nonlocal done_cnt
        vecs = _embed_batch_resilient(client, creds, creds_lock, types, model_name, batch, out_dim)
        if checkpoint_dir is not None:
            ckpt = checkpoint_dir / f"b_{b_idx:05d}.bin"
            tmp = ckpt.with_name(ckpt.name + ".tmp")
            flat_vals = [x for v in vecs for x in v]
            tmp.write_bytes(struct.pack(f"{len(flat_vals)}f", *flat_vals))
            os.replace(tmp, ckpt)
        with done_lock:
            done_cnt += len(vecs)
            if done_cnt % 1200 < len(vecs) or done_cnt == total:
                print(f"    -> Vertex AI {done_cnt}/{total} embeddings ({out_dim}D) générés...", flush=True)
        return b_idx, vecs

    if max_workers <= 1:
        for b_idx, batch in pending:
            bi, vecs = _run_batch(b_idx, batch)
            results_by_batch[bi] = vecs
    else:
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            futs = [pool.submit(_run_batch, b_idx, batch) for b_idx, batch in pending]
            for fut in as_completed(futs):
                bi, vecs = fut.result()
                results_by_batch[bi] = vecs

    out: list[list[float]] = []
    for b_idx, _ in batches:
        out.extend(results_by_batch[b_idx])
    return out


def _embed_svd_offline(texts: list[str], out_dim: int = EMBED_DIM) -> list[list[float]]:
    """Fallback déterministe hors ligne : n-grammes + TF-IDF hachés -> out_dim (SVD numpy ou stdlib)."""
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
        rng = np.random.default_rng(42)
        q_dim = min(bins, max(out_dim, min(320, n_docs)))
        proj = rng.normal(0.0, 1.0 / math.sqrt(q_dim), size=(bins, q_dim)).astype(np.float32)
        sub = np.zeros((n_docs, q_dim), dtype=np.float32)
        for row_i, tf_map in enumerate(doc_tf):
            if not tf_map:
                continue
            idxs = np.fromiter(tf_map.keys(), dtype=np.int32)
            vals = np.array([math.log1p(cnt) * idf[b] for b, cnt in tf_map.items()], dtype=np.float32)
            nrm = float(np.linalg.norm(vals)) or 1.0
            vals /= nrm
            sub[row_i] = vals @ proj[idxs]

        # SVD rapide sur matrice réduite (D x D) si n_docs grand pour économiser RAM
        cov = sub.T @ sub
        evals, evecs = np.linalg.eigh(cov)
        order = np.argsort(evals)[::-1]
        k = min(out_dim, evecs.shape[1])
        coords = sub @ evecs[:, order[:k]]
        if k < out_dim:
            coords = np.pad(coords, ((0, 0), (0, out_dim - k)))
        cn = np.linalg.norm(coords, axis=1, keepdims=True)
        cn[cn == 0.0] = 1.0
        return (coords / cn).astype(np.float32).tolist()

    # Fallback 100% pure stdlib si numpy absent
    out: list[list[float]] = []
    for tf_map in doc_tf:
        vec = [0.0] * out_dim
        for b, cnt in tf_map.items():
            w = math.log1p(cnt) * idf[b]
            h1 = (b * 2654435761) & 0xFFFFFFFF
            vec[h1 % out_dim] += w
            vec[(h1 >> 8) % out_dim] += w if ((h1 >> 16) & 1) else -w
        norm = math.sqrt(sum(x * x for x in vec)) or 1.0
        out.append([x / norm for x in vec])
    return out


def _project_umap_3d(vecs: Any, n_neighbors: int = 15, n_epochs: int = 140) -> Any:
    """Projette N vecteurs haute dimension vers R^3 via UMAP cosinus borné en mémoire (Pi 3B safe)."""
    n = int(vecs.shape[0]) if HAS_NUMPY else len(vecs)
    if not HAS_NUMPY:
        out: list[list[float]] = []
        for idx, v in enumerate(vecs):
            x, y, z = sum(v[0:21]), sum(v[21:42]), sum(v[42:])
            rm = math.sqrt(x * x + y * y + z * z) or 1.0
            out.append([max(-0.98, min(0.98, x / rm)), max(-0.98, min(0.98, y / rm)), max(-0.98, min(0.98, z / rm))])
        return out

    if n <= 5:
        out = np.zeros((n, 3), dtype=np.float32)
        for i in range(n):
            ang = (2.0 * math.pi * i) / max(1, n)
            out[i] = [0.75 * math.cos(ang), 0.75 * math.sin(ang), 0.35 * ((i % 3) - 1)]
        return out

    mat = np.asarray(vecs, dtype=np.float32)
    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    norms[norms == 0.0] = 1.0
    mat = mat / norms

    # 1. PCA 3D rapide via covariance (D x D)
    centered = mat - mat.mean(axis=0, keepdims=True)
    cov = (centered.T @ centered) / max(1, n)
    evals, evecs = np.linalg.eigh(cov)
    top3 = np.argsort(evals)[::-1][: min(3, cov.shape[0])]
    pca_3d = np.zeros((n, 3), dtype=np.float32)
    pca_3d[:, : len(top3)] = centered @ evecs[:, top3]
    p_std = float(np.std(pca_3d)) or 1.0
    pca_3d /= p_std

    # 2. Graphe k-NN cosinus exact en blocs (128 lignes/bloc = ~19 Mo pic sur 36 812 versets)
    k = min(n_neighbors, n - 1)
    knn_idx = np.zeros((n, k), dtype=np.int32)
    knn_dist = np.zeros((n, k), dtype=np.float32)
    chunk = 128
    for s in range(0, n, chunk):
        e = min(n, s + chunk)
        sims = mat[s:e] @ mat.T
        rows_local = np.arange(e - s)
        sims[rows_local, rows_local + s] = -2.0
        cand_idx = np.argpartition(sims, -k, axis=1)[:, -k:]
        cand_sims = sims[rows_local[:, None], cand_idx]
        ord_local = np.argsort(cand_sims, axis=1)[:, ::-1]
        best_idx = cand_idx[rows_local[:, None], ord_local]
        best_sims = np.clip(cand_sims[rows_local[:, None], ord_local], -1.0, 1.0)
        knn_idx[s:e] = best_idx
        knn_dist[s:e] = np.maximum(0.0, 1.0 - best_sims)
    del sims, cand_idx, cand_sims, ord_local, best_idx, best_sims
    gc.collect()

    # 3. Calibration locale rho & sigma (32 itérations dichotomiques vectorisées)
    rho = knn_dist[:, 0]
    target = math.log2(max(2, k))
    lo = np.full(n, 1e-4, dtype=np.float32)
    hi = np.full(n, 10.0, dtype=np.float32)
    mid = np.ones(n, dtype=np.float32)
    delta = np.maximum(0.0, knn_dist - rho[:, None])
    for _ in range(32):
        mid = 0.5 * (lo + hi)
        psum = np.exp(-delta / mid[:, None]).sum(axis=1)
        too_high = psum > target
        hi = np.where(too_high, mid, hi)
        lo = np.where(too_high, lo, mid)

    p_dir = np.exp(-delta / np.maximum(mid[:, None], 1e-4)).astype(np.float32)

    # 4. Union floue symétrique sans dictionnaire Python
    src_flat = np.repeat(np.arange(n, dtype=np.int64), k)
    dst_flat = knn_idx.reshape(-1).astype(np.int64)
    w_flat = p_dir.reshape(-1)
    u_min = np.minimum(src_flat, dst_flat)
    v_max = np.maximum(src_flat, dst_flat)
    keys = u_min * np.int64(n) + v_max
    order = np.argsort(keys)
    keys_s = keys[order]
    u_s = u_min[order].astype(np.int32)
    v_s = v_max[order].astype(np.int32)
    w_s = w_flat[order]

    dup_prev = np.empty(len(keys_s), dtype=bool)
    dup_prev[0] = False
    dup_prev[1:] = keys_s[1:] == keys_s[:-1]
    keep = ~dup_prev
    dup_idx = np.flatnonzero(dup_prev)
    if len(dup_idx) > 0:
        w_s[dup_idx - 1] = w_s[dup_idx - 1] + w_s[dup_idx] - (w_s[dup_idx - 1] * w_s[dup_idx])

    e_u = u_s[keep]
    e_v = v_s[keep]
    e_w = np.clip(w_s[keep], 1e-4, 1.0).astype(np.float32)

    # 5. Initialisation spectrale creuse via bincount rapide sur D^(-1/2) W D^(-1/2)
    deg = np.bincount(e_u, weights=e_w, minlength=n).astype(np.float32) + np.bincount(e_v, weights=e_w, minlength=n).astype(np.float32)
    inv_sq = np.where(deg > 1e-6, 1.0 / np.sqrt(np.maximum(deg, 1e-6)), 0.0).astype(np.float32)
    w_sym = (e_w * inv_sq[e_u] * inv_sq[e_v]).astype(np.float32)

    rng = np.random.default_rng(42)
    spec_4 = np.zeros((n, 4), dtype=np.float32)
    spec_4[:, 0] = 1.0 / math.sqrt(n)
    spec_4[:, 1:] = pca_3d * 0.05 + rng.normal(0.0, 0.01, size=(n, 3)).astype(np.float32)
    spec_4, _ = np.linalg.qr(spec_4)

    for _ in range(24):
        acc = 0.5 * spec_4
        for c_dim in range(4):
            msg_u = spec_4[e_v, c_dim] * w_sym
            msg_v = spec_4[e_u, c_dim] * w_sym
            acc[:, c_dim] += 0.5 * (
                np.bincount(e_u, weights=msg_u, minlength=n) + np.bincount(e_v, weights=msg_v, minlength=n)
            )
        spec_4, _ = np.linalg.qr(acc)

    spec_3d = spec_4[:, 1:4]
    s_std = float(np.std(spec_3d)) or 1.0
    spec_3d /= s_std
    pos = (0.76 * spec_3d + 0.24 * pca_3d).astype(np.float32)
    pos *= 3.5

    # 6. Optimisation UMAP Cross-Entropy vectorisée via bincount (a=1.521, b=0.895, min_dist=0.12)
    a_coef, b_coef = 1.521, 0.895
    eff_epochs = min(n_epochs, 70) if n > 400 else 55
    neg_k = 4
    w_mean = float(np.mean(e_w)) or 1.0
    e_w_norm = (e_w / w_mean).astype(np.float32)

    for epoch in range(eff_epochs):
        lr = 0.9 * (1.0 - (epoch / eff_epochs)) + 0.03
        diff = pos[e_u] - pos[e_v]
        d2 = np.maximum(1e-5, (diff * diff).sum(axis=1))
        att = (-2.0 * a_coef * b_coef * (d2 ** (b_coef - 1.0))) / (1.0 + a_coef * (d2 ** b_coef))
        grad = np.clip(diff * (att * lr * e_w_norm * 0.55)[:, None], -1.8, 1.8)
        for c_dim in range(3):
            pos[:, c_dim] += (
                np.bincount(e_u, weights=grad[:, c_dim], minlength=n)
                - np.bincount(e_v, weights=grad[:, c_dim], minlength=n)
            )

        # Répulsion stochastique (4 cibles négatives par point)
        neg_targets = rng.integers(0, n, size=(n, neg_k), dtype=np.int32)
        for ni in range(neg_k):
            nv = neg_targets[:, ni]
            diff_r = pos - pos[nv]
            d2_r = (diff_r * diff_r).sum(axis=1)
            rep = (2.0 * b_coef) / ((0.002 + d2_r) * (1.0 + a_coef * (d2_r ** b_coef)))
            grad_r = np.clip(diff_r * (rep * lr * 0.45)[:, None], -1.2, 1.2)
            pos += grad_r
        pos -= pos.mean(axis=0, keepdims=True)

    # Normalisation uniforme dans [-1.0, 1.0] préservant les proportions UMAP 3D
    pos -= pos.mean(axis=0, keepdims=True)
    radii = np.linalg.norm(pos, axis=1)
    scale = float(np.percentile(radii, 99.2)) if n >= 20 else (float(np.max(radii)) or 1.0)
    if scale <= 1e-6:
        scale = 1.0
    pos /= scale
    pos = np.where(
        np.abs(pos) > 0.92,
        np.sign(pos) * (0.92 + 0.08 * np.tanh((np.abs(pos) - 0.92) / 0.15)),
        pos,
    )
    return np.clip(pos, -1.0, 1.0).astype(np.float32)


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


def _atomic_replace_db(work_db: Path, eff_db: Path) -> None:
    for ext in ("-wal", "-shm"):
        old_p = Path(str(eff_db) + ext)
        if old_p.exists():
            old_p.unlink()
    if work_db.parent == eff_db.parent:
        os.replace(work_db, eff_db)
    else:
        tmp_db = eff_db.with_name(eff_db.name + ".tmp")
        shutil.copyfile(work_db, tmp_db)
        work_db.unlink()
        os.replace(tmp_db, eff_db)


def _build_verse_umap_and_vocab(
    conn: sqlite3.Connection,
    books_meta: dict[int, dict[str, Any]],
    domains_meta: dict[str, dict[str, Any]],
    all_topics: dict[int, dict[str, Any]],
    ch_vec_by_bc: dict[tuple[int, int], list[float]],
    topic_vec_by_id: dict[int, list[float]],
    v_texts: dict[int, str],
    backend: str,
    eff_project: str,
    location: str,
    ckpt_dir: Path | None = None,
) -> dict[str, Any]:
    """Génère les embeddings 64-D des 36 812 versets, la projection UMAP 3D, 24 clusters et vocab_embeddings."""
    ordered_domains = conn.execute(
        "SELECT domain_id, color_hex FROM macro_domains ORDER BY sort_order ASC"
    ).fetchall()
    dom_to_idx = {str(r[0]): i for i, r in enumerate(ordered_domains)}
    dom_colors = [str(r[1]) for r in ordered_domains]

    verses_rows = conn.execute(
        "SELECT verse_id, book_id, chapter, verse, usfm_ref FROM verses ORDER BY verse_id ASC"
    ).fetchall()
    n_v = len(verses_rows)
    if n_v == 0:
        return {"verse_count_umap": "0", "verse_umap_dim": str(VERSE_DIM), "vocab_token_count": "0"}

    # Meilleur sujet & domaine par verset
    best_topic_for_v: dict[int, tuple[int, int]] = {}
    for tid_r, vid_r, w_r in conn.execute("SELECT topic_id, verse_id, weight FROM verse_topics"):
        iv, it, iw = int(vid_r), int(tid_r), int(w_r)
        cur = best_topic_for_v.get(iv)
        if cur is None or iw > cur[0]:
            best_topic_for_v[iv] = (iw, it)

    verse_cards: list[str] = []
    for vid_r, _bid_r, _ch_r, _vnum_r, usfm_r in verses_rows:
        txt = v_texts.get(int(vid_r), "")
        verse_cards.append(f"{usfm_r} | {txt[:320]}"[:400])
    v_texts.clear()

    print(
        f"[UMAP 1/3] Génération des embeddings {VERSE_DIM}D individuels pour {n_v} versets (backend={backend})...",
        flush=True,
    )
    eff_ckpt = ckpt_dir or Path("/tmp/verse_ckpt_64")
    if backend != "svd" and eff_project:
        try:
            raw_v = _embed_vertex_ai(
                verse_cards,
                project_id=eff_project,
                location=location,
                batch_size=120,
                out_dim=VERSE_DIM,
                max_workers=4,
                checkpoint_dir=eff_ckpt,
            )
        except Exception as exc:  # noqa: BLE001
            if backend == "vertex":
                raise
            print(f"  [!] Vertex AI versets indisponible ({exc}), repli SVD hors ligne.", flush=True)
            raw_v = _embed_svd_offline(verse_cards, out_dim=VERSE_DIM)
    else:
        raw_v = _embed_svd_offline(verse_cards, out_dim=VERSE_DIM)

    del verse_cards
    gc.collect()

    # Mélange contextuel Matryoshka (82 % verset direct + 12 % chapitre + 6 % sujet principal)
    ch_64_map = {bc: _norm_vec(v[:VERSE_DIM]) for bc, v in ch_vec_by_bc.items()}
    tp_64_map = {tid: _norm_vec(v[:VERSE_DIM]) for tid, v in topic_vec_by_id.items()}
    fallback_64 = [1.0] + [0.0] * (VERSE_DIM - 1)

    v_dom_indices: list[int] = []
    vid_to_row: dict[int, int] = {}
    if HAS_NUMPY:
        v_mat = np.empty((n_v, VERSE_DIM), dtype=np.float32)
        blended_v: list[list[float]] = []
    else:
        v_mat = None
        blended_v = []

    for row_i, (vid_r, bid_r, ch_r, _vnum_r, _usfm_r) in enumerate(verses_rows):
        iv, ib, ic = int(vid_r), int(bid_r), int(ch_r)
        vid_to_row[iv] = row_i
        dv = raw_v[row_i]
        cv = ch_64_map.get((ib, ic))
        bt = best_topic_for_v.get(iv)
        tv = tp_64_map.get(bt[1]) if bt is not None else None
        if cv is None and tv is None:
            vec = dv
        else:
            c_use = cv if cv is not None else fallback_64
            t_use = tv if tv is not None else c_use
            vec = _norm_vec([0.82 * dv[j] + 0.12 * c_use[j] + 0.06 * t_use[j] for j in range(VERSE_DIM)])

        if HAS_NUMPY:
            v_mat[row_i] = vec
        else:
            blended_v.append(vec)

        dom_id = str(all_topics[bt[1]]["domain_id"]) if (bt is not None and bt[1] in all_topics) else ""
        if dom_id in dom_to_idx:
            v_dom_indices.append(dom_to_idx[dom_id])
        else:
            b_cat = str(books_meta.get(ib, {}).get("category_key") or "")
            v_dom_indices.append(dom_to_idx.get(b_cat, 0))

    del raw_v, ch_64_map, tp_64_map, best_topic_for_v
    gc.collect()

    print(f"[UMAP 2/3] Projection UMAP 3D ({n_v} versets) & clustering 24 constellations...", flush=True)
    if HAS_NUMPY:
        umap_xyz = _project_umap_3d(v_mat, n_neighbors=12, n_epochs=70)
        k_clusters = min(24, max(2, n_v // 4))
        anc_step = max(1, n_v // min(4000, n_v))
        anc_idx = np.arange(0, n_v, anc_step, dtype=np.int32)
        v_clusters = _spherical_kmeans_numpy(v_mat, anc_idx, k=k_clusters, iters=20)
        v_q8_mat = np.clip(np.rint(v_mat * 127.0), -127, 127).astype(np.int8)
    else:
        umap_xyz = _project_umap_3d(blended_v)
        k_clusters = min(24, max(2, n_v // 4))
        v_clusters = [i % k_clusters for i in range(n_v)]
        v_q8_mat = None

    verse_umap_rows: list[tuple[Any, ...]] = []
    cluster_dom_counts: list[Counter[int]] = [Counter() for _ in range(k_clusters)]
    cluster_xyz_acc: list[list[float]] = [[0.0, 0.0, 0.0, 0.0] for _ in range(k_clusters)]

    for row_i, (vid_r, bid_r, ch_r, vnum_r, _usfm_r) in enumerate(verses_rows):
        cid = int(v_clusters[row_i])
        didx = int(v_dom_indices[row_i])
        xyz = umap_xyz[row_i]
        fx, fy, fz = float(xyz[0]), float(xyz[1]), float(xyz[2])
        xq = max(-32767, min(32767, int(round(fx * 32767.0))))
        yq = max(-32767, min(32767, int(round(fy * 32767.0))))
        zq = max(-32767, min(32767, int(round(fz * 32767.0))))
        q8_b = v_q8_mat[row_i].tobytes() if HAS_NUMPY else _quantize_q8_bytes(blended_v[row_i])
        verse_umap_rows.append((
            int(vid_r), int(bid_r), int(ch_r), int(vnum_r), didx, cid, xq, yq, zq, q8_b
        ))
        cluster_dom_counts[cid][didx] += 1
        acc = cluster_xyz_acc[cid]
        acc[0] += fx
        acc[1] += fy
        acc[2] += fz
        acc[3] += 1.0

    del umap_xyz, verses_rows, v_dom_indices
    if HAS_NUMPY:
        del v_q8_mat
    gc.collect()

    # Nommage enrichi des clusters depuis les sujets des versets
    cluster_topic_counts: list[Counter[int]] = [Counter() for _ in range(k_clusters)]
    for tid_r, vid_r, _w_r in conn.execute("SELECT topic_id, verse_id, weight FROM verse_topics"):
        r_idx = vid_to_row.get(int(vid_r))
        if r_idx is not None:
            cluster_topic_counts[v_clusters[r_idx]][int(tid_r)] += 1

    v_cluster_rows: list[tuple[Any, ...]] = []
    for cid in range(k_clusters):
        acc = cluster_xyz_acc[cid]
        vc_cnt = int(acc[3])
        if vc_cnt <= 0:
            continue
        cx, cy, cz = acc[0] / vc_cnt, acc[1] / vc_cnt, acc[2] / vc_cnt
        dom_idx = cluster_dom_counts[cid].most_common(1)[0][0] if cluster_dom_counts[cid] else 0
        col = dom_colors[dom_idx] if dom_idx < len(dom_colors) else "#3b82f6"
        t_scores = [
            (cnt / math.sqrt(max(1, all_topics[tid]["verse_count"]) + 10.0), tid)
            for tid, cnt in cluster_topic_counts[cid].items()
            if tid in all_topics
        ]
        t_scores.sort(reverse=True)
        top_tids = [tid for _sc, tid in t_scores[:2]]
        if top_tids:
            l_fr = " · ".join(str(all_topics[t]["label_fr"]) for t in top_tids)
            l_es = " · ".join(str(all_topics[t]["label_es"] or all_topics[t]["label_fr"]) for t in top_tids)
            l_el = " · ".join(str(all_topics[t]["label_el"] or all_topics[t]["label_fr"]) for t in top_tids)
            l_en = " · ".join(str(all_topics[t]["label_en"] or all_topics[t]["label_fr"]) for t in top_tids)
        else:
            l_fr = l_es = l_el = l_en = f"Constellation {cid + 1}"
        v_cluster_rows.append((cid, vc_cnt, col, l_fr, l_es, l_el, l_en, round(cx, 5), round(cy, 5), round(cz, 5)))

    # Vocabulaire sémantique libre (vocab_embeddings, 64-D int8)
    print("[UMAP 3/3] Indexation du vocabulaire sémantique libre (vocab_embeddings)...", flush=True)
    df_toks: Counter[str] = Counter()
    cur_vid = -1
    cur_set: set[str] = set()
    for vid_r, txt_r in conn.execute(
        "SELECT verse_id, text FROM verse_texts WHERE lang_code IN ('fr', 'en', 'es', 'el', 'grc', 'he') ORDER BY verse_id ASC"
    ):
        iv = int(vid_r)
        if iv != cur_vid:
            for tok in cur_set:
                df_toks[tok] += 1
            cur_vid = iv
            cur_set = set()
        for raw_t in _TOKEN_RE.findall(str(txt_r)):
            ft = _fold_vocab_token(raw_t)
            if len(ft) >= 3:
                cur_set.add(ft)
    for tok in cur_set:
        df_toks[tok] += 1

    min_df = 4 if n_v > 500 else 1
    max_df = max(8, int(n_v * 0.45)) if n_v > 500 else n_v
    scored_toks = [
        (df_cnt * (math.log((n_v + 1.0) / (df_cnt + 1.0)) + 1.0), tok, df_cnt)
        for tok, df_cnt in df_toks.items()
        if min_df <= df_cnt <= max_df
    ]
    scored_toks.sort(reverse=True)
    kept_toks = scored_toks[:20000]
    tok_to_idx = {tok: idx for idx, (_sc, tok, _df) in enumerate(kept_toks)}

    vocab_rows: list[tuple[str, float, bytes]] = []
    if kept_toks:
        if HAS_NUMPY:
            v_sum = np.zeros((len(kept_toks), VERSE_DIM), dtype=np.float32)
        else:
            v_sum = [[0.0] * VERSE_DIM for _ in kept_toks]

        cur_vid = -1
        cur_indices: set[int] = set()

        def _flush_vid(vid_val: int, idxs: set[int]) -> None:
            r_idx = vid_to_row.get(vid_val)
            if r_idx is None or not idxs:
                return
            if HAS_NUMPY:
                v_sum[list(idxs)] += v_mat[r_idx]
            else:
                bv = blended_v[r_idx]
                for ti in idxs:
                    row_arr = v_sum[ti]
                    for d_i in range(VERSE_DIM):
                        row_arr[d_i] += bv[d_i]

        for vid_r, txt_r in conn.execute(
            "SELECT verse_id, text FROM verse_texts WHERE lang_code IN ('fr', 'en', 'es', 'el', 'grc', 'he') ORDER BY verse_id ASC"
        ):
            iv = int(vid_r)
            if iv != cur_vid:
                _flush_vid(cur_vid, cur_indices)
                cur_vid = iv
                cur_indices = set()
            for raw_t in _TOKEN_RE.findall(str(txt_r)):
                ft = _fold_vocab_token(raw_t)
                ti = tok_to_idx.get(ft)
                if ti is not None:
                    cur_indices.add(ti)
        _flush_vid(cur_vid, cur_indices)

        for idx, (_sc, tok, df_cnt) in enumerate(kept_toks):
            vec_raw = v_sum[idx].tolist() if HAS_NUMPY else v_sum[idx]
            idf_val = round(math.log((n_v + 1.0) / (df_cnt + 1.0)) + 1.0, 4)
            vocab_rows.append((tok, idf_val, _quantize_q8_bytes(_norm_vec(vec_raw))))

    conn.execute("DROP TABLE IF EXISTS verse_umap")
    conn.execute("DROP TABLE IF EXISTS verse_umap_clusters")
    conn.execute("DROP TABLE IF EXISTS vocab_embeddings")
    conn.executescript(EMBEDDINGS_SCHEMA_SQL)
    conn.executemany("INSERT INTO verse_umap VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", verse_umap_rows)
    conn.executemany("INSERT INTO verse_umap_clusters VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", v_cluster_rows)
    conn.executemany("INSERT INTO vocab_embeddings VALUES (?, ?, ?)", vocab_rows)
    conn.execute("ANALYZE verse_umap")
    conn.execute("ANALYZE verse_umap_clusters")
    conn.execute("ANALYZE vocab_embeddings")

    return {
        "verse_count_umap": str(len(verse_umap_rows)),
        "verse_umap_dim": str(VERSE_DIM),
        "verse_cluster_count": str(len(v_cluster_rows)),
        "vocab_token_count": str(len(vocab_rows)),
    }


def run_build_embeddings(
    db_path: Path | None = None,
    backend: str = "auto",
    project_id: str = "",
    location: str = "us-central1",
    reuse_anchors: bool = True,
) -> dict[str, Any]:
    """Construit atomiquement concept_embeddings, embedding_neighbors, verse_umap et vocab_embeddings."""
    eff_db = db_path if db_path is not None else resolve_db_path(data_dir=resolve_data_dir())
    if not eff_db.exists():
        raise FileNotFoundError(f"Base introuvable: {eff_db}")

    eff_project = (
        project_id
        or os.environ.get("GOOGLE_CLOUD_PROJECT")
        or os.environ.get("GCP_PROJECT_ID")
        or ""
    )

    t0 = time.monotonic()
    work_db = eff_db.with_name(eff_db.name + ".work")
    ckpt_dir = eff_db.parent / ".verse_ckpt_64"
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
        conn.execute("PRAGMA cache_size = -16000")

        print("[2/5] Extraction des cartes textuelles (chapitres, sujets, personnages)...", flush=True)
        books_meta = {int(r["book_id"]): dict(r) for r in conn.execute("SELECT * FROM books ORDER BY book_id ASC")}
        domains_meta = {str(r["domain_id"]): dict(r) for r in conn.execute("SELECT * FROM macro_domains")}

        # Textes de référence par verset (fr prioritaire, en/grc/es fallback)
        v_texts: dict[int, str] = {}
        for vid, lc, txt in conn.execute(
            "SELECT verse_id, lang_code, text FROM verse_texts WHERE lang_code IN ('fr', 'en', 'grc', 'es')"
        ):
            iv = int(vid)
            if lc == "fr" or iv not in v_texts:
                v_texts[iv] = str(txt)

        all_topics = {
            int(r["topic_id"]): dict(r)
            for r in conn.execute("SELECT * FROM topics ORDER BY verse_count DESC, topic_id ASC").fetchall()
        }

        # Réutilisation rapide des ancres 256D gemini-embedding-001 si déjà présentes
        if reuse_anchors and backend != "svd":
            try:
                existing_meta = {str(r[0]): str(r[1]) for r in conn.execute("SELECT key, value FROM embedding_meta")}
                has_ce = conn.execute("SELECT 1 FROM concept_embeddings LIMIT 1").fetchone() is not None
            except sqlite3.OperationalError:
                existing_meta, has_ce = {}, False

            if has_ce and existing_meta.get("model_name") == "gemini-embedding-001":
                print("  -> Réutilisation des 9 293 ancres gemini-embedding-001 existantes.", flush=True)
                ch_vec_by_bc: dict[tuple[int, int], list[float]] = {}
                topic_vec_by_id: dict[int, list[float]] = {}
                for etype, eid, bid_r, ch_r, blob in conn.execute(
                    "SELECT entity_type, entity_id, book_id, chapter, vec_q8 FROM concept_embeddings WHERE entity_type IN ('chapter', 'topic')"
                ):
                    if etype == "chapter":
                        ch_vec_by_bc[(int(bid_r), int(ch_r))] = _dequantize_q8(bytes(blob), VERSE_DIM)
                    else:
                        topic_vec_by_id[int(eid)] = _dequantize_q8(bytes(blob), VERSE_DIM)

                umap_meta = _build_verse_umap_and_vocab(
                    conn=conn,
                    books_meta=books_meta,
                    domains_meta=domains_meta,
                    all_topics=all_topics,
                    ch_vec_by_bc=ch_vec_by_bc,
                    topic_vec_by_id=topic_vec_by_id,
                    v_texts=v_texts,
                    backend=backend,
                    eff_project=eff_project,
                    location=location,
                    ckpt_dir=ckpt_dir,
                )
                merged_meta = {**existing_meta, **umap_meta, "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
                conn.executemany("INSERT OR REPLACE INTO embedding_meta VALUES (?, ?)", list(merged_meta.items()))
                conn.commit()
                conn.close()
                _atomic_replace_db(work_db, eff_db)
                if ckpt_dir.exists():
                    shutil.rmtree(ckpt_dir, ignore_errors=True)
                elapsed = time.monotonic() - t0
                print(
                    f"[OK] UMAP 3D ({umap_meta['verse_count_umap']} versets, {umap_meta['vocab_token_count']} mots) "
                    f"construit en {elapsed:.1f}s -> {eff_db}",
                    flush=True,
                )
                return {**merged_meta, "elapsed_s": round(elapsed, 2)}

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

        print("[5/5] Écriture SQLite & UMAP versets...", flush=True)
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

        ch_vec_by_bc = {bc: ch_vecs[i] for i, bc in enumerate(chapter_keys)}
        umap_meta = _build_verse_umap_and_vocab(
            conn=conn,
            books_meta=books_meta,
            domains_meta=domains_meta,
            all_topics=all_topics,
            ch_vec_by_bc=ch_vec_by_bc,
            topic_vec_by_id=all_topic_vecs,
            v_texts=v_texts,
            backend=backend,
            eff_project=eff_project,
            location=location,
            ckpt_dir=ckpt_dir,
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
            **umap_meta,
        }
        conn.executemany("INSERT INTO embedding_meta VALUES (?, ?)", list(meta_items.items()))
        conn.execute("ANALYZE concept_embeddings")
        conn.execute("ANALYZE embedding_neighbors")
        conn.commit()
    finally:
        conn.close()

    _atomic_replace_db(work_db, eff_db)
    if ckpt_dir.exists():
        shutil.rmtree(ckpt_dir, ignore_errors=True)

    elapsed = time.monotonic() - t0
    print(
        f"[OK] Embeddings ({model_used}, {EMBED_DIM}D + UMAP {umap_meta['verse_count_umap']} versets) construits en {elapsed:.1f}s : "
        f"{len(entities)} entités, {len(neighbor_rows)} liens sémantiques -> {eff_db}",
        flush=True,
    )
    return {**meta_items, "elapsed_s": round(elapsed, 2)}
