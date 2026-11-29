"""Ingestion de l'index topique (OpenBible / ChristianPure) et de Nave's Topical Dictionary."""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from pathlib import Path

from bible_analysis.canon import VerseIndex


@dataclass
class ParsedTopic:
    """Représentation intermédiaire d'un sujet topique et de ses ancrages versets."""

    topic_id: int
    topic_key: str
    topic_en: str
    verse_weights: dict[int, int]
    nave_summary: str = ""


_NAVE_LINE_RE = re.compile(r"\s+")


def parse_naves_summaries(naves_csv_path: Path) -> dict[str, str]:
    """Extrait un résumé structuré depuis NavesTopicalDictionary.csv indexé par sujet normalisé."""
    if not naves_csv_path.exists():
        return {}
    summaries: dict[str, str] = {}
    with naves_csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            subj = (row.get("subject") or "").strip()
            entry = (row.get("entry") or "").strip()
            if not subj or not entry:
                continue
            key = re.sub(r"[^a-z0-9]+", "-", subj.lower()).strip("-")
            lines = [ln.strip("- ").strip() for ln in entry.splitlines() if ln.strip()]
            compact = " · ".join(lines[:5])
            compact = _NAVE_LINE_RE.sub(" ", compact)
            if len(compact) > 380:
                compact = compact[:377].rstrip() + "..."
            summaries[key] = compact
    return summaries


def parse_topical_bible(
    topical_csv_path: Path,
    verse_index: VerseIndex,
    naves_summaries: dict[str, str] | None = None,
) -> tuple[list[ParsedTopic], dict[str, int]]:
    """Parse topical-bible.csv et convertit toutes les références OSIS en verse_id."""
    topics_by_key: dict[str, ParsedTopic] = {}
    ordered_topics: list[ParsedTopic] = []
    stats = {
        "csv_rows": 0,
        "unresolved_osis": 0,
        "expanded_links": 0,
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

            try:
                weight = max(1, int(float(raw_score))) if raw_score else 1
            except ValueError:
                weight = 1

            vids = verse_index.expand_osis_spec(osis)
            if not vids:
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

    return ordered_topics, stats
