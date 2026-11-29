"""Ingestion des discours directs, écrits canoniques et mentions des personnages bibliques."""

from __future__ import annotations

import csv
from pathlib import Path

from bible_analysis.canon import BOOKS_BY_USFM, VerseIndex
from bible_analysis.personas import (
    FEATURED_AND_CORE_PERSONAS,
    map_person_verse_id,
    map_speaker_tokens,
)


def parse_personas(
    speaker_projections_tsv: Path,
    person_verse_csv: Path,
    verse_index: VerseIndex,
) -> tuple[list[tuple[str, str, int, str]], dict[str, int]]:
    """Construit toutes les associations (persona_id, role, verse_id, quote_type).

    Rôles générés :
      - 'spoken'    : citations / paroles directes (Clear-Aligned-Projections.tsv)
      - 'authored'  : livres et Psaumes canoniquement attribués
      - 'mentioned' : occurrences narratives dans BibleData-PersonVerse.csv
    """
    dedup: dict[tuple[str, str, int], str] = {}
    stats = {
        "projection_rows": 0,
        "spoken_links": 0,
        "authored_links": 0,
        "mentioned_links": 0,
    }

    # 1. Paroles directes (Clear-Aligned-Projections.tsv)
    with speaker_projections_tsv.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh, delimiter="\t")
        for row in reader:
            stats["projection_rows"] += 1
            start_vs = (row.get("START VS") or "").strip()
            end_vs = (row.get("END VS") or "").strip()
            if not start_vs:
                continue

            vids = verse_index.expand_usfm_range(start_vs, end_vs)
            if not vids:
                continue
            first_book_id = verse_index.vid_to_bcv[vids[0]][0]

            clear_label = (row.get("SPEAKER REFERENT LABEL (CLEAR)") or "").strip()
            fcbh_label = (row.get("SPEAKER (FCBH)") or "").strip()
            quote_type = (row.get("QUOTE TYPE") or "Normal").strip() or "Normal"

            persona_ids = map_speaker_tokens(clear_label, fcbh_label, book_id=first_book_id)
            for pid in persona_ids:
                for vid in vids:
                    key = (pid, "spoken", vid)
                    if key not in dedup:
                        dedup[key] = quote_type
                        stats["spoken_links"] += 1

    # 2. Livres & Psaumes rédigés par les auteurs bibliques (Moïse, Luc, Jean, Pierre, Paul, David...)
    for spec in FEATURED_AND_CORE_PERSONAS:
        for usfm in spec.authored_books:
            book = BOOKS_BY_USFM.get(usfm)
            if book is None:
                continue
            bounds = verse_index.book_bounds.get(book.book_id)
            if bounds is None:
                continue
            for vid in range(bounds[0], bounds[1] + 1):
                key = (spec.persona_id, "authored", vid)
                if key not in dedup:
                    dedup[key] = "Authored"
                    stats["authored_links"] += 1

        for rng in spec.authored_ranges:
            vids = verse_index.expand_usfm_range(rng, rng)
            for vid in vids:
                key = (spec.persona_id, "authored", vid)
                if key not in dedup:
                    dedup[key] = "Authored"
                    stats["authored_links"] += 1

    # 3. Mentions narratives (BibleData-PersonVerse.csv)
    if person_verse_csv.exists():
        with person_verse_csv.open("r", encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            for row in reader:
                pid = map_person_verse_id(row.get("person_id") or "")
                if pid is None:
                    continue
                ref = (row.get("reference_id") or "").strip()
                vid = verse_index.resolve_usfm_ref(ref)
                if vid is None:
                    continue
                key = (pid, "mentioned", vid)
                if key not in dedup:
                    dedup[key] = "Mentioned"
                    stats["mentioned_links"] += 1

    rows = [(pid, role, vid, qtype) for (pid, role, vid), qtype in dedup.items()]
    return rows, stats
