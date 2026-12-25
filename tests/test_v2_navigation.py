"""Tests unitaires et HTTP de la navigation v2 (Personas, User Journeys, Palette ⌘K)."""

from __future__ import annotations

import json
import sqlite3
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

from bible_analysis.personas_journeys import (
    APP_VERSION,
    ENTRY_DOORS,
    NAV_POLES,
    USER_PERSONAS,
    USER_PERSONAS_BY_KEY,
    serialize_personas_navigation,
)
from bible_analysis.server import BibleAnalysisServer


def _build_minimal_v2_fixture_db(db_path: Path) -> None:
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
        CREATE TABLE topic_edges_global (
            topic_a INTEGER NOT NULL,
            topic_b INTEGER NOT NULL,
            shared_verses INTEGER NOT NULL,
            jaccard REAL NOT NULL,
            pmi REAL NOT NULL,
            relation_type TEXT NOT NULL DEFAULT '',
            rationale_fr TEXT NOT NULL DEFAULT '',
            PRIMARY KEY (topic_a, topic_b)
        ) WITHOUT ROWID;
        """
    )
    conn.execute("INSERT INTO languages VALUES ('fr','Français','Français','FOB','Ostervald','TR',1,'LTR','full',1,'16/16')")
    conn.execute("INSERT INTO books VALUES (42,'NT','gospels','LUK','Luke',24,1,1,1,'Luc','Lucas','Λουκάς','Luke','Lc','Lc','Λκ','Luke')")
    conn.execute("INSERT INTO verses VALUES (1,42,15,20,'LUK 15:20','Luke.15.20')")
    conn.execute("INSERT INTO macro_domains VALUES ('mercy',1,'#059669','Miséricorde','Misericordia','Έλεος','Mercy')")
    conn.execute("INSERT INTO topics VALUES (7,'forgiveness','mercy','Pardon','Perdón','Συγχώρεση','Forgiveness','pardon','perdón','συγχώρεση','αφεσις','forgiveness','','',12,4,8,40)")
    conn.commit()
    conn.close()


class TestV2PersonasAndJourneysModel(unittest.TestCase):
    def test_6_personas_18_journeys_and_6_doors(self) -> None:
        self.assertEqual(APP_VERSION, "2.0.0")
        self.assertEqual(len(NAV_POLES), 4)
        self.assertEqual(len(USER_PERSONAS), 6)
        self.assertEqual(len(ENTRY_DOORS), 6)

        expected_keys = {
            "seeker_meaning",
            "faithful_student",
            "theologian_exegete",
            "universal_humanist",
            "historian_contextualist",
            "educator_communicator",
        }
        self.assertEqual(set(USER_PERSONAS_BY_KEY.keys()), expected_keys)

        valid_tabs = {"discover", "reader", "network", "space3d", "map", "compare", "divergences"}
        total_journeys = 0
        seen_journey_ids: set[str] = set()
        for persona in USER_PERSONAS:
            self.assertEqual(len(persona.journeys), 3, persona.persona_key)
            self.assertTrue(persona.default_config)
            for j in persona.journeys:
                total_journeys += 1
                self.assertNotIn(j.journey_id, seen_journey_ids)
                seen_journey_ids.add(j.journey_id)
                self.assertGreaterEqual(len(j.steps), 3, j.journey_id)
                for st in j.steps:
                    self.assertIn(st.target_tab, valid_tabs, j.journey_id)
                    self.assertTrue(st.instruction_fr)

        self.assertEqual(total_journeys, 18)
        for door in ENTRY_DOORS:
            self.assertIn(door["persona_hint"], USER_PERSONAS_BY_KEY)
            self.assertIn(door["journey_id"], seen_journey_ids)

        ser = serialize_personas_navigation()
        self.assertEqual(ser["stats"]["persona_count"], 6)
        self.assertEqual(ser["stats"]["journey_count"], 18)
        self.assertEqual(ser["stats"]["entry_door_count"], 6)


class TestV2NavigationHttpEndpoints(unittest.TestCase):
    def test_meta_personas_and_v2_shell_html(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "v2_fixture.db"
            _build_minimal_v2_fixture_db(db_path)
            srv = BibleAnalysisServer(("127.0.0.1", 0), db_path)
            port = srv.server_address[1]
            t = threading.Thread(target=srv.serve_forever, daemon=True)
            t.start()
            base = f"http://127.0.0.1:{port}"
            try:
                with urllib.request.urlopen(f"{base}/api/meta", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    meta = json.loads(resp.read().decode("utf-8"))
                    self.assertEqual(meta.get("app_version"), "2.0.0")

                with urllib.request.urlopen(f"{base}/api/navigation/personas", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    data = json.loads(resp.read().decode("utf-8"))
                    self.assertEqual(data["app_version"], "2.0.0")
                    self.assertEqual(len(data["personas"]), 6)
                    self.assertEqual(data["stats"]["journey_count"], 18)
                    # Vérifier la résolution SQL de 'forgiveness' -> topic_id 7
                    seeker = data["personas"][0]
                    step3 = seeker["journeys"][0]["steps"][2]
                    self.assertEqual(step3["action_payload"].get("resolved_topic_id"), 7)

                with urllib.request.urlopen(f"{base}/", timeout=5) as resp:
                    html = resp.read().decode("utf-8")
                    for marker in (
                        'id="v2NavRail"',
                        'id="tab-discover"',
                        'id="commandPaletteModal"',
                        'id="activeJourneyBar"',
                        'id="btnOpenParablesTop"',
                        'id="btnCorpusInfo"',
                        'id="tab-reader"',
                        'id="tab-network"',
                        'id="tab-space3d"',
                        'id="tab-map"',
                        'id="tab-compare"',
                        'id="tab-divergences"',
                        "https://bible-analysis-lj6pnv7fna-uc.a.run.app",
                        "?v=9",
                    ):
                        self.assertIn(marker, html, f"Missing marker: {marker}")
            finally:
                srv.shutdown()
                srv.server_close()


if __name__ == "__main__":
    unittest.main()
