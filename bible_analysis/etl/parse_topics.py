"""Ingestion de l'index topique (OpenBible / ChristianPure) et de Nave's Topical Dictionary."""

from __future__ import annotations

import csv
import re
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from bible_analysis.canon import BOOKS_BY_USFM, BookSpec, VerseIndex

MAX_SPAN_VERSES = 28

NOISY_TOPIC_KEYS: frozenset[str] = frozenset({
    "the-da-vinci-code",
    "condoms",
    "aliens",
    "ufo",
    "vampires",
    "zombies",
    "horoscopes",
})


@dataclass
class ParsedTopic:
    """Représentation intermédiaire d'un sujet topique et de ses ancrages versets."""

    topic_id: int
    topic_key: str
    topic_en: str
    verse_weights: dict[int, int]
    nave_summary: str = ""


_NAVE_LINE_RE = re.compile(r"\s+")
_NAVE_BOOK_REF_RE = re.compile(r"\b([1-3]?[A-Z]{2,3})\s+(\d[\d:,\-\s]*)")
_NAVE_NUM_SEQ_RE = re.compile(r"^\s*(\d[\d:,\-\s]*)$")


def _extract_nave_entry_verses(entry: str, verse_index: VerseIndex) -> list[int]:
    """Extrait les verse_id explicites (avec numéro de verset) d'une notice de Nave."""
    out: list[int] = []
    seen: set[int] = set()

    for line in entry.splitlines():
        active_book: BookSpec | None = None
        for raw_seg in line.split(";"):
            seg = raw_seg.strip().rstrip(".,)")
            if not seg:
                continue

            ref_expr: str | None = None
            m_book = _NAVE_BOOK_REF_RE.search(seg)
            if m_book and m_book.group(1) in BOOKS_BY_USFM:
                active_book = BOOKS_BY_USFM[m_book.group(1)]
                ref_expr = m_book.group(2).strip()
            elif active_book is not None:
                m_num = _NAVE_NUM_SEQ_RE.match(seg)
                if m_num:
                    ref_expr = m_num.group(1).strip()
                else:
                    active_book = None
                    continue
            else:
                continue

            if active_book is None or not ref_expr:
                continue

            cur_chap: int | None = None
            for raw_tok in ref_expr.split(","):
                tok = raw_tok.strip()
                if not tok:
                    continue
                if ":" in tok:
                    chap_s, vs_s = tok.split(":", 1)
                    if not chap_s.strip().isdigit():
                        cur_chap = None
                        continue
                    cur_chap = int(chap_s.strip())
                elif cur_chap is None:
                    # Chapitre entier sans ":" ignoré pour éviter de diluer le sujet
                    continue
                else:
                    vs_s = tok

                vs_clean = vs_s.strip()
                if "-" in vs_clean:
                    a_s, b_s = vs_clean.split("-", 1)
                    if a_s.strip().isdigit() and b_s.strip().isdigit():
                        v_start, v_end = int(a_s.strip()), int(b_s.strip())
                        if v_start <= v_end and (v_end - v_start + 1) <= MAX_SPAN_VERSES:
                            for vnum in range(v_start, v_end + 1):
                                vid = verse_index.bcv_to_vid.get((active_book.book_id, cur_chap, vnum))
                                if vid is not None and vid not in seen:
                                    seen.add(vid)
                                    out.append(vid)
                elif vs_clean.isdigit():
                    vid = verse_index.bcv_to_vid.get((active_book.book_id, cur_chap, int(vs_clean)))
                    if vid is not None and vid not in seen:
                        seen.add(vid)
                        out.append(vid)
    return out


def parse_naves_dictionary(
    naves_csv_path: Path,
    verse_index: VerseIndex | None = None,
) -> tuple[dict[str, str], dict[str, list[int]]]:
    """Extrait résumés et références USFM canoniques depuis NavesTopicalDictionary.csv."""
    if not naves_csv_path.exists():
        return {}, {}
    summaries: dict[str, str] = {}
    naves_verses: dict[str, list[int]] = {}
    with naves_csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            subj = (row.get("subject") or "").strip()
            entry = (row.get("entry") or "").strip()
            if not subj or not entry:
                continue
            key = re.sub(r"[^a-z0-9]+", "-", subj.lower()).strip("-")
            if not key:
                continue
            lines = [ln.strip("- ").strip() for ln in entry.splitlines() if ln.strip()]
            compact = " · ".join(lines[:5])
            compact = _NAVE_LINE_RE.sub(" ", compact)
            if len(compact) > 380:
                compact = compact[:377].rstrip() + "..."
            summaries[key] = compact
            if verse_index is not None:
                vids = _extract_nave_entry_verses(entry, verse_index)
                if vids:
                    naves_verses[key] = vids
    return summaries, naves_verses


def parse_naves_summaries(naves_csv_path: Path) -> dict[str, str]:
    """Extrait un résumé structuré depuis NavesTopicalDictionary.csv indexé par sujet normalisé."""
    summaries, _ = parse_naves_dictionary(naves_csv_path, verse_index=None)
    return summaries


def parse_topical_bible(
    topical_csv_path: Path,
    verse_index: VerseIndex,
    naves_summaries: dict[str, str] | None = None,
    naves_verses: dict[str, list[int]] | None = None,
    excluded_keys: Iterable[str] | None = None,
) -> tuple[list[ParsedTopic], dict[str, int]]:
    """Parse topical-bible.csv et Nave, filtre les plages démesurées et convertit en verse_id."""
    topics_by_key: dict[str, ParsedTopic] = {}
    ordered_topics: list[ParsedTopic] = []
    excluded = set(NOISY_TOPIC_KEYS)
    if excluded_keys:
        excluded.update(k.strip().lower() for k in excluded_keys if k)

    stats = {
        "csv_rows": 0,
        "unresolved_osis": 0,
        "skipped_mega_ranges": 0,
        "skipped_excluded": 0,
        "expanded_links": 0,
        "nave_merged_links": 0,
        "nave_added_topics": 0,
    }
    naves = naves_summaries or {}

    with topical_csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            stats["csv_rows"] += 1
            topic_en = (row.get("topic") or "").strip()
            topic_key = (row.get("topic_key") or "").strip().lower()
            osis = (row.get("osis") or "").strip()
            raw_score = (row.get("openbible_score") or "").strip()
            if not topic_key or not osis:
                continue
            if topic_key in excluded:
                stats["skipped_excluded"] += 1
                continue

            try:
                weight = max(1, int(float(raw_score))) if raw_score else 1
            except ValueError:
                weight = 1

            vids: list[int] = []
            seen_row: set[int] = set()
            had_mega = False
            for raw_part in osis.split(","):
                part = raw_part.strip()
                if not part:
                    continue
                part_vids = verse_index.expand_osis_spec(part)
                if len(part_vids) > MAX_SPAN_VERSES:
                    had_mega = True
                    continue
                for vid in part_vids:
                    if vid not in seen_row:
                        seen_row.add(vid)
                        vids.append(vid)

            if not vids:
                if had_mega:
                    stats["skipped_mega_ranges"] += 1
                else:
                    stats["unresolved_osis"] += 1
                continue

            topic = topics_by_key.get(topic_key)
            if topic is None:
                topic = ParsedTopic(
                    topic_id=len(ordered_topics) + 1,
                    topic_key=topic_key,
                    topic_en=topic_en or topic_key.replace("-", " ").title(),
                    verse_weights={},
                    nave_summary=naves.get(topic_key, ""),
                )
                topics_by_key[topic_key] = topic
                ordered_topics.append(topic)

            for vid in vids:
                prev = topic.verse_weights.get(vid, 0)
                if weight > prev:
                    topic.verse_weights[vid] = weight
                stats["expanded_links"] += 1

    if naves_verses:
        for nkey, nvids in naves_verses.items():
            if not nkey or nkey in excluded:
                continue
            topic = topics_by_key.get(nkey)
            if topic is None:
                if len(nvids) < 8:
                    continue
                topic = ParsedTopic(
                    topic_id=len(ordered_topics) + 1,
                    topic_key=nkey,
                    topic_en=nkey.replace("-", " ").title(),
                    verse_weights={},
                    nave_summary=naves.get(nkey, ""),
                )
                topics_by_key[nkey] = topic
                ordered_topics.append(topic)
                stats["nave_added_topics"] += 1
            for vid in nvids:
                prev = topic.verse_weights.get(vid, 0)
                if 6 > prev:
                    topic.verse_weights[vid] = 6
                stats["nave_merged_links"] += 1

    return ordered_topics, stats
