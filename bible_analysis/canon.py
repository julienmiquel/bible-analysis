"""Référentiel canonique des 66 livres de la Bible (MT-TR-66) et parsing de références."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class BookSpec:
    """Métadonnées canoniques et multilingues d'un livre biblique."""

    book_id: int
    testament: str  # "OT" ou "NT"
    category_key: str
    usfm_code: str
    osis_code: str
    chapter_count: int
    name_fr: str
    name_es: str
    name_el: str
    name_en: str
    abbrev_fr: str
    abbrev_es: str
    abbrev_el: str
    abbrev_en: str


BOOK_CATEGORIES: dict[str, dict[str, str]] = {
    "pentateuch": {
        "fr": "Pentateuque",
        "es": "Pentateuco",
        "el": "Πεντάτευχος",
        "en": "Pentateuch",
    },
    "historical": {
        "fr": "Livres historiques",
        "es": "Libros históricos",
        "el": "Ιστορικά Βιβλία",
        "en": "Historical Books",
    },
    "poetic": {
        "fr": "Livres poétiques et sapientiaux",
        "es": "Libros poéticos y sapienciales",
        "el": "Ποιητικά Βιβλία",
        "en": "Wisdom & Poetry",
    },
    "major_prophets": {
        "fr": "Grands prophètes",
        "es": "Profetas mayores",
        "el": "Μεγάλοι Προφήτες",
        "en": "Major Prophets",
    },
    "minor_prophets": {
        "fr": "Petits prophètes",
        "es": "Profetas menores",
        "el": "Μικροί Προφήτες",
        "en": "Minor Prophets",
    },
    "gospels_acts": {
        "fr": "Évangiles & Actes",
        "es": "Evangelios y Hechos",
        "el": "Ευαγγέλια & Πράξεις",
        "en": "Gospels & Acts",
    },
    "pauline_epistles": {
        "fr": "Épîtres de Paul",
        "es": "Epístolas paulinas",
        "el": "Επιστολές Παύλου",
        "en": "Pauline Epistles",
    },
    "general_epistles": {
        "fr": "Épîtres générales",
        "es": "Epístolas generales",
        "el": "Καθολικές Επιστολές",
        "en": "General Epistles",
    },
    "apocalypse": {
        "fr": "Apocalypse",
        "es": "Apocalipsis",
        "el": "Αποκάλυψη",
        "en": "Revelation",
    },
}


BOOKS: tuple[BookSpec, ...] = (
    # --- ANCIEN TESTAMENT (1..39) ---
    BookSpec(1, "OT", "pentateuch", "GEN", "Gen", 50, "Genèse", "Génesis", "Γένεσις", "Genesis", "Gn", "Gn", "Γέν", "Gen"),
    BookSpec(2, "OT", "pentateuch", "EXO", "Exod", 40, "Exode", "Éxodo", "Έξοδος", "Exodus", "Ex", "Éx", "Έξ", "Exod"),
    BookSpec(3, "OT", "pentateuch", "LEV", "Lev", 27, "Lévitique", "Levítico", "Λευιτικόν", "Leviticus", "Lv", "Lv", "Λευ", "Lev"),
    BookSpec(4, "OT", "pentateuch", "NUM", "Num", 36, "Nombres", "Números", "Αριθμοί", "Numbers", "Nb", "Nm", "Αρ", "Num"),
    BookSpec(5, "OT", "pentateuch", "DEU", "Deut", 34, "Deutéronome", "Deuteronomio", "Δευτερονόμιον", "Deuteronomy", "Dt", "Dt", "Δευτ", "Deut"),
    BookSpec(6, "OT", "historical", "JOS", "Josh", 24, "Josué", "Josué", "Ιησούς του Ναυή", "Joshua", "Jos", "Jos", "Ιησ", "Josh"),
    BookSpec(7, "OT", "historical", "JDG", "Judg", 21, "Juges", "Jueces", "Κριταί", "Judges", "Jg", "Jue", "Κρ", "Judg"),
    BookSpec(8, "OT", "historical", "RUT", "Ruth", 4, "Ruth", "Rut", "Ρουθ", "Ruth", "Rt", "Rt", "Ρουθ", "Ruth"),
    BookSpec(9, "OT", "historical", "1SA", "1Sam", 31, "1 Samuel", "1 Samuel", "Α΄ Σαμουήλ", "1 Samuel", "1S", "1S", "Α΄Σαμ", "1Sam"),
    BookSpec(10, "OT", "historical", "2SA", "2Sam", 24, "2 Samuel", "2 Samuel", "Β΄ Σαμουήλ", "2 Samuel", "2S", "2S", "Β΄Σαμ", "2Sam"),
    BookSpec(11, "OT", "historical", "1KI", "1Kgs", 22, "1 Rois", "1 Reyes", "Α΄ Βασιλέων", "1 Kings", "1R", "1R", "Α΄Βασ", "1Kgs"),
    BookSpec(12, "OT", "historical", "2KI", "2Kgs", 25, "2 Rois", "2 Reyes", "Β΄ Βασιλέων", "2 Kings", "2R", "2R", "Β΄Βασ", "2Kgs"),
    BookSpec(13, "OT", "historical", "1CH", "1Chr", 29, "1 Chroniques", "1 Crónicas", "Α΄ Χρονικών", "1 Chronicles", "1Ch", "1Cr", "Α΄Χρ", "1Chr"),
    BookSpec(14, "OT", "historical", "2CH", "2Chr", 36, "2 Chroniques", "2 Crónicas", "Β΄ Χρονικών", "2 Chronicles", "2Ch", "2Cr", "Β΄Χρ", "2Chr"),
    BookSpec(15, "OT", "historical", "EZR", "Ezra", 10, "Esdras", "Esdras", "Έσδρας", "Ezra", "Esd", "Esd", "Έσδ", "Ezra"),
    BookSpec(16, "OT", "historical", "NEH", "Neh", 13, "Néhémie", "Nehemías", "Νεεμίας", "Nehemiah", "Né", "Neh", "Νεεμ", "Neh"),
    BookSpec(17, "OT", "historical", "EST", "Esth", 10, "Esther", "Ester", "Εσθήρ", "Esther", "Est", "Est", "Εσθ", "Esth"),
    BookSpec(18, "OT", "poetic", "JOB", "Job", 42, "Job", "Job", "Ιώβ", "Job", "Jb", "Job", "Ιώβ", "Job"),
    BookSpec(19, "OT", "poetic", "PSA", "Ps", 150, "Psaumes", "Salmos", "Ψαλμοί", "Psalms", "Ps", "Sal", "Ψαλμ", "Ps"),
    BookSpec(20, "OT", "poetic", "PRO", "Prov", 31, "Proverbes", "Proverbios", "Παροιμίαι", "Proverbs", "Pr", "Pr", "Παρ", "Prov"),
    BookSpec(21, "OT", "poetic", "ECC", "Eccl", 12, "Ecclésiaste", "Eclesiastés", "Εκκλησιαστής", "Ecclesiastes", "Ec", "Ec", "Εκκλ", "Eccl"),
    BookSpec(22, "OT", "poetic", "SNG", "Song", 8, "Cantique des cantiques", "Cantares", "Άσμα Ασμάτων", "Song of Solomon", "Ct", "Cnt", "Άσμ", "Song"),
    BookSpec(23, "OT", "major_prophets", "ISA", "Isa", 66, "Ésaïe", "Isaías", "Ησαΐας", "Isaiah", "És", "Is", "Ησ", "Isa"),
    BookSpec(24, "OT", "major_prophets", "JER", "Jer", 52, "Jérémie", "Jeremías", "Ιερεμίας", "Jeremiah", "Jr", "Jer", "Ιερ", "Jer"),
    BookSpec(25, "OT", "major_prophets", "LAM", "Lam", 5, "Lamentations", "Lamentaciones", "Θρήνοι Ιερεμίου", "Lamentations", "Lm", "Lm", "Θρ", "Lam"),
    BookSpec(26, "OT", "major_prophets", "EZK", "Ezek", 48, "Ézéchiel", "Ezequiel", "Ιεζεκιήλ", "Ezekiel", "Éz", "Ez", "Ιεζ", "Ezek"),
    BookSpec(27, "OT", "major_prophets", "DAN", "Dan", 12, "Daniel", "Daniel", "Δανιήλ", "Daniel", "Dn", "Dn", "Δαν", "Dan"),
    BookSpec(28, "OT", "minor_prophets", "HOS", "Hos", 14, "Osée", "Oseas", "Ωσηέ", "Hosea", "Os", "Os", "Ωσ", "Hos"),
    BookSpec(29, "OT", "minor_prophets", "JOL", "Joel", 3, "Joël", "Joel", "Ιωήλ", "Joel", "Jl", "Jl", "Ιωήλ", "Joel"),
    BookSpec(30, "OT", "minor_prophets", "AMO", "Amos", 9, "Amos", "Amós", "Αμώς", "Amos", "Am", "Am", "Αμ", "Amos"),
    BookSpec(31, "OT", "minor_prophets", "OBA", "Obad", 1, "Abdias", "Abdías", "Αβδιού", "Obadiah", "Ab", "Abd", "Αβδ", "Obad"),
    BookSpec(32, "OT", "minor_prophets", "JON", "Jonah", 4, "Jonas", "Jonás", "Ιωνάς", "Jonah", "Jon", "Jon", "Ιων", "Jonah"),
    BookSpec(33, "OT", "minor_prophets", "MIC", "Mic", 7, "Michée", "Miqueas", "Μιχαίας", "Micah", "Mi", "Mi", "Μιχ", "Mic"),
    BookSpec(34, "OT", "minor_prophets", "NAM", "Nah", 3, "Nahum", "Nahúm", "Ναούμ", "Nahum", "Na", "Nah", "Ναούμ", "Nah"),
    BookSpec(35, "OT", "minor_prophets", "HAB", "Hab", 3, "Habakuk", "Habacuc", "Αββακούμ", "Habakkuk", "Ha", "Hab", "Αββ", "Hab"),
    BookSpec(36, "OT", "minor_prophets", "ZEP", "Zeph", 3, "Sophonie", "Sofonías", "Σοφονίας", "Zephaniah", "So", "Sof", "Σοφ", "Zeph"),
    BookSpec(37, "OT", "minor_prophets", "HAG", "Hag", 2, "Aggée", "Hageo", "Αγγαίος", "Haggai", "Ag", "Hag", "Αγγ", "Hag"),
    BookSpec(38, "OT", "minor_prophets", "ZEC", "Zech", 14, "Zacharie", "Zacarías", "Ζαχαρίας", "Zechariah", "Za", "Zac", "Ζαχ", "Zech"),
    BookSpec(39, "OT", "minor_prophets", "MAL", "Mal", 4, "Malachie", "Malaquías", "Μαλαχίας", "Malachi", "Ml", "Mal", "Μαλ", "Mal"),
    # --- NOUVEAU TESTAMENT (40..66) ---
    BookSpec(40, "NT", "gospels_acts", "MAT", "Matt", 28, "Matthieu", "Mateo", "Κατά Ματθαίον", "Matthew", "Mt", "Mt", "Ματθ", "Matt"),
    BookSpec(41, "NT", "gospels_acts", "MRK", "Mark", 16, "Marc", "Marcos", "Κατά Μάρκον", "Mark", "Mc", "Mr", "Μάρκ", "Mark"),
    BookSpec(42, "NT", "gospels_acts", "LUK", "Luke", 24, "Luc", "Lucas", "Κατά Λουκάν", "Luke", "Lc", "Lc", "Λουκ", "Luke"),
    BookSpec(43, "NT", "gospels_acts", "JHN", "John", 21, "Jean", "Juan", "Κατά Ιωάννην", "John", "Jn", "Jn", "Ιωάν", "John"),
    BookSpec(44, "NT", "gospels_acts", "ACT", "Acts", 28, "Actes des Apôtres", "Hechos", "Πράξεις Αποστόλων", "Acts", "Ac", "Hch", "Πράξ", "Acts"),
    BookSpec(45, "NT", "pauline_epistles", "ROM", "Rom", 16, "Romains", "Romanos", "Προς Ρωμαίους", "Romans", "Rm", "Ro", "Ρωμ", "Rom"),
    BookSpec(46, "NT", "pauline_epistles", "1CO", "1Cor", 16, "1 Corinthiens", "1 Corintios", "Α΄ Κορινθίους", "1 Corinthians", "1Co", "1Co", "Α΄Κορ", "1Cor"),
    BookSpec(47, "NT", "pauline_epistles", "2CO", "2Cor", 13, "2 Corinthiens", "2 Corintios", "Β΄ Κορινθίους", "2 Corinthians", "2Co", "2Co", "Β΄Κορ", "2Cor"),
    BookSpec(48, "NT", "pauline_epistles", "GAL", "Gal", 6, "Galates", "Gálatas", "Προς Γαλάτας", "Galatians", "Ga", "Gá", "Γαλ", "Gal"),
    BookSpec(49, "NT", "pauline_epistles", "EPH", "Eph", 6, "Éphésiens", "Efesios", "Προς Εφεσίους", "Ephesians", "Ép", "Ef", "Εφ", "Eph"),
    BookSpec(50, "NT", "pauline_epistles", "PHP", "Phil", 4, "Philippiens", "Filipenses", "Προς Φιλιππησίους", "Philippians", "Ph", "Fil", "Φιλ", "Phil"),
    BookSpec(51, "NT", "pauline_epistles", "COL", "Col", 4, "Colossiens", "Colosenses", "Προς Κολοσσαείς", "Colossians", "Col", "Col", "Κολ", "Col"),
    BookSpec(52, "NT", "pauline_epistles", "1TH", "1Thess", 5, "1 Thessaloniciens", "1 Tesalonicenses", "Α΄ Θεσσαλονικείς", "1 Thessalonians", "1Th", "1Ts", "Α΄Θεσ", "1Thess"),
    BookSpec(53, "NT", "pauline_epistles", "2TH", "2Thess", 3, "2 Thessaloniciens", "2 Tesalonicenses", "Β΄ Θεσσαλονικείς", "2 Thessalonians", "2Th", "2Ts", "Β΄Θεσ", "2Thess"),
    BookSpec(54, "NT", "pauline_epistles", "1TI", "1Tim", 6, "1 Timothée", "1 Timoteo", "Α΄ Τιμόθεον", "1 Timothy", "1Ti", "1Ti", "Α΄Τιμ", "1Tim"),
    BookSpec(55, "NT", "pauline_epistles", "2TI", "2Tim", 4, "2 Timothée", "2 Timoteo", "Β΄ Τιμόθεον", "2 Timothy", "2Ti", "2Ti", "Β΄Τιμ", "2Tim"),
    BookSpec(56, "NT", "pauline_epistles", "TIT", "Titus", 3, "Tite", "Tito", "Προς Τίτον", "Titus", "Tt", "Tit", "Τίτ", "Titus"),
    BookSpec(57, "NT", "pauline_epistles", "PHM", "Phlm", 1, "Philémon", "Filemón", "Προς Φιλήμονα", "Philemon", "Phm", "Flm", "Φιλμ", "Phlm"),
    BookSpec(58, "NT", "general_epistles", "HEB", "Heb", 13, "Hébreux", "Hebreos", "Προς Εβραίους", "Hebrews", "Hé", "He", "Εβρ", "Heb"),
    BookSpec(59, "NT", "general_epistles", "JAS", "Jas", 5, "Jacques", "Santiago", "Ιακώβου", "James", "Jc", "Stg", "Ιακ", "Jas"),
    BookSpec(60, "NT", "general_epistles", "1PE", "1Pet", 5, "1 Pierre", "1 Pedro", "Α΄ Πέτρου", "1 Peter", "1P", "1P", "Α΄Πέτ", "1Pet"),
    BookSpec(61, "NT", "general_epistles", "2PE", "2Pet", 3, "2 Pierre", "2 Pedro", "Β΄ Πέτρου", "2 Peter", "2P", "2P", "Β΄Πέτ", "2Pet"),
    BookSpec(62, "NT", "general_epistles", "1JN", "1John", 5, "1 Jean", "1 Juan", "Α΄ Ιωάννου", "1 John", "1Jn", "1Jn", "Α΄Ιω", "1John"),
    BookSpec(63, "NT", "general_epistles", "2JN", "2John", 1, "2 Jean", "2 Juan", "Β΄ Ιωάννου", "2 John", "2Jn", "2Jn", "Β΄Ιω", "2John"),
    BookSpec(64, "NT", "general_epistles", "3JN", "3John", 1, "3 Jean", "3 Juan", "Γ΄ Ιωάννου", "3 John", "3Jn", "3Jn", "Γ΄Ιω", "3John"),
    BookSpec(65, "NT", "general_epistles", "JUD", "Jude", 1, "Jude", "Judas", "Ιούδα", "Jude", "Jd", "Jud", "Ιούδ", "Jude"),
    BookSpec(66, "NT", "apocalypse", "REV", "Rev", 22, "Apocalypse", "Apocalipsis", "Αποκάλυψις Ιωάννου", "Revelation", "Ap", "Ap", "Αποκ", "Rev"),
)

BOOKS_BY_ID: dict[int, BookSpec] = {b.book_id: b for b in BOOKS}
BOOKS_BY_USFM: dict[str, BookSpec] = {b.usfm_code: b for b in BOOKS}
BOOKS_BY_OSIS: dict[str, BookSpec] = {b.osis_code: b for b in BOOKS}

# Table unifiée de résolution d'alias (USFM, OSIS, variantes scrollmapper / Nave / Clear-Bible)
BOOK_ALIASES: dict[str, BookSpec] = {}
for _b in BOOKS:
    for _key in (
        _b.usfm_code,
        _b.osis_code,
        _b.name_en,
        _b.abbrev_en,
    ):
        BOOK_ALIASES[_key.lower()] = _b

_EXTRA_ALIASES: dict[str, str] = {
    "ge": "GEN", "gn": "GEN",
    "ex": "EXO", "exo": "EXO",
    "le": "LEV", "lv": "LEV",
    "nu": "NUM", "nm": "NUM", "nb": "NUM",
    "de": "DEU", "dt": "DEU",
    "jos": "JOS", "jsh": "JOS",
    "jdg": "JDG", "jg": "JDG", "jdgs": "JDG",
    "ru": "RUT", "rth": "RUT",
    "1sa": "1SA", "i samuel": "1SA", "1 samuel": "1SA", "1sm": "1SA",
    "2sa": "2SA", "ii samuel": "2SA", "2 samuel": "2SA", "2sm": "2SA",
    "1ki": "1KI", "i kings": "1KI", "1 kings": "1KI", "1kg": "1KI",
    "2ki": "2KI", "ii kings": "2KI", "2 kings": "2KI", "2kg": "2KI",
    "1ch": "1CH", "i chronicles": "1CH", "1 chronicles": "1CH",
    "2ch": "2CH", "ii chronicles": "2CH", "2 chronicles": "2CH",
    "ezr": "EZR", "ez": "EZR",
    "ne": "NEH",
    "es": "EST",
    "jb": "JOB",
    "ps": "PSA", "psa": "PSA", "psm": "PSA", "pss": "PSA", "psalm": "PSA",
    "pr": "PRO", "prv": "PRO",
    "ec": "ECC", "qo": "ECC", "qoh": "ECC",
    "so": "SNG", "sos": "SNG", "sol": "SNG", "cant": "SNG", "song of songs": "SNG",
    "is": "ISA",
    "je": "JER", "jr": "JER",
    "la": "LAM",
    "eze": "EZK", "ezek": "EZK",
    "da": "DAN", "dn": "DAN",
    "ho": "HOS",
    "joe": "JOL", "jl": "JOL",
    "am": "AMO",
    "ob": "OBA",
    "jnh": "JON", "jon": "JON",
    "mi": "MIC", "mc": "MIC",
    "na": "NAM", "nah": "NAM",
    "hb": "HAB",
    "zep": "ZEP", "zp": "ZEP",
    "hg": "HAG",
    "zec": "ZEC", "zc": "ZEC",
    "ml": "MAL",
    "mt": "MAT",
    "mk": "MRK", "mr": "MRK",
    "lk": "LUK", "lu": "LUK",
    "jn": "JHN", "joh": "JHN",
    "ac": "ACT",
    "ro": "ROM", "rm": "ROM",
    "1co": "1CO", "i corinthians": "1CO", "1 corinthians": "1CO",
    "2co": "2CO", "ii corinthians": "2CO", "2 corinthians": "2CO",
    "ga": "GAL",
    "ep": "EPH",
    "php": "PHP", "pp": "PHP",
    "co": "COL",
    "1th": "1TH", "i thessalonians": "1TH", "1 thessalonians": "1TH",
    "2th": "2TH", "ii thessalonians": "2TH", "2 thessalonians": "2TH",
    "1ti": "1TI", "i timothy": "1TI", "1 timothy": "1TI", "1tm": "1TI",
    "2ti": "2TI", "ii timothy": "2TI", "2 timothy": "2TI", "2tm": "2TI",
    "ti": "TIT",
    "phm": "PHM", "pm": "PHM", "philem": "PHM",
    "he": "HEB",
    "ja": "JAS", "jm": "JAS",
    "1pe": "1PE", "i peter": "1PE", "1 peter": "1PE", "1pt": "1PE",
    "2pe": "2PE", "ii peter": "2PE", "2 peter": "2PE", "2pt": "2PE",
    "1jn": "1JN", "i john": "1JN", "1 john": "1JN", "1jo": "1JN",
    "2jn": "2JN", "ii john": "2JN", "2 john": "2JN", "2jo": "2JN",
    "3jn": "3JN", "iii john": "3JN", "3 john": "3JN", "3jo": "3JN",
    "jde": "JUD", "revelation of john": "REV", "revelation": "REV", "re": "REV", "rv": "REV",
    "song of solomon": "SNG",
}
for _alias, _usfm in _EXTRA_ALIASES.items():
    BOOK_ALIASES[_alias] = BOOKS_BY_USFM[_usfm]


def resolve_book(token: str) -> BookSpec | None:
    """Résout un code ou nom de livre (USFM, OSIS, KJV) vers son BookSpec."""
    clean = token.strip().rstrip(".")
    if not clean:
        return None
    if clean in BOOKS_BY_USFM:
        return BOOKS_BY_USFM[clean]
    if clean in BOOKS_BY_OSIS:
        return BOOKS_BY_OSIS[clean]
    return BOOK_ALIASES.get(clean.lower())


_OSIS_SINGLE_RE = re.compile(r"^([1-3]?[A-Za-z]+)\.(\d+)(?:\.(\d+))?$")
_USFM_REF_RE = re.compile(r"^([1-3]?[A-Za-z]{2,4})\s+(\d+)(?::(\d+))?$")


class VerseIndex:
    """Index canonique bidirectionnel des 31 102 versets de la Bible (1..31102)."""

    def __init__(self, verses: list[tuple[int, int, int, int]]) -> None:
        """Construit l'index à partir d'une liste de (verse_id, book_id, chapter, verse)."""
        self.verses = verses
        self.bcv_to_vid: dict[tuple[int, int, int], int] = {}
        self.usfm_to_vid: dict[str, int] = {}
        self.osis_to_vid: dict[str, int] = {}
        self.book_bounds: dict[int, tuple[int, int]] = {}
        self.chapter_bounds: dict[tuple[int, int], tuple[int, int]] = {}
        self.chapter_max_verse: dict[tuple[int, int], int] = {}
        self.vid_to_bcv: dict[int, tuple[int, int, int]] = {}

        for vid, book_id, chapter, verse in verses:
            spec = BOOKS_BY_ID[book_id]
            self.bcv_to_vid[(book_id, chapter, verse)] = vid
            self.vid_to_bcv[vid] = (book_id, chapter, verse)
            self.usfm_to_vid[f"{spec.usfm_code} {chapter}:{verse}"] = vid
            self.osis_to_vid[f"{spec.osis_code}.{chapter}.{verse}"] = vid

            if book_id not in self.book_bounds:
                self.book_bounds[book_id] = (vid, vid)
            else:
                lo, hi = self.book_bounds[book_id]
                self.book_bounds[book_id] = (min(lo, vid), max(hi, vid))

            ckey = (book_id, chapter)
            if ckey not in self.chapter_bounds:
                self.chapter_bounds[ckey] = (vid, vid)
                self.chapter_max_verse[ckey] = verse
            else:
                lo, hi = self.chapter_bounds[ckey]
                self.chapter_bounds[ckey] = (min(lo, vid), max(hi, vid))
                if verse > self.chapter_max_verse[ckey]:
                    self.chapter_max_verse[ckey] = verse

    def resolve_osis_endpoint(self, token: str, is_end: bool = False) -> int | None:
        """Résout un point d'ancrage OSIS ('Exod.20.1', 'Exod.20', 'Jude.4')."""
        m = _OSIS_SINGLE_RE.match(token.strip())
        if not m:
            return None
        book = resolve_book(m.group(1))
        if book is None:
            return None
        num1 = int(m.group(2))
        num2 = int(m.group(3)) if m.group(3) is not None else None

        if num2 is None:
            if book.chapter_count == 1:
                # Livres à 1 chapitre parfois notés "Jude.4"
                return self.bcv_to_vid.get((book.book_id, 1, num1))
            bounds = self.chapter_bounds.get((book.book_id, num1))
            if bounds is None:
                return None
            return bounds[1] if is_end else bounds[0]

        vid = self.bcv_to_vid.get((book.book_id, num1, num2))
        if vid is not None:
            return vid
        # Borne si le verset dépasse légèrement le maximum du chapitre canonique
        bounds = self.chapter_bounds.get((book.book_id, num1))
        if bounds is not None and is_end:
            return bounds[1]
        return None

    def expand_osis_spec(self, osis_spec: str) -> list[int]:
        """Convertit une spécification OSIS (simple, plage ou liste) en liste de verse_id."""
        if not osis_spec:
            return []
        result: list[int] = []
        seen: set[int] = set()
        for raw_part in osis_spec.split(","):
            part = raw_part.strip()
            if not part:
                continue
            if "-" in part:
                left, right = part.split("-", 1)
                start_vid = self.resolve_osis_endpoint(left, is_end=False)
                end_vid = self.resolve_osis_endpoint(right, is_end=True)
                if start_vid is not None and end_vid is not None and start_vid <= end_vid:
                    for vid in range(start_vid, end_vid + 1):
                        if vid not in seen:
                            seen.add(vid)
                            result.append(vid)
            else:
                # Peut être un chapitre entier ("Exod.20") ou un verset ("Gal.5.14")
                m = _OSIS_SINGLE_RE.match(part)
                if m and m.group(3) is None:
                    book = resolve_book(m.group(1))
                    if book and book.chapter_count > 1:
                        bounds = self.chapter_bounds.get((book.book_id, int(m.group(2))))
                        if bounds:
                            for vid in range(bounds[0], bounds[1] + 1):
                                if vid not in seen:
                                    seen.add(vid)
                                    result.append(vid)
                        continue
                vid = self.resolve_osis_endpoint(part, is_end=False)
                if vid is not None and vid not in seen:
                    seen.add(vid)
                    result.append(vid)
        return result

    def resolve_usfm_ref(self, ref: str, is_end: bool = False) -> int | None:
        """Résout une référence USFM ('GEN 1:3', 'GEN 1')."""
        clean = ref.strip()
        if clean in self.usfm_to_vid:
            return self.usfm_to_vid[clean]
        m = _USFM_REF_RE.match(clean)
        if not m:
            return None
        book = resolve_book(m.group(1))
        if book is None:
            return None
        chap = int(m.group(2))
        if m.group(3) is None:
            bounds = self.chapter_bounds.get((book.book_id, chap))
            return None if bounds is None else (bounds[1] if is_end else bounds[0])
        vs = int(m.group(3))
        vid = self.bcv_to_vid.get((book.book_id, chap, vs))
        if vid is not None:
            return vid
        bounds = self.chapter_bounds.get((book.book_id, chap))
        if bounds is not None and is_end:
            return bounds[1]
        return None

    def expand_usfm_range(self, start_ref: str, end_ref: str | None = None) -> list[int]:
        """Étend une plage USFM [start_ref, end_ref] en liste de verse_id."""
        start_vid = self.resolve_usfm_ref(start_ref, is_end=False)
        if start_vid is None:
            return []
        if not end_ref or end_ref.strip() == start_ref.strip():
            return [start_vid]
        end_vid = self.resolve_usfm_ref(end_ref, is_end=True)
        if end_vid is None or end_vid < start_vid:
            return [start_vid]
        return list(range(start_vid, end_vid + 1))
