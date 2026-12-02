"""Interface en ligne de commande pour Bible Analysis."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from bible_analysis.config import resolve_data_dir, resolve_db_path, resolve_default_port
from bible_analysis.etl.build_db import run_build_divergences, run_ingest, run_refresh_topics
from bible_analysis.etl.build_context import run_build_context
from bible_analysis.etl.build_embeddings import run_build_embeddings
from bible_analysis.etl.build_morphology import run_build_morphology
from bible_analysis.etl.build_traditions import run_build_traditions
from bible_analysis.langextract_pipeline import run_live_langextract
from bible_analysis.repository import BibleRepository, FilterSpec
from bible_analysis.server import serve
from bible_analysis.validate_corpus import validate_database


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="bible-analysis",
        description="Modélisation topique multilingue et cartographie de la Bible (corpus homogène MT-TR-66).",
    )
    parser.add_argument("--data-dir", help="Répertoire de stockage des données brutes et de la base SQLite")
    parser.add_argument("--db", help="Chemin explicite vers bible_analysis.db")

    sub = parser.add_subparsers(dest="command", required=True)

    p_ingest = sub.add_parser("ingest", help="Télécharge les datasets MT-TR-66 et construit la base SQLite")
    p_ingest.add_argument("--tier", choices=("priority1", "full"), default="full")
    p_ingest.add_argument("--force", action="store_true", help="Re-télécharge les fichiers déjà en cache")

    sub.add_parser("refresh-topics", help="Ré-ingère les sujets curés et co-occurrences typées sans re-parser les Bibles")
    sub.add_parser("build-divergences", help="Construit les tables de divergences philologiques et exports langextract")
    sub.add_parser("build-traditions", help="Ajoute les Deutérocanoniques (eBible) et les corpus des traditions mondiales")

    p_morph = sub.add_parser("build-morphology", help="Ingère Strong's HE/GRC, MorphHB, MorphGNT (SBLGNT) & apparat TR")
    p_morph.add_argument("--offline", action="store_true", help="N'effectue aucun téléchargement réseau (cache ou repli fixture)")

    p_emb = sub.add_parser("build-embeddings", help="Génère les embeddings 256D et la projection 3D du corpus")
    p_emb.add_argument("--backend", choices=("auto", "vertex", "svd"), default="auto")
    p_emb.add_argument("--project", default="", help="ID du projet GCP Vertex AI (défaut: $GOOGLE_CLOUD_PROJECT)")
    p_emb.add_argument("--location", default="us-central1", help="Région Vertex AI")

    p_ctx = sub.add_parser("build-context", help="Ingère le contexte Wikipédia FR, décontextualise les vecteurs et prépare le mode 2026")
    p_ctx.add_argument("--offline", action="store_true", help="N'effectue aucun appel réseau Wikipédia")
    p_ctx.add_argument("--backend", choices=("auto", "vertex", "svd"), default="auto")
    p_ctx.add_argument("--project", default="", help="ID du projet GCP Vertex AI (défaut: $GOOGLE_CLOUD_PROJECT)")
    p_ctx.add_argument("--location", default="us-central1", help="Région Vertex AI")

    p_lx = sub.add_parser("langextract-run", help="Exécute google/langextract (lx.extract) sur une référence USFM")
    p_lx.add_argument("--ref", default="JHN 21:15", help="Référence USFM à analyser (ex: 'JHN 21:15')")
    p_lx.add_argument("--model", default="gemini-2.5-flash", help="ID du modèle LLM pour langextract")

    sub.add_parser("validate", help="Vérifie l'intégrité canonique et l'homogénéité MT-TR-66")
    sub.add_parser("stats", help="Affiche les statistiques globales du corpus indexé")

    p_query = sub.add_parser("query", help="Interroge les thèmes ou co-occurrences depuis le CLI")
    p_query.add_argument("--testament", choices=("all", "OT", "NT"), default="all")
    p_query.add_argument("--book-id", type=int, default=None)
    p_query.add_argument("--persona", default=None)
    p_query.add_argument("--scope", choices=("propos", "spoken", "authored", "mentioned"), default="propos")
    p_query.add_argument("--q", default="", help="Recherche de sujet (FR, ES, EL, EN)")
    p_query.add_argument("--limit", type=int, default=15)

    p_serve = sub.add_parser("serve", help="Démarre l'interface web interactive et l'API REST")
    p_serve.add_argument("--host", default="0.0.0.0")
    p_serve.add_argument("--port", type=int, default=None, help="Port HTTP (défaut: $PORT ou 8085)")

    args = parser.parse_args(argv)
    data_dir = resolve_data_dir(args.data_dir)
    db_path = resolve_db_path(data_dir=data_dir, db_path=args.db)

    if args.command == "ingest":
        run_ingest(data_dir=data_dir, db_path=db_path, tier=args.tier, force_download=args.force)
        return 0

    if args.command == "refresh-topics":
        run_refresh_topics(data_dir=data_dir, db_path=db_path)
        return 0

    if args.command == "build-divergences":
        run_build_divergences(data_dir=data_dir, db_path=db_path)
        return 0

    if args.command == "build-traditions":
        run_build_traditions(data_dir=data_dir, db_path=db_path)
        return 0

    if args.command == "build-morphology":
        run_build_morphology(db_path=db_path, data_dir=data_dir, offline_only=args.offline)
        return 0

    if args.command == "build-embeddings":
        run_build_embeddings(
            db_path=db_path,
            backend=args.backend,
            project_id=args.project,
            location=args.location,
        )
        return 0

    if args.command == "build-context":
        run_build_context(
            db_path=db_path,
            data_dir=data_dir,
            offline_only=args.offline,
            backend=args.backend,
            project_id=args.project,
            location=args.location,
        )
        return 0

    if args.command == "langextract-run":
        repo = BibleRepository(db_path)
        try:
            pas = repo.get_passage(FilterSpec(), langs=["grc", "he", "fr", "es", "el", "en"], book_id=None, chapter=None, limit=5)
            # Filtre verset précis si possible via usfm_ref
            conn = repo._conn()
            vrow = conn.execute("SELECT verse_id, book_id, chapter FROM verses WHERE usfm_ref = ?", [args.ref.strip().upper()]).fetchone()
            if vrow is None:
                print(f"Référence introuvable: {args.ref}", file=sys.stderr)
                return 1
            chap = repo.get_passage(FilterSpec(), langs=["grc", "he", "fr", "es", "el", "en"], book_id=int(vrow["book_id"]), chapter=int(vrow["chapter"]), limit=180)
            target_v = next((v for v in chap["verses"] if v["verse_id"] == int(vrow["verse_id"])), None)
            if not target_v:
                print(f"Texte introuvable pour {args.ref}", file=sys.stderr)
                return 1
            block = f"[{args.ref}]\n" + "\n".join(f"[{lc}] {txt}" for lc, txt in target_v["texts"].items())
            res = run_live_langextract(block, model_id=args.model)
            print(res)
            return 0
        finally:
            repo.close_all()

    if args.command == "validate":
        report = validate_database(db_path)
        for chk in report.checks:
            print(f"[OK] {chk}")
        for err in report.errors:
            print(f"[ERREUR] {err}", file=sys.stderr)
        return 0 if report.ok else 1

    if args.command == "stats":
        repo = BibleRepository(db_path)
        meta = repo.get_meta()
        print(json.dumps(meta["stats"], ensure_ascii=False, indent=2))
        return 0

    if args.command == "query":
        repo = BibleRepository(db_path)
        flt = FilterSpec(
            testament=args.testament,
            book_id=args.book_id,
            persona_id=args.persona,
            persona_scope=args.scope,
        )
        res = repo.get_topics(flt, query=args.q, limit=args.limit)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.command == "serve":
        port = args.port if args.port is not None else resolve_default_port()
        serve(db_path=db_path, host=args.host, port=port)
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
