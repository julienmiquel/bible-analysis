"""Tests de taxonomie thématique, traduction FR/ES/EL et signatures PMI multilingues."""

from __future__ import annotations

import unittest

from bible_analysis.multilingual_topics import (
    classify_domain,
    compute_multilingual_signatures,
    translate_topic_labels,
)
from bible_analysis.topic_lexicon import MACRO_DOMAINS


class TestMultilingualTopics(unittest.TestCase):
    def test_16_macro_domains(self) -> None:
        self.assertEqual(len(MACRO_DOMAINS), 16)
        for dom in MACRO_DOMAINS:
            self.assertTrue(dom.color_hex.startswith("#"))
            self.assertTrue(dom.name_fr and dom.name_es and dom.name_el and dom.name_en)

    def test_curated_and_compositional_labels(self) -> None:
        love = translate_topic_labels("love", "Love")
        self.assertEqual(love["fr"], "L'Amour")
        self.assertEqual(love["es"], "El Amor")
        self.assertEqual(love["el"], "Αγάπη")

        comp = translate_topic_labels("peace-and-hope", "Peace and hope")
        self.assertIn("Paix", comp["fr"])
        self.assertIn("Paz", comp["es"])
        self.assertIn("Ειρήνη", comp["el"])

        self.assertEqual(classify_domain("forgiveness", "Forgiveness"), "sin_repentance")
        self.assertEqual(classify_domain("10-commandments", "10 commandments"), "law_covenant")

    def test_pmi_multilingual_signatures(self) -> None:
        verse_texts = {
            "fr": {
                1: "Car Dieu a tant aimé le monde qu'il a donné son Fils unique.",
                2: "L'amour de Dieu est répandu dans nos cœurs.",
                3: "Aimez vos ennemis et priez pour eux avec amour.",
                4: "Au commencement Dieu créa les cieux et la terre.",
                5: "La terre était informe et vide sur la face de l'abîme.",
                6: "Dieu créa les grands poissons et les animaux de la terre.",
            },
            "es": {
                1: "Porque de tal manera amó Dios al mundo que dio a su Hijo.",
                2: "El amor de Dios ha sido derramado en nuestros corazones.",
                3: "Amad a vuestros enemigos y orad con amor.",
                4: "En el principio creó Dios los cielos y la tierra.",
                5: "La tierra estaba desordenada y vacía.",
                6: "Y creó Dios los grandes monstruos y animales de la tierra.",
            },
            "el": {
                1: "Διότι τόσον ηγάπησεν ο Θεός τον κόσμον.",
                2: "Η αγάπη του Θεού εξεχύθη εν ταις καρδίαις ημών.",
                3: "Αγαπάτε τους εχθρούς σας με αγάπη.",
                4: "Εν αρχή εποίησεν ο Θεός τον ουρανόν και την γην.",
                5: "Η δε γη ήτο άμορφος και έρημος.",
                6: "Και εποίησεν ο Θεός τα θηρία της γης.",
            },
        }
        topic_verses = {
            1: [(1, 8), (2, 6), (3, 5)],
            2: [(4, 8), (5, 5), (6, 5)],
        }
        sigs = compute_multilingual_signatures(verse_texts, topic_verses, top_k=3)
        self.assertTrue(len(sigs[1]["fr"]) >= 1)
        self.assertTrue(len(sigs[1]["es"]) >= 1)
        self.assertTrue(len(sigs[1]["el"]) >= 1)
        # "amour" / "amor" / "αγάπη" doit ressortir dans le sujet 1, "terre"/"tierra"/"γης" dans le sujet 2
        self.assertTrue(any("amour" in w or "aime" in w for w in sigs[1]["fr"]))
        self.assertTrue(any("amor" in w or "amo" in w for w in sigs[1]["es"]))
        self.assertTrue(any("αγαπ" in w or "αγάπ" in w for w in sigs[1]["el"]))


if __name__ == "__main__":
    unittest.main()
