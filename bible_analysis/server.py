"""Serveur HTTP REST JSON et fichiers statiques SPA pour Bible Analysis."""

from __future__ import annotations

import gzip
import json
import mimetypes
import signal
import threading
import time
from dataclasses import replace
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from bible_analysis.config import DEFAULT_PORT, PACKAGE_DIR, WEB_DIR
from bible_analysis.repository import BibleRepository, FilterSpec

mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("image/svg+xml", ".svg")


def parse_filter_spec(qs: dict[str, list[str]]) -> FilterSpec:
    """Extrait le FilterSpec commun depuis les paramètres query HTTP."""
    testament_raw = (qs.get("testament", ["all"])[0] or "all").strip()
    testament = testament_raw.upper() if testament_raw.lower() != "all" else "all"

    category = (qs.get("category", [""])[0] or "").strip() or None
    book_raw = (qs.get("book_id", [""])[0] or "").strip()
    book_id = int(book_raw) if book_raw.isdigit() else None
    persona_id = (qs.get("persona_id", [""])[0] or "").strip() or None
    persona_scope = (qs.get("persona_scope", ["propos"])[0] or "propos").strip().lower()
    if persona_scope not in ("propos", "spoken", "authored", "mentioned"):
        persona_scope = "propos"
    domain_id = (qs.get("domain_id", [""])[0] or "").strip() or None
    tradition = (qs.get("tradition", ["all"])[0] or "all").strip() or "all"
    era_slug = (qs.get("era", [""])[0] or "").strip() or None
    region_slug = (qs.get("region", [""])[0] or "").strip() or None

    return FilterSpec(
        testament=testament,
        category=category,
        book_id=book_id,
        persona_id=persona_id,
        persona_scope=persona_scope,
        domain_id=domain_id,
        tradition=tradition,
        era_slug=era_slug,
        region_slug=region_slug,
    )


def parse_langs(qs: dict[str, list[str]]) -> list[str]:
    """Extrait la liste ordonnée des langues parallèles demandées."""
    raw = qs.get("langs", ["fr,es,el,grc"])[0]
    langs = [part.strip() for part in raw.split(",") if part.strip()]
    return langs or ["fr", "es", "el", "grc"]


class BibleAnalysisHandler(BaseHTTPRequestHandler):
    """Gestionnaire HTTP REST JSON + SPA statique."""

    server: BibleAnalysisServer  # type: ignore[assignment]

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return

    def _accepts_gzip(self) -> bool:
        return "gzip" in (self.headers.get("Accept-Encoding") or "").lower()

    def _send_bytes(
        self,
        content: bytes,
        content_type: str,
        cache_control: str,
        status: HTTPStatus = HTTPStatus.OK,
    ) -> None:
        payload = content
        use_gzip = len(content) >= 1024 and self._accepts_gzip()
        if use_gzip:
            payload = gzip.compress(content, compresslevel=5)
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", cache_control)
        self.send_header("Vary", "Accept-Encoding")
        if use_gzip:
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _send_json(self, payload: Any, status: HTTPStatus = HTTPStatus.OK) -> None:
        raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self._send_bytes(raw, "application/json; charset=utf-8", "no-store", status=status)

    def _send_static(self, rel_path: str) -> None:
        clean = "index.html" if rel_path in ("", "/") else rel_path.lstrip("/")
        if ".." in clean:
            self._send_json({"error": "Chemin invalide"}, HTTPStatus.BAD_REQUEST)
            return
        target = (self.server.web_dir / clean).resolve()
        if not str(target).startswith(str(self.server.web_dir.resolve())) or not target.is_file():
            self._send_json({"error": "Ressource introuvable"}, HTTPStatus.NOT_FOUND)
            return
        mime, _ = mimetypes.guess_type(str(target))
        content = target.read_bytes()
        self._send_bytes(content, f"{mime or 'application/octet-stream'}; charset=utf-8", "no-cache")

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path in ("/healthz", "/api/health"):
            self._send_json({"status": "ok"})
            return

        if not path.startswith("/api/"):
            self._send_static(path)
            return

        t0 = time.monotonic()
        repo = self.server.repo
        try:
            flt = parse_filter_spec(qs)
            langs = parse_langs(qs)

            if path == "/api/health":
                self._send_json({"status": "ok"})
                return

            if path == "/api/meta":
                self._send_json(repo.get_meta())
                return

            if path == "/api/navigation/personas":
                res = repo.get_navigation_personas()
                res["elapsed_ms"] = round((time.monotonic() - t0) * 1000, 1)
                self._send_json(res)
                return

            if path == "/api/topics":
                q = qs.get("q", [""])[0]
                limit = int(qs.get("limit", ["80"])[0])
                offset = int(qs.get("offset", ["0"])[0])
                res = repo.get_topics(flt, query=q, limit=limit, offset=offset)
                res["elapsed_ms"] = round((time.monotonic() - t0) * 1000, 1)
                self._send_json(res)
                return

            if path == "/api/network":
                max_nodes = int(qs.get("max_nodes", ["75"])[0])
                min_shared = int(qs.get("min_edge_shared", ["2"])[0])
                focus_raw = qs.get("focus_topic_id", [""])[0].strip()
                focus_id = int(focus_raw) if focus_raw.isdigit() else None
                res = repo.get_network(
                    flt,
                    max_nodes=max_nodes,
                    min_edge_shared=min_shared,
                    focus_topic_id=focus_id,
                )
                res["elapsed_ms"] = round((time.monotonic() - t0) * 1000, 1)
                self._send_json(res)
                return

            if path.startswith("/api/topic/"):
                sub_path = path.removeprefix("/api/topic/").strip("/")
                parts = [p for p in sub_path.split("/") if p]
                if len(parts) == 2 and parts[1] == "storyline" and parts[0].isdigit():
                    modern_profile = qs.get("modern_profile", [""])[0].strip()
                    res = repo.get_topic_storyline(
                        int(parts[0]), flt, langs=langs, modern_profile=modern_profile
                    )
                    if res is None:
                        self._send_json({"error": "Sujet introuvable"}, HTTPStatus.NOT_FOUND)
                        return
                    res["elapsed_ms"] = round((time.monotonic() - t0) * 1000, 1)
                    self._send_json(res)
                    return
                if len(parts) != 1 or not parts[0].isdigit():
                    self._send_json({"error": "topic_id invalide"}, HTTPStatus.BAD_REQUEST)
                    return
                limit = int(qs.get("limit", ["35"])[0])
                offset = int(qs.get("offset", ["0"])[0])
                res = repo.get_topic_detail(int(parts[0]), flt, langs=langs, limit=limit, offset=offset)
                if res is None:
                    self._send_json({"error": "Sujet introuvable"}, HTTPStatus.NOT_FOUND)
                    return
                res["elapsed_ms"] = round((time.monotonic() - t0) * 1000, 1)
                self._send_json(res)
                return

            if path == "/api/context":
                book_raw = (qs.get("book_id", ["1"])[0] or "1").strip()
                chap_raw = (qs.get("chapter", ["1"])[0] or "1").strip()
                bid = int(book_raw) if book_raw.isdigit() else 1
                ch = int(chap_raw) if chap_raw.isdigit() else 1
                res = repo.get_historical_context(book_id=bid, chapter=ch)
                res["elapsed_ms"] = round((time.monotonic() - t0) * 1000, 1)
                self._send_json(res)
                return

            if path == "/api/cooccurrence":
                ta_raw = qs.get("topic_a", [""])[0].strip()
                tb_raw = qs.get("topic_b", [""])[0].strip()
                if not (ta_raw.isdigit() and tb_raw.isdigit()):
                    self._send_json({"error": "topic_a et topic_b requis"}, HTTPStatus.BAD_REQUEST)
                    return
                limit = int(qs.get("limit", ["40"])[0])
                offset = int(qs.get("offset", ["0"])[0])
                res = repo.get_cooccurrence(
                    int(ta_raw), int(tb_raw), flt, langs=langs, limit=limit, offset=offset
                )
                if res is None:
                    self._send_json({"error": "Sujet introuvable"}, HTTPStatus.NOT_FOUND)
                    return
                res["elapsed_ms"] = round((time.monotonic() - t0) * 1000, 1)
                self._send_json(res)
                return

            if path == "/api/bible-map":
                raw_ids = qs.get("topic_ids", [""])[0]
                tids = [int(x) for x in raw_ids.split(",") if x.strip().isdigit()]
                res = repo.get_bible_map(flt, tids)
                res["elapsed_ms"] = round((time.monotonic() - t0) * 1000, 1)
                self._send_json(res)
                return

            if path == "/api/passage":
                book_raw = qs.get("book_id", [""])[0].strip()
                chap_raw = qs.get("chapter", [""])[0].strip()
                limit = int(qs.get("limit", ["80"])[0])
                offset = int(qs.get("offset", ["0"])[0])
                prism_id = qs.get("prism_id", [""])[0].strip() or None
                custom_prism = qs.get("custom_prism", [""])[0].strip()
                modern_profile = qs.get("modern_profile", [""])[0].strip()
                alpha_raw = (qs.get("alpha", ["0.0"])[0] or "0.0").strip()
                res = repo.get_passage(
                    flt,
                    langs=langs,
                    book_id=int(book_raw) if book_raw.isdigit() else None,
                    chapter=int(chap_raw) if chap_raw.isdigit() else None,
                    limit=limit,
                    offset=offset,
                    prism_id=prism_id,
                    custom_prism=custom_prism,
                    modern_profile=modern_profile,
                    alpha=float(alpha_raw),
                )
                res["elapsed_ms"] = round((time.monotonic() - t0) * 1000, 1)
                self._send_json(res)
                return

            if path == "/api/prisms":
                res = repo.get_prisms()
                res["elapsed_ms"] = round((time.monotonic() - t0) * 1000, 1)
                self._send_json(res)
                return

            if path == "/api/prism-scan":
                prism_id = qs.get("prism_id", [""])[0].strip() or None
                custom_q = qs.get("custom_prism", [""])[0].strip()
                mode = qs.get("mode", ["all"])[0].strip() or "all"
                limit = int(qs.get("limit", ["35"])[0])
                offset = int(qs.get("offset", ["0"])[0])
                res = repo.scan_prism(
                    flt,
                    prism_id=prism_id,
                    custom_q=custom_q,
                    langs=langs,
                    mode=mode,
                    limit=limit,
                    offset=offset,
                )
                res["elapsed_ms"] = round((time.monotonic() - t0) * 1000, 1)
                self._send_json(res)
                return

            if path == "/api/divergences":
                div_cat = (qs.get("div_category", [""])[0] or qs.get("category", [""])[0]).strip()
                book_cat = qs.get("book_category", [""])[0].strip() or None
                div_flt = FilterSpec(
                    testament=flt.testament,
                    category=book_cat,
                    book_id=flt.book_id,
                    persona_id=flt.persona_id,
                    persona_scope=flt.persona_scope,
                    domain_id=flt.domain_id,
                    tradition=flt.tradition,
                )
                severity = qs.get("severity", [""])[0].strip()
                q = qs.get("q", [""])[0].strip()
                limit = int(qs.get("limit", ["30"])[0])
                offset = int(qs.get("offset", ["0"])[0])
                res = repo.get_divergences(
                    div_flt,
                    category=div_cat,
                    severity=severity,
                    query=q,
                    langs=langs,
                    limit=limit,
                    offset=offset,
                )
                res["elapsed_ms"] = round((time.monotonic() - t0) * 1000, 1)
                self._send_json(res)
                return

            if path == "/api/langextract/visualize":
                viz_path = PACKAGE_DIR / "data_curated" / "langextract_audit_viz.html"
                if not viz_path.is_file():
                    self._send_json({"error": "Rapport HTML LangExtract non encore généré."}, HTTPStatus.NOT_FOUND)
                    return
                content = viz_path.read_bytes()
                self._send_bytes(content, "text/html; charset=utf-8", "no-store")
                return

            if path == "/api/compare":
                left_spec = qs.get("left", ["persona:moses"])[0]
                right_spec = qs.get("right", ["persona:jesus"])[0]
                res = repo.get_compare(left_spec, right_spec, persona_scope=flt.persona_scope)
                res["elapsed_ms"] = round((time.monotonic() - t0) * 1000, 1)
                self._send_json(res)
                return

            if path == "/api/compare/decontextualized":
                left_spec = qs.get("left", ["testament:OT"])[0]
                right_spec = qs.get("right", ["testament:NT"])[0]
                alpha = float(qs.get("alpha", ["1.0"])[0] or "1.0")
                modern_profile = qs.get("modern_profile", [""])[0].strip()
                res = repo.get_compare_decontextualized(
                    left_spec,
                    right_spec,
                    persona_scope=flt.persona_scope,
                    alpha=alpha,
                    modern_profile=modern_profile,
                )
                res["elapsed_ms"] = round((time.monotonic() - t0) * 1000, 1)
                self._send_json(res)
                return

            if path == "/api/embeddings/space":
                mode = (qs.get("mode", ["topics"])[0] or "topics").strip()
                limit = int(qs.get("limit", ["320"])[0])
                min_sim = float(qs.get("min_sim", ["0.58"])[0])
                q = qs.get("q", [""])[0]
                res = repo.get_embedding_space(flt, mode=mode, limit=limit, min_sim=min_sim, query=q)
                res["elapsed_ms"] = round((time.monotonic() - t0) * 1000, 1)
                self._send_json(res)
                return

            if path == "/api/embeddings/neighbors":
                etype = (qs.get("type", ["topic"])[0] or "topic").strip()
                eid = (qs.get("id", [""])[0] or "").strip()
                if not eid:
                    self._send_json({"error": "Paramètre id requis"}, HTTPStatus.BAD_REQUEST)
                    return
                res = repo.get_embedding_neighbors(etype, eid, flt=flt)
                if res is None:
                    self._send_json({"error": "Entité introuvable dans l'espace sémantique"}, HTTPStatus.NOT_FOUND)
                    return
                res["elapsed_ms"] = round((time.monotonic() - t0) * 1000, 1)
                self._send_json(res)
                return

            if path == "/api/embeddings/verses-umap":
                q = qs.get("q", [""])[0]
                res = repo.get_verses_umap_space(flt, query=q)
                res["elapsed_ms"] = round((time.monotonic() - t0) * 1000, 1)
                self._send_json(res)
                return

            if path == "/api/embeddings/verses-umap-pure":
                q = qs.get("q", [""])[0]
                alpha = float(qs.get("alpha", ["1.0"])[0] or "1.0")
                modern_profile = qs.get("modern_profile", [""])[0].strip()
                res = repo.get_verses_umap_pure(
                    flt, query=q, alpha=alpha, modern_profile=modern_profile
                )
                res["elapsed_ms"] = round((time.monotonic() - t0) * 1000, 1)
                self._send_json(res)
                return

            if path == "/api/embeddings/verse-neighbors":
                vid_raw = (qs.get("verse_id", [""])[0] or "").strip()
                if not vid_raw.isdigit():
                    self._send_json({"error": "Paramètre verse_id entier requis"}, HTTPStatus.BAD_REQUEST)
                    return
                alpha = float(qs.get("alpha", ["0.0"])[0] or "0.0")
                modern_profile = qs.get("modern_profile", [""])[0].strip()
                res = repo.get_verse_umap_neighbors(
                    int(vid_raw),
                    langs=langs,
                    flt=flt,
                    alpha=alpha,
                    modern_profile=modern_profile,
                )
                if res is None:
                    self._send_json({"error": "Verset introuvable dans l'espace UMAP"}, HTTPStatus.NOT_FOUND)
                    return
                res["elapsed_ms"] = round((time.monotonic() - t0) * 1000, 1)
                self._send_json(res)
                return

            if path == "/api/interlinear":
                vid_raw = (qs.get("verse_id", [""])[0] or "").strip()
                bid_raw = (qs.get("book_id", [""])[0] or "").strip()
                ch_raw = (qs.get("chapter", [""])[0] or "").strip()
                if vid_raw.isdigit():
                    res = repo.get_interlinear(verse_id=int(vid_raw))
                elif bid_raw.isdigit() and ch_raw.isdigit():
                    res = repo.get_interlinear(book_id=int(bid_raw), chapter=int(ch_raw))
                else:
                    self._send_json({"error": "Paramètre verse_id ou (book_id, chapter) requis"}, HTTPStatus.BAD_REQUEST)
                    return
                res["elapsed_ms"] = round((time.monotonic() - t0) * 1000, 1)
                self._send_json(res)
                return

            if path == "/api/strongs":
                sid = (qs.get("id", [""])[0] or "").strip()
                if not sid:
                    self._send_json({"error": "Paramètre id requis (ex: H7225, G3056)"}, HTTPStatus.BAD_REQUEST)
                    return
                res = repo.get_strongs_entry(sid)
                if res is None:
                    self._send_json({"error": "Entrée Strong introuvable"}, HTTPStatus.NOT_FOUND)
                    return
                res["elapsed_ms"] = round((time.monotonic() - t0) * 1000, 1)
                self._send_json(res)
                return

            if path == "/api/export/markdown":
                bid_raw = (qs.get("book_id", ["1"])[0] or "1").strip()
                ch_raw = (qs.get("chapter", ["1"])[0] or "1").strip()
                prism_id = qs.get("prism_id", [""])[0].strip() or None
                custom_prism = qs.get("custom_prism", [""])[0].strip()
                modern_profile = qs.get("modern_profile", [""])[0].strip()
                bid = int(bid_raw) if bid_raw.isdigit() else 1
                ch = int(ch_raw) if ch_raw.isdigit() else 1
                filename, md_text = repo.export_study_markdown(
                    flt,
                    book_id=bid,
                    chapter=ch,
                    langs=langs,
                    prism_id=prism_id,
                    custom_prism=custom_prism,
                    modern_profile=modern_profile,
                )
                raw_md = md_text.encode("utf-8")
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/markdown; charset=utf-8")
                self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(raw_md)))
                self.end_headers()
                self.wfile.write(raw_md)
                return

            if path == "/api/search":
                q = qs.get("q", [""])[0]
                search_lang = qs.get("search_lang", ["fr"])[0].strip() or "fr"
                limit = int(qs.get("limit", ["25"])[0])
                res = repo.search_corpus(q, search_lang=search_lang, flt=flt, langs=langs, limit=limit)
                res["elapsed_ms"] = round((time.monotonic() - t0) * 1000, 1)
                self._send_json(res)
                return

            if path == "/api/parables":
                category = qs.get("category", [""])[0].strip()
                q = qs.get("q", [""])[0].strip()
                modern_profile = qs.get("modern_profile", [""])[0].strip()
                book_cat = (qs.get("book_category", [""])[0] or "").strip() or None
                flt_parables = replace(flt, category=book_cat)
                res = repo.get_parables_catalog(
                    flt_parables,
                    category=category,
                    query=q,
                    modern_profile=modern_profile,
                )
                res["elapsed_ms"] = round((time.monotonic() - t0) * 1000, 1)
                self._send_json(res)
                return

            if path.startswith("/api/parables/"):
                pid = path.removeprefix("/api/parables/").strip("/")
                if not pid or "/" in pid:
                    self._send_json({"error": f"Endpoint inconnu: {path}"}, HTTPStatus.NOT_FOUND)
                    return
                modern_profile = qs.get("modern_profile", [""])[0].strip()
                res = repo.get_parable_detail(
                    pid,
                    flt,
                    langs=langs,
                    modern_profile=modern_profile,
                )
                if res is None:
                    self._send_json({"error": "Parabole introuvable"}, HTTPStatus.NOT_FOUND)
                    return
                res["elapsed_ms"] = round((time.monotonic() - t0) * 1000, 1)
                self._send_json(res)
                return

            self._send_json({"error": f"Endpoint inconnu: {path}"}, HTTPStatus.NOT_FOUND)
        except Exception as exc:  # noqa: BLE001
            self._send_json({"error": str(exc)}, HTTPStatus.INTERNAL_SERVER_ERROR)


class BibleAnalysisServer(ThreadingHTTPServer):
    """Serveur HTTP multi-threadé pour Bible Analysis."""

    allow_reuse_address = True
    daemon_threads = True

    def __init__(
        self,
        server_address: tuple[str, int],
        db_path: Path,
        web_dir: Path = WEB_DIR,
    ) -> None:
        self.repo = BibleRepository(db_path)
        self.web_dir = web_dir
        super().__init__(server_address, BibleAnalysisHandler)

    def server_close(self) -> None:
        self.repo.close_all()
        super().server_close()


def serve(
    db_path: Path,
    host: str = "0.0.0.0",
    port: int = DEFAULT_PORT,
) -> None:
    """Démarre le serveur web local Bible Analysis."""
    httpd = BibleAnalysisServer((host, port), db_path=db_path)
    if threading.current_thread() is threading.main_thread():
        def _graceful_shutdown(_signum: int, _frame: Any) -> None:
            threading.Thread(target=httpd.shutdown, daemon=True).start()

        signal.signal(signal.SIGTERM, _graceful_shutdown)
    print(f"Bible Analysis actif sur http://{host}:{port} (base: {db_path})")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
