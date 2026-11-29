"""Interface en ligne de commande pour Bible Analysis."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from bible_analysis.config import DEFAULT_PORT, resolve_data_dir, resolve_db_path
from bible_analysis.etl.build_db import run_ingest, run_refresh_topics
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
    p_serve.add_argument("--port", type=int, default=DEFAULT_PORT)

    args = parser.parse_args(argv)
    data_dir = resolve_data_dir(args.data_dir)
    db_path = resolve_db_path(data_dir=data_dir, db_path=args.db)

    if args.command == "ingest":
        run_ingest(data_dir=data_dir, db_path=db_path, tier=args.tier, force_download=args.force)
        return 0

    if args.command == "refresh-topics":
        run_refresh_topics(data_dir=data_dir, db_path=db_path)
        return 0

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
        serve(db_path=db_path, host=args.host, port=args.port)
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
