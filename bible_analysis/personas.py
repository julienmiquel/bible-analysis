"""Normalisation des personnages bibliques (locuteurs, auteurs canoniques et mentions)."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class PersonaSpec:
    """Définition normalisée d'une figure biblique et de ses attributions."""

    persona_id: str
    is_featured: bool
    sort_order: int
    name_fr: str
    name_es: str
    name_el: str
    name_en: str
    role_summary_fr: str
    speaker_aliases: tuple[str, ...]
    authored_books: tuple[str, ...]
    authored_ranges: tuple[str, ...] = ()
    person_verse_ids: tuple[str, ...] = ()


# Les Psaumes traditionnellement attribués à David (titres canoniques + Actes 4:25, Héb 4:7)
DAVIDIC_PSALMS: tuple[str, ...] = tuple(
    [f"PSA {c}" for c in (
        2, 3, 4, 5, 6, 7, 8, 9, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24,
        25, 26, 27, 28, 29, 30, 31, 32, 34, 35, 36, 37, 38, 39, 40, 41, 51, 52, 53, 54,
        55, 56, 57, 58, 59, 60, 61, 62, 63, 64, 65, 68, 69, 70, 86, 95, 101, 103, 108,
        109, 110, 122, 124, 131, 133, 138, 139, 140, 141, 142, 143, 144, 145,
    )]
)

MOSES_RANGES: tuple[str, ...] = ("PSA 90",)
SOLOMON_RANGES: tuple[str, ...] = ("PSA 72", "PSA 127")


FEATURED_AND_CORE_PERSONAS: tuple[PersonaSpec, ...] = (
    PersonaSpec(
        persona_id="jesus",
        is_featured=True,
        sort_order=1,
        name_fr="Jésus-Christ",
        name_es="Jesucristo",
        name_el="Ιησούς Χριστός",
        name_en="Jesus Christ",
        role_summary_fr="Paroles directes dans les Évangiles, Actes et l'Apocalypse",
        speaker_aliases=("jesus", "christ jesus", "jesus christ", "lord jesus"),
        authored_books=(),
        person_verse_ids=("Jesus_1", "Jesus Christ_1"),
    ),
    PersonaSpec(
        persona_id="moses",
        is_featured=True,
        sort_order=2,
        name_fr="Moïse",
        name_es="Moisés",
        name_el="Μωυσής",
        name_en="Moses",
        role_summary_fr="Propos directs et rédaction du Pentateuque (+ Psaume 90)",
        speaker_aliases=("moses",),
        authored_books=("GEN", "EXO", "LEV", "NUM", "DEU"),
        authored_ranges=MOSES_RANGES,
        person_verse_ids=("Moses_1",),
    ),
    PersonaSpec(
        persona_id="john_apostle",
        is_featured=True,
        sort_order=3,
        name_fr="Jean (Apôtre)",
        name_es="Juan (Apóstol)",
        name_el="Ιωάννης (Απόστολος)",
        name_en="John (Apostle)",
        role_summary_fr="Évangile selon Jean, Épîtres 1–3 Jean, Apocalypse et interventions",
        speaker_aliases=(
            "john",
            "john the brother of james (one of the twelve)",
            "john (apostle)",
        ),
        authored_books=("JHN", "1JN", "2JN", "3JN", "REV"),
        person_verse_ids=("John_2", "John_3"),
    ),
    PersonaSpec(
        persona_id="luke",
        is_featured=True,
        sort_order=4,
        name_fr="Luc (Évangéliste)",
        name_es="Lucas (Evangelista)",
        name_el="Λουκάς (Ευαγγελιστής)",
        name_en="Luke (Evangelist)",
        role_summary_fr="Auteur de l'Évangile selon Luc et des Actes des Apôtres",
        speaker_aliases=("luke",),
        authored_books=("LUK", "ACT"),
        person_verse_ids=("Luke_1",),
    ),
    PersonaSpec(
        persona_id="peter",
        is_featured=True,
        sort_order=5,
        name_fr="Pierre (Simon Pierre)",
        name_es="Pedro (Simón Pedro)",
        name_el="Πέτρος (Απόστολος)",
        name_en="Peter (Simon Peter)",
        role_summary_fr="Discours dans les Évangiles & Actes, et Épîtres 1–2 Pierre",
        speaker_aliases=(
            "peter",
            "simon peter",
            "simon peter (brother of andrew, one of the twelve)",
        ),
        authored_books=("1PE", "2PE"),
        person_verse_ids=("Peter_1", "Simon Peter_1"),
    ),
    PersonaSpec(
        persona_id="paul",
        is_featured=True,
        sort_order=6,
        name_fr="Paul (Apôtre)",
        name_es="Pablo (Apóstol)",
        name_el="Παύλος (Απόστολος)",
        name_en="Paul (Apostle)",
        role_summary_fr="Discours dans les Actes et 13 Épîtres pauliniennes",
        speaker_aliases=("paul", "paul the apostle (saul)", "saul"),
        authored_books=(
            "ROM", "1CO", "2CO", "GAL", "EPH", "PHP", "COL",
            "1TH", "2TH", "1TI", "2TI", "TIT", "PHM",
        ),
        person_verse_ids=("Paul_1", "Saul_2"),
    ),
    PersonaSpec(
        persona_id="david",
        is_featured=True,
        sort_order=7,
        name_fr="David (Roi & Psalmiste)",
        name_es="David (Rey y Salmista)",
        name_el="Δαβίδ",
        name_en="David",
        role_summary_fr="Discours royaux (1-2 Samuel, Chroniques) et Psaumes davidiques",
        speaker_aliases=("david",),
        authored_books=(),
        authored_ranges=DAVIDIC_PSALMS,
        person_verse_ids=("David_1",),
    ),
    PersonaSpec(
        persona_id="god",
        is_featured=True,
        sort_order=8,
        name_fr="Dieu / L'Éternel (YHWH)",
        name_es="Dios / Jehová",
        name_el="Θεός / Κύριος",
        name_en="God / Yahweh",
        role_summary_fr="Paroles divines directes à travers l'Ancien et le Nouveau Testament",
        speaker_aliases=("god", "yahweh", "lord", "sovereign", "god of", "god of israel"),
        authored_books=(),
        person_verse_ids=("YHVH_1",),
    ),
    PersonaSpec(
        persona_id="john_baptist",
        is_featured=True,
        sort_order=9,
        name_fr="Jean-Baptiste",
        name_es="Juan el Bautista",
        name_el="Ιωάννης ο Βαπτιστής",
        name_en="John the Baptist",
        role_summary_fr="Prédications au Jourdain et témoignage sur le Messie",
        speaker_aliases=("john the baptist",),
        authored_books=(),
        person_verse_ids=("John_1", "John the Baptist_1"),
    ),
    PersonaSpec(
        persona_id="solomon",
        is_featured=True,
        sort_order=10,
        name_fr="Salomon",
        name_es="Salomón",
        name_el="Σολομών",
        name_en="Solomon",
        role_summary_fr="Proverbes, Ecclésiaste, Cantique des cantiques et prières royales",
        speaker_aliases=("solomon",),
        authored_books=("PRO", "ECC", "SNG"),
        authored_ranges=SOLOMON_RANGES,
        person_verse_ids=("Solomon_1",),
    ),
    PersonaSpec(
        persona_id="isaiah",
        is_featured=False,
        sort_order=11,
        name_fr="Ésaïe (Prophète)",
        name_es="Isaías (Profeta)",
        name_el="Ησαΐας",
        name_en="Isaiah",
        role_summary_fr="Livre d'Ésaïe et oracles prophétiques",
        speaker_aliases=("isaiah",),
        authored_books=("ISA",),
        person_verse_ids=("Isaiah_1",),
    ),
    PersonaSpec(
        persona_id="jeremiah",
        is_featured=False,
        sort_order=12,
        name_fr="Jérémie (Prophète)",
        name_es="Jeremías (Profeta)",
        name_el="Ιερεμίας",
        name_en="Jeremiah",
        role_summary_fr="Livre de Jérémie et Lamentations",
        speaker_aliases=("jeremiah",),
        authored_books=("JER", "LAM"),
        person_verse_ids=("Jeremiah_1",),
    ),
    PersonaSpec(
        persona_id="ezekiel",
        is_featured=False,
        sort_order=13,
        name_fr="Ézéchiel (Prophète)",
        name_es="Ezequiel (Profeta)",
        name_el="Ιεζεκιήλ",
        name_en="Ezekiel",
        role_summary_fr="Livre d'Ézéchiel",
        speaker_aliases=("ezekiel",),
        authored_books=("EZK",),
        person_verse_ids=("Ezekiel_1",),
    ),
    PersonaSpec(
        persona_id="daniel",
        is_featured=False,
        sort_order=14,
        name_fr="Daniel (Prophète)",
        name_es="Daniel (Profeta)",
        name_el="Δανιήλ",
        name_en="Daniel",
        role_summary_fr="Livre de Daniel et visions prophétiques",
        speaker_aliases=("daniel",),
        authored_books=("DAN",),
        person_verse_ids=("Daniel_1", "Daniel_2"),
    ),
    PersonaSpec(
        persona_id="matthew",
        is_featured=False,
        sort_order=15,
        name_fr="Matthieu (Évangéliste)",
        name_es="Mateo (Evangelista)",
        name_el="Ματθαίος",
        name_en="Matthew",
        role_summary_fr="Évangile selon Matthieu",
        speaker_aliases=("matthew",),
        authored_books=("MAT",),
        person_verse_ids=("Matthew_1",),
    ),
    PersonaSpec(
        persona_id="mark",
        is_featured=False,
        sort_order=16,
        name_fr="Marc (Évangéliste)",
        name_es="Marcos (Evangelista)",
        name_el="Μάρκος",
        name_en="Mark",
        role_summary_fr="Évangile selon Marc",
        speaker_aliases=("mark",),
        authored_books=("MRK",),
        person_verse_ids=("Mark_1", "John Mark_1"),
    ),
    PersonaSpec(
        persona_id="james",
        is_featured=False,
        sort_order=17,
        name_fr="Jacques",
        name_es="Santiago",
        name_el="Ιάκωβος",
        name_en="James",
        role_summary_fr="Épître de Jacques et discours à Jérusalem (Actes 15)",
        speaker_aliases=("james", "james, brother of jesus", "james the brother of the lord"),
        authored_books=("JAS",),
        person_verse_ids=("James_3",),
    ),
    PersonaSpec(
        persona_id="jude",
        is_featured=False,
        sort_order=18,
        name_fr="Jude",
        name_es="Judas (Apóstol)",
        name_el="Ιούδας",
        name_en="Jude",
        role_summary_fr="Épître de Jude",
        speaker_aliases=("jude", "judas (not iscariot)"),
        authored_books=("JUD",),
        person_verse_ids=("Jude_1",),
    ),
    PersonaSpec(
        persona_id="abraham",
        is_featured=False,
        sort_order=19,
        name_fr="Abraham",
        name_es="Abraham",
        name_el="Αβραάμ",
        name_en="Abraham",
        role_summary_fr="Dialogues et alliances patriarcales",
        speaker_aliases=("abraham", "abram"),
        authored_books=(),
        person_verse_ids=("Abraham_1", "Abram_1"),
    ),
    PersonaSpec(
        persona_id="jacob",
        is_featured=False,
        sort_order=20,
        name_fr="Jacob (Israël)",
        name_es="Jacob (Israel)",
        name_el="Ιακώβ",
        name_en="Jacob",
        role_summary_fr="Bénédictions patriarcales et dialogues",
        speaker_aliases=("jacob",),
        authored_books=(),
        person_verse_ids=("Jacob_1",),
    ),
    PersonaSpec(
        persona_id="joseph_son_jacob",
        is_featured=False,
        sort_order=21,
        name_fr="Joseph (fils de Jacob)",
        name_es="José (hijo de Jacob)",
        name_el="Ιωσήφ",
        name_en="Joseph (son of Jacob)",
        role_summary_fr="Dialogues en Égypte (Genèse 37–50)",
        speaker_aliases=("joseph", "joseph, son of jacob"),
        authored_books=(),
        person_verse_ids=("Joseph_1",),
    ),
    PersonaSpec(
        persona_id="joshua",
        is_featured=False,
        sort_order=22,
        name_fr="Josué",
        name_es="Josué",
        name_el="Ιησούς του Ναυή",
        name_en="Joshua",
        role_summary_fr="Livre de Josué et discours au peuple d'Israël",
        speaker_aliases=("joshua",),
        authored_books=("JOS",),
        person_verse_ids=("Joshua_1",),
    ),
    PersonaSpec(
        persona_id="samuel",
        is_featured=False,
        sort_order=23,
        name_fr="Samuel",
        name_es="Samuel",
        name_el="Σαμουήλ",
        name_en="Samuel",
        role_summary_fr="Prophète et juge d'Israël (1 Samuel)",
        speaker_aliases=("samuel",),
        authored_books=("JDG", "RUT"),
        person_verse_ids=("Samuel_2", "Samuel_1"),
    ),
    PersonaSpec(
        persona_id="elijah",
        is_featured=False,
        sort_order=24,
        name_fr="Élie",
        name_es="Elías",
        name_el="Ηλίας",
        name_en="Elijah",
        role_summary_fr="Prophète Élie (1-2 Rois)",
        speaker_aliases=("elijah",),
        authored_books=(),
        person_verse_ids=("Elijah_1",),
    ),
    PersonaSpec(
        persona_id="elisha",
        is_featured=False,
        sort_order=25,
        name_fr="Élisée",
        name_es="Eliseo",
        name_el="Ελισαίος",
        name_en="Elisha",
        role_summary_fr="Prophète Élisée (1-2 Rois)",
        speaker_aliases=("elisha",),
        authored_books=(),
        person_verse_ids=("Elisha_1",),
    ),
    PersonaSpec(
        persona_id="job",
        is_featured=False,
        sort_order=26,
        name_fr="Job",
        name_es="Job",
        name_el="Ιώβ",
        name_en="Job",
        role_summary_fr="Discours de Job face à l'épreuve",
        speaker_aliases=("job",),
        authored_books=(),
        person_verse_ids=("Job_1",),
    ),
    PersonaSpec(
        persona_id="aaron",
        is_featured=False,
        sort_order=27,
        name_fr="Aaron",
        name_es="Aarón",
        name_el="Ααρών",
        name_en="Aaron",
        role_summary_fr="Souverain sacrificateur, frère de Moïse",
        speaker_aliases=("aaron",),
        authored_books=(),
        person_verse_ids=("Aaron_1",),
    ),
    PersonaSpec(
        persona_id="saul_king",
        is_featured=False,
        sort_order=28,
        name_fr="Saül (Roi)",
        name_es="Saúl (Rey)",
        name_el="Σαούλ",
        name_en="Saul (King)",
        role_summary_fr="Premier roi d'Israël",
        speaker_aliases=("saul", "king saul"),
        authored_books=(),
        person_verse_ids=("Saul_1",),
    ),
    PersonaSpec(
        persona_id="nehemiah",
        is_featured=False,
        sort_order=29,
        name_fr="Néhémie",
        name_es="Nehemías",
        name_el="Νεεμίας",
        name_en="Nehemiah",
        role_summary_fr="Livre de Néhémie et prières de restauration",
        speaker_aliases=("nehemiah",),
        authored_books=("NEH",),
        person_verse_ids=("Nehemiah_1",),
    ),
    PersonaSpec(
        persona_id="ezra",
        is_featured=False,
        sort_order=30,
        name_fr="Esdras",
        name_es="Esdras",
        name_el="Έσδρας",
        name_en="Ezra",
        role_summary_fr="Livre d'Esdras (et Chroniques)",
        speaker_aliases=("ezra",),
        authored_books=("EZR",),
        person_verse_ids=("Ezra_1",),
    ),
    PersonaSpec(
        persona_id="mary_mother",
        is_featured=False,
        sort_order=31,
        name_fr="Marie (mère de Jésus)",
        name_es="María (madre de Jesús)",
        name_el="Μαρία",
        name_en="Mary (mother of Jesus)",
        role_summary_fr="Magnificat et dialogues dans les Évangiles",
        speaker_aliases=("mary", "mary, mother of jesus", "mary the mother of jesus"),
        authored_books=(),
        person_verse_ids=("Mary_1",),
    ),
    PersonaSpec(
        persona_id="stephen",
        is_featured=False,
        sort_order=32,
        name_fr="Étienne (Diacre)",
        name_es="Esteban",
        name_el="Στέφανος",
        name_en="Stephen",
        role_summary_fr="Discours devant le Sanhédrin (Actes 7)",
        speaker_aliases=("stephen",),
        authored_books=(),
        person_verse_ids=("Stephen_1",),
    ),
    PersonaSpec(
        persona_id="gabriel",
        is_featured=False,
        sort_order=33,
        name_fr="Gabriel (Ange)",
        name_es="Gabriel (Ángel)",
        name_el="Γαβριήλ",
        name_en="Gabriel (Angel)",
        role_summary_fr="Annonces prophétiques (Daniel, Luc)",
        speaker_aliases=("gabriel", "angel gabriel"),
        authored_books=(),
        person_verse_ids=("Gabriel_1",),
    ),
    PersonaSpec(
        persona_id="satan",
        is_featured=False,
        sort_order=34,
        name_fr="Satan / Le Tentateur",
        name_es="Satanás",
        name_el="Σατανάς",
        name_en="Satan",
        role_summary_fr="Interventions dans Job et la tentation de Jésus",
        speaker_aliases=("satan", "the devil", "devil", "serpent"),
        authored_books=(),
        person_verse_ids=("Satan_1",),
    ),
    PersonaSpec(
        persona_id="pilate",
        is_featured=False,
        sort_order=35,
        name_fr="Ponce Pilate",
        name_es="Poncio Pilato",
        name_el="Πόντιος Πιλάτος",
        name_en="Pontius Pilate",
        role_summary_fr="Procès de Jésus dans les Évangiles",
        speaker_aliases=("pilate", "pontius pilate"),
        authored_books=(),
        person_verse_ids=("Pilate_1",),
    ),
    PersonaSpec(
        persona_id="esther",
        is_featured=False,
        sort_order=36,
        name_fr="Esther",
        name_es="Ester",
        name_el="Εσθήρ",
        name_en="Esther",
        role_summary_fr="Reine Esther (Livre d'Esther)",
        speaker_aliases=("esther", "queen esther"),
        authored_books=(),
        person_verse_ids=("Esther_1",),
    ),
    PersonaSpec(
        persona_id="ruth",
        is_featured=False,
        sort_order=37,
        name_fr="Ruth",
        name_es="Rut",
        name_el="Ρουθ",
        name_en="Ruth",
        role_summary_fr="Dialogues du Livre de Ruth",
        speaker_aliases=("ruth",),
        authored_books=(),
        person_verse_ids=("Ruth_1",),
    ),
    PersonaSpec(
        persona_id="jonah",
        is_featured=False,
        sort_order=38,
        name_fr="Jonas (Prophète)",
        name_es="Jonás",
        name_el="Ιωνάς",
        name_en="Jonah",
        role_summary_fr="Livre de Jonas et prière dans le poisson",
        speaker_aliases=("jonah",),
        authored_books=("JON",),
        person_verse_ids=("Jonah_1",),
    ),
)

PERSONAS_BY_ID: dict[str, PersonaSpec] = {p.persona_id: p for p in FEATURED_AND_CORE_PERSONAS}

# Index inversé alias -> persona_id (et résolution contextuelle AT/NT pour homonymes comme Saul)
_ALIAS_TO_PERSONA: dict[str, str] = {}
for _p in FEATURED_AND_CORE_PERSONAS:
    for _alias in _p.speaker_aliases:
        # "saul" est roi dans l'AT et Paul dans le NT ; géré explicitement ci-dessous
        if _alias != "saul":
            _ALIAS_TO_PERSONA[_alias.lower()] = _p.persona_id

_PERSON_VERSE_TO_PERSONA: dict[str, str] = {}
for _p in FEATURED_AND_CORE_PERSONAS:
    for _pvid in _p.person_verse_ids:
        _PERSON_VERSE_TO_PERSONA[_pvid] = _p.persona_id

# Étiquettes bruitées ou trop génériques à écarter lors de l'extraction Clear-Bible
NOISY_SPEAKER_LABELS: frozenset[str] = frozenset({
    "", "word of", "man", "men", "woman", "people", "sons of", "children",
    "israel", "to jesus", "king", "the king", "a", "held fast", "eleazar",
    ".a.god", "jesus' disciples", "disciples", "crowd", "multitude",
})

_NON_NAME_PREFIXES = ("person who ", "two ", "a ", "an ", "the ")


def map_speaker_tokens(raw_label: str, fallback_fcbh: str = "", book_id: int | None = None) -> list[str]:
    """Associe une étiquette Clear-Bible/FCBH à zéro, un ou plusieurs persona_id normalisés."""
    candidates: list[str] = []
    source = raw_label.strip() or fallback_fcbh.strip()
    if not source:
        return candidates

    # Découpage sur virgules uniquement si ce n'est pas une apposition descriptive entre parenthèses
    # ex: "Moses,Aaron" -> ["Moses", "Aaron"], mais "Simon Peter (brother of Andrew, one of the Twelve)" reste entier
    parts: list[str] = []
    depth = 0
    buf: list[str] = []
    for ch in source:
        if ch == "(":
            depth += 1
        elif ch == ")" and depth > 0:
            depth -= 1
        if ch == "," and depth == 0:
            parts.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
    if buf:
        parts.append("".join(buf).strip())

    # Cas spécial d'apposition du type "James, brother of Jesus"
    whole_norm = re.sub(r"\s+", " ", source.lower()).strip()
    if whole_norm in _ALIAS_TO_PERSONA:
        return [_ALIAS_TO_PERSONA[whole_norm]]

    for part in parts:
        norm = re.sub(r"\s+", " ", part.lower()).strip()
        if not norm or norm in NOISY_SPEAKER_LABELS:
            continue
        if norm == "saul":
            if book_id is not None and book_id >= 40:
                pid = "paul"
            else:
                pid = "saul_king"
            if pid not in candidates:
                candidates.append(pid)
            continue
        if norm in _ALIAS_TO_PERSONA:
            pid = _ALIAS_TO_PERSONA[norm]
            if pid not in candidates:
                candidates.append(pid)
            continue
        # Vérification des préfixes avant parenthèses : "Abraham (Abram)"
        base = norm.split("(", 1)[0].strip()
        if base in _ALIAS_TO_PERSONA:
            pid = _ALIAS_TO_PERSONA[base]
            if pid not in candidates:
                candidates.append(pid)
    return candidates


def map_person_verse_id(person_id_raw: str) -> str | None:
    """Associe un identifiant BradyStephenson ('Moses_1', 'Jesus_1') au persona_id normalisé."""
    return _PERSON_VERSE_TO_PERSONA.get(person_id_raw.strip())
