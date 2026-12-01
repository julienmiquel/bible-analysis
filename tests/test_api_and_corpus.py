"""Tests d'intégration du repository, des endpoints HTTP REST et du corpus MT-TR-66."""

from __future__ import annotations

import gzip
import json
import os
import sqlite3
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

from bible_analysis.config import resolve_db_path, resolve_default_port
from bible_analysis.etl.build_db import SCHEMA_SQL
from bible_analysis.repository import BibleRepository, FilterSpec, sanitize_fts_query
from bible_analysis.server import BibleAnalysisServer
from bible_analysis.topic_lexicon import MACRO_DOMAINS
from bible_analysis.validate_corpus import validate_database


def _build_fixture_db(db_path: Path) -> None:
    """Construit une base SQLite minimale valide pour tester l'API HTTP en isolation."""
    conn = sqlite3.connect(str(db_path))
    try:
        conn.executescript(SCHEMA_SQL)
        conn.executemany(
            "INSERT INTO languages VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                ("fr", "Français", "Français", "FOB", "Ostervald", "MT+TR", 1, "LTR", "ALL", 4, "16/16"),
                ("es", "Español", "Espagnol", "RV1909", "Reina-Valera 1909", "MT+TR", 1, "LTR", "ALL", 4, "16/16"),
                ("el", "Ελληνικά", "Grec", "VAMVAS", "Vamvas 1850", "MT+TR", 1, "LTR", "ALL", 4, "16/16"),
                ("grc", "Κοινή", "Grec TR", "TR1550", "Textus Receptus", "TR", 1, "LTR", "NT", 2, "16/16"),
            ],
        )
        conn.executemany(
            "INSERT INTO books VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (2, "OT", "pentateuch", "EXO", "Exod", 40, 2, 1, 2, "Exode", "Éxodo", "Έξοδος", "Exodus", "Ex", "Éx", "Έξ", "Exod"),
                (42, "NT", "gospels_acts", "LUK", "Luke", 24, 1, 3, 3, "Luc", "Lucas", "Κατά Λουκάν", "Luke", "Lc", "Lc", "Λουκ", "Luke"),
                (43, "NT", "gospels_acts", "JHN", "John", 21, 1, 4, 4, "Jean", "Juan", "Κατά Ιωάννην", "John", "Jn", "Jn", "Ιωάν", "John"),
            ],
        )
        conn.executemany(
            "INSERT INTO verses VALUES (?, ?, ?, ?, ?, ?)",
            [
                (1, 2, 20, 1, "EXO 20:1", "Exod.20.1"),
                (2, 2, 20, 2, "EXO 20:2", "Exod.20.2"),
                (3, 42, 6, 27, "LUK 6:27", "Luke.6.27"),
                (4, 43, 3, 16, "JHN 3:16", "John.3.16"),
            ],
        )
        conn.executemany(
            "INSERT INTO verse_texts VALUES (?, ?, ?, ?)",
            [
                ("fr", 1, "Alors Dieu prononça toutes ces paroles.", 0),
                ("es", 1, "Y habló Dios todas estas palabras.", 0),
                ("el", 1, "Και ελάλησεν ο Θεός πάντας τους λόγους τούτους.", 0),
                ("fr", 3, "Mais je vous dis, à vous qui m'écoutez: Aimez vos ennemis.", 0),
                ("es", 3, "Mas á vosotros los que oís, digo: Amad á vuestros enemigos.", 0),
                ("el", 3, "Αλλά εις εσάς τους ακούοντας λέγω, Αγαπάτε τους εχθρούς σας.", 0),
                ("grc", 3, "Ἀλλὰ ὑμῖν λέγω τοῖς ἀκούουσιν, Ἀγαπᾶτε τοὺς ἐχθροὺς ὑμῶν.", 0),
                ("fr", 4, "Car Dieu a tant aimé le monde qu'il a donné son Fils unique.", 0),
                ("es", 4, "Porque de tal manera amó Dios al mundo.", 0),
                ("el", 4, "Διότι τόσον ηγάπησεν ο Θεός τον κόσμον.", 0),
                ("grc", 4, "Οὕτω γὰρ ἠγάπησεν ὁ Θεὸς τὸν κόσμον.", 0),
            ],
        )
        conn.executemany(
            "INSERT INTO verses_fts(lang_code, verse_id, text) VALUES (?, ?, ?)",
            [
                ("fr", 3, "Aimez vos ennemis"),
                ("fr", 4, "Dieu a tant aimé le monde"),
                ("es", 4, "amó Dios al mundo"),
                ("el", 4, "ηγάπησεν ο Θεός τον κόσμον"),
            ],
        )
        conn.executemany(
            "INSERT INTO macro_domains VALUES (?, ?, ?, ?, ?, ?, ?)",
            [(d.domain_id, d.sort_order, d.color_hex, d.name_fr, d.name_es, d.name_el, d.name_en) for d in MACRO_DOMAINS],
        )
        conn.executemany(
            "INSERT INTO topics VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (1, "love", "love_charity", "L'Amour", "El Amor", "Αγάπη", "Love", "amour", "amor", "αγάπη", "αγαπη", "love", "", "L'amour agapè constitue le cœur du commandement évangélique.", 2, 0, 2, 18),
                (2, "law", "law_covenant", "La Loi", "La Ley", "Νόμος", "Law", "loi", "ley", "νόμος", "", "law", "", "La Loi mosaïque révèle la volonté sainte de Dieu.", 2, 2, 0, 15),
                (3, "grace", "faith_salvation", "La Grâce", "La Gracia", "Χάρις", "Grace", "grâce", "gracia", "χάρις", "χαρις", "grace", "", "La grâce manifeste la faveur imméritée de Dieu envers les hommes.", 2, 0, 2, 12),
            ],
        )
        conn.executemany(
            "INSERT INTO topics_fts(topic_id, topic_key, label_fr, label_es, label_el, label_en, keywords_fr, keywords_es, keywords_el, summary_fr) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (1, "love", "L'Amour", "El Amor", "Αγάπη", "Love", "amour", "amor", "αγάπη", "L'amour agapè constitue le cœur du commandement évangélique."),
                (2, "law", "La Loi", "La Ley", "Νόμος", "Law", "loi", "ley", "νόμος", "La Loi mosaïque révèle la volonté sainte de Dieu."),
                (3, "grace", "La Grâce", "La Gracia", "Χάρις", "Grace", "grâce", "gracia", "χάρις", "La grâce manifeste la faveur imméritée de Dieu envers les hommes."),
            ],
        )
        conn.executemany(
            "INSERT INTO verse_topics VALUES (?, ?, ?)",
            [(2, 1, 8), (2, 2, 7), (1, 3, 9), (3, 3, 6), (1, 4, 10), (3, 4, 8)],
        )
        conn.execute(
            "INSERT INTO topic_edges_global VALUES (1, 3, 2, 1.0, 0.5, 'complement', ?)",
            ["L'amour et la grâce s'unissent dans l'œuvre rédemptrice."],
        )
        conn.executemany(
            "INSERT INTO personas VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                ("jesus", 1, 1, "Jésus-Christ", "Jesucristo", "Ιησούς Χριστός", "Jesus Christ", "Paroles directes", 2, 0, 2, 2),
                ("moses", 1, 2, "Moïse", "Moisés", "Μωυσής", "Moses", "Pentateuque", 0, 2, 2, 2),
                ("luke", 1, 4, "Luc", "Lucas", "Λουκάς", "Luke", "Luc et Actes", 0, 1, 1, 0),
            ],
        )
        conn.executemany(
            "INSERT INTO verse_personas VALUES (?, ?, ?, ?)",
            [
                ("moses", "authored", 1, "Authored"),
                ("moses", "authored", 2, "Authored"),
                ("jesus", "spoken", 3, "Normal"),
                ("jesus", "spoken", 4, "Normal"),
                ("luke", "authored", 3, "Authored"),
            ],
        )
        fr_jhn316 = "Car Dieu a tant aimé le monde qu'il a donné son Fils unique."
        grc_jhn316 = "Οὕτω γὰρ ἠγάπησεν ὁ Θεὸς τὸν κόσμον."
        fr_s = fr_jhn316.index("aimé")
        grc_s = grc_jhn316.index("ἠγάπησεν")
        conn.execute(
            """
            INSERT INTO translation_divergences
            VALUES (1, 4, 'JHN 3:16', 'lexical_flattening', 'major', 'grc', 'ἠγάπησεν',
                    'aimer d’un amour agapè', 'Nuance agapè',
                    'Le verbe grec exprime un don sacrificiel.', 'LUK 6:27',
                    'love_mercy,translation_critical', 'agent_curator')
            """
        )
        conn.executemany(
            """
            INSERT INTO langextract_spans
            (divergence_id, verse_id, lang_code, extraction_class, extraction_text,
             start_pos, end_pos, alignment_status, note_fr)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (1, 4, "grc", "terme_source", "ἠγάπησεν", grc_s, grc_s + len("ἠγάπησεν"), "match_exact", "Verbe agapao"),
                (1, 4, "fr", "aplatissement", "aimé", fr_s, fr_s + len("aimé"), "match_exact", "Verbe générique"),
            ],
        )
        conn.commit()
    finally:
        conn.close()


class TestHttpApiFixture(unittest.TestCase):
    def test_resolve_default_port(self) -> None:
        prev = os.environ.pop("PORT", None)
        try:
            self.assertEqual(resolve_default_port(), 8085)
            os.environ["PORT"] = "8080"
            self.assertEqual(resolve_default_port(), 8080)
            os.environ["PORT"] = "invalid"
            self.assertEqual(resolve_default_port(), 8085)
        finally:
            if prev is None:
                os.environ.pop("PORT", None)
            else:
                os.environ["PORT"] = prev

    def test_sanitize_fts_query(self) -> None:
        self.assertEqual(sanitize_fts_query("l'amour de Dieu!"), '"amour"* AND "de"* AND "Dieu"*')
        self.assertEqual(sanitize_fts_query("???"), "")

    def test_end_to_end_http_endpoints(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "fixture.db"
            _build_fixture_db(db_path)
            srv = BibleAnalysisServer(("127.0.0.1", 0), db_path=db_path)
            port = srv.server_address[1]
            thread = threading.Thread(target=srv.serve_forever, daemon=True)
            thread.start()
            try:
                base = f"http://127.0.0.1:{port}"
                for path in (
                    "/",
                    "/api/meta",
                    "/api/network",
                    "/api/network?testament=NT&persona_id=jesus&persona_scope=propos",
                    "/api/topic/1?langs=fr,es,el,grc",
                    "/api/cooccurrence?topic_a=1&topic_b=3&langs=fr,es,el",
                    "/api/bible-map?topic_ids=1,3",
                    "/api/passage?book_id=42&chapter=6&langs=fr,es,el,grc",
                    "/api/passage?book_id=43&chapter=3&prism_id=love_mercy&langs=fr,es,el,grc",
                    "/api/prisms",
                    "/api/prism-scan?prism_id=love_mercy",
                    "/api/prism-scan?custom_prism=aime+vs+monde",
                    "/api/divergences?category=lexical_flattening&severity=major",
                    "/api/langextract/visualize",
                    "/api/compare?left=persona:moses&right=persona:jesus",
                    "/api/search?q=aime&search_lang=fr&langs=fr,es,el",
                ):
                    with urllib.request.urlopen(base + path, timeout=5) as resp:
                        self.assertEqual(resp.status, 200)
                        body = resp.read()
                        if path.startswith("/api/") and path != "/api/langextract/visualize":
                            payload = json.loads(body.decode("utf-8"))
                            self.assertIsInstance(payload, dict)

                with urllib.request.urlopen(f"{base}/healthz", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertEqual(json.loads(resp.read().decode("utf-8")), {"status": "ok"})

                for gz_path, expect_json in (("/", False), ("/api/meta", True)):
                    req = urllib.request.Request(
                        f"{base}{gz_path}",
                        headers={"Accept-Encoding": "gzip"},
                    )
                    with urllib.request.urlopen(req, timeout=5) as resp:
                        self.assertEqual(resp.status, 200)
                        self.assertEqual(resp.headers.get("Content-Encoding"), "gzip")
                        decompressed = gzip.decompress(resp.read()).decode("utf-8")
                        if expect_json:
                            self.assertIn("domains", json.loads(decompressed))
                        else:
                            self.assertIn("Bible Analysis", decompressed)

                with urllib.request.urlopen(f"{base}/api/cooccurrence?topic_a=1&topic_b=3", timeout=5) as resp:
                    co = json.loads(resp.read().decode("utf-8"))
                    self.assertEqual(co["shared_count"], 2)
                    self.assertEqual(co["relation_type"], "complement")
                    self.assertTrue(co["rationale_fr"])
                    self.assertEqual(co["verses"][0]["usfm_ref"], "JHN 3:16")
                    self.assertEqual(co["verses"][0]["texts"]["grc"][0], "Ο")

                with urllib.request.urlopen(f"{base}/api/prisms", timeout=5) as resp:
                    pr = json.loads(resp.read().decode("utf-8"))
                    self.assertEqual(pr["divergence_count"], 1)
                    self.assertEqual(pr["span_count"], 2)
                    self.assertGreaterEqual(len(pr["prisms"]), 8)

                with urllib.request.urlopen(f"{base}/api/prism-scan?custom_prism=aime+vs+monde", timeout=5) as resp:
                    ps = json.loads(resp.read().decode("utf-8"))
                    self.assertTrue(ps["prism"]["is_dual"])
                    self.assertEqual(ps["all_total"], 2)
                    self.assertEqual(ps["both_total"], 1)
                    self.assertEqual(len(ps["books"]), 3)

                with urllib.request.urlopen(
                    f"{base}/api/divergences?category=lexical_flattening&severity=major",
                    timeout=5,
                ) as resp:
                    dv = json.loads(resp.read().decode("utf-8"))
                    self.assertEqual(dv["total"], 1)
                    self.assertEqual(dv["items"][0]["usfm_ref"], "JHN 3:16")
                    self.assertIn("grc", dv["items"][0]["spans_by_lang"])

                with urllib.request.urlopen(
                    f"{base}/api/passage?book_id=43&chapter=3&prism_id=love_mercy&langs=fr,es,el,grc",
                    timeout=5,
                ) as resp:
                    pg = json.loads(resp.read().decode("utf-8"))
                    v4 = pg["verses"][0]
                    self.assertTrue(v4["prism"]["matched"])
                    self.assertTrue(v4["prism"]["spans"]["fr"])
                    self.assertEqual(len(v4["divergences"]), 1)
            finally:
                srv.shutdown()
                srv.server_close()


class TestLiveCorpusIntegration(unittest.TestCase):
    @unittest.skipUnless(
        os.environ.get("BIBLE_RUN_CORPUS_TESTS") == "1",
        "Définir BIBLE_RUN_CORPUS_TESTS=1 pour tester la base complète construite sur disque.",
    )
    def test_real_corpus_homogeneity_and_queries(self) -> None:
        db_path = resolve_db_path()
        report = validate_database(db_path)
        self.assertTrue(report.ok, msg=f"Erreurs validation: {report.errors}")

        repo = BibleRepository(db_path)
        try:
            for pid in ("jesus", "moses", "john_apostle", "luke", "peter", "paul"):
                net = repo.get_network(FilterSpec(persona_id=pid, persona_scope="propos"), max_nodes=40)
                self.assertGreater(net["filtered_verse_count"], 50, msg=f"{pid} sans versets")
                self.assertGreater(len(net["nodes"]), 10, msg=f"{pid} sans sujets")
                self.assertGreater(len(net["edges"]), 5, msg=f"{pid} sans liens")

            # Luc = Luc + Actes
            luke_net = repo.get_network(FilterSpec(persona_id="luke", persona_scope="propos"))
            self.assertGreaterEqual(luke_net["filtered_verse_count"], 2100)

            # Recherche multilingue FR, ES, EL
            for q in ("amour", "gracia", "αγαπη"):
                res = repo.get_topics(FilterSpec(), query=q, limit=10)
                self.assertGreater(len(res["topics"]), 0, msg=f"Aucun résultat pour {q}")

            # Vérifie que les textes parallèles de Jean 3:16 contiennent fr, es, el, grc
            jhn3 = repo.get_passage(FilterSpec(), langs=["fr", "es", "el", "grc"], book_id=43, chapter=3)
            v16 = next(v for v in jhn3["verses"] if v["verse"] == 16)
            for lc in ("fr", "es", "el", "grc"):
                self.assertIn(lc, v16["texts"])
                self.assertTrue(v16["texts"][lc])

            # Vérifie les prismes et les spans LangExtract ancrés sur le corpus réel
            prisms_meta = repo.get_prisms()
            self.assertGreaterEqual(prisms_meta["divergence_count"], 150)
            self.assertGreaterEqual(prisms_meta["span_count"], 500)

            dual_scan = repo.scan_prism(FilterSpec(tradition="protestant"), prism_id="duality_love_punishment", limit=15)
            self.assertGreater(dual_scan["both_total"], 0)
            self.assertEqual(len(dual_scan["books"]), 66)

            dual_scan_all = repo.scan_prism(FilterSpec(), prism_id="duality_love_punishment", limit=15)
            self.assertEqual(len(dual_scan_all["books"]), 96)

            divs = repo.get_divergences(FilterSpec(), limit=20)
            self.assertGreaterEqual(divs["total"], 150)
            for item in divs["items"]:
                for lc, spans in item["spans_by_lang"].items():
                    if lc in item["texts"]:
                        txt = item["texts"][lc]
                        for sp in spans:
                            self.assertEqual(
                                txt[sp["start_pos"] : sp["end_pos"]],
                                sp["text"],
                                msg=f"Span désaligné sur {item['usfm_ref']} ({lc})",
                            )
        finally:
            repo.close()


if __name__ == "__main__":
    unittest.main()
