"""Prismes de lecture thématiques, dualités et extraction d'intervalles CharInterval."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field


def strip_diacritics_with_map(text: str) -> tuple[str, list[int]]:
    """Normalise un texte (NFD sans diacritiques ni nikud, ς->σ) en conservant l'index source.

    Permet de mapper tout intervalle trouvé sur la version normalisée vers des bornes exactes
    CharInterval(start_pos, end_pos) dans le texte original (hébreu WLC, grec TR, FR, ES, EL, EN).
    """
    norm_chars: list[str] = []
    pos_map: list[int] = []
    for idx, ch in enumerate(text):
        if unicodedata.category(ch) == "Mn":
            continue
        decomp = unicodedata.normalize("NFD", ch.lower())
        for dch in decomp:
            if unicodedata.category(dch) == "Mn":
                continue
            norm_chars.append("σ" if dch == "ς" else dch)
            pos_map.append(idx)
    return "".join(norm_chars), pos_map


def map_norm_span_to_orig(text: str, pos_map: list[int], n_start: int, n_end: int) -> tuple[int, int]:
    """Convertit un intervalle [n_start, n_end) normalisé vers les offsets exacts du texte brut."""
    orig_start = pos_map[n_start]
    last_base_idx = pos_map[n_end - 1]
    orig_end = last_base_idx + 1
    n_len = len(text)
    while orig_end < n_len and unicodedata.category(text[orig_end]) == "Mn":
        orig_end += 1
    return orig_start, orig_end


@dataclass(frozen=True)
class PrismSpec:
    """Définition d'un prisme de lecture thématique ou critique (simple ou bi-polaire)."""

    prism_id: str
    sort_order: int
    is_dual: bool
    color_hex: str
    secondary_color_hex: str
    name_fr: str
    name_es: str
    name_el: str
    name_en: str
    description_fr: str
    pole_a_label_fr: str
    pole_b_label_fr: str = ""
    topic_keys: tuple[str, ...] = ()
    secondary_topic_keys: tuple[str, ...] = ()
    patterns: dict[str, tuple[str, ...]] = field(default_factory=dict)
    secondary_patterns: dict[str, tuple[str, ...]] = field(default_factory=dict)
    peak_chapters: tuple[tuple[int, int, str], ...] = ()
    use_divergences: bool = False


_LOVE_PATTERNS: dict[str, tuple[str, ...]] = {
    "fr": (
        r"\b(?:aim\w*|amour|charite\w*|misericord\w*|compassion\w*|compatiss\w*|grac[ei]\w*|pardon\w*|bonte\w*|bienveill\w*|fidelit\w*|tendress\w*)\b",
    ),
    "es": (
        r"\b(?:am[aeo]\w*|amar\w*|amor\w*|caridad\w*|misericord\w*|compasi\w*|piados\w*|gracia\w*|perdon\w*|bondad\w*|benign\w*|clement\w*)\b",
    ),
    "el": (
        r"\b(?:αγαπ\w*|ελε[οη]\w*|οικτιρ\w*|χαρι[τσ]\w*|συγχωρ\w*|φιλ[εοω]\w*|αγαθο\w*|μακροθυμ\w*)\b",
    ),
    "grc": (
        r"\b(?:αγαπ\w*|ελε[οη]\w*|οικτιρ\w*|χαρι[τσ]\w*|αφιη\w*|αφεσ\w*|φιλ[εοω]\w*|χρηστοτ\w*|μακροθυμ\w*)\b",
    ),
    "he": (
        r"\b[ומבלכהשת]?(?:אהב\w*|חסד\w*|רחמ\w*|רחום\w*|חנן\w*|חנון\w*|סלח\w*|סליח\w*|טוב\w*)\b",
    ),
    "en": (
        r"\b(?:lov\w*|charity|merc\w*|compassion\w*|grace|gracious\w*|forgiv\w*|pardon\w*|kindness\w*|lovingkindness\w*|tender\w*)\b",
    ),
}

_PUNISHMENT_PATTERNS: dict[str, tuple[str, ...]] = {
    "fr": (
        r"\b(?:coler\w*|fureur\w*|jugement\w*|jug[ea]\w*|chati\w*|puni\w*|vengean\w*|veng[ea]\w*|condamn\w*|malediction\w*|maud\w*|enfer\w*|gehenne\w*|courroux\w*|jaloux|jalousie|extermin\w*|detrui\w*)\b",
    ),
    "es": (
        r"\b(?:ira\w*|furor\w*|juicio\w*|juzg\w*|castig\w*|venganz\w*|veng[ao]\w*|conden\w*|maldicion\w*|maldit\w*|infierno\w*|gehen\w*|celoso|destru\w*)\b",
    ),
    "el": (
        r"\b(?:οργ\w*|θυμ\w*|κρισ\w*|κριν\w*|εκδικ\w*|τιμωρ\w*|κολασ\w*|κατακριν\w*|καταρ\w*|γεενν\w*|αδ[ηο]\w*|παιδευ\w*|ζηλωτ\w*)\b",
    ),
    "grc": (
        r"\b(?:οργ\w*|θυμ\w*|κρισ\w*|κριν\w*|εκδικ\w*|τιμωρ\w*|κολασ\w*|κατακριν\w*|καταρ\w*|γεενν\w*|αδ[ηο]\w*|παιδευ\w*|ζηλωτ\w*)\b",
    ),
    "he": (
        r"\b[ומבלכהשת]?(?:אפ[יו]?|חמ[הת]\w*|קצף\w*|זעם\w*|משפט\w*|ש[ו]?פט\w*|נקם\w*|פקד\w*|ארור\w*|קלל\w*|יסר\w*|כרת\w*|אבד\w*)\b",
    ),
    "en": (
        r"\b(?:wrath\w*|anger|angry|fury|furious\w*|judg\w*|punish\w*|vengeance|aveng\w*|condemn\w*|curs\w*|hell|chasten\w*|jealous\w*|destroy\w*)\b",
    ),
}

_LOVE_KEYS: tuple[str, ...] = (
    "love", "gods-love", "love-of-god", "mercy", "gods-mercy", "compassion",
    "forgiveness", "forgiving-others", "grace", "gods-grace", "kindness", "love-one-another",
)

_PUNISHMENT_KEYS: tuple[str, ...] = (
    "gods-wrath", "wrath", "punishment", "judgment", "judgment-day", "hell",
    "condemnation", "vengeance", "cursing", "anger", "chastening", "judgments", "wicked-people",
)

PRISMS: tuple[PrismSpec, ...] = (
    PrismSpec(
        prism_id="love_mercy",
        sort_order=1,
        is_dual=False,
        color_hex="#059669",
        secondary_color_hex="",
        name_fr="Amour, Miséricorde & Pardon",
        name_es="Amor, Misericordia y Perdón",
        name_el="Αγάπη, Έλεος & Συγχώρεση",
        name_en="Love, Mercy & Forgiveness",
        description_fr="Met en lumière la grâce, l'amour agapè/héssed, la compassion et le pardon à travers tout le canon.",
        pole_a_label_fr="Amour & Miséricorde",
        topic_keys=_LOVE_KEYS,
        patterns=_LOVE_PATTERNS,
        peak_chapters=(
            (46, 13, "1 Cor. 13"),
            (62, 4, "1 Jean 4"),
            (19, 103, "Psaume 103"),
            (19, 136, "Psaume 136"),
            (43, 21, "Jean 21"),
            (42, 15, "Luc 15"),
            (28, 11, "Osée 11"),
        ),
    ),
    PrismSpec(
        prism_id="punishment_wrath",
        sort_order=2,
        is_dual=False,
        color_hex="#dc2626",
        secondary_color_hex="",
        name_fr="Dieu qui punit, Jugement & Colère",
        name_es="Dios que castiga, Juicio e Ira",
        name_el="Κρίση, Οργή & Τιμωρία",
        name_en="Divine Punishment, Judgment & Wrath",
        description_fr="Met en lumière les passages de colère divine, châtiment, malédiction, jugement et rétribution.",
        pole_a_label_fr="Châtiment & Jugement",
        topic_keys=_PUNISHMENT_KEYS,
        patterns=_PUNISHMENT_PATTERNS,
        peak_chapters=(
            (5, 28, "Deut. 28"),
            (23, 24, "Ésaïe 24"),
            (34, 1, "Nahum 1"),
            (40, 23, "Matthieu 23"),
            (45, 2, "Romains 2"),
            (66, 16, "Apocalypse 16"),
        ),
    ),
    PrismSpec(
        prism_id="duality_love_punishment",
        sort_order=3,
        is_dual=True,
        color_hex="#059669",
        secondary_color_hex="#dc2626",
        name_fr="Dualité : Amour ↔ Dieu qui punit",
        name_es="Dualidad: Amor ↔ Dios que castiga",
        name_el="Δυαδικότητα: Αγάπη ↔ Κρίση",
        name_en="Duality: Love vs Divine Punishment",
        description_fr="Compare simultanément les deux pôles (Miséricorde en vert vs Châtiment en rouge) pour repérer les passages de tension.",
        pole_a_label_fr="Pôle Amour / Grâce",
        pole_b_label_fr="Pôle Châtiment / Jugement",
        topic_keys=_LOVE_KEYS,
        secondary_topic_keys=_PUNISHMENT_KEYS,
        patterns=_LOVE_PATTERNS,
        secondary_patterns=_PUNISHMENT_PATTERNS,
        peak_chapters=(
            (2, 34, "Exode 34"),
            (2, 20, "Exode 20"),
            (5, 28, "Deut. 28"),
            (28, 11, "Osée 11"),
            (32, 4, "Jonas 4"),
            (45, 11, "Romains 11"),
            (58, 12, "Hébreux 12"),
            (62, 4, "1 Jean 4"),
        ),
    ),
    PrismSpec(
        prism_id="law_covenant",
        sort_order=4,
        is_dual=False,
        color_hex="#4f46e5",
        secondary_color_hex="",
        name_fr="Loi, Alliance & Sainteté",
        name_es="Ley, Pacto y Santidad",
        name_el="Νόμος, Διαθήκη & Αγιότητα",
        name_en="Law, Covenant & Holiness",
        description_fr="Met en évidence les commandements, alliances (AT/NT), serments et prescriptions cultuelles.",
        pole_a_label_fr="Loi & Alliance",
        topic_keys=("law", "law-of-moses", "covenant", "new-covenant", "10-commandments", "commandments", "holiness", "obedience"),
        patterns={
            "fr": (r"\b(?:loi\w*|alliance\w*|commandement\w*|statut\w*|ordonnan\w*|saint\w*|sanctifi\w*|sabbat\w*)\b",),
            "es": (r"\b(?:ley\w*|pacto\w*|mandamiento\w*|estatut\w*|ordenanz\w*|sant\w*|sabado\w*)\b",),
            "el": (r"\b(?:νομ\w*|διαθηκ\w*|εντολ\w*|αγι\w*|σαββατ\w*)\b",),
            "grc": (r"\b(?:νομ\w*|διαθηκ\w*|εντολ\w*|αγι\w*|σαββατ\w*)\b",),
            "he": (r"\b[ומבלכהשת]?(?:תור[הת]\w*|ברית\w*|מצו[הת]\w*|חק\w*|קדוש\w*|קדש\w*|שבת\w*)\b",),
            "en": (r"\b(?:law\w*|covenant\w*|commandment\w*|statute\w*|ordinance\w*|holi\w*|holy|sanctif\w*|sabbath\w*)\b",),
        },
        peak_chapters=(
            (2, 20, "Exode 20"),
            (2, 24, "Exode 24"),
            (24, 31, "Jérémie 31"),
            (58, 8, "Hébreux 8"),
            (48, 3, "Galates 3"),
        ),
    ),
    PrismSpec(
        prism_id="grace_faith",
        sort_order=5,
        is_dual=False,
        color_hex="#0284c7",
        secondary_color_hex="",
        name_fr="Grâce, Foi & Salut",
        name_es="Gracia, Fe y Salvación",
        name_el="Χάρις, Πίστη & Σωτηρία",
        name_en="Grace, Faith & Salvation",
        description_fr="Suit les occurrences de foi, confiance, grâce, justification, rédemption et salut.",
        pole_a_label_fr="Grâce & Foi",
        topic_keys=("faith", "grace", "salvation", "justification", "redemption", "eternal-life", "faith-and-works"),
        patterns={
            "fr": (r"\b(?:foi|croi\w*|croy\w*|cru\w*|grac[ei]\w*|salut|sauv\w*|justifi\w*|redempt\w*|rachet\w*)\b",),
            "es": (r"\b(?:fe\b|cre[eo]\w*|crey\w*|gracia\w*|salv\w*|justific\w*|redenc\w*|redim\w*)\b",),
            "el": (r"\b(?:πιστ\w*|χαρι[τσ]\w*|σωζ\w*|σωτηρ\w*|δικαι\w*|λυτρω\w*)\b",),
            "grc": (r"\b(?:πιστ\w*|χαρι[τσ]\w*|σωζ\w*|σωτηρ\w*|δικαι\w*|λυτρω\w*)\b",),
            "he": (r"\b[ומבלכהשת]?(?:אמונ\w*|אמן\w*|חן\b|ישוע\w*|ישע\w*|צדק\w*|גאל\w*)\b",),
            "en": (r"\b(?:faith\w*|believ\w*|grace|salvation|sav\w*|justif\w*|redeem\w*|redempt\w*)\b",),
        },
        peak_chapters=(
            (45, 3, "Romains 3"),
            (49, 2, "Éphésiens 2"),
            (58, 11, "Hébreux 11"),
            (59, 2, "Jacques 2"),
            (43, 3, "Jean 3"),
        ),
    ),
    PrismSpec(
        prism_id="messianic_promise",
        sort_order=6,
        is_dual=False,
        color_hex="#d97706",
        secondary_color_hex="",
        name_fr="Promesse, Messie & Accomplissement",
        name_es="Promesa, Mesías y Cumplimiento",
        name_el="Μεσσίας, Επαγγελία & Εκπλήρωση",
        name_en="Messianic Promise & Fulfillment",
        description_fr="Trace les promesses messianiques de l'AT, la lignée davidique et leur accomplissement dans le NT.",
        pole_a_label_fr="Promesse & Messie",
        topic_keys=("jesus-the-christ", "christ", "messiah", "prophecy", "jesus", "israel-prophecies-concerning", "son-of-david"),
        patterns={
            "fr": (r"\b(?:christ\w*|messie\w*|oint\w*|promess\w*|promi\w*|accompl\w*|prophet\w*|posterit\w*|fils de david)\b",),
            "es": (r"\b(?:cristo\w*|mesias|ungid\w*|promes\w*|cumpl\w*|profet\w*|profec\w*|simiente)\b",),
            "el": (r"\b(?:χριστ\w*|μεσσι\w*|χρισμ\w*|επαγγελ\w*|πληρω\w*|προφητ\w*|σπερμ\w*)\b",),
            "grc": (r"\b(?:χριστ\w*|μεσσι\w*|εχρισ\w*|επαγγελ\w*|πληρω\w*|προφητ\w*|σπερμ\w*)\b",),
            "he": (r"\b[ומבלכהשת]?(?:משיח\w*|משח\w*|זרע\w*|נביא\w*|שבוע\w*|עבד\w*)\b",),
            "en": (r"\b(?:christ\w*|messiah\w*|anoint\w*|promis\w*|fulfil\w*|prophe\w*|seed\b)\b",),
        },
        peak_chapters=(
            (23, 7, "Ésaïe 7"),
            (23, 53, "Ésaïe 53"),
            (19, 22, "Psaume 22"),
            (40, 1, "Matthieu 1"),
            (42, 4, "Luc 4"),
            (44, 15, "Actes 15"),
        ),
    ),
    PrismSpec(
        prism_id="justice_oppressed",
        sort_order=7,
        is_dual=False,
        color_hex="#0d9488",
        secondary_color_hex="",
        name_fr="Justice, Pauvres & Opprimés",
        name_es="Justicia, Pobres y Oprimidos",
        name_el="Δικαιοσύνη, Πτωχοί & Καταδυναστευόμενοι",
        name_en="Justice, Poor & Oppressed",
        description_fr="Suit la justice sociale biblique envers l'orphelin, la veuve, l'étranger et le pauvre.",
        pole_a_label_fr="Justice & Pauvres",
        topic_keys=("justice", "poor", "widows", "orphans", "oppression", "righteousness", "righteous"),
        patterns={
            "fr": (r"\b(?:justic\w*|juste\w*|droiture|pauvr\w*|indigen\w*|miserabl\w*|veuve\w*|orphelin\w*|opprim\w*|etrange\w*)\b",),
            "es": (r"\b(?:justici\w*|justo\w*|pobre\w*|menesteros\w*|viuda\w*|huerfan\w*|oprim\w*|extranjer\w*)\b",),
            "el": (r"\b(?:δικαιο\w*|πτωχ\w*|πενη\w*|χηρ\w*|ορφαν\w*|καταδυναστ\w*|ξεν\w*)\b",),
            "grc": (r"\b(?:δικαιο\w*|πτωχ\w*|πενη\w*|χηρ\w*|ορφαν\w*|καταδυναστ\w*|ξεν\w*)\b",),
            "he": (r"\b[ומבלכהשת]?(?:צדק\w*|משפט\w*|עני\w*|דל\w*|אביון\w*|אלמנ\w*|יתום\w*|גר\w*|עשק\w*)\b",),
            "en": (r"\b(?:justic\w*|righteous\w*|poor\b|needy|widow\w*|orphan\w*|fatherless|oppress\w*|stranger\w*)\b",),
        },
        peak_chapters=(
            (30, 5, "Amos 5"),
            (33, 6, "Michée 6"),
            (23, 58, "Ésaïe 58"),
            (42, 6, "Luc 6"),
            (59, 5, "Jacques 5"),
        ),
    ),
    PrismSpec(
        prism_id="translation_critical",
        sort_order=8,
        is_dual=False,
        color_hex="#9333ea",
        secondary_color_hex="",
        name_fr="Traductions discutables & Incohérences",
        name_es="Traducciones discutibles e Inconsistencias",
        name_el="Μεταφραστικές αποκλίσεις & Ασυνέπειες",
        name_en="Translation Divergences & Tensions",
        description_fr="Met en avant les passages à nuances lexicales aplaties, écarts AT→NT ou tensions théologiques.",
        pole_a_label_fr="Point de divergence",
        use_divergences=True,
        peak_chapters=(
            (43, 21, "Jean 21"),
            (40, 16, "Matthieu 16"),
            (9, 15, "1 Samuel 15"),
            (58, 10, "Hébreux 10"),
            (44, 15, "Actes 15"),
            (66, 20, "Apocalypse 20"),
        ),
    ),
    PrismSpec(
        prism_id="impeccable_speech_logos",
        sort_order=9,
        is_dual=False,
        color_hex="#0891b2",
        secondary_color_hex="",
        name_fr="Parole Impeccable, Vérité & Logos",
        name_es="Palabra Impecable, Verdad y Logos",
        name_el="Λόγος, Αλήθεια & Άψογος Λόγος",
        name_en="Impeccable Word, Truth & Logos",
        description_fr="Suit la puissance créatrice et éthique de la parole (1er Accord Toltèque, Jacques 3, Proverbes, Socrate, Logos johannique et Confucius).",
        pole_a_label_fr="Parole & Vérité",
        topic_keys=("speech", "tongues", "truth", "words", "slander", "falsehood", "sincerity", "wisdom", "word-of-god"),
        patterns={
            "fr": (r"\b(?:parol\w*|verit\w*|mensong\w*|medis\w*|calomn\w*|impeccabl\w*|langue\w*|logos|verbe\b)\b",),
            "es": (r"\b(?:palabr\w*|verdad\w*|mentir\w*|calumni\w*|impecabl\w*|lengu\w*|logos|verbo|escuch\w*)\b",),
            "el": (r"\b(?:λογ\w*|αληθ\w*|ψευδ\w*|γλωσσ\w*|καταλαλ\w*|ακου\w*)\b",),
            "grc": (r"\b(?:λογ\w*|αληθ\w*|ψευδ\w*|γλωσσ\w*|καταλαλ\w*|ακου\w*)\b",),
            "he": (r"\b[ומבלכהשת]?(?:דבר\w*|אמת\w*|שקר\w*|לשון\w*|שמע\w*)\b",),
            "en": (r"\b(?:word\w*|speech|tongue\w*|truth\w*|impeccabl\w*|slander\w*|lie\b|lies|lying|gossip\w*|logos)\b",),
        },
        peak_chapters=(
            (202, 1, "Accords Toltèques 1"),
            (59, 3, "Jacques 3"),
            (20, 18, "Proverbes 18"),
            (207, 2, "Platon Apologie 2"),
            (43, 1, "Jean 1"),
            (201, 1, "Pirkei Avot 1"),
        ),
    ),
    PrismSpec(
        prism_id="inner_freedom_detachment",
        sort_order=10,
        is_dual=False,
        color_hex="#0f766e",
        secondary_color_hex="",
        name_fr="Liberté Intérieure, Détachement & Équanimité",
        name_es="Libertad Interior, Desapego y Ecuanimidad",
        name_el="Εσωτερική Ελευθερία & Αταραξία",
        name_en="Inner Freedom, Detachment & Equanimity",
        description_fr="Met en lumière la maîtrise des réactions, le détachement et la paix intérieure à travers Stoïcisme, Accords Toltèques, Tao, Dhammapada, Gîtâ et Épîtres.",
        pole_a_label_fr="Liberté & Équanimité",
        topic_keys=("freedom", "peace", "self-control", "patience", "contentment", "mind", "anger", "humility", "forgiveness", "conscience"),
        patterns={
            "fr": (r"\b(?:liberte\w*|libre\b|libres\b|detache\w*|equanimit\w*|serenit\w*|paix|maitris\w*|supposition\w*)\b",),
            "es": (r"\b(?:libr\w*|libertad\w*|interior\w*|desapeg\w*|ecuanim\w*|seren\w*|paz\b|domini\w*|pasion\w*|suposicion\w*|sufrimient\w*)\b",),
            "el": (r"\b(?:ελευθερ\w*|απαθ\w*|αταραξ\w*|ειρην\w*|εγκρατ\w*|παθ\w*|ψυχ\w*|γνωμ\w*)\b",),
            "grc": (r"\b(?:ελευθερ\w*|απαθ\w*|αταραξ\w*|ειρην\w*|εγκρατ\w*|παθ\w*|δογμα\w*)\b",),
            "he": (r"\b[ומבלכהשת]?(?:חפש\w*|שלום\w*|רוח\w*|נפש\w*|ענו\w*)\b",),
            "en": (r"\b(?:free\w*|inner|detach\w*|attach\w*|equanim\w*|seren\w*|peace\w*|self-control\w*|passion\w*|assumption\w*|suffer\w*)\b",),
        },
        peak_chapters=(
            (210, 1, "Épictète Manuel 1"),
            (202, 2, "Accords Toltèques 2"),
            (211, 1, "Marc Aurèle 1"),
            (214, 1, "Dhammapada 1"),
            (212, 2, "Tao Te King 2"),
            (50, 4, "Philippiens 4"),
        ),
    ),
    PrismSpec(
        prism_id="parables_mashal",
        sort_order=11,
        is_dual=False,
        color_hex="#d97706",
        secondary_color_hex="",
        name_fr="Paraboles, Métaphores du Royaume & Mashal",
        name_es="Parábolas, Metáforas del Reino y Mashal",
        name_el="Παραβολές, Μεταφορές & Μασάλ",
        name_en="Parables, Kingdom Metaphors & Mashal",
        description_fr="Met en relief les récits analogiques (māšāl hébreu, parabolē synoptique, paroimia johannique et comparaisons agricoles ou domestiques).",
        pole_a_label_fr="Paraboles & Mashal",
        topic_keys=("kingdom_god", "mercy", "forgiveness", "harvest", "wisdom", "compassion", "humility", "stewardship"),
        patterns={
            "fr": (r"\b(?:parabol\w*|semblabl\w*|semeur\w*|semenc\w*|vign\w*|vigneron\w*|brebis|berger\w*|levain|talent\w*|denier\w*|noces|festin\w*|tresor\w*|perle\w*)\b",),
            "es": (r"\b(?:parabol\w*|semejant\w*|sembrador\w*|semill\w*|vin\w*|viñ\w*|ovej\w*|pastor\w*|levadur\w*|talent\w*|denari\w*|bodas|banquet\w*|tesor\w*|perl\w*)\b",),
            "el": (r"\b(?:παραβολ\w*|ομοι\w*|σπειρ\w*|σπορ\w*|αμπελ\w*|ποιμ\w*|προβατ\w*|ζυμ\w*|ταλαντ\w*|δηναρ\w*|γαμ\w*|δειπν\w*|θησαυρ\w*|μαργαριτ\w*)\b",),
            "grc": (r"\b(?:παραβολ\w*|ομοι\w*|σπειρ\w*|σπορ\w*|αμπελ\w*|ποιμ\w*|προβατ\w*|ζυμ\w*|ταλαντ\w*|δηναρ\w*|γαμ\w*|δειπν\w*|θησαυρ\w*|μαργαριτ\w*)\b",),
            "he": (r"\b[ומבלכהשת]?(?:משל\w*|כרם\w*|רעה\w*|צאן\w*|זרע\w*|קציר\w*)\b",),
            "en": (r"\b(?:parabl\w*|kingdom\w*|sower\w*|seed\w*|mustard|vineyard\w*|shepherd\w*|sheep|leaven\w*|yeast|talent\w*|denari\w*|banquet\w*|feast\w*|treasure\w*|pearl\w*)\b",),
        },
        peak_chapters=(
            (40, 13, "Matthieu 13"),
            (42, 15, "Luc 15"),
            (42, 10, "Luc 10"),
            (40, 25, "Matthieu 25"),
            (40, 20, "Matthieu 20"),
            (43, 10, "Jean 10"),
            (10, 12, "2 Samuel 12"),
            (23, 5, "Ésaïe 5"),
        ),
    ),
)

PRISMS_BY_ID: dict[str, PrismSpec] = {p.prism_id: p for p in PRISMS}

_COMPILED_CACHE: dict[tuple[str, str, str], tuple[re.Pattern[str], ...]] = {}


def _get_compiled(prism: PrismSpec, lang_code: str, pole: str) -> tuple[re.Pattern[str], ...]:
    key = (prism.prism_id, lang_code, pole)
    cached = _COMPILED_CACHE.get(key)
    if cached is not None:
        return cached
    raw_pats = (
        prism.patterns.get(lang_code, ())
        if pole == "a"
        else prism.secondary_patterns.get(lang_code, ())
    )
    compiled = tuple(re.compile(p, re.UNICODE) for p in raw_pats if p)
    _COMPILED_CACHE[key] = compiled
    return compiled


def _patterns_for_phrase(phrase: str) -> dict[str, tuple[str, ...]]:
    """Construit les expressions régulières multilingues associées à un pôle thématique libre."""
    norm_q, _ = strip_diacritics_with_map(phrase)
    words = [w for w in re.findall(r"[^\W\d_]{2,}", norm_q) if len(w) >= 3][:8]
    if not words:
        words = [w for w in re.findall(r"[^\W\d_]{2,}", norm_q)][:4]
    pat_str = r"\b(?:" + "|".join(re.escape(w) + r"\w*" for w in words) + r")\b" if words else ""
    return {lc: ((pat_str,) if pat_str else ()) for lc in ("fr", "es", "el", "grc", "he", "en", "de", "it", "pt")}


def build_custom_prism(query_text: str) -> PrismSpec:
    """Construit un prisme dynamique à la volée à partir d'un thème ou d'une opposition 'A vs B'."""
    clean = " ".join(query_text.strip().split())
    parts = [p.strip() for p in re.split(r"\s+(?:vs\.?|<->|↔|/)\s+", clean, maxsplit=1, flags=re.IGNORECASE) if p.strip()]
    if len(parts) == 2:
        part_a, part_b = parts
        return PrismSpec(
            prism_id=f"custom:{clean}",
            sort_order=99,
            is_dual=True,
            color_hex="#059669",
            secondary_color_hex="#dc2626",
            name_fr=f"Dualité : {part_a} ↔ {part_b}",
            name_es=f"Dualidad: {part_a} ↔ {part_b}",
            name_el=f"Δυαδικότητα: {part_a} ↔ {part_b}",
            name_en=f"Duality: {part_a} ↔ {part_b}",
            description_fr=f"Double prisme mettant en regard « {part_a} » et « {part_b} » dans les versets alignés.",
            pole_a_label_fr=part_a,
            pole_b_label_fr=part_b,
            patterns=_patterns_for_phrase(part_a),
            secondary_patterns=_patterns_for_phrase(part_b),
        )

    return PrismSpec(
        prism_id=f"custom:{clean}",
        sort_order=99,
        is_dual=False,
        color_hex="#7c3aed",
        secondary_color_hex="",
        name_fr=f"Prisme : {clean}",
        name_es=f"Prisma: {clean}",
        name_el=f"Πρίσμα: {clean}",
        name_en=f"Prism: {clean}",
        description_fr=f"Lecture ciblée de toute la Bible à travers le filtre « {clean} ».",
        pole_a_label_fr=clean,
        patterns=_patterns_for_phrase(clean),
    )


def get_prism(prism_id: str | None, custom_query: str = "") -> PrismSpec | None:
    """Résout un prisme prédéfini ou dynamique."""
    if prism_id and prism_id in PRISMS_BY_ID:
        return PRISMS_BY_ID[prism_id]
    if prism_id and prism_id.startswith("custom:"):
        raw = prism_id.removeprefix("custom:").strip()
        return build_custom_prism(raw) if raw else None
    if custom_query.strip():
        return build_custom_prism(custom_query.strip())
    return None


def find_prism_char_intervals(
    text: str,
    lang_code: str,
    prism: PrismSpec,
) -> list[dict[str, object]]:
    """Détecte tous les intervalles CharInterval(start_pos, end_pos) non chevauchants dans un verset."""
    if not text:
        return []
    pats_a = _get_compiled(prism, lang_code, "a")
    pats_b = _get_compiled(prism, lang_code, "b") if prism.is_dual else ()
    if not pats_a and not pats_b:
        return []

    norm_text, pos_map = strip_diacritics_with_map(text)
    if not norm_text or not pos_map:
        return []

    candidates: list[dict[str, object]] = []
    for pole, pats, label, color in (
        ("a", pats_a, prism.pole_a_label_fr, prism.color_hex),
        ("b", pats_b, prism.pole_b_label_fr, prism.secondary_color_hex),
    ):
        for pat in pats:
            for m in pat.finditer(norm_text):
                if m.start() >= m.end():
                    continue
                s, e = map_norm_span_to_orig(text, pos_map, m.start(), m.end())
                candidates.append({
                    "start_pos": s,
                    "end_pos": e,
                    "text": text[s:e],
                    "pole": pole,
                    "label": label,
                    "color_hex": color,
                })

    if not candidates:
        return []

    # Tri par début croissant puis longueur décroissante pour éliminer les chevauchements
    candidates.sort(key=lambda item: (int(item["start_pos"]), -(int(item["end_pos"]) - int(item["start_pos"]))))
    merged: list[dict[str, object]] = []
    last_end = -1
    for item in candidates:
        s = int(item["start_pos"])
        e = int(item["end_pos"])
        if s >= last_end:
            merged.append(item)
            last_end = e
    return merged


def prism_to_dict(prism: PrismSpec) -> dict[str, object]:
    """Sérialise un PrismSpec pour l'API REST."""
    return {
        "prism_id": prism.prism_id,
        "sort_order": prism.sort_order,
        "is_dual": prism.is_dual,
        "color_hex": prism.color_hex,
        "secondary_color_hex": prism.secondary_color_hex,
        "name_fr": prism.name_fr,
        "name_es": prism.name_es,
        "name_el": prism.name_el,
        "name_en": prism.name_en,
        "description_fr": prism.description_fr,
        "pole_a_label_fr": prism.pole_a_label_fr,
        "pole_b_label_fr": prism.pole_b_label_fr,
        "use_divergences": prism.use_divergences,
        "peak_chapters": [
            {"book_id": b, "chapter": c, "label_fr": lbl}
            for b, c, lbl in prism.peak_chapters
        ],
    }
