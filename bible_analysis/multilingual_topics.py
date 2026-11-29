"""Classification thématique et modélisation lexicale multilingue (FR, ES, EL, GRC, EN)."""

from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter

from bible_analysis.topic_lexicon import (
    CONNECTORS,
    CURATED_TOPICS,
    DOMAIN_KEYWORD_RULES,
    MACRO_DOMAINS,
    THEOLOGICAL_GLOSSARY,
)

# Stopwords bibliques dédiés par langue (inclut formes classiques Ostervald, RV1909, Vamvas, TR, KJV)
STOPWORDS: dict[str, frozenset[str]] = {
    "fr": frozenset({
        "le", "la", "les", "un", "une", "des", "du", "de", "d", "l", "et", "ou", "mais",
        "car", "donc", "or", "ni", "que", "qui", "quoi", "dont", "ou", "où", "ce", "cet",
        "cette", "ces", "celui", "celle", "ceux", "celles", "ci", "là", "il", "elle",
        "ils", "elles", "on", "je", "tu", "nous", "vous", "me", "te", "se", "lui", "leur",
        "leurs", "mon", "ton", "son", "ma", "ta", "sa", "mes", "tes", "ses", "nos", "vos",
        "en", "dans", "par", "pour", "sur", "sous", "avec", "sans", "chez", "vers", "entre",
        "est", "sont", "était", "étaient", "fut", "furent", "sera", "seront", "être",
        "a", "ai", "as", "ont", "avait", "avaient", "eut", "aura", "auront", "avoir",
        "ne", "pas", "point", "plus", "rien", "jamais", "tout", "tous", "toute", "toutes",
        "comme", "quand", "lorsque", "si", "afin", "aussi", "ainsi", "alors", "encore",
        "dit", "dire", "disant", "fit", "faire", "fait", "point", "meme", "même", "peu",
        "bien", "tres", "très", "aux", "au", "y", "s", "n", "c", "j", "m", "t", "qu",
        "etoit", "étoit", "etoient", "avoit", "avoient", "seroit", "faisoit",
        "envers", "devant", "après", "apres", "avant", "contre", "depuis", "pendant",
        "selon", "parmi", "voici", "voilà", "ceci", "cela", "moi", "toi", "soi", "eux",
    }),
    "es": frozenset({
        "el", "la", "los", "las", "un", "una", "unos", "unas", "de", "del", "al", "a",
        "y", "e", "o", "u", "pero", "mas", "sino", "porque", "pues", "que", "quien",
        "quienes", "cual", "cuales", "cuyo", "donde", "como", "cuando", "cuanto", "si",
        "en", "con", "por", "para", "sin", "sobre", "entre", "hacia", "hasta", "desde",
        "contra", "según", "segun", "ante", "bajo", "tras", "durante", "mediante",
        "yo", "tú", "tu", "él", "ella", "nosotros", "vosotros", "ellos", "ellas", "me",
        "te", "se", "le", "les", "lo", "nos", "os", "mi", "mis", "su", "sus", "tu", "tus",
        "nuestro", "nuestra", "vuestro", "vuestra", "este", "esta", "estos", "estas",
        "ese", "esa", "esos", "esas", "aquel", "aquella", "aquellos", "aquellas",
        "es", "son", "era", "eran", "fue", "fueron", "será", "serán", "ser", "está",
        "están", "estaba", "estuvo", "ha", "han", "había", "hubo", "habrá", "haber",
        "no", "ni", "tampoco", "nunca", "jamás", "siempre", "todo", "todos", "toda",
        "todas", "muy", "más", "menos", "tan", "tanto", "así", "entonces", "también",
        "dijo", "dijeron", "hizo", "hacer", "hecho", "he", "aquí", "alli", "allí",
    }),
    "el": frozenset({
        "ο", "η", "το", "οι", "αι", "τα", "του", "της", "των", "τω", "τη", "τους", "τις",
        "τον", "την", "ενα", "ένα", "μια", "μία", "ενας", "ένας", "και", "κι", "ή", "αλλα",
        "αλλά", "διοτι", "διότι", "επειδη", "επειδή", "οτι", "ότι", "πως", "πώς", "αν", "εαν",
        "εάν", "να", "θα", "ας", "δεν", "μη", "μην", "ου", "ουκ", "ουχ", "εις", "σε", "εν",
        "επι", "επί", "απο", "από", "προς", "δια", "διά", "μετα", "μετά", "κατα", "κατά",
        "υπερ", "υπέρ", "υπο", "υπό", "παρα", "παρά", "περι", "περί", "προ", "με", "για",
        "αυτος", "αυτός", "αυτη", "αυτή", "αυτο", "αυτό", "αυτοι", "αυτοί", "αυτων", "αυτών",
        "αυτους", "αυτούς", "εγω", "εγώ", "εσυ", "εσύ", "εμεις", "εμείς", "εσεις", "εσείς",
        "μου", "σου", "του", "της", "μας", "σας", "των", "ειναι", "είναι", "ητο", "ήτο",
        "ην", "ήν", "ησαν", "ήσαν", "εγεινε", "έγεινε", "ειπε", "είπε", "ειπεν", "είπεν",
        "λεγει", "λέγει", "ωστε", "ώστε", "καθως", "καθώς", "οταν", "όταν", "οπου", "όπου",
        "ως", "καθε", "κάθε", "ολος", "όλος", "ολοι", "όλοι", "ολα", "όλα", "δε", "δέ", "μεν",
        "γαρ", "γάρ", "ουν", "ούν", "τι", "τί", "τις", "οστις", "όστις", "οποιος", "οποίος",
    }),
    "grc": frozenset({
        "ο", "η", "το", "οι", "αι", "τα", "του", "της", "των", "τω", "τη", "τοις", "ταις",
        "τους", "τας", "τον", "την", "και", "δε", "γαρ", "ουν", "μεν", "τε", "αλλα", "αλλ",
        "η", "ει", "εαν", "αν", "οτι", "διοτι", "ως", "ωστε", "ινα", "οπως", "οτε", "οταν",
        "εν", "εις", "εκ", "εξ", "απο", "δια", "επι", "κατα", "μετα", "παρα", "περι", "προ",
        "προς", "συν", "υπερ", "υπο", "ου", "ουκ", "ουχ", "ουχι", "μη", "μηδε", "ουδε",
        "αυτος", "αυτη", "αυτο", "αυτοι", "αυτων", "αυτοις", "αυτους", "αυτω", "αυτου",
        "αυτην", "αυτον", "εγω", "μου", "μοι", "με", "συ", "σου", "σοι", "σε", "ημεις",
        "ημων", "ημιν", "ημας", "υμεις", "υμων", "υμιν", "υμας", "ος", "η", "ο", "ων", "οις",
        "ους", "ας", "ον", "ην", "οστις", "τις", "τι", "εστι", "εστιν", "ειμι", "ει", "εστε",
        "εισι", "εισιν", "ην", "ησαν", "εσται", "εγενετο", "ειπεν", "λεγει", "λεγων",
        "πας", "πασα", "παν", "παντες", "παντων", "πασιν", "παντα", "ουτος", "αυτη", "τουτο",
        "εκείνος", "εκεινος", "εκεινη", "εκεινο", "ιδου", "καθως", "ουν", "τοτε", "νυν",
    }),
    "en": frozenset({
        "the", "and", "of", "to", "in", "that", "he", "shall", "unto", "for", "i", "his",
        "a", "an", "they", "be", "is", "it", "not", "them", "with", "all", "thou", "thy",
        "thee", "ye", "you", "your", "my", "me", "we", "us", "our", "their", "him", "her",
        "she", "which", "who", "whom", "whose", "what", "when", "where", "why", "how",
        "from", "by", "on", "at", "upon", "out", "up", "into", "out", "over", "under",
        "before", "after", "against", "among", "but", "or", "nor", "if", "then", "so",
        "as", "are", "was", "were", "will", "would", "should", "may", "might", "can",
        "have", "has", "had", "hath", "hast", "did", "do", "does", "doth", "done", "said",
        "say", "saith", "saying", "spake", "came", "come", "went", "go", "also", "even",
        "there", "here", "this", "these", "those", "one", "two", "man", "men", "no", "behold",
        "therefore", "because", "let", "now", "make", "made", "give", "gave", "put",
    }),
}

_STRIPPED_STOPWORDS: dict[str, frozenset[str]] = {}
_TOKEN_RE = re.compile(r"[^\W\d_]{2,}", re.UNICODE)


def strip_diacritics(text: str) -> str:
    """Supprime les diacritiques et normalise le sigma final grec pour regroupement lexical."""
    nfd = unicodedata.normalize("NFD", text.lower())
    cleaned = "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")
    return cleaned.replace("ς", "σ")


for _lang, _words in STOPWORDS.items():
    _STRIPPED_STOPWORDS[_lang] = frozenset(strip_diacritics(w) for w in _words)


def tokenize_for_keywords(text: str, lang_code: str) -> list[tuple[str, str]]:
    """Extrait des couples (clé_normalisée, forme_surface) filtrés des mots outils."""
    stops = _STRIPPED_STOPWORDS.get(lang_code, frozenset())
    out: list[tuple[str, str]] = []
    for raw in _TOKEN_RE.findall(text):
        norm = strip_diacritics(raw)
        if len(norm) < 3 or norm in stops:
            continue
        out.append((norm, raw.lower()))
    return out


def classify_domain(topic_key: str, topic_en: str, neighbor_domains: list[str] | None = None) -> str:
    """Assigne un sujet à l'un des 16 macro-domaines."""
    curated = CURATED_TOPICS.get(topic_key)
    if curated is not None:
        return curated[0]

    haystack = f" {topic_en.lower()} {topic_key.replace('-', ' ')} "
    for domain_id, needles in DOMAIN_KEYWORD_RULES:
        for needle in needles:
            if needle in haystack:
                return domain_id

    if neighbor_domains:
        counts = Counter(neighbor_domains)
        if counts:
            return counts.most_common(1)[0][0]

    # Répartition de repli déterministe si aucun mot-clé ni voisin
    return MACRO_DOMAINS[9].domain_id  # wisdom_ethics


def _compose_from_glossary(topic_en: str, lang_idx: int) -> tuple[str | None, float]:
    """Tente une traduction compositionnelle depuis le glossaire théologique.

    Retourne (chaîne_traduite_ou_None, ratio_couverture_mots_pleins).
    """
    words = re.findall(r"[A-Za-z0-9']+", topic_en.lower())
    if not words:
        return None, 0.0

    content_total = 0
    content_matched = 0
    translated_parts: list[str] = []

    for w in words:
        clean = w.strip("'")
        if not clean:
            continue
        if clean in CONNECTORS:
            conn = CONNECTORS[clean][lang_idx]
            if conn:
                translated_parts.append(conn)
            continue
        content_total += 1
        # Gère simplement les possessifs anglais "god's"
        lookup = clean[:-2] + "s" if clean.endswith("'s") and (clean[:-2] + "s") in THEOLOGICAL_GLOSSARY else (
            clean[:-2] if clean.endswith("'s") else clean
        )
        entry = THEOLOGICAL_GLOSSARY.get(lookup) or THEOLOGICAL_GLOSSARY.get(lookup.rstrip("s"))
        if entry is not None:
            content_matched += 1
            translated_parts.append(entry[lang_idx])
        else:
            translated_parts.append(w)

    if content_total == 0:
        return None, 0.0
    ratio = content_matched / content_total
    joined = re.sub(r"\s+", " ", " ".join(translated_parts)).strip()
    if not joined:
        return None, 0.0
    joined = joined[0].upper() + joined[1:]
    return joined, ratio


def translate_topic_labels(
    topic_key: str,
    topic_en: str,
    signatures: dict[str, list[str]] | None = None,
) -> dict[str, str]:
    """Produit des étiquettes multilingues FR / ES / EL / EN cohérentes pour chaque sujet."""
    curated = CURATED_TOPICS.get(topic_key)
    if curated is not None:
        _, fr, es, el, en = curated
        return {"fr": fr, "es": es, "el": el, "en": en or topic_en}

    clean_en = topic_en.strip()
    if clean_en and clean_en[0].islower():
        clean_en = clean_en[0].upper() + clean_en[1:]

    sig = signatures or {}
    labels: dict[str, str] = {"en": clean_en}
    for lang_idx, lang_code in ((0, "fr"), (1, "es"), (2, "el")):
        composed, ratio = _compose_from_glossary(topic_en, lang_idx)
        top_kw = sig.get(lang_code, [])[:2]
        if composed and ratio >= 0.99:
            labels[lang_code] = composed
        elif composed and ratio >= 0.5:
            if top_kw:
                labels[lang_code] = f"{composed} ({', '.join(top_kw)})"
            else:
                labels[lang_code] = composed
        elif top_kw:
            labels[lang_code] = f"{clean_en} · {', '.join(top_kw)}"
        else:
            labels[lang_code] = clean_en
    return labels


def compute_multilingual_signatures(
    verse_texts_by_lang: dict[str, dict[int, str]],
    topic_verses: dict[int, list[tuple[int, int]]],
    top_k: int = 5,
    min_topic_verses: int = 1,
) -> dict[int, dict[str, list[str]]]:
    """Extrait les top_k mots-clés discriminants (PMI × sqrt(TF)) par sujet et par langue.

    Exécuté langue par langue avec cache lexical et Counter.update() en C pour
    maintenir un temps d'exécution rapide et une empreinte mémoire faible (< 60 Mo).
    """
    signatures: dict[int, dict[str, list[str]]] = {tid: {} for tid in topic_verses}

    # Pré-trie et plafonne les versets par sujet (les 120 plus pondérés suffisent largement pour PMI)
    bounded_topics: list[tuple[int, list[int]]] = []
    for tid, vpairs in topic_verses.items():
        if len(vpairs) < min_topic_verses:
            continue
        if len(vpairs) > 120:
            top_vp = sorted(vpairs, key=lambda x: x[1], reverse=True)[:120]
            bounded_topics.append((tid, [vid for vid, _ in top_vp]))
        else:
            bounded_topics.append((tid, [vid for vid, _ in vpairs]))

    for lang_code, vtexts in verse_texts_by_lang.items():
        if not vtexts:
            continue

        stops = _STRIPPED_STOPWORDS.get(lang_code, frozenset())
        norm_cache: dict[str, str] = {}
        verse_tokens: dict[int, tuple[str, ...]] = {}
        global_norm_counts: Counter[str] = Counter()
        surface_votes: dict[str, Counter[str]] = {}
        total_tokens = 0

        for vid, txt in vtexts.items():
            norms: list[str] = []
            for raw in _TOKEN_RE.findall(txt):
                low = raw.lower()
                norm = norm_cache.get(low)
                if norm is None:
                    norm = strip_diacritics(low)
                    norm_cache[low] = norm
                if len(norm) < 3 or norm in stops:
                    continue
                norms.append(norm)
                sv = surface_votes.get(norm)
                if sv is None:
                    sv = Counter()
                    surface_votes[norm] = sv
                sv[low] += 1
            if norms:
                tup = tuple(norms)
                verse_tokens[vid] = tup
                global_norm_counts.update(tup)
                total_tokens += len(tup)

        if total_tokens == 0:
            continue

        best_surface: dict[str, str] = {
            norm: sv.most_common(1)[0][0]
            for norm, sv in surface_votes.items()
        }
        del surface_votes, norm_cache

        min_global_df = 2
        for tid, vids in bounded_topics:
            topic_tf: Counter[str] = Counter()
            for vid in vids:
                toks = verse_tokens.get(vid)
                if toks:
                    topic_tf.update(toks)

            topic_total = sum(topic_tf.values())
            if topic_total <= 0:
                continue

            scored: list[tuple[float, str]] = []
            n_vids = len(vids)
            for norm, tf in topic_tf.items():
                g_count = global_norm_counts.get(norm, 0)
                if g_count < min_global_df and n_vids > 1:
                    continue
                p_topic = (tf + 0.5) / (topic_total + 5.0)
                p_global = (g_count + 1.0) / (total_tokens + 10.0)
                pmi = math.log(p_topic / p_global)
                if pmi > 0:
                    scored.append((pmi * math.sqrt(tf), norm))

            scored.sort(key=lambda x: x[0], reverse=True)
            signatures[tid][lang_code] = [best_surface.get(n, n) for _, n in scored[:top_k]]

        del verse_tokens, global_norm_counts, best_surface

    return signatures
