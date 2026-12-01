"""Tests des traditions religieuses, canons étendus (73/78/Judaïsme) et sagesses mondiales."""

from __future__ import annotations

import os
import unittest

from bible_analysis.config import resolve_db_path
from bible_analysis.repository import BibleRepository, FilterSpec
from bible_analysis.traditions import BOOK_TRADITION_IDS, TRADITIONS


class TestTraditionsRegistry(unittest.TestCase):
    def test_tradition_canon_cardinalities(self) -> None:
        self.assertEqual(len(TRADITIONS), 13)
        counts: dict[str, set[int]] = {t.tradition_id: set() for t in TRADITIONS}
        for bid, tids in BOOK_TRADITION_IDS.items():
            for tid in tids:
                counts[tid].add(bid)

        self.assertEqual(len(counts["protestant"]), 66)
        self.assertEqual(counts["protestant"], set(range(1, 67)))
        self.assertEqual(counts["evangelical"], set(range(1, 67)))
        self.assertEqual(len(counts["catholic"]), 73)
        self.assertEqual(counts["catholic"], set(range(1, 67)) | set(range(101, 108)))
        self.assertEqual(len(counts["orthodox"]), 78)
        self.assertEqual(len(counts["christianity"]), 78)
        self.assertEqual(len(counts["judaism"]), 40)
        self.assertFalse(counts["judaism"] & set(range(40, 67)))
        self.assertEqual(counts["toltec"], {202, 203})
        self.assertEqual(counts["greek_mythology"], {204, 205, 206})
        self.assertEqual(counts["greek_philosophy"], {110, 207, 208, 209, 210, 211})


class TestLiveMultiTraditionCorpus(unittest.TestCase):
    @unittest.skipUnless(
        os.environ.get("BIBLE_RUN_CORPUS_TESTS") == "1",
        "Définir BIBLE_RUN_CORPUS_TESTS=1 pour tester les données multi-traditions sur disque.",
    )
    def test_live_traditions_filtering_prisms_and_compare(self) -> None:
        repo = BibleRepository(resolve_db_path())
        try:
            meta = repo.get_meta()
            self.assertEqual(len(meta["traditions"]), 13)
            sample_tids = [t["topic_id"] for t in repo.get_topics(FilterSpec(), limit=2)["topics"]]

            # Canons chrétiens & Judaïsme
            for tid, exp_books in (
                ("protestant", 66),
                ("evangelical", 66),
                ("catholic", 73),
                ("orthodox", 78),
                ("christianity", 78),
                ("judaism", 40),
            ):
                bmap = repo.get_bible_map(FilterSpec(tradition=tid), sample_tids)
                self.assertEqual(len(bmap["books"]), exp_books, msg=f"Nombre de livres inattendu pour {tid}")

            # Judaïsme : zéro verset NT et présence d'Avot
            jud_map = repo.get_bible_map(FilterSpec(tradition="judaism"), sample_tids)
            self.assertTrue(all(b["book_id"] <= 39 or b["book_id"] == 201 for b in jud_map["books"]))
            avot = repo.get_passage(FilterSpec(tradition="judaism"), langs=["fr", "es", "el", "he", "en"], book_id=201, chapter=1)
            self.assertGreaterEqual(len(avot["verses"]), 6)
            for lc in ("fr", "es", "el", "he", "en"):
                self.assertTrue(avot["verses"][0]["texts"].get(lc))

            # Deutérocanoniques (Sagesse, 2 Maccabées, Psaume 151)
            wis2 = repo.get_passage(FilterSpec(tradition="catholic"), langs=["fr", "es", "el", "grc", "en"], book_id=103, chapter=2)
            self.assertGreater(len(wis2["verses"]), 15)
            ps151 = repo.get_passage(FilterSpec(tradition="orthodox"), langs=["fr", "grc", "en"], book_id=112, chapter=1)
            self.assertGreaterEqual(len(ps151["verses"]), 5)

            # Courants de pensée : Toltèque, Mythologie & Philo grecque, Orient, Islam, Philo moderne
            for tid, sample_bid in (
                ("toltec", 202),
                ("greek_mythology", 204),
                ("greek_philosophy", 207),
                ("eastern_tao_confucian", 212),
                ("buddhism_hinduism", 214),
                ("islam", 216),
                ("ancient_modern_thought", 218),
            ):
                net = repo.get_network(FilterSpec(tradition=tid), max_nodes=30, min_edge_shared=1)
                self.assertGreater(net["filtered_verse_count"], 15, msg=f"{tid} sans versets")
                self.assertGreater(len(net["nodes"]), 4, msg=f"{tid} sans sujets")
                pas = repo.get_passage(FilterSpec(tradition=tid), langs=["fr", "es", "el", "en"], book_id=sample_bid, chapter=1)
                self.assertGreaterEqual(len(pas["verses"]), 4)
                for lc in ("fr", "es", "el", "en"):
                    self.assertTrue(pas["verses"][0]["texts"].get(lc), msg=f"{tid} manque {lc}")

            # Prismes transversaux & Comparateur inter-traditions
            speech_scan = repo.scan_prism(FilterSpec(), prism_id="impeccable_speech_logos", limit=15)
            self.assertGreater(speech_scan["all_total"], 100)
            cmp1 = repo.get_compare("tradition:christianity", "tradition:greek_philosophy")
            self.assertGreater(cmp1["shared_topic_count"], 5)
            cmp2 = repo.get_compare("tradition:toltec", "tradition:greek_philosophy")
            self.assertGreater(cmp2["shared_topic_count"], 3)
        finally:
            repo.close()


if __name__ == "__main__":
    unittest.main()
