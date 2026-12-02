"""Tests unitaires et d'intégration pour Contexte Historique, Décontextualisation & Mode 2026."""

from __future__ import annotations

import base64
import json
import os
import sqlite3
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

from bible_analysis.canon import BOOKS
from bible_analysis.config import resolve_db_path
from bible_analysis.context_transposer import transpose_verse_to_2026
from bible_analysis.etl.build_context import _subtract_context_python, run_build_context
from bible_analysis.etl.build_embeddings import HAS_NUMPY, run_build_embeddings
from bible_analysis.historical_data import (
    HISTORICAL_CONTEXT_SPECS,
    MODERN_PROFILES_2026,
    POLAR_AXES,
    find_context_spec_for,
)
from bible_analysis.repository import BibleRepository, FilterSpec
from bible_analysis.server import BibleAnalysisServer
from bible_analysis.traditions import EXTENDED_BOOKS
from tests.test_api_and_corpus import _build_fixture_db


class TestHistoricalAnd2026TransposerUnit(unittest.TestCase):
    def test_all_96_books_have_context_specs(self) -> None:
        expected_ids = {b.book_id for b in BOOKS} | {b.book_id for b in EXTENDED_BOOKS}
        self.assertEqual(len(expected_ids), 96)
        covered_ids = {s.book_id for s in HISTORICAL_CONTEXT_SPECS}
        self.assertEqual(expected_ids, covered_ids)
        for bid in expected_ids:
            spec = find_context_spec_for(bid, 1)
            self.assertIsNotNone(spec, f"Contexte manquant pour book_id={bid}")

    def test_transposition_2026_preserves_original_and_adapts_per_culture(self) -> None:
        src_texts = {
            "fr": "Tu ne convoiteras point le serviteur de ton prochain, ni son bœuf, ni son âne, au jour du sabbat.",
            "en": "You shall not covet your neighbor's servant, ox, or donkey on the Sabbath day.",
        }
        hist_ctx = {
            "era_label_fr": "Sinaï & Désert",
            "date_start": -1300,
            "date_end": -1200,
            "place_label_fr": "Mont Sinaï",
        }
        res_fr = transpose_verse_to_2026("EXO 20:17", src_texts, hist_ctx, "fr_2026", ctx_load_pct=61.0, resonance_2026_pct=82.0)
        res_us = transpose_verse_to_2026("EXO 20:17", src_texts, hist_ctx, "us_2026", ctx_load_pct=61.0, resonance_2026_pct=79.0)
        res_cn = transpose_verse_to_2026("EXO 20:17", src_texts, hist_ctx, "cn_2026", ctx_load_pct=61.0, resonance_2026_pct=84.0)
        res_neu = transpose_verse_to_2026("EXO 20:17", src_texts, hist_ctx, "neutral_2026", ctx_load_pct=61.0, resonance_2026_pct=90.0)

        for res in (res_fr, res_us, res_cn, res_neu):
            self.assertTrue(res["invariant_principle_fr"])
            self.assertTrue(res["actualized_text_fr"])
            self.assertGreaterEqual(len(res["detected_markers"]), 2)

        self.assertNotEqual(res_fr["actualized_text_fr"], res_cn["actualized_text_fr"])
        self.assertNotEqual(res_us["actualized_text_fr"], res_cn["actualized_text_fr"])
        self.assertIn("subordin", res_fr["actualized_text_fr"].lower())
        self.assertIn("996", json.dumps(res_cn["detected_markers"], ensure_ascii=False))
        # Le texte source d'origine reste intact
        self.assertIn("bœuf", src_texts["fr"])

    def test_mathematical_orthogonality(self) -> None:
        vec = [0.6, 0.5, 0.4, 0.3, 0.25, 0.15, 0.1, 0.05]
        ctx = [0.7, 0.4, -0.2, 0.3, 0.1, 0.0, 0.0, 0.48]
        n_v = sum(x * x for x in vec) ** 0.5
        n_c = sum(x * x for x in ctx) ** 0.5
        u_v = [x / n_v for x in vec]
        u_c = [x / n_c for x in ctx]

        pure_py, load_py = _subtract_context_python(u_v, u_c, [u_c])
        dot_py = abs(sum(pure_py[i] * u_c[i] for i in range(len(u_v))))
        self.assertLess(dot_py, 1e-6)
        self.assertGreater(load_py, 0.1)

        if HAS_NUMPY:
            import numpy as np
            from bible_analysis.etl.build_context import _subtract_context_numpy

            v_arr = np.array([u_v], dtype=np.float32)
            c_arr = np.array([u_c], dtype=np.float32)
            p_np, load_np = _subtract_context_numpy(v_arr, c_arr, c_arr.T, alpha=1.0)
            dot_np = abs(float((p_np[0] * c_arr[0]).sum()))
            self.assertLess(dot_np, 1e-5)
            self.assertGreater(float(load_np[0]), 0.1)


class TestContextAnd2026HttpFixture(unittest.TestCase):
    def test_context_storyline_pure_umap_and_lab_endpoints(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "fixture.db"
            data_dir = Path(tmp) / "data"
            data_dir.mkdir(parents=True, exist_ok=True)
            _build_fixture_db(db_path)

            run_build_embeddings(db_path=db_path, backend="svd", reuse_anchors=False)
            ctx_res = run_build_context(db_path=db_path, data_dir=data_dir, offline_only=True, backend="svd")
            self.assertGreaterEqual(ctx_res["context_count"], 100)
            self.assertEqual(ctx_res["modern_profile_count"], len(MODERN_PROFILES_2026))
            self.assertEqual(ctx_res["polar_axis_count"], len(POLAR_AXES))
            self.assertEqual(ctx_res["verse_pure_count"], 4)

            srv = BibleAnalysisServer(("127.0.0.1", 0), db_path=db_path)
            port = srv.server_address[1]
            thread = threading.Thread(target=srv.serve_forever, daemon=True)
            thread.start()
            try:
                base = f"http://127.0.0.1:{port}"

                with urllib.request.urlopen(f"{base}/api/meta", timeout=5) as resp:
                    meta = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(len(meta["eras"]), 12)
                self.assertEqual(len(meta["regions"]), 10)
                self.assertEqual(len(meta["modern_profiles_2026"]), 6)

                with urllib.request.urlopen(f"{base}/api/context?book_id=43&chapter=3", timeout=5) as resp:
                    ctx_j = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(ctx_j["historical_context"]["book_id"], 43)
                self.assertTrue(ctx_j["historical_context"]["wiki_extract_fr"])

                with urllib.request.urlopen(f"{base}/api/passage?book_id=43&chapter=3", timeout=5) as resp:
                    pas_orig = json.loads(resp.read().decode("utf-8"))
                with urllib.request.urlopen(
                    f"{base}/api/passage?book_id=43&chapter=3&modern_profile=fr_2026", timeout=5
                ) as resp:
                    pas_fr = json.loads(resp.read().decode("utf-8"))
                with urllib.request.urlopen(
                    f"{base}/api/passage?book_id=43&chapter=3&modern_profile=cn_2026", timeout=5
                ) as resp:
                    pas_cn = json.loads(resp.read().decode("utf-8"))

                self.assertEqual(pas_orig["verses"][0]["texts"]["fr"], pas_fr["verses"][0]["texts"]["fr"])
                self.assertIn("actualized", pas_fr["verses"][0])
                self.assertIn("actualized", pas_cn["verses"][0])
                self.assertNotEqual(
                    pas_fr["verses"][0]["actualized"]["actualized_text_fr"],
                    pas_cn["verses"][0]["actualized"]["actualized_text_fr"],
                )

                with urllib.request.urlopen(
                    f"{base}/api/topic/1/storyline?modern_profile=us_2026", timeout=5
                ) as resp:
                    st = json.loads(resp.read().decode("utf-8"))
                self.assertIn("anatomy", st)
                self.assertTrue(st["stages"])
                self.assertTrue(st["invariant_verses"])

                with urllib.request.urlopen(f"{base}/api/embeddings/verses-umap", timeout=5) as resp:
                    raw_u = json.loads(resp.read().decode("utf-8"))
                with urllib.request.urlopen(f"{base}/api/embeddings/verses-umap-pure?alpha=1", timeout=5) as resp:
                    pure_u = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(raw_u["point_count"], pure_u["point_count"])
                self.assertEqual(len(base64.b64decode(pure_u["packed_pure_b64"])), 8 * pure_u["point_count"])

                with urllib.request.urlopen(
                    f"{base}/api/compare/decontextualized?left=testament:OT&right=testament:NT&alpha=1&modern_profile=fr_2026",
                    timeout=5,
                ) as resp:
                    cmp_lab = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(len(cmp_lab["polar_profile"]), 12)
                self.assertIn("raw_similarity", cmp_lab)
                self.assertIn("pure_similarity", cmp_lab)

                with urllib.request.urlopen(
                    f"{base}/api/export/markdown?book_id=43&chapter=3&modern_profile=fr_2026", timeout=5
                ) as resp:
                    md_txt = resp.read().decode("utf-8")
                self.assertIn("Actualisation 2026", md_txt)
                self.assertIn("Contexte historique", md_txt)
            finally:
                srv.shutdown()
                srv.server_close()


class TestLiveCorpusContextAnd2026(unittest.TestCase):
    @unittest.skipUnless(
        os.environ.get("BIBLE_RUN_CORPUS_TESTS") == "1",
        "Définir BIBLE_RUN_CORPUS_TESTS=1 pour tester les données complètes sur disque.",
    )
    def test_real_corpus_36812_pure_context_and_2026(self) -> None:
        db_path = resolve_db_path()
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        try:
            hc_books = int(conn.execute("SELECT COUNT(DISTINCT book_id) FROM historical_contexts").fetchone()[0])
            pure_cnt = int(conn.execute("SELECT COUNT(*) FROM verse_umap_pure").fetchone()[0])
            links_cnt = int(conn.execute("SELECT COUNT(*) FROM cross_context_links").fetchone()[0])
        finally:
            conn.close()

        self.assertEqual(hc_books, 96)
        self.assertEqual(pure_cnt, 36812)
        self.assertGreater(links_cnt, 5000)

        repo = BibleRepository(db_path)
        try:
            raw_sp = repo.get_verses_umap_space(FilterSpec())
            pure_sp = repo.get_verses_umap_pure(FilterSpec(), alpha=1.0)
            self.assertEqual(raw_sp["point_count"], 36812)
            self.assertEqual(pure_sp["point_count"], 36812)
            self.assertEqual(len(base64.b64decode(pure_sp["packed_pure_b64"])), 8 * 36812)

            exo20_fr = repo.get_passage(FilterSpec(), langs=["fr"], book_id=2, chapter=20, modern_profile="fr_2026")
            self.assertTrue(exo20_fr["historical_context"]["wiki_extract_fr"])
            self.assertEqual(exo20_fr["verses"][0]["actualized"]["profile_id"], "fr_2026")

            mat5_us = repo.get_passage(FilterSpec(), langs=["fr"], book_id=40, chapter=5, modern_profile="us_2026")
            self.assertTrue(mat5_us["verses"][0]["actualized"]["actualized_text_fr"])

            stl = repo.get_topic_storyline(1, FilterSpec(), langs=["fr"], modern_profile="cn_2026")
            self.assertIsNotNone(stl)
            self.assertGreaterEqual(len(stl["stages"]), 3)

            lab = repo.get_compare_decontextualized(
                "era:exodus_judges_iron1", "era:apostolic_1st_century", alpha=1.0, modern_profile="fr_2026"
            )
            self.assertGreater(lab["left_verse_count"], 0)
            self.assertGreater(lab["right_verse_count"], 0)
            self.assertEqual(len(lab["polar_profile"]), 12)
        finally:
            repo.close()


if __name__ == "__main__":
    unittest.main()
