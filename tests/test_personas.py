"""Tests de normalisation et d'attribution des personnages bibliques."""

from __future__ import annotations

import unittest

from bible_analysis.personas import (
    FEATURED_AND_CORE_PERSONAS,
    PERSONAS_BY_ID,
    map_person_verse_id,
    map_speaker_tokens,
)


class TestPersonas(unittest.TestCase):
    def test_featured_personas_present(self) -> None:
        for pid in ("jesus", "moses", "john_apostle", "luke", "peter", "paul", "david", "god"):
            self.assertIn(pid, PERSONAS_BY_ID)
            spec = PERSONAS_BY_ID[pid]
            self.assertTrue(spec.name_fr)
            self.assertTrue(spec.name_es)
            self.assertTrue(spec.name_el)

    def test_speaker_label_consolidation(self) -> None:
        self.assertEqual(map_speaker_tokens("Christ Jesus", book_id=43), ["jesus"])
        self.assertEqual(map_speaker_tokens("Jesus", book_id=40), ["jesus"])
        self.assertEqual(
            map_speaker_tokens("Simon Peter (brother of Andrew, one of the Twelve)", book_id=43),
            ["peter"],
        )
        self.assertEqual(map_speaker_tokens("Peter", book_id=44), ["peter"])
        self.assertEqual(map_speaker_tokens("Moses,Aaron", book_id=2), ["moses", "aaron"])
        self.assertEqual(map_speaker_tokens("John the Baptist", book_id=40), ["john_baptist"])
        self.assertEqual(map_speaker_tokens("John", book_id=43), ["john_apostle"])
        self.assertEqual(map_speaker_tokens("word of", book_id=23), [])

    def test_saul_ot_vs_nt_disambiguation(self) -> None:
        self.assertEqual(map_speaker_tokens("Saul", book_id=9), ["saul_king"])
        self.assertEqual(map_speaker_tokens("Saul", book_id=44), ["paul"])

    def test_luke_and_moses_authored_books(self) -> None:
        luke = PERSONAS_BY_ID["luke"]
        self.assertEqual(luke.authored_books, ("LUK", "ACT"))
        moses = PERSONAS_BY_ID["moses"]
        self.assertEqual(moses.authored_books, ("GEN", "EXO", "LEV", "NUM", "DEU"))
        self.assertIn("PSA 90", moses.authored_ranges)
        self.assertEqual(map_person_verse_id("Moses_1"), "moses")
        self.assertGreaterEqual(len(FEATURED_AND_CORE_PERSONAS), 30)


if __name__ == "__main__":
    unittest.main()
