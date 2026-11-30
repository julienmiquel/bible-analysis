"""Scanner philologique déterministe + fusion des fiches langextract de bible-philology-extractor."""

from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path
from typing import Any

from bible_analysis.langextract_pipeline import (
    build_annotated_documents_and_spans,
    export_langextract_artifacts,
)
from bible_analysis.prisms import map_norm_span_to_orig, strip_diacritics_with_map

_RE_FLAGS = re.UNICODE


def _find_exact_norm_span(text: str, pattern: re.Pattern[str]) -> str | None:
    """Retourne le segment exact du texte source correspondant au premier match normalisé."""
    if not text:
        return None
    norm, pos_map = strip_diacritics_with_map(text)
    if not norm or not pos_map:
        return None
    m = pattern.search(norm)
    if not m or m.start() >= m.end():
        return None
    s, e = map_norm_span_to_orig(text, pos_map, m.start(), m.end())
    return text[s:e]


def merge_agent_philology_outputs(
    scratch_dir: Path,
    dest_json: Path,
) -> list[dict[str, Any]]:
    """Valide et fusionne out_phil_1..4.json dans agent_philology_divergences.json."""
    merged: list[dict[str, Any]] = []
    seen_refs: set[str] = set()
    for idx in range(1, 5):
        in_p = scratch_dir / f"in_phil_{idx}.json"
        out_p = scratch_dir / f"out_phil_{idx}.json"
        if not out_p.exists():
            raise FileNotFoundError(f"Sortie sous-agent manquante: {out_p}")
        in_data = json.loads(in_p.read_text(encoding="utf-8"))
        out_data = json.loads(out_p.read_text(encoding="utf-8"))
        in_map = {str(item["usfm_ref"]): item for item in in_data}
        for rec in out_data:
            ref = str(rec.get("usfm_ref") or "").strip()
            if not ref or ref in seen_refs or ref not in in_map:
                continue
            seen_refs.add(ref)
            merged.append({
                "verse_id": int(in_map[ref]["verse_id"]),
                "usfm_ref": ref,
                "category": str(rec.get("category") or "semantic_shift").strip(),
                "severity": str(rec.get("severity") or "notable").strip(),
                "source_lang": str(rec.get("source_lang") or "grc").strip(),
                "source_term": str(rec.get("source_term") or "").strip(),
                "source_gloss": str(rec.get("source_gloss") or "").strip(),
                "title_fr": str(rec.get("title_fr") or ref).strip(),
                "analysis_fr": str(rec.get("analysis_fr") or "").strip(),
                "related_usfm": str(rec.get("related_usfm") or in_map[ref].get("related_usfm") or "").strip(),
                "prism_tags": list(rec.get("prism_tags") or ["translation_critical"]),
                "source": "agent_curator",
                "extractions": list(rec.get("extractions") or []),
            })
    dest_json.parent.mkdir(parents=True, exist_ok=True)
    dest_json.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")
    return merged


def scan_corpus_divergences(
    conn: sqlite3.Connection,
    already_covered_vids: set[int],
) -> tuple[list[dict[str, Any]], dict[int, dict[str, str]]]:
    """Détecte automatiquement des occurrences systématiques de divergences dans toute la Bible."""
    vrows = conn.execute("SELECT verse_id, usfm_ref FROM verses ORDER BY verse_id ASC").fetchall()
    vid_to_ref = {int(r[0]): str(r[1]) for r in vrows}

    verse_texts: dict[int, dict[str, str]] = {}
    range_merged_vids: list[int] = []
    for lc, vid, txt, is_rng in conn.execute(
        "SELECT lang_code, verse_id, text, is_range_merged FROM verse_texts "
        "WHERE lang_code IN ('fr', 'es', 'el', 'grc', 'he', 'en')"
    ):
        ivid = int(vid)
        slc = str(lc)
        verse_texts.setdefault(ivid, {})[slc] = str(txt)
        if slc == "fr" and int(is_rng) == 1:
            range_merged_vids.append(ivid)

    pat_grc_hades = re.compile(r"\bαδ[ηοου]\w*", _RE_FLAGS)
    pat_grc_gehenna = re.compile(r"\bγεενν\w*", _RE_FLAGS)
    pat_grc_aion = re.compile(r"\bαιων\w*", _RE_FLAGS)
    pat_grc_kosmos = re.compile(r"\bκοσμ\w*", _RE_FLAGS)
    pat_grc_psyche = re.compile(r"\bψυχ\w*", _RE_FLAGS)
    pat_grc_metamel = re.compile(r"\bμεταμελ\w*", _RE_FLAGS)
    pat_grc_doulos = re.compile(r"\bδουλ(?:ο[ισυν]|ων)\b", _RE_FLAGS)
    pat_he_sheol = re.compile(r"\b[ומבלכהשת]?שאול[ה]?\b", _RE_FLAGS)

    pat_fr_hell = re.compile(r"\b(?:enfer\w*|sepulcre\w*|sejour des morts)\b", _RE_FLAGS)
    pat_es_hell = re.compile(r"\b(?:infierno\w*|seol|sepulcro\w*|hades)\b", _RE_FLAGS)
    pat_en_hell = re.compile(r"\b(?:hell|grave|hades|pit)\b", _RE_FLAGS)
    pat_fr_monde = re.compile(r"\bmonde\b", _RE_FLAGS)
    pat_es_mundo = re.compile(r"\bmundo\b", _RE_FLAGS)
    pat_fr_siecle = re.compile(r"\b(?:siecle\w*|eternel\w*|jamais|toujours)\b", _RE_FLAGS)
    pat_fr_vie = re.compile(r"\bvie\b", _RE_FLAGS)
    pat_fr_ame = re.compile(r"\bame\w*\b", _RE_FLAGS)
    pat_fr_serviteur = re.compile(r"\bserviteur\w*\b", _RE_FLAGS)
    pat_fr_esclave = re.compile(r"\besclave\w*\b", _RE_FLAGS)
    pat_es_siervo = re.compile(r"\bsiervo\w*\b", _RE_FLAGS)
    pat_fr_repent_regret = re.compile(r"\b(?:repent\w*|regrett\w*|remord\w*)\b", _RE_FLAGS)

    scanned: list[dict[str, Any]] = []
    seen = set(already_covered_vids)
    doulos_count = 0
    range_count = 0

    for vid in sorted(verse_texts):
        if vid in seen:
            continue
        texts = verse_texts[vid]
        ref = vid_to_ref.get(vid, "")
        grc = texts.get("grc", "")
        he = texts.get("he", "")
        fr = texts.get("fr", "")
        es = texts.get("es", "")
        en = texts.get("en", "")

        # 1. Hadès / Géhenne / Shéol
        if grc:
            g_hades = _find_exact_norm_span(grc, pat_grc_hades)
            g_geh = _find_exact_norm_span(grc, pat_grc_gehenna)
            if g_hades or g_geh:
                fr_h = _find_exact_norm_span(fr, pat_fr_hell)
                es_h = _find_exact_norm_span(es, pat_es_hell)
                en_h = _find_exact_norm_span(en, pat_en_hell)
                if fr_h or es_h:
                    exts = [{"lang_code": "grc", "extraction_class": "terme_source", "extraction_text": g_hades or g_geh or "", "note_fr": "Hadès (séjour des morts)" if g_hades else "Géhenne (vallée de Hinnom)"}]
                    if fr_h:
                        exts.append({"lang_code": "fr", "extraction_class": "aplatissement", "extraction_text": fr_h, "note_fr": "Rendu Ostervald FOB"})
                    if es_h:
                        exts.append({"lang_code": "es", "extraction_class": "aplatissement", "extraction_text": es_h, "note_fr": "Rendu Reina-Valera 1909"})
                    if en_h:
                        exts.append({"lang_code": "en", "extraction_class": "aplatissement", "extraction_text": en_h, "note_fr": "Rendu KJV"})
                    seen.add(vid)
                    scanned.append({
                        "verse_id": vid,
                        "usfm_ref": ref,
                        "category": "lexical_flattening",
                        "severity": "major",
                        "source_lang": "grc",
                        "source_term": "ᾅδης" if g_hades else "γέεννα",
                        "source_gloss": "Séjour des morts (Hadès)" if g_hades else "Vallée de Hinnom (Géhenne)",
                        "title_fr": f"Confusion Hadès / Géhenne / Enfer en {ref}",
                        "analysis_fr": "Les termes grecs distincts ᾅδης (séjour des morts) et γέεννα (lieu de jugement) tendent à être rendus indistinctement par enfer/infierno/hell ou sépulcre.",
                        "related_usfm": "REV 20:14" if g_hades else "MAT 5:22",
                        "prism_tags": ["translation_critical", "punishment_wrath"],
                        "source": "scanner_corpus",
                        "extractions": exts,
                    })
                    continue

        if he and not grc:
            h_sheol = _find_exact_norm_span(he, pat_he_sheol)
            fr_h = _find_exact_norm_span(fr, pat_fr_hell)
            es_h = _find_exact_norm_span(es, pat_es_hell)
            if h_sheol and (fr_h or es_h):
                exts = [{"lang_code": "he", "extraction_class": "terme_source", "extraction_text": h_sheol, "note_fr": "Shéol hébreu (שְׁאוֹל)"}]
                if fr_h:
                    exts.append({"lang_code": "fr", "extraction_class": "aplatissement", "extraction_text": fr_h, "note_fr": "Traduit par sépulcre/enfer/abîme en FOB"})
                if es_h:
                    exts.append({"lang_code": "es", "extraction_class": "aplatissement", "extraction_text": es_h, "note_fr": "Rendu Seol/sepulcro/infierno en RV1909"})
                seen.add(vid)
                scanned.append({
                    "verse_id": vid,
                    "usfm_ref": ref,
                    "category": "lexical_flattening",
                    "severity": "notable",
                    "source_lang": "he",
                    "source_term": "שְׁאוֹל",
                    "source_gloss": "Shéol (séjour des morts, non l'enfer tardif)",
                    "title_fr": f"Rendu variable du Shéol hébreu en {ref}",
                    "analysis_fr": "L'hébreu שְׁאוֹל désigne la demeure souterraine des morts dans l'AT, mais oscille en traduction entre sépulcre, abîme, fosse ou enfer/infierno selon le contexte.",
                    "related_usfm": "PSA 16:10",
                    "prism_tags": ["translation_critical", "punishment_wrath"],
                    "source": "scanner_corpus",
                    "extractions": exts,
                })
                continue

        # 2. αἰών rendu par monde/mundo sans κόσμος
        if grc and fr:
            g_aion = _find_exact_norm_span(grc, pat_grc_aion)
            has_kosmos = _find_exact_norm_span(grc, pat_grc_kosmos) is not None
            fr_monde = _find_exact_norm_span(fr, pat_fr_monde)
            has_siecle = _find_exact_norm_span(fr, pat_fr_siecle) is not None
            if g_aion and not has_kosmos and fr_monde and not has_siecle:
                exts = [
                    {"lang_code": "grc", "extraction_class": "terme_source", "extraction_text": g_aion, "note_fr": "Terme temporel αἰών (âge, ère, cycle)"},
                    {"lang_code": "fr", "extraction_class": "glissement", "extraction_text": fr_monde, "note_fr": "Traduit par le terme spatial 'monde'"},
                ]
                es_mundo = _find_exact_norm_span(es, pat_es_mundo)
                if es_mundo:
                    exts.append({"lang_code": "es", "extraction_class": "glissement", "extraction_text": es_mundo, "note_fr": "Traduit par 'mundo' au lieu de 'siglo'"})
                seen.add(vid)
                scanned.append({
                    "verse_id": vid,
                    "usfm_ref": ref,
                    "category": "semantic_shift",
                    "severity": "notable",
                    "source_lang": "grc",
                    "source_term": "αἰών",
                    "source_gloss": "Âge, ère, temps présent (non κόσμος)",
                    "title_fr": f"Glissement temporel → spatial (αἰών → monde) en {ref}",
                    "analysis_fr": "Le nom temporel grec αἰών (ère, âge, monde présent) est traduit par 'monde'/'mundo', effaçant la distinction d'avec κόσμος (ordre créé).",
                    "related_usfm": "EPH 2:2",
                    "prism_tags": ["translation_critical", "messianic_promise"],
                    "source": "scanner_corpus",
                    "extractions": exts,
                })
                continue

        # 3. ψυχή dédoublé (vie + âme dans un même verset)
        if grc and fr:
            g_ps = _find_exact_norm_span(grc, pat_grc_psyche)
            norm_g, _ = strip_diacritics_with_map(grc)
            if g_ps and len(pat_grc_psyche.findall(norm_g)) >= 2:
                fr_vie = _find_exact_norm_span(fr, pat_fr_vie)
                fr_ame = _find_exact_norm_span(fr, pat_fr_ame)
                if fr_vie and fr_ame:
                    seen.add(vid)
                    scanned.append({
                        "verse_id": vid,
                        "usfm_ref": ref,
                        "category": "lexical_flattening",
                        "severity": "notable",
                        "source_lang": "grc",
                        "source_term": "ψυχή",
                        "source_gloss": "Souffle vital / personne / âme (terme unique)",
                        "title_fr": f"Double rendu de ψυχή (vie vs âme) en {ref}",
                        "analysis_fr": "Le même nom grec ψυχή apparaît plusieurs fois dans ce verset mais bascule entre 'vie' et 'âme' en français, masquant l'unité du jeu de mots biblique.",
                        "related_usfm": "MAT 16:25",
                        "prism_tags": ["translation_critical", "grace_faith"],
                        "source": "scanner_corpus",
                        "extractions": [
                            {"lang_code": "grc", "extraction_class": "terme_source", "extraction_text": g_ps, "note_fr": "Terme grec ψυχή répété dans le verset"},
                            {"lang_code": "fr", "extraction_class": "glissement", "extraction_text": fr_vie, "note_fr": "Premier sens traduit 'vie'"},
                            {"lang_code": "fr", "extraction_class": "glissement", "extraction_text": fr_ame, "note_fr": "Autre occurrence traduite 'âme'"},
                        ],
                    })
                    continue

        # 4. μεταμέλομαι (regret) traduit par "repentir"
        if grc and fr:
            g_mm = _find_exact_norm_span(grc, pat_grc_metamel)
            fr_rep = _find_exact_norm_span(fr, pat_fr_repent_regret)
            if g_mm and fr_rep:
                seen.add(vid)
                scanned.append({
                    "verse_id": vid,
                    "usfm_ref": ref,
                    "category": "lexical_flattening",
                    "severity": "notable",
                    "source_lang": "grc",
                    "source_term": "μεταμέλομαι",
                    "source_gloss": "Regret affectif / remords (distinct de μετάνοια)",
                    "title_fr": f"Regret (μεταμέλομαι) confondu avec repentance en {ref}",
                    "analysis_fr": "Le verbe grec μεταμέλομαι (regret émotionnel, changement de sentiment) est souvent traduit par le même radical 'repentir' que μετανοέω (conversion).",
                    "related_usfm": "2CO 7:10",
                    "prism_tags": ["translation_critical", "love_mercy"],
                    "source": "scanner_corpus",
                    "extractions": [
                        {"lang_code": "grc", "extraction_class": "terme_source", "extraction_text": g_mm, "note_fr": "Verbe μεταμέλομαι (remords / regret)"},
                        {"lang_code": "fr", "extraction_class": "aplatissement", "extraction_text": fr_rep, "note_fr": "Rendu 'se repentir / regretter' en français"},
                    ],
                })
                continue

        # 5. δοῦλος adouci en serviteur/siervo (échantillon représentatif des épîtres/évangiles)
        if grc and fr and doulos_count < 16:
            g_dl = _find_exact_norm_span(grc, pat_grc_doulos)
            fr_sv = _find_exact_norm_span(fr, pat_fr_serviteur)
            if g_dl and fr_sv and not _find_exact_norm_span(fr, pat_fr_esclave):
                exts = [
                    {"lang_code": "grc", "extraction_class": "terme_source", "extraction_text": g_dl, "note_fr": "δοῦλος = esclave (statut juridique strict)"},
                    {"lang_code": "fr", "extraction_class": "semantic_shift", "extraction_text": fr_sv, "note_fr": "Atténué en 'serviteur' dans Ostervald FOB"},
                ]
                es_sv = _find_exact_norm_span(es, pat_es_siervo)
                if es_sv:
                    exts.append({"lang_code": "es", "extraction_class": "semantic_shift", "extraction_text": es_sv, "note_fr": "Atténué en 'siervo' dans RV1909"})
                seen.add(vid)
                doulos_count += 1
                scanned.append({
                    "verse_id": vid,
                    "usfm_ref": ref,
                    "category": "semantic_shift",
                    "severity": "nuance",
                    "source_lang": "grc",
                    "source_term": "δοῦλος",
                    "source_gloss": "Esclave, lié à un maître (atténué en serviteur)",
                    "title_fr": f"Atténuation de δοῦλος (esclave → serviteur) en {ref}",
                    "analysis_fr": "Le mot grec δοῦλος signifie littéralement 'esclave', distinct de διάκονος (serviteur/ministre), mais est adouci en 'serviteur'/'siervo'/'servant' dans les traductions classiques.",
                    "related_usfm": "1CO 7:21",
                    "prism_tags": ["translation_critical", "justice_oppressed"],
                    "source": "scanner_corpus",
                    "extractions": exts,
                })

    # 6. Fusions de versification (<range> dans Ostervald FOB vs autres éditions)
    for vid in range_merged_vids:
        if vid in seen or range_count >= 18:
            continue
        texts = verse_texts.get(vid, {})
        fr = texts.get("fr", "")
        if not fr.startswith("↳"):
            continue
        seen.add(vid)
        range_count += 1
        ref = vid_to_ref.get(vid, "")
        scanned.append({
            "verse_id": vid,
            "usfm_ref": ref,
            "category": "idiom_literalism",
            "severity": "nuance",
            "source_lang": "multi",
            "source_term": "<range>",
            "source_gloss": "Versets fusionnés dans l'édition Ostervald FOB",
            "title_fr": f"Découpage de versets fusionné (Ostervald) en {ref}",
            "analysis_fr": "L'édition française Ostervald (FOB) regroupe ce numéro de verset avec le précédent (<range> marqué '↳'), alors que les éditions espagnole, grecque et anglaise conservent une coupure distincte.",
            "related_usfm": "",
            "prism_tags": ["translation_critical"],
            "source": "scanner_corpus",
            "extractions": [
                {"lang_code": "fr", "extraction_class": "versification", "extraction_text": fr[:45], "note_fr": "Verset rattaché au précédent dans FOB"},
            ],
        })

    return scanned, verse_texts


def build_all_divergences(
    conn: sqlite3.Connection,
    agent_json_path: Path,
    jsonl_path: Path,
    html_path: Path,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, int]]:
    """Fusionne analyses curées + scanner corpus, valide les CharInterval et génère JSONL + HTML."""
    curated_records: list[dict[str, Any]] = []
    if agent_json_path.exists():
        curated_records = json.loads(agent_json_path.read_text(encoding="utf-8"))

    covered_vids = {int(r["verse_id"]) for r in curated_records if r.get("verse_id")}
    scanned_records, verse_texts = scan_corpus_divergences(conn, covered_vids)

    all_records = curated_records + scanned_records
    docs, verified_spans, lx_stats = build_annotated_documents_and_spans(all_records, verse_texts)
    export_langextract_artifacts(docs, jsonl_path=jsonl_path, html_path=html_path)

    return all_records, verified_spans, lx_stats
