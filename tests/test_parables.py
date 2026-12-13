"""Tests unitaires, HTTP et corpus réel du module Atelier & Atlas des Paraboles."""

from __future__ import annotations

import json
import os
import sqlite3
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from bible_analysis.context_transposer import (
    CULTURAL_SCHEMAS,
    CURATED_2026_PASSAGES,
    transpose_verse_to_2026,
)
from bible_analysis.parables import (
    PARABLE_CATEGORIES,
    PARABLE_CATEGORIES_BY_ID,
    PARABLES,
    PARABLES_BY_ID,
    find_parables_in_chapter,
    resolve_parable_reading_2026,
)
from bible_analysis.prisms import PRISMS, PRISMS_BY_ID, find_prism_char_intervals
from bible_analysis.repository import BibleRepository, FilterSpec
from bible_analysis.server import BibleAnalysisServer


def _build_parables_fixture_db(db_path: Path) -> None:
    conn = sqlite3.connect(db_path)
    conn.executescript(
        """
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
            osis_ref TEXT NOT NULL UNIQUE
        );
        CREATE TABLE verse_texts (
            lang_code TEXT NOT NULL,
            verse_id INTEGER NOT NULL,
            text TEXT NOT NULL,
            is_range_merged INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (lang_code, verse_id)
        ) WITHOUT ROWID;
        CREATE TABLE macro_domains (
            domain_id TEXT PRIMARY KEY,
            sort_order INTEGER NOT NULL,
            color_hex TEXT NOT NULL,
            name_fr TEXT NOT NULL,
            name_es TEXT NOT NULL,
            name_el TEXT NOT NULL,
            name_en TEXT NOT NULL
        );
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
            total_weight INTEGER NOT NULL
        );
        CREATE TABLE verse_topics (
            topic_id INTEGER NOT NULL,
            verse_id INTEGER NOT NULL,
            weight INTEGER NOT NULL,
            PRIMARY KEY (topic_id, verse_id)
        ) WITHOUT ROWID;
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
            PRIMARY KEY (tradition_id, book_id)
        ) WITHOUT ROWID;
        CREATE TABLE strongs_lexicon (
            strong_id TEXT PRIMARY KEY,
            lang TEXT NOT NULL,
            lemma TEXT NOT NULL,
            translit TEXT NOT NULL,
            pron TEXT NOT NULL,
            derivation TEXT NOT NULL,
            strongs_def TEXT NOT NULL,
            kjv_def TEXT NOT NULL
        ) WITHOUT ROWID;
        CREATE TABLE verse_morphology (
            verse_id INTEGER PRIMARY KEY,
            src_lang TEXT NOT NULL,
            tokens_tsv TEXT NOT NULL,
            sblgnt_text TEXT NOT NULL DEFAULT '',
            tr_sbl_diff TEXT NOT NULL DEFAULT ''
        ) WITHOUT ROWID;
        """
    )

    conn.executemany(
        "INSERT INTO languages VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        [
            ("fr", "Français", "Français", "FOB", "Ostervald", "TR", 1, "LTR", "full", 31102, "ok"),
            ("en", "English", "Anglais", "KJV", "KJV", "TR", 2, "LTR", "full", 31102, "ok"),
        ],
    )
    conn.executemany(
        "INSERT INTO books VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        [
            (40, "NT", "gospels", "MAT", "Matt", 28, 1071, 23146, 24216, "Matthieu", "Mateo", "Ματθαίος", "Matthew", "Mt", "Mt", "Μτ", "Matt"),
            (42, "NT", "gospels", "LUK", "Luke", 24, 1151, 24895, 26045, "Luc", "Lucas", "Λουκάς", "Luke", "Lc", "Lc", "Λκ", "Luke"),
            (45, "NT", "epistles", "ROM", "Rom", 16, 433, 27932, 28364, "Romains", "Romanos", "Ρωμαίους", "Romans", "Rm", "Rm", "Ρωμ", "Rom"),
        ],
    )
    conn.execute(
        "INSERT INTO macro_domains VALUES ('ethics', 1, '#0284c7', 'Éthique & Justice', 'Ética', 'Ηθική', 'Ethics')"
    )
    conn.execute(
        "INSERT INTO topics VALUES (1, 'neighbor_love', 'ethics', 'Amour du prochain', 'Amor al prójimo', 'Αγάπη', 'Neighbor Love', 'prochain', 'prójimo', 'πλησίον', 'πλησιον', 'neighbor', '', '', 5, 0, 5, 25)"
    )

    # Insérer Luc 10:25-37 (Good Samaritan) + Romains 13:8-10 (écho doctrinal) + Matthieu 13:31
    vid_base = 25300
    for offset, vs in enumerate(range(25, 38)):
        vid = vid_base + offset
        ref = f"LUK 10:{vs}"
        conn.execute(
            "INSERT INTO verses VALUES (?,?,?,?,?,?)",
            [vid, 42, 10, vs, ref, f"Luke.10.{vs}"],
        )
        fr_t = (
            "Mais un Samaritain, qui voyageait, étant venu là, fut ému de compassion lorsqu'il le vit."
            if vs == 33
            else f"Texte de Luc 10:{vs} sur le prochain et la miséricorde."
        )
        en_t = f"Text of Luke 10:{vs} on neighbor and mercy."
        conn.execute("INSERT INTO verse_texts VALUES ('fr', ?, ?, 0)", [vid, fr_t])
        conn.execute("INSERT INTO verse_texts VALUES ('en', ?, ?, 0)", [vid, en_t])
        conn.execute("INSERT INTO verse_topics VALUES (1, ?, 10)", [vid])

    conn.execute("INSERT INTO verses VALUES (28200, 45, 13, 10, 'ROM 13:10', 'Rom.13.10')")
    conn.execute(
        "INSERT INTO verse_texts VALUES ('fr', 28200, ?, 0)",
        ["L'amour ne fait point de mal au prochain : l'amour est donc l'accomplissement de la loi."],
    )
    conn.execute(
        "INSERT INTO verse_texts VALUES ('en', 28200, ?, 0)",
        ["Love worketh no ill to his neighbour: therefore love is the fulfilling of the law."],
    )
    conn.execute("INSERT INTO verse_topics VALUES (1, 28200, 12)")

    conn.execute(
        "INSERT INTO traditions VALUES ('protestant', 1, 'Christianisme', '✝️', '#2563eb', 'Protestant', 'Protestante', 'Προτεσταντική', 'Protestant', 'Canon 66 livres', 1)"
    )
    conn.executemany("INSERT INTO book_traditions VALUES ('protestant', ?)", [(40,), (42,), (45,)])
    conn.commit()
    conn.close()


class TestParablesCatalogueAndTransposition(unittest.TestCase):
    def test_39_parables_and_6_categories_integrity(self) -> None:
        self.assertEqual(len(PARABLE_CATEGORIES), 6)
        self.assertEqual(len(PARABLES), 39)
        seen_ids: set[str] = set()
        for spec in PARABLES:
            self.assertNotIn(spec.parable_id, seen_ids)
            seen_ids.add(spec.parable_id)
            self.assertIn(spec.category_id, PARABLE_CATEGORIES_BY_ID)
            self.assertTrue(spec.material_image_fr)
            self.assertTrue(spec.audience_shock_fr)
            self.assertTrue(spec.invariant_kernel_fr)
            self.assertGreaterEqual(len(spec.key_metaphors), 2)
            for pid in ("fr_2026", "us_2026", "cn_2026", "es_latam_2026", "el_med_2026", "neutral_2026"):
                txt = resolve_parable_reading_2026(spec, pid)
                self.assertTrue(len(txt) >= 25, f"Missing 2026 text for {spec.parable_id}/{pid}")

    def test_chapter_matching_and_parallels(self) -> None:
        luk15_primary = find_parables_in_chapter(42, 15, include_parallels=False)
        self.assertEqual(
            [h["spec"].parable_id for h in luk15_primary],
            ["lost_sheep", "lost_coin", "prodigal_son"],
        )
        luk15_with_parallels = find_parables_in_chapter(42, 15, include_parallels=True)
        self.assertEqual(
            [h["spec"].parable_id for h in luk15_with_parallels],
            ["lost_sheep", "lost_coin", "prodigal_son", "good_shepherd"],
        )
        self.assertTrue(luk15_with_parallels[-1]["is_parallel"])
        mrk4 = find_parables_in_chapter(41, 4)
        mrk4_ids = {h["spec"].parable_id for h in mrk4}
        self.assertIn("growing_seed", mrk4_ids)
        self.assertIn("sower", mrk4_ids)
        self.assertIn("mustard_seed", mrk4_ids)

    def test_11th_prism_and_parable_cultural_schemas(self) -> None:
        self.assertGreaterEqual(len(PRISMS), 11)
        self.assertIn("parables_mashal", PRISMS_BY_ID)
        prism = PRISMS_BY_ID["parables_mashal"]
        spans = find_prism_char_intervals(
            "Il leur dit encore une autre parabole : Le royaume est semblable à un grain de sénevé ou du levain.",
            "fr",
            prism,
        )
        self.assertGreaterEqual(len(spans), 2)

        schema_ids = {sc.key for sc in CULTURAL_SCHEMAS}
        self.assertIn("agronomy_seed_vineyard", schema_ids)
        self.assertIn("banquet_lamp_pearl", schema_ids)
        self.assertIn("LUK 15:20", CURATED_2026_PASSAGES)
        self.assertIn("2SA 12:7", CURATED_2026_PASSAGES)

        res = transpose_verse_to_2026(
            usfm_ref="MAT 13:33",
            texts={"fr": "Le royaume des cieux est semblable à du levain qu'une femme a pris et mis dans la farine."},
            hist_ctx={"historical_crisis_fr": "Galilée rurale", "place_label_fr": "Capharnaüm"},
            profile_id="fr_2026",
            ctx_load_pct=48.0,
            resonance_2026_pct=82.5,
        )
        self.assertTrue(res["actualized_text_fr"])
        marker_labels = {m["label_fr"] for m in res["detected_markers"]}
        self.assertIn("Semence, moisson, vigne, levain & ivraie", marker_labels)


class TestParablesHttpEndpoints(unittest.TestCase):
    def test_parables_endpoints_and_export_on_fixture(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "parables_fixture.db"
            _build_parables_fixture_db(db_path)
            srv = BibleAnalysisServer(("127.0.0.1", 0), db_path)
            port = srv.server_address[1]
            t = threading.Thread(target=srv.serve_forever, daemon=True)
            t.start()
            base = f"http://127.0.0.1:{port}"
            try:
                with urllib.request.urlopen(f"{base}/api/parables?modern_profile=fr_2026", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    cat = json.loads(resp.read().decode("utf-8"))
                    self.assertEqual(cat["stats"]["total_parables"], 39)
                    self.assertEqual(len(cat["categories"]), 6)
                    self.assertEqual(cat["stats"]["filtered_count"], 39)

                with urllib.request.urlopen(
                    f"{base}/api/parables?category=neighbor_justice&modern_profile=fr_2026",
                    timeout=5,
                ) as resp:
                    self.assertEqual(resp.status, 200)
                    cat_nj = json.loads(resp.read().decode("utf-8"))
                    self.assertEqual(cat_nj["stats"]["filtered_count"], 6)
                    self.assertTrue(any(it["parable_id"] == "good_samaritan" for it in cat_nj["items"]))

                with urllib.request.urlopen(
                    f"{base}/api/parables/good_samaritan?modern_profile=fr_2026&langs=fr,en",
                    timeout=5,
                ) as resp:
                    self.assertEqual(resp.status, 200)
                    det = json.loads(resp.read().decode("utf-8"))
                    self.assertEqual(det["parable_id"], "good_samaritan")
                    self.assertEqual(len(det["verses"]), 13)
                    self.assertEqual(len(det["similar_parables"]), 5)
                    self.assertTrue(det["reading_2026"])
                    self.assertTrue(det["teaching_echoes"])
                    self.assertEqual(det["teaching_echoes"][0]["usfm_ref"], "ROM 13:10")

                with self.assertRaises(urllib.error.HTTPError) as ctx_err:
                    urllib.request.urlopen(f"{base}/api/parables/not_a_parable", timeout=5)
                self.assertEqual(ctx_err.exception.code, 404)

                with urllib.request.urlopen(
                    f"{base}/api/passage?book_id=42&chapter=10&langs=fr,en&modern_profile=fr_2026",
                    timeout=5,
                ) as resp:
                    pas = json.loads(resp.read().decode("utf-8"))
                    self.assertIn("chapter_parables", pas)
                    self.assertEqual(pas["chapter_parables"][0]["parable_id"], "good_samaritan")

                with urllib.request.urlopen(
                    f"{base}/api/export/markdown?book_id=42&chapter=10&langs=fr,en&modern_profile=fr_2026",
                    timeout=5,
                ) as resp:
                    md = resp.read().decode("utf-8")
                    self.assertIn("## Analyse herméneutique des paraboles du chapitre", md)
                    self.assertIn("Le Bon Samaritain", md)
            finally:
                srv.shutdown()
                srv.server_close()


@unittest.skipUnless(
    os.environ.get("BIBLE_RUN_CORPUS_TESTS") == "1",
    "Tests sur corpus réel sautés (définir BIBLE_RUN_CORPUS_TESTS=1 pour exécuter).",
)
class TestParablesLiveCorpus(unittest.TestCase):
    def test_all_39_parables_live_vectors_polar_and_echoes(self) -> None:
        db_path = Path(
            os.environ.get("BIBLE_DB_PATH", "/mnt/usb_vfat/bible-analysis/bible_analysis.db")
        )
        repo = BibleRepository(db_path)
        try:
            cat = repo.get_parables_catalog(FilterSpec(), modern_profile="fr_2026")
            self.assertEqual(cat["stats"]["total_parables"], 39)
            self.assertEqual(cat["stats"]["filtered_count"], 39)
            self.assertGreater(cat["stats"]["avg_ctx_load_pct"], 0.0)

            for p in PARABLES:
                det = repo.get_parable_detail(
                    p.parable_id,
                    FilterSpec(),
                    langs=["fr", "en"],
                    modern_profile="fr_2026",
                )
                self.assertIsNotNone(det, p.parable_id)
                assert det is not None
                self.assertGreaterEqual(len(det["verses"]), 1, p.parable_id)
                an = det["analytics"]
                self.assertIsNotNone(an["coords_raw"], p.parable_id)
                self.assertIsNotNone(an["coords_pure"], p.parable_id)
                self.assertEqual(len(an["polar_profile"]), 12, p.parable_id)
                self.assertEqual(len(det["similar_parables"]), 5, p.parable_id)
                self.assertGreaterEqual(len(det["teaching_echoes"]), 1, p.parable_id)
        finally:
            repo.close_all()


if __name__ == "__main__":
    unittest.main()
