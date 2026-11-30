"""Tests unitaires des prismes de lecture, du grounding CharInterval et de google/langextract."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from bible_analysis.langextract_pipeline import (
    HAS_LANGEXTRACT,
    build_annotated_documents_and_spans,
    export_langextract_artifacts,
    ground_char_interval,
)
from bible_analysis.prisms import (
    PRISMS_BY_ID,
    build_custom_prism,
    find_prism_char_intervals,
)


class TestCharIntervalAndLangExtract(unittest.TestCase):
    def test_ground_char_interval_exact_polytonic_hebrew_and_reject(self) -> None:
        fr_txt = "Car Dieu a tant aimé le monde."
        exact = ground_char_interval(fr_txt, "aimé")
        self.assertIsNotNone(exact)
        s, e, status = exact  # type: ignore[misc]
        self.assertEqual(status, "match_exact")
        self.assertEqual(fr_txt[s:e], "aimé")

        # Grec polytonique + sigma final -> match_fuzzy mais bornes exactes sur le brut
        grc_txt = "Σίμων Ἰωνᾶ, ἀγαπᾷς με;"
        fuzzy_grc = ground_char_interval(grc_txt, "αγαπας")
        self.assertIsNotNone(fuzzy_grc)
        gs, ge, gstatus = fuzzy_grc  # type: ignore[misc]
        self.assertEqual(gstatus, "match_fuzzy")
        self.assertEqual(grc_txt[gs:ge], "ἀγαπᾷς")

        # Hébreu WLC vocalisé (nikud préservé en fin de mot grâce à map_norm_span_to_orig)
        he_txt = "אֵל רַחוּם וְחַנּוּן"
        fuzzy_he = ground_char_interval(he_txt, "רחום")
        self.assertIsNotNone(fuzzy_he)
        hs, he_end, hstatus = fuzzy_he  # type: ignore[misc]
        self.assertEqual(hstatus, "match_fuzzy")
        self.assertEqual(he_txt[hs:he_end], "רַחוּם")

        # Toute chaîne absente du verset est strictement rejetée
        self.assertIsNone(ground_char_interval(fr_txt, "expression inventée absente"))

    def test_find_prism_char_intervals_single_dual_and_custom(self) -> None:
        grc_jhn = "λέγει αὐτῷ, Ναί, Κύριε· σὺ οἶδας ὅτι φιλῶ σε."
        love_prism = PRISMS_BY_ID["love_mercy"]
        spans_grc = find_prism_char_intervals(grc_jhn, "grc", love_prism)
        self.assertTrue(spans_grc)
        self.assertEqual(spans_grc[0]["pole"], "a")
        self.assertEqual(spans_grc[0]["text"], "φιλῶ")

        dual_prism = PRISMS_BY_ID["duality_love_punishment"]
        exo34_fr = "L'Éternel est miséricordieux et compatissant, mais qui ne tient point le coupable pour innocent, qui punit l'iniquité."
        spans_dual = find_prism_char_intervals(exo34_fr, "fr", dual_prism)
        poles = {sp["pole"] for sp in spans_dual}
        self.assertEqual(poles, {"a", "b"})
        # Vérification stricte de non-chevauchement
        for prev, nxt in zip(spans_dual, spans_dual[1:]):
            self.assertLessEqual(int(prev["end_pos"]), int(nxt["start_pos"]))

        custom_dual = build_custom_prism("amour vs jugement")
        self.assertTrue(custom_dual.is_dual)
        self.assertEqual(custom_dual.pole_a_label_fr, "amour")
        self.assertEqual(custom_dual.pole_b_label_fr, "jugement")
        custom_spans = find_prism_char_intervals(
            "Son amour demeure, mais son jugement vient.", "fr", custom_dual
        )
        self.assertEqual({sp["pole"] for sp in custom_spans}, {"a", "b"})

    def test_langextract_annotated_documents_and_export(self) -> None:
        self.assertTrue(HAS_LANGEXTRACT)
        records = [
            {
                "verse_id": 26901,
                "usfm_ref": "JHN 21:15",
                "category": "lexical_flattening",
                "severity": "major",
                "title_fr": "Distinction ἀγαπάω / φιλέω aplatie",
                "analysis_fr": "Le texte grec oppose deux verbes d'amour distincts.",
                "extractions": [
                    {
                        "lang_code": "grc",
                        "extraction_class": "terme_source",
                        "extraction_text": "αγαπας",
                        "note_fr": "ἀγαπάω",
                    },
                    {
                        "lang_code": "fr",
                        "extraction_class": "aplatissement",
                        "extraction_text": "m'aimes",
                        "note_fr": "Verbe générique aimer",
                    },
                    {
                        "lang_code": "fr",
                        "extraction_class": "terme_source",
                        "extraction_text": "segment halluciné inexistant",
                        "note_fr": "Doit être rejeté",
                    },
                ],
            }
        ]
        vtexts = {
            26901: {
                "grc": "Σίμων Ἰωνᾶ, ἀγαπᾷς με πλεῖον τούτων;",
                "fr": "Simon, fils de Jonas, m'aimes-tu plus que ceux-ci?",
            }
        }
        docs, verified_spans, stats = build_annotated_documents_and_spans(records, vtexts)
        self.assertEqual(stats["docs"], 1)
        self.assertEqual(stats["grounded"], 2)
        self.assertEqual(stats["rejected"], 1)
        self.assertEqual(verified_spans[0]["extraction_text"], "ἀγαπᾷς")
        self.assertEqual(verified_spans[1]["extraction_text"], "m'aimes")

        with tempfile.TemporaryDirectory() as tmp:
            jsonl_path = Path(tmp) / "test_lx.jsonl"
            html_path = Path(tmp) / "test_lx.html"
            export_langextract_artifacts(docs, jsonl_path, html_path)
            self.assertTrue(jsonl_path.is_file())
            self.assertGreater(jsonl_path.stat().st_size, 50)
            self.assertTrue(html_path.is_file())
            html_content = html_path.read_text(encoding="utf-8")
            self.assertIn("JHN 21:15", html_content)
            self.assertIn("aplatissement", html_content)


if __name__ == "__main__":
    unittest.main()
