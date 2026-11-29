"""Tests du canon des 66 livres, du parsing OSIS/USFM et de l'alignement vref.txt."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from bible_analysis.canon import BOOKS, BOOKS_BY_ID, VerseIndex, resolve_book
from bible_analysis.etl.parse_bibles import parse_ebible_txt


def _make_sample_verse_index() -> VerseIndex:
    """Construit un VerseIndex synthétique couvrant GEN 1, EXO 20, PSA 23, MAT 17, ACT 8, JUD 1, REV 22."""
    spec = [
        (1, 1, 1), (1, 1, 2), (1, 1, 3),
        (2, 20, 1), (2, 20, 2), (2, 20, 3), (2, 20, 4),
        (19, 23, 1), (19, 23, 2),
        (40, 17, 20), (40, 17, 21),
        (44, 8, 36), (44, 8, 37),
        (65, 1, 4), (65, 1, 5),
        (66, 22, 20), (66, 22, 21),
    ]
    return VerseIndex([(idx, b, c, v) for idx, (b, c, v) in enumerate(spec, start=1)])


class TestCanonAndRefs(unittest.TestCase):
    def test_66_canonical_books(self) -> None:
        self.assertEqual(len(BOOKS), 66)
        ot = [b for b in BOOKS if b.testament == "OT"]
        nt = [b for b in BOOKS if b.testament == "NT"]
        self.assertEqual(len(ot), 39)
        self.assertEqual(len(nt), 27)
        self.assertEqual(len({b.usfm_code for b in BOOKS}), 66)
        self.assertEqual(len({b.osis_code for b in BOOKS}), 66)
        self.assertEqual(BOOKS_BY_ID[42].name_fr, "Luc")
        self.assertEqual(BOOKS_BY_ID[42].name_es, "Lucas")
        self.assertEqual(BOOKS_BY_ID[42].name_el, "Κατά Λουκάν")

    def test_jdg_vs_jud_disambiguation(self) -> None:
        self.assertEqual(resolve_book("JDG").book_id, 7)
        self.assertEqual(resolve_book("JUD").book_id, 65)
        self.assertEqual(resolve_book("Judg").book_id, 7)
        self.assertEqual(resolve_book("Jude").book_id, 65)
        self.assertEqual(resolve_book("Song").book_id, 22)
        self.assertEqual(resolve_book("Ps").book_id, 19)

    def test_osis_expansion(self) -> None:
        vidx = _make_sample_verse_index()
        self.assertEqual(vidx.expand_osis_spec("Exod.20.1-Exod.20.3"), [4, 5, 6])
        self.assertEqual(vidx.expand_osis_spec("Exod.20"), [4, 5, 6, 7])
        self.assertEqual(vidx.expand_osis_spec("Jude.4"), [14])
        self.assertEqual(vidx.expand_osis_spec("Matt.17.21,Acts.8.37"), [11, 13])

    def test_ebible_vref_mapping_and_range_merge(self) -> None:
        vidx = _make_sample_verse_index()
        vref = [
            "GEN 1:1",
            "GEN 1:2",
            "GEN 1:3",
            "PSA 23:0",     # hors canon KJV 31102 -> ignoré sans décaler les suivants
            "PSA 23:1",
            "MAT 17:21",
            "TOB 1:1",      # deutérocanonique intercalé -> ignoré
            "REV 22:21",
        ]
        corpus = [
            "Au commencement Dieu créa.",
            "<range>",
            "Et Dieu dit.",
            "Titre apocryphe",
            "L'Éternel est mon berger.",
            "Cette sorte de démons ne sort que par la prière et le jeûne.",
            "Texte deutérocanonique",
            "La grâce du Seigneur soit avec vous tous.",
        ]
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "sample_fr.txt"
            p.write_text("\n".join(corpus), encoding="utf-8")
            parsed = parse_ebible_txt(p, vref, vidx, scope="ALL")

        self.assertEqual(parsed[1], ("Au commencement Dieu créa.", 0))
        self.assertEqual(parsed[2], ("↳ Au commencement Dieu créa.", 1))
        self.assertEqual(parsed[11][0], "Cette sorte de démons ne sort que par la prière et le jeûne.")
        self.assertEqual(parsed[17][0], "La grâce du Seigneur soit avec vous tous.")


if __name__ == "__main__":
    unittest.main()
