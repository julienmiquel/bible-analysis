"""Tests unitaires et corpus réel de l'espace sémantique 3D et des embeddings."""

from __future__ import annotations

import gzip
import json
import math
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from bible_analysis.config import resolve_db_path
from bible_analysis.etl.build_embeddings import run_build_embeddings
from bible_analysis.repository import BibleRepository, FilterSpec
from bible_analysis.server import BibleAnalysisServer
from tests.test_api_and_corpus import _build_fixture_db


def _http_get_json(url: str, accept_gzip: bool = True) -> tuple[int, dict[str, str], dict[str, Any]]:
    headers = {"Accept-Encoding": "gzip"} if accept_gzip else {}
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=10) as resp:
        raw = resp.read()
        if resp.headers.get("Content-Encoding") == "gzip":
            raw = gzip.decompress(raw)
        return resp.status, {k.lower(): v for k, v in resp.headers.items()}, json.loads(raw.decode("utf-8"))


class TestFixtureEmbeddings3D(unittest.TestCase):
    """Vérifie le pipeline SVD hors ligne, l'API 3D et les voisins sémantiques sur base fixture."""

    def test_svd_build_repository_and_http_endpoints(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db_path = Path(td) / "fixture_3d.db"
            _build_fixture_db(db_path)

            stats = run_build_embeddings(db_path, backend="svd")
            self.assertEqual(stats["model_name"], "tfidf-svd-256")
            self.assertEqual(int(stats["dimensions"]), 256)
            self.assertGreater(int(stats["total_entities"]), 0)
            self.assertGreater(int(stats["neighbor_links"]), 0)

            repo = BibleRepository(db_path)
            try:
                for mode in ("topics", "chapters", "books_personas", "mixed"):
                    space = repo.get_embedding_space(FilterSpec(), mode=mode, limit=80, min_sim=0.25)
                    self.assertGreater(space["point_count"], 0, f"Aucun point retourné pour mode={mode}")
                    self.assertEqual(space["point_count"], len(space["points"]))
                    self.assertEqual(space["edge_count"], len(space["edges"]))
                    self.assertGreater(len(space["clusters"]), 0)
                    for pt in space["points"]:
                        for coord in (pt["x"], pt["y"], pt["z"]):
                            self.assertIsInstance(coord, float)
                            self.assertTrue(math.isfinite(coord))
            finally:
                if hasattr(repo, "close"):
                    repo.close()

            srv = BibleAnalysisServer(("127.0.0.1", 0), db_path=db_path)
            port = srv.server_address[1]
            thread = threading.Thread(target=srv.serve_forever, daemon=True)
            thread.start()
            try:
                status, headers, space_json = _http_get_json(
                    f"http://127.0.0.1:{port}/api/embeddings/space?mode=topics&limit=50&min_sim=0.25",
                    accept_gzip=True,
                )
                self.assertEqual(status, 200)
                self.assertEqual(headers.get("content-encoding"), "gzip")
                self.assertEqual(space_json["meta"]["model_name"], "tfidf-svd-256")
                self.assertGreater(space_json["point_count"], 0)
                self.assertEqual(space_json["point_count"], len(space_json["points"]))

                status_ch, _, chap_json = _http_get_json(
                    f"http://127.0.0.1:{port}/api/embeddings/space?mode=chapters&testament=NT&min_sim=0.25"
                )
                self.assertEqual(status_ch, 200)
                self.assertGreater(chap_json["point_count"], 0)

                first_pt = space_json["points"][0]
                qs = urllib.parse.urlencode({"type": first_pt["entity_type"], "id": first_pt["id"]})
                status_nb, _, nb_json = _http_get_json(f"http://127.0.0.1:{port}/api/embeddings/neighbors?{qs}")
                self.assertEqual(status_nb, 200)
                self.assertEqual(nb_json["entity"]["entity_type"], first_pt["entity_type"])
                self.assertEqual(nb_json["entity"]["id"], first_pt["id"])
                for key in ("similar_topics", "similar_chapters", "similar_books", "similar_personas"):
                    self.assertIn(key, nb_json)
                self.assertTrue(
                    any(
                        len(nb_json[k]) > 0
                        for k in ("similar_topics", "similar_chapters", "similar_books", "similar_personas")
                    )
                )

                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(
                        f"http://127.0.0.1:{port}/api/embeddings/neighbors?type=topic&id=nonexistent_999999",
                        timeout=5,
                    )
                self.assertEqual(ctx.exception.code, 404)
            finally:
                srv.shutdown()
                srv.server_close()


@unittest.skipUnless(
    os.environ.get("BIBLE_RUN_CORPUS_TESTS") == "1",
    "Définir BIBLE_RUN_CORPUS_TESTS=1 pour tester la base réelle",
)
class TestLiveCorpus3DEmbeddings(unittest.TestCase):
    """Vérifie les embeddings gemini-embedding-001 256-D sur le corpus complet."""

    def setUp(self) -> None:
        self.repo = BibleRepository(resolve_db_path())

    def tearDown(self) -> None:
        if hasattr(self.repo, "close"):
            self.repo.close()

    def test_corpus_3d_manifold_and_modes(self) -> None:
        space_topics = self.repo.get_embedding_space(FilterSpec(), mode="topics", limit=320, min_sim=0.55)
        meta = space_topics["meta"]
        self.assertEqual(meta.get("model_name"), "gemini-embedding-001")
        self.assertEqual(int(meta["chapter_count"]), 1431)
        self.assertEqual(int(meta["topic_count"]), 7713)
        self.assertEqual(int(meta["book_count"]), 96)
        self.assertEqual(int(meta["persona_count"]), 53)
        self.assertEqual(len(space_topics["points"]), 320)
        self.assertGreater(len(space_topics["edges"]), 0)
        self.assertGreater(len(space_topics["clusters"]), 0)

        for mode in ("chapters", "books_personas", "mixed"):
            res = self.repo.get_embedding_space(FilterSpec(), mode=mode, limit=240, min_sim=0.52)
            self.assertGreater(len(res["points"]), 0, f"Points manquants en mode {mode}")
            for pt in res["points"]:
                for coord in (pt["x"], pt["y"], pt["z"]):
                    self.assertTrue(math.isfinite(float(coord)))

        space_logos = self.repo.get_embedding_space(FilterSpec(), mode="mixed", limit=240, min_sim=0.52, query="logos")
        self.assertIsNotNone(space_logos.get("query_seed"))
        self.assertGreater(len(space_logos["points"]), 0)

        space_toltec = self.repo.get_embedding_space(
            FilterSpec(tradition="toltec"), mode="chapters", limit=120, min_sim=0.45
        )
        self.assertGreaterEqual(len(space_toltec["points"]), 4)
        for pt in space_toltec["points"]:
            self.assertGreaterEqual(int(pt["book_id"]), 200)

    def test_toltec_chapter_semantic_neighbors(self) -> None:
        nb = self.repo.get_embedding_neighbors("chapter", "202:1")
        self.assertIsNotNone(nb)
        assert nb is not None
        self.assertEqual(nb["entity"]["entity_type"], "chapter")
        self.assertEqual(nb["entity"]["id"], "202:1")
        self.assertGreater(len(nb["similar_topics"]), 0)
        self.assertGreater(len(nb["similar_chapters"]), 0)
        for item in nb["similar_chapters"]:
            self.assertTrue(0.0 <= float(item["cosine_sim"]) <= 1.0)
