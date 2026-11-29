"""Ingestion et alignement strict des éditions MT-TR-66 sur les 31 102 verse_id canoniques."""

from __future__ import annotations

import json
import re
from pathlib import Path

from bible_analysis.canon import BOOKS_BY_ID, VerseIndex, resolve_book
from bible_analysis.config import EditionSpec

_WHITESPACE_RE = re.compile(r"\s+")


def _clean_verse_text(text: str) -> str:
    """Normalise les espaces et nettoie d'éventuelles balises parasites légères."""
    if not text:
        return ""
    cleaned = _WHITESPACE_RE.sub(" ", text).strip()
    return cleaned


def build_canonical_verse_index(kjv_json_path: Path) -> tuple[VerseIndex, list[tuple[int, int, int, int, str, str]]]:
    """Construit la table canonique exacte des 31 102 versets depuis KJV.json."""
    data = json.loads(kjv_json_path.read_text(encoding="utf-8-sig"))
    books = data.get("books", [])
    if len(books) != 66:
        raise ValueError(f"KJV.json doit contenir exactement 66 livres, trouvé {len(books)}")

    rows: list[tuple[int, int, int, int, str, str]] = []
    idx_input: list[tuple[int, int, int, int]] = []
    vid = 0
    for book_id, book_obj in enumerate(books, start=1):
        spec = BOOKS_BY_ID[book_id]
        for ch_obj in book_obj.get("chapters", []):
            ch_num = int(ch_obj["chapter"])
            for v_obj in ch_obj.get("verses", []):
                v_num = int(v_obj["verse"])
                vid += 1
                usfm_ref = f"{spec.usfm_code} {ch_num}:{v_num}"
                osis_ref = f"{spec.osis_code}.{ch_num}.{v_num}"
                rows.append((vid, book_id, ch_num, v_num, usfm_ref, osis_ref))
                idx_input.append((vid, book_id, ch_num, v_num))

    if len(rows) != 31102:
        raise ValueError(f"Attendu 31 102 versets canoniques dans KJV.json, trouvé {len(rows)}")
    return VerseIndex(idx_input), rows


def parse_scrollmapper_json(
    path: Path,
    verse_index: VerseIndex,
    scope: str = "ALL",
) -> dict[int, tuple[str, int]]:
    """Parse un JSON scrollmapper et l'aligne sur les verse_id canoniques."""
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    books = data.get("books", [])
    out: dict[int, tuple[str, int]] = {}

    for seq_idx, book_obj in enumerate(books, start=1):
        resolved = resolve_book(str(book_obj.get("name", "")))
        book_id = resolved.book_id if resolved is not None else seq_idx
        if book_id < 1 or book_id > 66:
            continue
        if scope == "OT" and book_id > 39:
            continue
        if scope == "NT" and book_id < 40:
            continue
        for ch_obj in book_obj.get("chapters", []):
            ch_num = int(ch_obj["chapter"])
            for v_obj in ch_obj.get("verses", []):
                v_num = int(v_obj["verse"])
                vid = verse_index.bcv_to_vid.get((book_id, ch_num, v_num))
                if vid is None:
                    continue
                txt = _clean_verse_text(str(v_obj.get("text", "")))
                if txt:
                    out[vid] = (txt, 0)
    return out


def parse_getbible_json(
    path: Path,
    verse_index: VerseIndex,
    scope: str = "ALL",
) -> dict[int, tuple[str, int]]:
    """Parse un JSON getbible v2 et l'aligne sur les verse_id canoniques."""
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    out: dict[int, tuple[str, int]] = {}

    for book_obj in data.get("books", []):
        book_id = int(book_obj["nr"])
        if book_id < 1 or book_id > 66:
            continue
        if scope == "OT" and book_id > 39:
            continue
        if scope == "NT" and book_id < 40:
            continue
        for ch_obj in book_obj.get("chapters", []):
            ch_num = int(ch_obj["chapter"])
            for v_obj in ch_obj.get("verses", []):
                v_num = int(v_obj["verse"])
                vid = verse_index.bcv_to_vid.get((book_id, ch_num, v_num))
                if vid is None:
                    continue
                txt = _clean_verse_text(str(v_obj.get("text", "")))
                if txt:
                    out[vid] = (txt, 0)
    return out


def parse_ebible_txt(
    path: Path,
    vref_lines: list[str],
    verse_index: VerseIndex,
    scope: str = "ALL",
) -> dict[int, tuple[str, int]]:
    """Parse un fichier ligne-aligné BibleNLP/ebible en utilisant impérativement vref.txt."""
    corpus_lines = path.read_text(encoding="utf-8-sig").splitlines()
    if len(corpus_lines) < len(vref_lines):
        raise ValueError(
            f"{path.name} contient {len(corpus_lines)} lignes, inférieur à vref.txt ({len(vref_lines)})"
        )

    out: dict[int, tuple[str, int]] = {}
    last_in_chapter: dict[tuple[int, int], str] = {}

    for ref_raw, txt_raw in zip(vref_lines, corpus_lines):
        ref = ref_raw.strip()
        vid = verse_index.usfm_to_vid.get(ref)
        if vid is None:
            continue
        book_id, chapter, _ = verse_index.vid_to_bcv[vid]
        if scope == "OT" and book_id > 39:
            continue
        if scope == "NT" and book_id < 40:
            continue

        txt = _clean_verse_text(txt_raw)
        if not txt:
            continue
        if txt == "<range>":
            prev = last_in_chapter.get((book_id, chapter))
            if prev:
                out[vid] = (f"↳ {prev}", 1)
            continue

        out[vid] = (txt, 0)
        last_in_chapter[(book_id, chapter)] = txt

    return out


def parse_edition(
    spec: EditionSpec,
    file_path: Path,
    vref_lines: list[str],
    verse_index: VerseIndex,
) -> dict[int, tuple[str, int]]:
    """Dispatche le parseur adapté selon le format source de l'édition."""
    if spec.source_kind == "scrollmapper_json":
        return parse_scrollmapper_json(file_path, verse_index, scope=spec.scope)
    if spec.source_kind == "getbible_json":
        return parse_getbible_json(file_path, verse_index, scope=spec.scope)
    if spec.source_kind == "ebible_txt":
        return parse_ebible_txt(file_path, vref_lines, verse_index, scope=spec.scope)
    raise ValueError(f"Format source inconnu: {spec.source_kind}")
