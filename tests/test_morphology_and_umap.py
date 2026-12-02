"""Tests unitaires et d'intégration pour Morphologie Strong's, SBLGNT, UMAP 3D WebGL et Export."""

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

from bible_analysis.config import resolve_db_path
from bible_analysis.etl.build_embeddings import run_build_embeddings
from bible_analysis.etl.build_morphology import run_build_morphology
from bible_analysis.morphology import decode_greek_morph, decode_hebrew_morph, unpack_verse_tokens
from bible_analysis.repository import BibleRepository, FilterSpec
from bible_analysis.server import BibleAnalysisServer
from tests.test_api_and_corpus import _build_fixture_db


class TestMorphologyUnit(unittest.TestCase):
    def test_hebrew_decoder(self) -> None:
        self.assertEqual(decode_hebrew_morph("HR/Ncfsa"), "Prép. + Nom commun · fém. sg. abs.")
        self.assertEqual(decode_hebrew_morph("HVqp3ms"), "Verbe Qal · parfait · 3e masc. sg.")
        self.assertIn("[Aram.]", decode_hebrew_morph("AVqp3ms"))

    def test_greek_decoder(self) -> None:
        self.assertIn("Verbe · aoriste actif indicatif · 3e sg.", decode_greek_morph("V-", "3AAI-S--"))
        self.assertIn("Nom · nominatif sg. masc.", decode_greek_morph("N-", "----NSM-"))

    def test_unpack_verse_tokens(self) -> None:
        toks = unpack_verse_tokens("בְּרֵאשִׁית\tH7225\tHR/Ncfsa\tרֵאשִׁית\n", "he")
        self.assertEqual(len(toks), 1)
        self.assertEqual(toks[0]["strong_id"], "H7225")
        self.assertIn("Prép.", toks[0]["morph_label_fr"])


class TestUmapAndInterlinearHttpFixture(unittest.TestCase):
    def test_morphology_umap_and_export_endpoints(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "fixture.db"
            morph_data = Path(tmp) / "morph_data"
            morph_data.mkdir(parents=True, exist_ok=True)
            _build_fixture_db(db_path)

            m_res = run_build_morphology(db_path=db_path, data_dir=morph_data, offline_only=True)
            self.assertGreaterEqual(m_res["strongs_count"], 4)
            self.assertGreaterEqual(m_res["morph_verse_count"], 2)

            e_res = run_build_embeddings(db_path=db_path, backend="svd", reuse_anchors=False)
            self.assertEqual(int(e_res["verse_count_umap"]), 4)

            srv = BibleAnalysisServer(("127.0.0.1", 0), db_path=db_path)
            port = srv.server_address[1]
            thread = threading.Thread(target=srv.serve_forever, daemon=True)
            thread.start()
            try:
                base = f"http://127.0.0.1:{port}"

                with urllib.request.urlopen(f"{base}/api/embeddings/verses-umap", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    up = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(up["point_count"], 4)
                raw_bin = base64.b64decode(up["packed_b64"])
                self.assertEqual(len(raw_bin), 16 * up["point_count"])

                with urllib.request.urlopen(f"{base}/api/embeddings/verses-umap?q=amour+monde", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    uq = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(uq["semantic_hits"])
                self.assertIsNotNone(uq["query_focus"])

                with urllib.request.urlopen(
                    f"{base}/api/embeddings/verse-neighbors?verse_id=4&langs=fr,es,grc,grc_sbl",
                    timeout=5,
                ) as resp:
                    self.assertEqual(resp.status, 200)
                    vn = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(vn["verse"]["usfm_ref"], "JHN 3:16")
                self.assertGreater(len(vn["similar_verses"]), 0)

                for path in ("/api/interlinear?verse_id=4", "/api/interlinear?book_id=43&chapter=3"):
                    with urllib.request.urlopen(f"{base}{path}", timeout=5) as resp:
                        self.assertEqual(resp.status, 200)
                        il = json.loads(resp.read().decode("utf-8"))
                    self.assertEqual(len(il["verses"]), 1)
                    self.assertTrue(il["verses"][0]["tokens"])
                    self.assertTrue(il["verses"][0]["tokens"][0]["morph_label_fr"])
                    self.assertTrue(il["lexicon"])

                with urllib.request.urlopen(f"{base}/api/strongs?id=G26", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    st = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(st["strong_id"], "G26")
                self.assertEqual(st["lemma"], "ἀγάπη")
                self.assertTrue(st["occurrences_sample"])

                with urllib.request.urlopen(
                    f"{base}/api/export/markdown?book_id=43&chapter=3&langs=fr,grc,grc_sbl",
                    timeout=5,
                ) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertIn("text/markdown", resp.headers.get("Content-Type", ""))
                    md_txt = resp.read().decode("utf-8")
                self.assertIn("# Jean", md_txt)
                self.assertIn("JHN 3:16", md_txt)
                self.assertIn("G26", md_txt)
            finally:
                srv.shutdown()
                srv.server_close()


class TestLiveUmapAndMorphCorpus(unittest.TestCase):
    @unittest.skipUnless(
        os.environ.get("BIBLE_RUN_CORPUS_TESTS") == "1",
        "Définir BIBLE_RUN_CORPUS_TESTS=1 pour tester les données complètes sur disque.",
    )
    def test_real_umap_36812_morph_and_sblgnt(self) -> None:
        db_path = resolve_db_path()
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        try:
            gen11_vid = int(conn.execute("SELECT verse_id FROM verses WHERE usfm_ref = 'GEN 1:1'").fetchone()[0])
            jhn11_vid = int(conn.execute("SELECT verse_id FROM verses WHERE usfm_ref = 'JHN 1:1'").fetchone()[0])
            strongs_cnt = int(conn.execute("SELECT COUNT(*) FROM strongs_lexicon").fetchone()[0])
            sbl_cnt = int(conn.execute("SELECT COUNT(*) FROM verse_texts WHERE lang_code = 'grc_sbl'").fetchone()[0])
            tv_cnt = int(
                conn.execute("SELECT COUNT(*) FROM translation_divergences WHERE category = 'textual_variant'").fetchone()[0]
            )
            vocab_cnt = int(conn.execute("SELECT COUNT(*) FROM vocab_embeddings").fetchone()[0])
        finally:
            conn.close()

        self.assertGreaterEqual(strongs_cnt, 14000)
        self.assertGreaterEqual(sbl_cnt, 7900)
        self.assertGreaterEqual(tv_cnt, 35)
        self.assertGreaterEqual(vocab_cnt, 10000)

        repo = BibleRepository(db_path)
        try:
            sp = repo.get_verses_umap_space(FilterSpec(), query="")
            self.assertEqual(sp["point_count"], 36812)
            self.assertEqual(len(sp["clusters"]), 24)
            self.assertEqual(len(base64.b64decode(sp["packed_b64"])), 16 * 36812)

            sq = repo.get_verses_umap_space(FilterSpec(), query="aimer ses ennemis pardon")
            self.assertGreater(len(sq["semantic_hits"]), 0)
            self.assertIsNotNone(sq["query_focus"])

            nb = repo.get_verse_umap_neighbors(jhn11_vid, langs=["fr", "grc", "grc_sbl"])
            self.assertIsNotNone(nb)
            self.assertGreaterEqual(len(nb["similar_verses"]), 8)

            il_he = repo.get_interlinear(verse_id=gen11_vid)
            self.assertIn("H7225", il_he["lexicon"])
            self.assertTrue(any(tk["strong_id"] == "H7225" for tk in il_he["verses"][0]["tokens"]))

            il_gr = repo.get_interlinear(verse_id=jhn11_vid)
            self.assertIn("G3056", il_gr["lexicon"])
            self.assertTrue(il_gr["verses"][0]["sblgnt_text"])

            fn, md_txt = repo.export_study_markdown(
                FilterSpec(), book_id=43, chapter=1, langs=["fr", "grc", "grc_sbl"]
            )
            self.assertEqual(fn, "JHN_ch1_etude.md")
            self.assertIn("G3056", md_txt)
        finally:
            repo.close()


if __name__ == "__main__":
    unittest.main()
