"""Décodeur morphologique 100 % stdlib pour l'hébreu (OSHM / MorphHB) et le grec (MorphGNT SBLGNT)."""

from __future__ import annotations

_HEB_POS = {
    "N": "Nom",
    "V": "Verbe",
    "A": "Adj.",
    "P": "Pron.",
    "R": "Prép.",
    "D": "Adv.",
    "C": "Conj.",
    "T": "Part.",
    "S": "Suff.",
    "I": "Interj.",
}

_HEB_NOUN_TYPES = {"c": "commun", "p": "propre", "g": "gentilice"}
_HEB_ADJ_TYPES = {"a": "", "c": "cardinal", "o": "ordinal", "g": "gentilice"}
_HEB_PART_TYPES = {
    "a": "affirm.",
    "d": "art. déf.",
    "e": "exhort.",
    "i": "interrog.",
    "j": "interj.",
    "m": "dém.",
    "n": "nég.",
    "o": "COD",
    "r": "rel.",
}
_HEB_STEMS = {
    "q": "Qal",
    "N": "Niphal",
    "p": "Piel",
    "P": "Pual",
    "h": "Hiphil",
    "H": "Hophal",
    "t": "Hithpael",
    "o": "Polel",
    "O": "Polal",
    "r": "Hithpolel",
    "m": "Poel",
    "M": "Poal",
    "k": "Palel",
    "K": "Pulal",
    "Q": "Qal passif",
    "l": "Pilpel",
    "L": "Polpal",
    "f": "Hithpalpel",
    "D": "Nithpael",
    "j": "Pealal",
    "i": "Pilel",
    "u": "Hothpaal",
    "c": "Tiphil",
    "v": "Hishtaphel",
    "w": "Nithpalel",
    "y": "Nithpoel",
    "z": "Hithpoel",
}
_HEB_TENSES = {
    "p": "parfait",
    "q": "parf. séq.",
    "i": "imparfait",
    "w": "wayyiqtol",
    "h": "cohortatif",
    "j": "jussif",
    "v": "impératif",
    "r": "part. actif",
    "s": "part. passif",
    "a": "inf. absolu",
    "c": "inf. constr.",
}
_HEB_GENDER = {"m": "masc.", "f": "fém.", "b": "comm.", "c": "masc./fém."}
_HEB_NUMBER = {"s": "sg.", "p": "pl.", "d": "duel"}
_HEB_STATE = {"a": "abs.", "c": "constr.", "d": "dét."}


def _decode_heb_segment(seg: str, is_aram: bool = False) -> str:
    if not seg:
        return ""
    pos = seg[0]
    rest = seg[1:]
    base = _HEB_POS.get(pos, pos)
    if pos == "V" and rest:
        stem = _HEB_STEMS.get(rest[0], rest[0])
        if is_aram and rest[0] == "q":
            stem = "Peal"
        parts = [f"Verbe {stem}"]
        if len(rest) >= 2 and rest[1] in _HEB_TENSES:
            parts.append(_HEB_TENSES[rest[1]])
        pgn: list[str] = []
        idx = 2
        if len(rest) > idx and rest[idx] in ("1", "2", "3"):
            pgn.append(f"{rest[idx]}e" if rest[idx] != "1" else "1re")
            idx += 1
        if len(rest) > idx and rest[idx] in _HEB_GENDER:
            pgn.append(_HEB_GENDER[rest[idx]])
            idx += 1
        if len(rest) > idx and rest[idx] in _HEB_NUMBER:
            pgn.append(_HEB_NUMBER[rest[idx]])
            idx += 1
        if len(rest) > idx and rest[idx] in _HEB_STATE:
            pgn.append(_HEB_STATE[rest[idx]])
        if pgn:
            parts.append(" ".join(pgn))
        return " · ".join(parts)

    if pos == "N" and rest:
        ntype = _HEB_NOUN_TYPES.get(rest[0], "")
        head = f"Nom {ntype}".strip()
        tail = []
        if len(rest) >= 2 and rest[1] in _HEB_GENDER:
            tail.append(_HEB_GENDER[rest[1]])
        if len(rest) >= 3 and rest[2] in _HEB_NUMBER:
            tail.append(_HEB_NUMBER[rest[2]])
        if len(rest) >= 4 and rest[3] in _HEB_STATE:
            tail.append(_HEB_STATE[rest[3]])
        return f"{head} · {' '.join(tail)}" if tail else head

    if pos == "A" and rest:
        atype = _HEB_ADJ_TYPES.get(rest[0], "")
        head = f"Adj. {atype}".strip()
        tail = [
            m
            for i, tbl in ((1, _HEB_GENDER), (2, _HEB_NUMBER), (3, _HEB_STATE))
            if len(rest) > i and (m := tbl.get(rest[i]))
        ]
        return f"{head} · {' '.join(tail)}" if tail else head

    if pos == "T" and rest:
        pt = _HEB_PART_TYPES.get(rest[0], "")
        return f"Part. {pt}".strip()

    if pos == "R" and rest == "d":
        return "Prép. + art. déf."

    if pos == "S" and rest:
        pgn = []
        for ch in rest[1:]:
            if ch in ("1", "2", "3"):
                pgn.append("1re" if ch == "1" else f"{ch}e")
            elif ch in _HEB_GENDER:
                pgn.append(_HEB_GENDER[ch])
            elif ch in _HEB_NUMBER:
                pgn.append(_HEB_NUMBER[ch])
        return f"Suff. pron. {' '.join(pgn)}".strip()

    return base


def decode_hebrew_morph(morph_code: str) -> str:
    """Décode une étiquette OpenScriptures OSHM (ex. 'HR/Ncfsa', 'HVqp3ms')."""
    raw = (morph_code or "").strip()
    if not raw:
        return ""
    is_aram = raw.startswith("A")
    body = raw[1:] if raw[0] in ("H", "A") and len(raw) > 1 else raw
    segs = [s for s in body.split("/") if s]
    decoded = [_decode_heb_segment(s, is_aram=is_aram) for s in segs]
    prefix = "[Aram.] " if is_aram else ""
    return prefix + " + ".join(d for d in decoded if d)


_GRK_POS = {
    "N-": "Nom",
    "V-": "Verbe",
    "A-": "Adj.",
    "RA": "Article déf.",
    "RP": "Pron. pers.",
    "RD": "Pron. dém.",
    "RI": "Pron. interr./indéf.",
    "RR": "Pron. rel.",
    "P-": "Prép.",
    "C-": "Conj.",
    "D-": "Adv.",
    "I-": "Interj.",
    "X-": "Part.",
}
_GRK_TENSE = {
    "P": "présent",
    "I": "imparfait",
    "F": "futur",
    "A": "aoriste",
    "X": "parfait",
    "Y": "plus-que-parf.",
}
_GRK_VOICE = {"A": "actif", "M": "moyen", "P": "passif"}
_GRK_MOOD = {
    "I": "indicatif",
    "D": "impératif",
    "S": "subjonctif",
    "O": "optatif",
    "N": "infinitif",
    "P": "participe",
}
_GRK_CASE = {"N": "nominatif", "G": "génitif", "D": "datif", "A": "accusatif", "V": "vocatif"}
_GRK_NUM = {"S": "sg.", "P": "pl."}
_GRK_GEN = {"M": "masc.", "F": "fém.", "N": "neutre"}
_GRK_DEG = {"C": "comparatif", "S": "superlatif"}


def decode_greek_morph(pos: str, parse: str) -> str:
    """Décode un couple POS + analyse 8 caractères MorphGNT (SBLGNT)."""
    p_clean = (pos or "").strip()
    label = _GRK_POS.get(p_clean, p_clean)
    code = (parse or "").ljust(8, "-")

    v_parts: list[str] = []
    if code[1] in _GRK_TENSE:
        v_parts.append(_GRK_TENSE[code[1]])
    if code[2] in _GRK_VOICE:
        v_parts.append(_GRK_VOICE[code[2]])
    if code[3] in _GRK_MOOD:
        v_parts.append(_GRK_MOOD[code[3]])

    pers_num: list[str] = []
    if code[0] in ("1", "2", "3"):
        pers_num.append("1re" if code[0] == "1" else f"{code[0]}e")

    nom_parts: list[str] = []
    if code[4] in _GRK_CASE:
        nom_parts.append(_GRK_CASE[code[4]])
    if code[5] in _GRK_NUM and (not pers_num or code[4] in _GRK_CASE or code[6] in _GRK_GEN):
        nom_parts.append(_GRK_NUM[code[5]])
    if code[6] in _GRK_GEN:
        nom_parts.append(_GRK_GEN[code[6]])
    if code[7] in _GRK_DEG:
        nom_parts.append(_GRK_DEG[code[7]])

    chunks = [label]
    if v_parts:
        chunks.append(" ".join(v_parts))
    if pers_num and code[5] in _GRK_NUM and not nom_parts:
        chunks.append(f"{pers_num[0]} {_GRK_NUM[code[5]]}")
    elif pers_num:
        chunks.extend(pers_num)
    if nom_parts:
        chunks.append(" ".join(nom_parts))
    return " · ".join(c for c in chunks if c)


def unpack_verse_tokens(tokens_tsv: str, src_lang: str) -> list[dict[str, str]]:
    """Transforme le TSV compact d'un verset en jetons structurés avec étiquette française."""
    out: list[dict[str, str]] = []
    if not tokens_tsv:
        return out
    for line in tokens_tsv.splitlines():
        if not line:
            continue
        parts = line.split("\t")
        surface = parts[0] if len(parts) > 0 else ""
        strong_id = parts[1] if len(parts) > 1 else ""
        morph = parts[2] if len(parts) > 2 else ""
        lemma = parts[3] if len(parts) > 3 else ""
        if src_lang == "he":
            mlabel = decode_hebrew_morph(morph)
        else:
            if "|" in morph:
                gpos, gparse = morph.split("|", 1)
                mlabel = decode_greek_morph(gpos, gparse)
            else:
                mlabel = decode_greek_morph(morph[:2], morph[2:]) if len(morph) > 2 else morph
        out.append({
            "surface": surface,
            "strong_id": strong_id,
            "morph": morph,
            "lemma": lemma,
            "morph_label_fr": mlabel,
        })
    return out
