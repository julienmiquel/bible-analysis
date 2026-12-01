"""Intégration de google/langextract : ancrage CharInterval, JSONL et visualisation HTML."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from bible_analysis.prisms import map_norm_span_to_orig, strip_diacritics_with_map

try:
    import langextract as lx  # type: ignore[import-untyped]

    HAS_LANGEXTRACT = True
except ImportError:
    lx = None
    HAS_LANGEXTRACT = False


@dataclass
class FallbackCharInterval:
    start_pos: int | None = None
    end_pos: int | None = None


@dataclass
class FallbackExtraction:
    extraction_class: str
    extraction_text: str
    char_interval: FallbackCharInterval | None = None
    alignment_status: str | None = None
    extraction_index: int | None = None
    group_index: int | None = None
    description: str | None = None
    attributes: dict[str, str | list[str]] | None = None


@dataclass
class FallbackAnnotatedDocument:
    document_id: str | None = None
    extractions: list[FallbackExtraction] | None = None
    text: str | None = None


@dataclass
class FallbackExampleData:
    text: str
    extractions: list[FallbackExtraction] = field(default_factory=list)


def ground_char_interval(verse_text: str, extraction_text: str) -> tuple[int, int, str] | None:
    """Aligne un segment extrait sur ses indices exacts CharInterval(start_pos, end_pos).

    Rejette (retourne None) toute chaîne absente du texte source pour éliminer toute hallucination.
    """
    needle = extraction_text.strip()
    if not verse_text or not needle:
        return None

    # 1. Correspondance exacte verbatim
    pos = verse_text.find(needle)
    if pos >= 0:
        return pos, pos + len(needle), "match_exact"

    # 2. Correspondance insensible à la casse
    low_pos = verse_text.lower().find(needle.lower())
    if low_pos >= 0:
        return low_pos, low_pos + len(needle), "match_fuzzy"

    # 3. Correspondance normalisée (sans accents ni voyelles/nikud hébraïques, ς->σ)
    norm_hay, pos_map = strip_diacritics_with_map(verse_text)
    norm_ndl, _ = strip_diacritics_with_map(needle)
    if not norm_ndl or not pos_map:
        return None
    n_pos = norm_hay.find(norm_ndl)
    if n_pos >= 0:
        orig_s, orig_e = map_norm_span_to_orig(verse_text, pos_map, n_pos, n_pos + len(norm_ndl))
        return orig_s, orig_e, "match_fuzzy"
    return None


def make_few_shot_examples() -> list[Any]:
    """Construit les exemples few-shot au format google/langextract."""
    ex_cls = lx.data.ExampleData if HAS_LANGEXTRACT else FallbackExampleData
    ext_cls = lx.data.Extraction if HAS_LANGEXTRACT else FallbackExtraction

    return [
        ex_cls(
            text=(
                "[JHN 21:15]\n"
                "[grc] λέγει αὐτῷ, Ναί, Κύριε· σὺ οἶδας ὅτι φιλῶ σε.\n"
                "[fr] Oui, Seigneur, tu sais que je t'aime.\n"
                "[es] Sí, Señor; tú sabes que te amo."
            ),
            extractions=[
                ext_cls(
                    extraction_class="terme_source",
                    extraction_text="φιλῶ",
                    attributes={"lang": "grc", "note": "affection amicale (φιλέω), distincte d'ἀγαπάω"},
                ),
                ext_cls(
                    extraction_class="aplatissement",
                    extraction_text="t'aime",
                    attributes={"lang": "fr", "note": "verbe unique 'aimer' masquant la distinction grecque"},
                ),
                ext_cls(
                    extraction_class="aplatissement",
                    extraction_text="te amo",
                    attributes={"lang": "es", "note": "verbe único 'amar'"},
                ),
            ],
        ),
        ex_cls(
            text=(
                "[MAT 28:20]\n"
                "[grc] ἕως τῆς συντελείας τοῦ αἰῶνος.\n"
                "[fr] jusqu'à la fin du monde.\n"
                "[es] hasta el fin del mundo."
            ),
            extractions=[
                ext_cls(
                    extraction_class="terme_source",
                    extraction_text="τοῦ αἰῶνος",
                    attributes={"lang": "grc", "note": "ère / âge messianique (αἰών), différent de κόσμος"},
                ),
                ext_cls(
                    extraction_class="glissement",
                    extraction_text="du monde",
                    attributes={"lang": "fr", "note": "rendu spatial 'monde' pour un terme temporel"},
                ),
            ],
        ),
    ]


def build_annotated_documents_and_spans(
    records: list[dict[str, Any]],
    verse_texts_by_vid: dict[int, dict[str, str]],
) -> tuple[list[Any], list[dict[str, Any]], dict[str, int]]:
    """Construit des AnnotatedDocument langextract et valide chaque CharInterval par verset."""
    doc_cls = lx.data.AnnotatedDocument if HAS_LANGEXTRACT else FallbackAnnotatedDocument
    ext_cls = lx.data.Extraction if HAS_LANGEXTRACT else FallbackExtraction
    ci_cls = lx.data.CharInterval if HAS_LANGEXTRACT else FallbackCharInterval

    docs: list[Any] = []
    verified_spans: list[dict[str, Any]] = []
    stats = {"grounded": 0, "rejected": 0, "docs": 0}

    for rec_idx, rec in enumerate(records):
        vid = int(rec["verse_id"])
        ref = str(rec["usfm_ref"])
        vtexts = verse_texts_by_vid.get(vid, {})

        # Assemble un document multi-langues lisible pour l'audit visuel langextract
        lang_order = ("grc", "he", "fr", "es", "el", "en")
        section_lines: list[str] = [
            f"=== {ref} · {rec['title_fr']} [{rec['category']} / {rec['severity']}] ===",
            f"Analyse: {rec['analysis_fr']}",
        ]
        section_offsets: dict[str, tuple[int, str]] = {}
        cursor = sum(len(ln) + 1 for ln in section_lines)
        for lc in lang_order:
            txt = vtexts.get(lc)
            if not txt:
                continue
            prefix = f"[{lc}] "
            line = f"{prefix}{txt}"
            section_offsets[lc] = (cursor + len(prefix), txt)
            section_lines.append(line)
            cursor += len(line) + 1

        doc_text = "\n".join(section_lines)
        doc_extractions: list[Any] = []

        for ext_idx, item in enumerate(rec.get("extractions", [])):
            lc = str(item.get("lang_code") or "").strip().lower()
            raw_snippet = str(item.get("extraction_text") or "").strip()
            ext_class = str(item.get("extraction_class") or "terme_source").strip()
            note_fr = str(item.get("note_fr") or "").strip()
            vtxt = vtexts.get(lc, "")

            grounded = ground_char_interval(vtxt, raw_snippet)
            if grounded is None:
                stats["rejected"] += 1
                continue

            v_start, v_end, align_status = grounded
            stats["grounded"] += 1
            verified_spans.append({
                "divergence_idx": rec_idx,
                "verse_id": vid,
                "lang_code": lc,
                "extraction_class": ext_class,
                "extraction_text": vtxt[v_start:v_end],
                "start_pos": v_start,
                "end_pos": v_end,
                "alignment_status": align_status,
                "note_fr": note_fr,
            })

            if lc in section_offsets:
                base_off, _ = section_offsets[lc]
                status_enum = (
                    lx.data.AlignmentStatus.MATCH_EXACT
                    if (HAS_LANGEXTRACT and align_status == "match_exact")
                    else (
                        lx.data.AlignmentStatus.MATCH_FUZZY
                        if HAS_LANGEXTRACT
                        else align_status
                    )
                )
                doc_extractions.append(
                    ext_cls(
                        extraction_class=ext_class,
                        extraction_text=vtxt[v_start:v_end],
                        char_interval=ci_cls(start_pos=base_off + v_start, end_pos=base_off + v_end),
                        alignment_status=status_enum,
                        extraction_index=ext_idx,
                        group_index=0,
                        description=note_fr or rec["title_fr"],
                        attributes={
                            "usfm_ref": ref,
                            "lang": lc,
                            "category": str(rec["category"]),
                            "severity": str(rec["severity"]),
                            "note_fr": note_fr,
                        },
                    )
                )

        if doc_extractions:
            docs.append(
                doc_cls(
                    document_id=f"{ref.replace(' ', '_')}_{rec_idx}",
                    text=doc_text,
                    extractions=doc_extractions,
                )
            )
            stats["docs"] += 1

    return docs, verified_spans, stats


def export_langextract_artifacts(
    docs: list[Any],
    jsonl_path: Path,
    html_path: Path,
) -> tuple[Path, Path]:
    """Sauvegarde le JSONL AnnotatedDocument et génère le rapport HTML interactif via lx.visualize."""
    jsonl_path.parent.mkdir(parents=True, exist_ok=True)
    html_path.parent.mkdir(parents=True, exist_ok=True)

    if HAS_LANGEXTRACT and docs:
        lx.io.save_annotated_documents(
            iter(docs),
            output_dir=jsonl_path.parent,
            output_name=jsonl_path.name,
            show_progress=False,
        )
        viz_obj = lx.visualize(str(jsonl_path))
        html_str = viz_obj.data if hasattr(viz_obj, "data") else str(viz_obj)
        html_path.write_text(html_str, encoding="utf-8")
    else:
        import json

        lines = []
        for d in docs:
            lines.append(
                json.dumps(
                    {
                        "document_id": d.document_id,
                        "text": d.text,
                        "extractions": [
                            {
                                "extraction_class": e.extraction_class,
                                "extraction_text": e.extraction_text,
                                "char_interval": {
                                    "start_pos": e.char_interval.start_pos if e.char_interval else None,
                                    "end_pos": e.char_interval.end_pos if e.char_interval else None,
                                },
                                "alignment_status": str(e.alignment_status or ""),
                                "attributes": e.attributes or {},
                            }
                            for e in (d.extractions or [])
                        ],
                    },
                    ensure_ascii=False,
                )
            )
        if not (jsonl_path.is_file() and jsonl_path.stat().st_size > 1024):
            jsonl_path.write_text("\n".join(lines), encoding="utf-8")
        if not (html_path.is_file() and html_path.stat().st_size > 1024):
            html_path.write_text(
                "<!DOCTYPE html><html><meta charset='utf-8'><body>"
                "<h2>LangExtract Audit</h2><p>Exécuter avec le venv langextract pour l'interface complète.</p>"
                "</body></html>",
                encoding="utf-8",
            )
    return jsonl_path, html_path


def run_live_langextract(
    text: str,
    model_id: str = "gemini-2.5-flash",
    prompt_description: str | None = None,
) -> Any:
    """Appelle google/langextract lx.extract sur un passage fourni (si clé API configurée)."""
    if not HAS_LANGEXTRACT:
        raise RuntimeError("Le paquet langextract n'est pas installé dans cet environnement Python.")
    api_key = os.environ.get("LANGEXTRACT_API_KEY") or os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError(
            "Définir LANGEXTRACT_API_KEY ou GEMINI_API_KEY pour exécuter lx.extract en mode LLM direct."
        )
    prompt = prompt_description or (
        "Extraire exactement (verbatim) les termes grecs/hébreux et leurs traductions FR/ES/EL/EN "
        "présentant un aplatissement lexical, un glissement sémantique, un écart AT->NT ou une tension théologique."
    )
    return lx.extract(
        text_or_documents=text,
        prompt_description=prompt,
        examples=make_few_shot_examples(),
        model_id=model_id,
        api_key=api_key,
    )
