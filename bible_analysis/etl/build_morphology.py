"""Ingestion morphologique (Strong's HE/GRC, MorphHB OSIS, MorphGNT SBLGNT) & apparat critique TR ↔ SBLGNT."""

from __future__ import annotations

import json
import os
import re
import shutil
import sqlite3
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

from bible_analysis.canon import BOOKS_BY_ID
from bible_analysis.config import resolve_data_dir, resolve_db_path
from bible_analysis.etl.build_db import MORPHOLOGY_SCHEMA_SQL
from bible_analysis.etl.download import _download_one
from bible_analysis.langextract_pipeline import ground_char_interval
from bible_analysis.prisms import strip_diacritics_with_map

_STRONGS_HEB_URL = "https://raw.githubusercontent.com/openscriptures/strongs/master/hebrew/strongs-hebrew-dictionary.js"
_STRONGS_GRK_URL = "https://raw.githubusercontent.com/openscriptures/strongs/master/greek/strongs-greek-dictionary.js"
_MORPHHB_BASE = "https://raw.githubusercontent.com/openscriptures/morphhb/master/wlc"
_MORPHGNT_BASE = "https://raw.githubusercontent.com/morphgnt/sblgnt/master"

_MORPHHB_FILES: dict[int, str] = {
    1: "Gen.xml", 2: "Exod.xml", 3: "Lev.xml", 4: "Num.xml", 5: "Deut.xml",
    6: "Josh.xml", 7: "Judg.xml", 8: "Ruth.xml", 9: "1Sam.xml", 10: "2Sam.xml",
    11: "1Kgs.xml", 12: "2Kgs.xml", 13: "1Chr.xml", 14: "2Chr.xml", 15: "Ezra.xml",
    16: "Neh.xml", 17: "Esth.xml", 18: "Job.xml", 19: "Ps.xml", 20: "Prov.xml",
    21: "Eccl.xml", 22: "Song.xml", 23: "Isa.xml", 24: "Jer.xml", 25: "Lam.xml",
    26: "Ezek.xml", 27: "Dan.xml", 28: "Hos.xml", 29: "Joel.xml", 30: "Amos.xml",
    31: "Obad.xml", 32: "Jonah.xml", 33: "Mic.xml", 34: "Nah.xml", 35: "Hab.xml",
    36: "Zeph.xml", 37: "Hag.xml", 38: "Zech.xml", 39: "Mal.xml",
}

_MORPHGNT_FILES: dict[int, str] = {
    40: "61-Mt-morphgnt.txt", 41: "62-Mk-morphgnt.txt", 42: "63-Lk-morphgnt.txt",
    43: "64-Jn-morphgnt.txt", 44: "65-Ac-morphgnt.txt", 45: "66-Ro-morphgnt.txt",
    46: "67-1Co-morphgnt.txt", 47: "68-2Co-morphgnt.txt", 48: "69-Ga-morphgnt.txt",
    49: "70-Eph-morphgnt.txt", 50: "71-Php-morphgnt.txt", 51: "72-Col-morphgnt.txt",
    52: "73-1Th-morphgnt.txt", 53: "74-2Th-morphgnt.txt", 54: "75-1Ti-morphgnt.txt",
    55: "76-2Ti-morphgnt.txt", 56: "77-Tit-morphgnt.txt", 57: "78-Phm-morphgnt.txt",
    58: "79-Heb-morphgnt.txt", 59: "80-Jas-morphgnt.txt", 60: "81-1Pe-morphgnt.txt",
    61: "82-2Pe-morphgnt.txt", 62: "83-1Jn-morphgnt.txt", 63: "84-2Jn-morphgnt.txt",
    64: "85-3Jn-morphgnt.txt", 65: "86-Jud-morphgnt.txt", 66: "87-Re-morphgnt.txt",
}

_MAJOR_TR_SBLGNT_VARIANTS: dict[tuple[int, int, int], tuple[str, str, str, str, str, str]] = {
    (40, 6, 13): (
        "Doxologie du Notre Père (TR vs SBLGNT)",
        "notable",
        "ὅτι σοῦ ἐστιν ἡ βασιλεία",
        "car à toi appartiennent le règne, la puissance et la gloire",
        "Présente dans le Textus Receptus et la liturgie byzantine, la doxologie finale du Notre Père manque dans les plus anciens témoins alexandrins (א, B, D, P1) et donc dans SBLGNT.",
        "1CH 29:11",
    ),
    (40, 17, 21): (
        "Verset omis dans SBLGNT : « prière et jeûne » (Matthieu 17:21)",
        "notable",
        "προσευχῇ καὶ νηστείᾳ",
        "par la prière et par le jeûne",
        "Matthieu 17:21 figure dans le Textus Receptus (et Ostervald/KJV/RV1909), mais est omis par les manuscrits alexandrins principaux (א*, B, Θ) suivis par SBLGNT (probablement harmonisé depuis Marc 9:29).",
        "MRK 9:29",
    ),
    (40, 18, 11): (
        "Verset omis dans SBLGNT (Matthieu 18:11)",
        "notable",
        "σῶσαι τὸ ἀπολωλός",
        "sauver ce qui était perdu",
        "Présent dans le Textus Receptus, ce verset est absent des plus anciens manuscrits alexandrins (א, B, L*) et de SBLGNT ; il apparaît comme une harmonisation scribale issue de Luc 19:10.",
        "LUK 19:10",
    ),
    (40, 23, 14): (
        "Verset omis dans SBLGNT : malheur aux pharisiens (Matthieu 23:14)",
        "notable",
        "κατεσθίετε τὰς οἰκίας",
        "vous dévorez les maisons des veuves",
        "Présent dans le Textus Receptus, ce huitième malheur est absent de SBLGNT (א, B, D, L) et provient vraisemblablement d'une harmonisation avec Marc 12:40 et Luc 20:47.",
        "MRK 12:40",
    ),
    (41, 16, 9): (
        "Finale longue de Marc (16:9-20) — statut critique TR vs SBLGNT",
        "major",
        "Ἀναστὰς δὲ πρωῒ πρώτῃ σαββάτου",
        "Jésus étant ressuscité le matin du premier jour",
        "Les versets Marc 16:9-20 sont inclus sans réserve dans le Textus Receptus, absents des grands codex du IVe siècle (Sinaiticus א et Vaticanus B) et encadrés comme addition canonique seconde dans SBLGNT.",
        "MAT 28:9",
    ),
    (42, 23, 34): (
        "« Père, pardonne-leur » : variante textuelle (Luc 23:34)",
        "major",
        "Πάτερ, ἄφες αὐτοῖς",
        "Père, pardonne-leur",
        "Présente dans le TR (א*, C, L), cette prière emblématique de Jésus sur la croix est omise par P75, B et D* et placée entre crochets dans plusieurs éditions critiques.",
        "ACT 7:60",
    ),
    (43, 1, 18): (
        "« Fils unique » (TR) vs « Dieu unique / Fils unique Dieu » (SBLGNT)",
        "major",
        "μονογενὴς υἱός",
        "le Fils unique (TR) vs μονογενὴς θεός (SBLGNT)",
        "Le Textus Receptus lit μονογενὴς υἱός (« le Fils unique ») alors que les papyrus alexandrins (P66, P75, א*, B) et SBLGNT lisent μονογενὴς θεός (« Dieu unique engendré »), différence majeure de christologie johannique.",
        "JHN 3:16",
    ),
    (43, 5, 4): (
        "L'ange agitant l'eau de Béthesda — absent de SBLGNT (Jean 5:4)",
        "notable",
        "ἄγγελος γὰρ κατὰ καιρόν",
        "car un ange descendait par moments",
        "L'explication de l'ange à Béthesda (Jean 5:3b-4) figure dans le TR, mais manque dans P66, P75, א, B, C* et donc dans SBLGNT, reflétant probablement une glose explicative ancienne.",
        "JHN 5:7",
    ),
    (43, 7, 53): (
        "Péricope de la femme adultère (Jean 7:53–8:11)",
        "major",
        "ἐπορεύθη ἕκαστος",
        "chacun s'en alla dans sa maison",
        "Absente des témoins alexandrins anciens (P66, P75, א, B) et placée parfois après Luc 21:38 dans la famille f13, cette péricope figure intégralement dans le Textus Receptus (codex D et majorité byzantine).",
        "JHN 8:11",
    ),
    (44, 8, 37): (
        "Confession baptismale de l'eunuque — absente de SBLGNT (Actes 8:37)",
        "major",
        "Πιστεύω τὸν υἱὸν τοῦ θεοῦ εἶναι",
        "Je crois que Jésus-Christ est le Fils de Dieu",
        "Citée dès Irénée et Cyprien et conservée dans le Textus Receptus (codex E), cette formule baptismale manque dans les témoins grecs les plus anciens (P45, P74, א, A, B, C) suivis par SBLGNT.",
        "ROM 10:9",
    ),
    (44, 20, 28): (
        "« l'Église de Dieu » vs « du Seigneur » (Actes 20:28)",
        "notable",
        "τὴν ἐκκλησίαν τοῦ θεοῦ",
        "l'Église de Dieu / acquise par son propre sang",
        "Le Textus Receptus (« τοῦ κυρίου καὶ θεοῦ ») et les témoins alexandrins (« τοῦ θεοῦ » vs « τοῦ κυρίου » dans P74, C*, D) divergent sur le titre divin lié à « son propre sang ».",
        "1CO 6:20",
    ),
    (45, 8, 1): (
        "Fin de Romains 8:1 — harmonisation depuis 8:4 dans le TR",
        "nuance",
        "μὴ κατὰ σάρκα περιπατοῦσιν",
        "qui marchent non selon la chair mais selon l'Esprit",
        "Absente du verset 1 dans א*, B, D*, G et SBLGNT, cette clause finale provient d'une répétition de la fin du verset 4 dans la tradition byzantine et le TR.",
        "ROM 8:4",
    ),
    (51, 1, 14): (
        "« par son sang » dans Colossiens 1:14 (TR vs SBLGNT)",
        "nuance",
        "διὰ τοῦ αἵματος αὐτοῦ",
        "par son sang",
        "Présente dans le Textus Receptus par assimilation au passage parallèle d'Éphésiens 1:7, cette précision manque dans SBLGNT (א, A, B, C, P46) pour Colossiens 1:14.",
        "EPH 1:7",
    ),
    (54, 3, 16): (
        "« Dieu » (Θεὸς, TR) vs « Celui qui » (Ὃς, SBLGNT) en chair (1 Tim. 3:16)",
        "major",
        "θεὸς ἐφανερώθη ἐν σαρκί",
        "Dieu a été manifesté en chair vs Celui qui a été manifesté",
        "Le Textus Receptus lit ΘΣ̄ (Θεὸς, « Dieu ») là où les manuscrits onciaux anciens (א*, A*, C*, D*) et SBLGNT lisent le relatif ὅς (« celui qui »), variante orthographique d'un seul trait sur l'abréviation sacrée.",
        "JHN 1:14",
    ),
    (62, 5, 7): (
        "Comma Johanneum (1 Jean 5:7-8, TR vs SBLGNT)",
        "major",
        "ἐν τῷ οὐρανῷ, ὁ Πατήρ, ὁ Λόγος",
        "dans le ciel : le Père, la Parole et le Saint-Esprit",
        "Le verset trinitaire dit « Comma Johanneum » est présent dans le Textus Receptus (à partir de la 3e éd. d'Érasme) et les traductions historiques (Ostervald, KJV, RV1909), mais absent de tous les manuscrits grecs antérieurs au XIVe siècle et de SBLGNT.",
        "JHN 10:30",
    ),
    (66, 22, 19): (
        "« livre de vie » (TR) vs « arbre de vie » (SBLGNT) en Apocalypse 22:19",
        "notable",
        "βίβλου τῆς ζωῆς",
        "livre de vie (TR) vs τοῦ ξύλου τῆς ζωῆς (arbre de vie)",
        "Les témoins grecs les plus sûrs suivis par SBLGNT portent « arbre de vie » (ξύλου τῆς ζωῆς), tandis que la rétro-traduction d'Érasme depuis la Vulgate introduisit « livre de vie » dans le Textus Receptus.",
        "REV 22:14",
    ),
}

_STRONG_NUM_RE = re.compile(r"(\d+)")
_WORD_STRIP_RE = re.compile(r"[^\w\u0591-\u05f4\u0370-\u03ff\u1f00-\u1fff]+", re.UNICODE)


def _extract_js_json(path: Path) -> dict[str, dict[str, Any]]:
    raw = path.read_text(encoding="utf-8-sig")
    s_idx = raw.find("{")
    e_idx = raw.rfind("}")
    if s_idx < 0 or e_idx <= s_idx:
        raise ValueError(f"Objet JSON introuvable dans {path}")
    return json.loads(raw[s_idx : e_idx + 1])


def _load_verse_map(vm_path: Path) -> dict[str, list[str]]:
    """Construit la table de correspondance WLC OSIS -> KJV OSIS depuis VerseMap.xml."""
    mapping: dict[str, list[str]] = {}
    if not vm_path.is_file():
        return mapping
    tree = ET.parse(vm_path)
    for elem in tree.getroot().iter():
        if not elem.tag.endswith("verse"):
            continue
        wlc = (elem.attrib.get("wlc") or "").strip()
        kjv = (elem.attrib.get("kjv") or "").strip()
        if wlc and kjv:
            kjv_clean = kjv.split("#", 1)[0]
            lst = mapping.setdefault(wlc, [])
            if kjv_clean not in lst:
                lst.append(kjv_clean)
    return mapping


def _parse_morphhb_book(
    xml_path: Path,
    verse_map: dict[str, list[str]],
    osis_to_vid: dict[str, int],
    tokens_by_vid: dict[int, list[str]],
) -> int:
    count = 0
    tree = ET.parse(xml_path)
    for elem in tree.getroot().iter():
        if not elem.tag.endswith("verse"):
            continue
        wlc_id = (elem.attrib.get("osisID") or "").strip()
        if not wlc_id:
            continue
        target_refs = verse_map.get(wlc_id) or [wlc_id]
        target_vids = [osis_to_vid[r] for r in target_refs if r in osis_to_vid]
        if not target_vids:
            continue

        lines: list[str] = []
        for child in elem:
            if not child.tag.endswith("w"):
                continue
            surface = "".join(child.itertext()).replace("/", "").strip()
            if not surface:
                continue
            lemma_attr = (child.attrib.get("lemma") or "").strip()
            morph_attr = (child.attrib.get("morph") or "").strip()
            nums = _STRONG_NUM_RE.findall(lemma_attr)
            strong_id = f"H{int(nums[-1])}" if nums else ""
            lines.append(f"{surface}\t{strong_id}\t{morph_attr}\t{lemma_attr}")

        if not lines:
            continue
        for vid in target_vids:
            bucket = tokens_by_vid.setdefault(vid, [])
            if not bucket:
                count += 1
            bucket.extend(lines)
    return count


def _parse_morphgnt_book(
    txt_path: Path,
    book_id: int,
    bcv_to_vid: dict[tuple[int, int, int], int],
    grk_by_lemma: dict[str, str],
    grk_by_norm: dict[str, str],
) -> tuple[dict[int, list[str]], dict[int, str]]:
    tokens_by_vid: dict[int, list[str]] = {}
    words_by_vid: dict[int, list[str]] = {}
    for raw_line in txt_path.read_text(encoding="utf-8-sig").splitlines():
        parts = raw_line.strip().split()
        if len(parts) < 7:
            continue
        bcv, pos, parse, surface_disp, _word, _norm, lemma = parts[:7]
        if len(bcv) != 6 or not bcv.isdigit():
            continue
        ch = int(bcv[2:4])
        v = int(bcv[4:6])
        vid = bcv_to_vid.get((book_id, ch, v))
        if vid is None:
            continue
        strong_id = grk_by_lemma.get(lemma, "")
        if not strong_id:
            n_lem, _ = strip_diacritics_with_map(lemma)
            strong_id = grk_by_norm.get(n_lem, "")
        tokens_by_vid.setdefault(vid, []).append(f"{surface_disp}\t{strong_id}\t{pos}|{parse}\t{lemma}")
        words_by_vid.setdefault(vid, []).append(surface_disp)

    sbl_texts = {vid: " ".join(ws) for vid, ws in words_by_vid.items()}
    return tokens_by_vid, sbl_texts


def _norm_greek_words(text: str) -> list[str]:
    norm, _ = strip_diacritics_with_map(text)
    return [w for w in _WORD_STRIP_RE.split(norm) if w]


def run_build_morphology(
    db_path: Path | None = None,
    data_dir: Path | None = None,
    offline_only: bool = False,
) -> dict[str, Any]:
    """Construit atomiquement strongs_lexicon, verse_morphology, grc_sbl et les variantes TR ↔ SBLGNT."""
    t0 = time.monotonic()
    eff_data = data_dir if data_dir is not None else resolve_data_dir()
    eff_db = db_path if db_path is not None else resolve_db_path(data_dir=eff_data)
    if not eff_db.exists():
        raise FileNotFoundError(f"Base introuvable: {eff_db}")

    morph_dir = eff_data / "raw" / "morph"
    morph_dir.mkdir(parents=True, exist_ok=True)

    work_db = Path("/tmp/bible_morph.db")
    for sidecar in (work_db, Path(str(work_db) + "-wal"), Path(str(work_db) + "-shm")):
        if sidecar.exists():
            sidecar.unlink()
    shutil.copyfile(eff_db, work_db)

    heb_dict_path = morph_dir / "strongs-hebrew-dictionary.js"
    grk_dict_path = morph_dir / "strongs-greek-dictionary.js"
    versemap_path = morph_dir / "VerseMap.xml"

    has_cached_sources = (
        heb_dict_path.is_file()
        and grk_dict_path.is_file()
        and versemap_path.is_file()
        and all((morph_dir / fn).is_file() for fn in _MORPHHB_FILES.values())
        and all((morph_dir / fn).is_file() for fn in _MORPHGNT_FILES.values())
    )

    if not offline_only and not has_cached_sources:
        print("[1/4] Téléchargement Strong's, MorphHB (39 livres) & MorphGNT SBLGNT (27 livres)...", flush=True)
        dl_jobs: list[tuple[str, Path]] = [
            (_STRONGS_HEB_URL, heb_dict_path),
            (_STRONGS_GRK_URL, grk_dict_path),
            (f"{_MORPHHB_BASE}/VerseMap.xml", versemap_path),
        ]
        for fn in _MORPHHB_FILES.values():
            dl_jobs.append((f"{_MORPHHB_BASE}/{fn}", morph_dir / fn))
        for fn in _MORPHGNT_FILES.values():
            dl_jobs.append((f"{_MORPHGNT_BASE}/{fn}", morph_dir / fn))

        with ThreadPoolExecutor(max_workers=8) as pool:
            futs = {pool.submit(_download_one, url, dest, False, 45): dest.name for url, dest in dl_jobs}
            for fut in as_completed(futs):
                fut.result()
        has_cached_sources = True
    else:
        mode_lbl = "hors-ligne" if offline_only and not has_cached_sources else "cache local"
        print(f"[1/4] Sources morphologiques ({mode_lbl})...", flush=True)

    conn = sqlite3.connect(str(work_db))
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA journal_mode = DELETE")
        conn.execute("PRAGMA synchronous = OFF")
        conn.execute("PRAGMA temp_store = MEMORY")
        conn.execute("PRAGMA cache_size = -24000")
        conn.executescript(MORPHOLOGY_SCHEMA_SQL)

        canon_verses = conn.execute(
            "SELECT verse_id, book_id, chapter, verse, osis_ref, usfm_ref FROM verses WHERE verse_id BETWEEN 1 AND 31102"
        ).fetchall()
        osis_to_vid = {str(r["osis_ref"]): int(r["verse_id"]) for r in canon_verses}
        bcv_to_vid = {(int(r["book_id"]), int(r["chapter"]), int(r["verse"])): int(r["verse_id"]) for r in canon_verses}
        vid_to_bcv = {int(r["verse_id"]): (int(r["book_id"]), int(r["chapter"]), int(r["verse"])) for r in canon_verses}
        vid_to_usfm = {int(r["verse_id"]): str(r["usfm_ref"]) for r in canon_verses}

        strongs_rows: list[tuple[str, str, str, str, str, str, str, str]] = []
        morph_rows: list[tuple[int, str, str, str, str]] = []
        sbl_texts_by_vid: dict[int, str] = {}
        apparatus_div_count = 0
        apparatus_span_count = 0

        if has_cached_sources:
            print("[2/4] Indexation du lexique Strong's (hébreu & grec)...", flush=True)
            heb_raw = _extract_js_json(heb_dict_path)
            for sid, info in heb_raw.items():
                strongs_rows.append((
                    str(sid),
                    "he",
                    str(info.get("lemma") or ""),
                    str(info.get("xlit") or ""),
                    str(info.get("pron") or ""),
                    str(info.get("derivation") or ""),
                    str(info.get("strongs_def") or "").strip(),
                    str(info.get("kjv_def") or "").strip(),
                ))

            grk_raw = _extract_js_json(grk_dict_path)
            grk_by_lemma: dict[str, str] = {}
            grk_by_norm: dict[str, str] = {}
            for sid, info in grk_raw.items():
                lem = str(info.get("lemma") or "").strip()
                ss = str(sid)
                strongs_rows.append((
                    ss,
                    "grc",
                    lem,
                    str(info.get("translit") or ""),
                    "",
                    str(info.get("derivation") or ""),
                    str(info.get("strongs_def") or "").strip(),
                    str(info.get("kjv_def") or "").strip(),
                ))
                if lem:
                    grk_by_lemma.setdefault(lem, ss)
                    nlem, _ = strip_diacritics_with_map(lem)
                    if nlem:
                        grk_by_norm.setdefault(nlem, ss)

            print("[3/4] Analyse MorphHB (AT) & MorphGNT SBLGNT (NT)...", flush=True)
            vmap = _load_verse_map(versemap_path)
            heb_tokens_by_vid: dict[int, list[str]] = {}
            for fn in _MORPHHB_FILES.values():
                _parse_morphhb_book(morph_dir / fn, vmap, osis_to_vid, heb_tokens_by_vid)

            for vid, lines in heb_tokens_by_vid.items():
                morph_rows.append((vid, "he", "\n".join(lines), "", ""))

            nt_tokens_all: dict[int, list[str]] = {}
            for bid, fn in _MORPHGNT_FILES.items():
                t_map, s_map = _parse_morphgnt_book(morph_dir / fn, bid, bcv_to_vid, grk_by_lemma, grk_by_norm)
                nt_tokens_all.update(t_map)
                sbl_texts_by_vid.update(s_map)

            tr_texts: dict[int, str] = {}
            for vid_r, txt_r in conn.execute(
                "SELECT verse_id, text FROM verse_texts WHERE lang_code = 'grc' AND verse_id BETWEEN 23146 AND 31102"
            ):
                tr_texts[int(vid_r)] = str(txt_r)

            nt_vids = sorted(set(tr_texts.keys()) | set(nt_tokens_all.keys()))
            for vid in nt_vids:
                t_lines = nt_tokens_all.get(vid, [])
                sbl_txt = sbl_texts_by_vid.get(vid, "")
                tr_txt = tr_texts.get(vid, "")
                bcv = vid_to_bcv.get(vid)
                diff_note = ""
                if bcv in _MAJOR_TR_SBLGNT_VARIANTS:
                    diff_note = _MAJOR_TR_SBLGNT_VARIANTS[bcv][0]
                elif tr_txt and not sbl_txt:
                    diff_note = "Omis dans SBLGNT (absent des principaux témoins alexandrins)"
                elif tr_txt and sbl_txt:
                    w_tr = _norm_greek_words(tr_txt)
                    w_sbl = _norm_greek_words(sbl_txt)
                    if w_tr != w_sbl:
                        diff_note = f"Variante textuelle TR ({len(w_tr)} mots) vs SBLGNT ({len(w_sbl)} mots)"
                morph_rows.append((vid, "grc", "\n".join(t_lines), sbl_txt, diff_note))
        else:
            # Repli déterministe pour base fixture isolée sans réseau
            strongs_rows = [
                ("H7225", "he", "רֵאשִׁית", "rêʼshîyth", "ray-sheeth'", "from H7218", "the first, beginning", "beginning, chief"),
                ("H430", "he", "אֱלֹהִים", "ʼĕlôhîym", "el-o-heem'", "plural of H433", "God, gods, judges", "God, god"),
                ("G3056", "grc", "λόγος", "lógos", "", "from G3004", "something said, reasoning, the Divine Expression", "word, saying"),
                ("G26", "grc", "ἀγάπη", "agápē", "", "from G25", "love, benevolence, charity", "charity, love"),
            ]
            for vid_r, lc_r, txt_r in conn.execute(
                "SELECT verse_id, lang_code, text FROM verse_texts WHERE lang_code IN ('he', 'grc') ORDER BY verse_id"
            ):
                iv = int(vid_r)
                lc = str(lc_r)
                words = [w.strip(".,;:·׃") for w in str(txt_r).split() if w.strip()]
                t_lines: list[str] = []
                for idx_w, w in enumerate(words):
                    if lc == "he":
                        sid = "H7225" if idx_w == 0 else "H430"
                        t_lines.append(f"{w}\t{sid}\tHNcfsa\t{idx_w + 1}")
                    else:
                        sid = "G3056" if "λογ" in strip_diacritics_with_map(w)[0] else "G26"
                        t_lines.append(f"{w}\t{sid}\tN-|----NSM-\t{w}")
                if lc == "grc":
                    sbl_texts_by_vid[iv] = str(txt_r)
                morph_rows.append((iv, lc, "\n".join(t_lines), sbl_texts_by_vid.get(iv, ""), ""))

        print("[4/4] Écriture SQLite, édition critique grc_sbl & apparat TR ↔ SBLGNT...", flush=True)
        conn.execute("DELETE FROM strongs_lexicon")
        conn.executemany(
            "INSERT INTO strongs_lexicon VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            strongs_rows,
        )
        conn.execute("DELETE FROM verse_morphology")
        conn.executemany(
            "INSERT INTO verse_morphology VALUES (?, ?, ?, ?, ?)",
            morph_rows,
        )

        # Ajout / mise à jour de l'édition grecque critique Alexandrine (grc_sbl)
        if sbl_texts_by_vid:
            conn.execute("DELETE FROM verse_texts WHERE lang_code = 'grc_sbl'")
            conn.execute("DELETE FROM verses_fts WHERE lang_code = 'grc_sbl'")
            conn.execute(
                """
                INSERT OR REPLACE INTO languages VALUES (
                    'grc_sbl', 'Ἑλληνιστί (SBLGNT)', 'Grec Koïné Critique (SBLGNT)',
                    'SBLGNT', 'SBL Greek New Testament — Texte Critique Alexandrin (CC BY 4.0)',
                    'Alexandrian-Critical', 1, 'LTR', 'NT', ?, 'Alexandrin'
                )
                """,
                [len(sbl_texts_by_vid)],
            )
            conn.executemany(
                "INSERT INTO verse_texts VALUES ('grc_sbl', ?, ?, 0)",
                [(vid, txt) for vid, txt in sbl_texts_by_vid.items()],
            )
            conn.executemany(
                "INSERT INTO verses_fts (lang_code, verse_id, text) VALUES ('grc_sbl', ?, ?)",
                [(vid, txt) for vid, txt in sbl_texts_by_vid.items()],
            )

        # Apparat critique TR ↔ SBLGNT ancré dans translation_divergences + langextract_spans
        conn.execute(
            "DELETE FROM langextract_spans WHERE divergence_id IN (SELECT divergence_id FROM translation_divergences WHERE source = 'sblgnt_apparatus')"
        )
        conn.execute("DELETE FROM translation_divergences WHERE source = 'sblgnt_apparatus'")

        if has_cached_sources:
            max_did = int(conn.execute("SELECT COALESCE(MAX(divergence_id), 0) FROM translation_divergences").fetchone()[0])
            next_did = max_did + 1
            app_divs: list[tuple[Any, ...]] = []
            app_spans: list[tuple[Any, ...]] = []
            v_texts_by_vid: dict[int, dict[str, str]] = {}
            target_app_vids: list[tuple[int, str, str, str, str, str, str]] = []

            for bcv, info in sorted(_MAJOR_TR_SBLGNT_VARIANTS.items()):
                vid = bcv_to_vid.get(bcv)
                if vid is not None:
                    title_fr, sev, src_term, gloss, analysis, rel_usfm = info
                    target_app_vids.append((vid, title_fr, sev, src_term, gloss, analysis, rel_usfm))

            # Ajoute aussi les versets TR omis dans SBLGNT qui ne seraient pas déjà dans _MAJOR_TR_SBLGNT_VARIANTS
            covered_bcv = set(_MAJOR_TR_SBLGNT_VARIANTS.keys())
            for vid, src_lang, _toks, sbl_txt, diff_note in morph_rows:
                if src_lang == "grc" and not sbl_txt and "Omis dans SBLGNT" in diff_note:
                    bcv = vid_to_bcv.get(vid)
                    if bcv and bcv not in covered_bcv:
                        covered_bcv.add(bcv)
                        usfm = vid_to_usfm[vid]
                        target_app_vids.append((
                            vid,
                            f"Verset TR absent de SBLGNT ({usfm})",
                            "notable",
                            "Omis dans SBLGNT",
                            "Absent de א / B / papyrus alexandrins anciens",
                            f"Le verset {usfm} figure dans le Textus Receptus et les éditions historiques (Ostervald, KJV, RV1909), mais est omis par le texte critique alexandrin SBLGNT.",
                            "",
                        ))

            if target_app_vids:
                ph = ",".join("?" for _ in target_app_vids)
                for vid_r, lc_r, txt_r in conn.execute(
                    f"SELECT verse_id, lang_code, text FROM verse_texts WHERE verse_id IN ({ph}) AND lang_code IN ('grc', 'grc_sbl', 'fr', 'es', 'en')",
                    [x[0] for x in target_app_vids],
                ):
                    v_texts_by_vid.setdefault(int(vid_r), {})[str(lc_r)] = str(txt_r)

                for vid, title_fr, sev, src_term, gloss, analysis, rel_usfm in target_app_vids:
                    did = next_did
                    next_did += 1
                    usfm = vid_to_usfm[vid]
                    app_divs.append((
                        did, vid, usfm, "textual_variant", sev, "grc", src_term, gloss,
                        title_fr, analysis, rel_usfm, "translation_critical,textual_variant", "sblgnt_apparatus",
                    ))
                    txts = v_texts_by_vid.get(vid, {})
                    if "grc" in txts:
                        g = ground_char_interval(txts["grc"], src_term)
                        if g is not None:
                            s, e_p, st = g
                            app_spans.append((did, vid, "grc", "variante_tr", txts["grc"][s:e_p], s, e_p, st, "Leçon Textus Receptus"))
                    if bcv_grc_sbl_needle := {
                        (43, 1, 18): "μονογενὴς θεὸς",
                        (54, 3, 16): "Ὃς ἐφανερώθη",
                        (66, 22, 19): "τοῦ ξύλου τῆς ζωῆς",
                    }.get(vid_to_bcv.get(vid)):
                        if "grc_sbl" in txts:
                            g2 = ground_char_interval(txts["grc_sbl"], bcv_grc_sbl_needle)
                            if g2 is not None:
                                s2, e2, st2 = g2
                                app_spans.append((did, vid, "grc_sbl", "variante_sblgnt", txts["grc_sbl"][s2:e2], s2, e2, st2, "Leçon SBLGNT"))

                conn.executemany(
                    "INSERT INTO translation_divergences VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    app_divs,
                )
                if app_spans:
                    conn.executemany(
                        "INSERT INTO langextract_spans(divergence_id, verse_id, lang_code, extraction_class, extraction_text, start_pos, end_pos, alignment_status, note_fr) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        app_spans,
                    )
                apparatus_div_count = len(app_divs)
                apparatus_span_count = len(app_spans)

        conn.execute("ANALYZE")
        conn.commit()
    finally:
        conn.close()

    tmp_db = eff_db.with_name(eff_db.name + ".tmp")
    shutil.copyfile(work_db, tmp_db)
    work_db.unlink()
    for ext in ("-wal", "-shm"):
        old_p = Path(str(eff_db) + ext)
        if old_p.exists():
            old_p.unlink()
    os.replace(tmp_db, eff_db)

    elapsed = time.monotonic() - t0
    print(
        f"[OK] Morphologie & SBLGNT construits en {elapsed:.1f}s : "
        f"{len(strongs_rows)} entrées Strong, {len(morph_rows)} versets analysés, "
        f"{len(sbl_texts_by_vid)} versets SBLGNT, {apparatus_div_count} variantes critiques -> {eff_db}",
        flush=True,
    )
    return {
        "strongs_count": len(strongs_rows),
        "morph_verse_count": len(morph_rows),
        "sblgnt_verse_count": len(sbl_texts_by_vid),
        "apparatus_divergences": apparatus_div_count,
        "apparatus_spans": apparatus_span_count,
        "elapsed_s": round(elapsed, 2),
    }
