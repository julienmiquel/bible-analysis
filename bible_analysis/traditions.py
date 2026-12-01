"""Registre des traditions religieuses, canons étendus et grands courants de pensée."""

from __future__ import annotations

from dataclasses import dataclass

from bible_analysis.canon import BookSpec
from bible_analysis.personas import PersonaSpec


@dataclass(frozen=True)
class TraditionSpec:
    """Définition d'une tradition, confession chrétienne ou courant de pensée filtrable."""

    tradition_id: str
    sort_order: int
    family: str  # "biblical_canon" | "world_wisdom"
    icon: str
    color_hex: str
    name_fr: str
    name_es: str
    name_el: str
    name_en: str
    description_fr: str
    default_book_id: int


TRADITIONS: tuple[TraditionSpec, ...] = (
    TraditionSpec(
        tradition_id="christianity",
        sort_order=1,
        family="biblical_canon",
        icon="✝️",
        color_hex="#2563eb",
        name_fr="Christianisme (Tous courants)",
        name_es="Cristianismo (General)",
        name_el="Χριστιανισμός (Γενικά)",
        name_en="Christianity (All)",
        description_fr="Ensemble des textes bibliques chrétiens : Ancien Testament, Deutérocanoniques / Septante et Nouveau Testament (78 livres).",
        default_book_id=43,
    ),
    TraditionSpec(
        tradition_id="protestant",
        sort_order=2,
        family="biblical_canon",
        icon="📖",
        color_hex="#1d4ed8",
        name_fr="Protestant (Canon 66 MT-TR)",
        name_es="Protestante (Canon 66)",
        name_el="Προτεσταντικός (Κανόνας 66)",
        name_en="Protestant (66-Book Canon)",
        description_fr="Canon réformé strict à 66 livres : 39 livres hébreux (Texte Massorétique) et 27 livres grecs (Textus Receptus).",
        default_book_id=45,
    ),
    TraditionSpec(
        tradition_id="evangelical",
        sort_order=3,
        family="biblical_canon",
        icon="🔥",
        color_hex="#0284c7",
        name_fr="Évangélique (Canon 66)",
        name_es="Evangélico (Canon 66)",
        name_el="Ευαγγελικός (Κανόνας 66)",
        name_en="Evangelical (66-Book Canon)",
        description_fr="Lecture centrée sur les 66 livres canoniques (Sola Scriptura, conversion, Évangiles et Épîtres).",
        default_book_id=43,
    ),
    TraditionSpec(
        tradition_id="catholic",
        sort_order=4,
        family="biblical_canon",
        icon="⛪",
        color_hex="#7c3aed",
        name_fr="Catholique (Canon 73)",
        name_es="Católico (Canon 73)",
        name_el="Καθολικός (Κανόνας 73)",
        name_en="Catholic (73-Book Canon)",
        description_fr="Canon catholique à 73 livres incluant les 7 livres deutérocanoniques (Tobie, Judith, Sagesse, Siracide, Baruch, 1–2 Maccabées).",
        default_book_id=103,
    ),
    TraditionSpec(
        tradition_id="orthodox",
        sort_order=5,
        family="biblical_canon",
        icon="☦️",
        color_hex="#b45309",
        name_fr="Orthodoxe (Septante 78)",
        name_es="Ortodoxo (Septuaginta 78)",
        name_el="Ορθόδοξος (Ο' 78)",
        name_en="Orthodox (LXX 78-Book Canon)",
        description_fr="Canon orthodoxe étendu de la Septante : 66 livres + 7 deutérocanoniques + 1 Esdras, 3–4 Maccabées, Manassé et Psaume 151.",
        default_book_id=104,
    ),
    TraditionSpec(
        tradition_id="judaism",
        sort_order=6,
        family="biblical_canon",
        icon="✡️",
        color_hex="#0369a1",
        name_fr="Judaïsme (Tanakh & Mishna)",
        name_es="Judaísmo (Tanaj y Mishná)",
        name_el="Ιουδαϊσμός (Τανάκ & Μίσνα)",
        name_en="Judaism (Tanakh & Mishnah)",
        description_fr="Les 39 livres de la Bible hébraïque (Torah, Neviim, Ketouvim) accompagnés du traité éthique Pirkei Avot (Maximes des Pères).",
        default_book_id=201,
    ),
    TraditionSpec(
        tradition_id="toltec",
        sort_order=7,
        family="world_wisdom",
        icon="🦅",
        color_hex="#d97706",
        name_fr="Sagesse Toltèque & Accords",
        name_es="Sabiduría Tolteca y Acuerdos",
        name_el="Τολτεκική Σοφία & Συμφωνίες",
        name_en="Toltec Wisdom & Agreements",
        description_fr="Synthèse analytique des 5 Accords Toltèques (parole impeccable, liberté intérieure) et discours moraux nahuas Huehuetlahtolli.",
        default_book_id=202,
    ),
    TraditionSpec(
        tradition_id="greek_mythology",
        sort_order=8,
        family="world_wisdom",
        icon="⚡",
        color_hex="#e11d48",
        name_fr="Mythologie Grecque",
        name_es="Mitología Griega",
        name_el="Ελληνική Μυθολογία",
        name_en="Greek Mythology",
        description_fr="Récits fondateurs d'Hésiode (Théogonie, Travaux et Jours) et épopées d'Homère (Iliade, Odyssée) sur le destin, l'hybris et les dieux.",
        default_book_id=204,
    ),
    TraditionSpec(
        tradition_id="greek_philosophy",
        sort_order=9,
        family="world_wisdom",
        icon="🏛️",
        color_hex="#0d9488",
        name_fr="Philosophie Grecque & Stoïcisme",
        name_es="Filosofía Griega y Estoicismo",
        name_el="Ελληνική Φιλοσοφία & Στωικισμός",
        name_en="Greek Philosophy & Stoicism",
        description_fr="Platon (Socrate), Aristote, Épictète, Marc Aurèle et 4 Maccabées (rencontre entre judaïsme et raison stoïcienne).",
        default_book_id=207,
    ),
    TraditionSpec(
        tradition_id="eastern_tao_confucian",
        sort_order=10,
        family="world_wisdom",
        icon="☯️",
        color_hex="#059669",
        name_fr="Taoïsme & Confucianisme",
        name_es="Taoísmo y Confucianismo",
        name_el="Ταοϊσμός & Κομφουκιανισμός",
        name_en="Taoism & Confucianism",
        description_fr="Tao Te King de Lao Tseu (non-agir, harmonie) et Entretiens de Confucius (vertu Ren, piété filiale, justesse).",
        default_book_id=212,
    ),
    TraditionSpec(
        tradition_id="buddhism_hinduism",
        sort_order=11,
        family="world_wisdom",
        icon="🪷",
        color_hex="#ea580c",
        name_fr="Bouddhisme & Hindouisme",
        name_es="Budismo e Hinduismo",
        name_el="Βουδισμός & Ινδουισμός",
        name_en="Buddhism & Hinduism",
        description_fr="Le Dhammapada (voie du milieu, maîtrise de l'esprit, compassion) et la Bhagavad-Gîtâ / Upanishads (Dharma, action désintéressée).",
        default_book_id=214,
    ),
    TraditionSpec(
        tradition_id="islam",
        sort_order=12,
        family="world_wisdom",
        icon="☪️",
        color_hex="#15803d",
        name_fr="Islam & Sagesse Soufie",
        name_es="Islam y Sabiduría Sufí",
        name_el="Ισλάμ & Σοφία Σούφι",
        name_en="Islam & Sufi Wisdom",
        description_fr="Sourates majeures du Coran (Al-Fatiha, Lumière, Miséricorde, figures d'Abraham et de Jésus) et traditions spirituelles soufies.",
        default_book_id=216,
    ),
    TraditionSpec(
        tradition_id="ancient_modern_thought",
        sort_order=13,
        family="world_wisdom",
        icon="📜",
        color_hex="#4f46e5",
        name_fr="Sagesses Antiques & Philo Moderne",
        name_es="Sabidurías Antiguas y Filo Moderna",
        name_el="Αρχαία & Νεότερη Φιλοσοφία",
        name_en="Ancient & Modern Philosophy",
        description_fr="Épopée de Gilgamesh, Maximes de Ptahhotep, et jalons de la pensée moderne (Montaigne, Pascal, Spinoza, Kant, Nietzsche).",
        default_book_id=218,
    ),
)

TRADITIONS_BY_ID: dict[str, TraditionSpec] = {t.tradition_id: t for t in TRADITIONS}

EXTENDED_BOOK_CATEGORIES: dict[str, dict[str, str]] = {
    "deuterocanon": {
        "fr": "Deutérocanoniques & Septante",
        "es": "Deuterocanónicos y Septuaginta",
        "el": "Δευτεροκανονικά & Ο'",
        "en": "Deuterocanonical & LXX",
    },
    "rabbinic": {
        "fr": "Judaïsme — Mishna",
        "es": "Judaísmo — Mishná",
        "el": "Ιουδαϊσμός — Μίσνα",
        "en": "Judaism — Mishnah",
    },
    "toltec_wisdom": {
        "fr": "Sagesse Toltèque & Accords",
        "es": "Sabiduría Tolteca y Acuerdos",
        "el": "Τολτεκική Σοφία",
        "en": "Toltec Wisdom & Agreements",
    },
    "greek_myth": {
        "fr": "Mythologie Grecque",
        "es": "Mitología Griega",
        "el": "Ελληνική Μυθολογία",
        "en": "Greek Mythology",
    },
    "greek_phil": {
        "fr": "Philosophie Grecque & Stoïcisme",
        "es": "Filosofía Griega y Estoicismo",
        "el": "Ελληνική Φιλοσοφία",
        "en": "Greek Philosophy & Stoicism",
    },
    "eastern_wisdom": {
        "fr": "Sagesses d'Asie",
        "es": "Sabidurías de Asia",
        "el": "Ανατολικές Σοφίες",
        "en": "Eastern Wisdom Traditions",
    },
    "islamic_thought": {
        "fr": "Islam & Sagesse Soufie",
        "es": "Islam y Tradición Sufí",
        "el": "Ισλαμική Σκέψη",
        "en": "Islamic & Sufi Thought",
    },
    "ancient_wisdom": {
        "fr": "Sagesses du Proche-Orient Ancien",
        "es": "Sabidurías Antiguas",
        "el": "Αρχαία Σοφία Εγγύς Ανατολής",
        "en": "Ancient Near East Wisdom",
    },
    "modern_philosophy": {
        "fr": "Philosophie Moderne",
        "es": "Filosofía Moderna",
        "el": "Νεότερη Φιλοσοφία",
        "en": "Modern Philosophy",
    },
}

EXTENDED_BOOKS: tuple[BookSpec, ...] = (
    # --- DEUTÉROCANONIQUES CATHOLIQUES & ORTHODOXES (101..112) ---
    BookSpec(101, "DEUT", "deuterocanon", "TOB", "Tob", 14, "Tobie", "Tobías", "Τωβίτ", "Tobit", "Tb", "Tob", "Τωβ", "Tob"),
    BookSpec(102, "DEUT", "deuterocanon", "JDT", "Jdt", 16, "Judith", "Judit", "Ιουδίθ", "Judith", "Jdt", "Jdt", "Ιουδ", "Jdt"),
    BookSpec(103, "DEUT", "deuterocanon", "WIS", "Wis", 19, "Sagesse de Salomon", "Sabiduría", "Σοφία Σολομώντος", "Wisdom of Solomon", "Sg", "Sab", "Σοφ", "Wis"),
    BookSpec(104, "DEUT", "deuterocanon", "SIR", "Sir", 51, "Siracide (Ecclésiastique)", "Eclesiástico (Sirácides)", "Σοφία Σειράχ", "Sirach", "Si", "Eclo", "Σειρ", "Sir"),
    BookSpec(105, "DEUT", "deuterocanon", "BAR", "Bar", 6, "Baruch & Lettre de Jérémie", "Baruc", "Βαρούχ", "Baruch", "Ba", "Bar", "Βαρ", "Bar"),
    BookSpec(106, "DEUT", "deuterocanon", "1MA", "1Macc", 16, "1 Maccabées", "1 Macabeos", "Α΄ Μακκαβαίων", "1 Maccabees", "1M", "1Mac", "Α΄Μακ", "1Macc"),
    BookSpec(107, "DEUT", "deuterocanon", "2MA", "2Macc", 15, "2 Maccabées", "2 Macabeos", "Β΄ Μακκαβαίων", "2 Maccabees", "2M", "2Mac", "Β΄Μακ", "2Macc"),
    BookSpec(108, "DEUT", "deuterocanon", "1ES", "1Esd", 9, "1 Esdras (Septante)", "1 Esdras (LXX)", "Έσδρας Α΄", "1 Esdras", "1Esd", "1Esd", "Α΄Έσδ", "1Esd"),
    BookSpec(109, "DEUT", "deuterocanon", "3MA", "3Macc", 7, "3 Maccabées", "3 Macabeos", "Γ΄ Μακκαβαίων", "3 Maccabees", "3M", "3Mac", "Γ΄Μακ", "3Macc"),
    BookSpec(110, "DEUT", "deuterocanon", "4MA", "4Macc", 18, "4 Maccabées (Raison & Foi)", "4 Macabeos", "Δ΄ Μακκαβαίων", "4 Maccabees", "4M", "4Mac", "Δ΄Μακ", "4Macc"),
    BookSpec(111, "DEUT", "deuterocanon", "MAN", "PrMan", 1, "Prière de Manassé", "Oración de Manasés", "Προσευχή Μανασσή", "Prayer of Manasseh", "Man", "Man", "Μαν", "PrMan"),
    BookSpec(112, "DEUT", "deuterocanon", "PS2", "AddPs", 1, "Psaume 151", "Salmo 151", "Ψαλμός ΡΝΑ΄ (151)", "Psalm 151", "Ps151", "Sal151", "Ψαλ151", "Ps151"),
    # --- TEXTES DES TRADITIONS & COURANTS DE PENSÉE (201..218) ---
    BookSpec(201, "JUDAIC", "rabbinic", "AVOT", "Avot", 6, "Pirkei Avot (Maximes des Pères)", "Pirkei Avot (Ética de los Padres)", "Περκέι Αβότ", "Pirkei Avot", "Avot", "Avot", "Αβότ", "Avot"),
    BookSpec(202, "TOLTEC", "toltec_wisdom", "TOL4", "TolAg", 5, "Les Accords Toltèques (Synthèse des 5 Accords)", "Los Acuerdos Toltecas (Síntesis)", "Τολτεκικές Συμφωνίες", "Toltec Agreements (Analytical Synthesis)", "Tol4", "Tol4", "Τολτ", "TolAg"),
    BookSpec(203, "TOLTEC", "toltec_wisdom", "HUEH", "Hueh", 3, "Huehuetlahtolli (Paroles des Anciens Nahuas)", "Huehuetlahtolli (Sabiduría Nahua)", "Ουεχουετλαχτόλι", "Huehuetlahtolli (Ancient Nahua Discourse)", "Hueh", "Hueh", "Νάχ", "Hueh"),
    BookSpec(204, "GREEK_MYTH", "greek_myth", "THEO", "Theog", 4, "Hésiode — Théogonie & Travaux", "Hesíodo — Teogonía y Trabajos", "Ησίοδος — Θεογονία", "Hesiod — Theogony & Works", "Théog", "Teog", "Θεογ", "Theog"),
    BookSpec(205, "GREEK_MYTH", "greek_myth", "HOMI", "Iliad", 4, "Homère — L'Iliade", "Homero — La Ilíada", "Όμηρος — Ιλιάς", "Homer — The Iliad", "Il", "Il", "Ιλ", "Iliad"),
    BookSpec(206, "GREEK_MYTH", "greek_myth", "HOMO", "Odys", 4, "Homère — L'Odyssée & Hymnes", "Homero — La Odisea", "Όμηρος — Οδύσσεια", "Homer — The Odyssey", "Od", "Od", "Οδ", "Odys"),
    BookSpec(207, "GREEK_PHIL", "greek_phil", "PSOC", "Apol", 3, "Platon — Apologie de Socrate & Criton", "Platón — Apología y Critón", "Πλάτων — Απολογία Σωκράτους", "Plato — Apology & Crito", "Apol", "Apol", "Απολ", "Apol"),
    BookSpec(208, "GREEK_PHIL", "greek_phil", "PREP", "Rep", 4, "Platon — République, Banquet & Phédon", "Platón — República y Banquete", "Πλάτων — Πολιτεία & Συμπόσιον", "Plato — Republic, Symposium & Phaedo", "Rép", "Rep", "Πολ", "Rep"),
    BookSpec(209, "GREEK_PHIL", "greek_phil", "ARIS", "EthNic", 3, "Aristote — Éthique à Nicomaque", "Aristóteles — Ética a Nicómaco", "Αριστοτέλης — Ηθικά Νικομάχεια", "Aristotle — Nicomachean Ethics", "ÉthN", "ÉtN", "ΗθΝ", "EthNic"),
    BookSpec(210, "GREEK_PHIL", "greek_phil", "EPIC", "Ench", 3, "Épictète — Le Manuel (Stoïcisme)", "Epicteto — Enquiridión", "Επίκτητος — Εγχειρίδιον", "Epictetus — Enchiridion", "Épict", "Epict", "Επίκτ", "Ench"),
    BookSpec(211, "GREEK_PHIL", "greek_phil", "MAUR", "Med", 4, "Marc Aurèle — Pensées pour moi-même", "Marco Aurelio — Meditaciones", "Μάρκος Αυρήλιος — Τα εις εαυτόν", "Marcus Aurelius — Meditations", "MAur", "MAur", "Μάρκ", "Med"),
    BookSpec(212, "WORLD_THOUGHT", "eastern_wisdom", "TAOT", "Tao", 4, "Lao Tseu — Tao Te King", "Lao-Tse — Tao Te Ching", "Λάο Τσε — Τάο Τε Τσινγκ", "Laozi — Tao Te Ching", "Tao", "Tao", "Τάο", "Tao"),
    BookSpec(213, "WORLD_THOUGHT", "eastern_wisdom", "CONF", "Anal", 3, "Confucius — Les Entretiens", "Confucio — Analectas", "Κομφούκιος — Ανάλεκτα", "Confucius — Analects", "Conf", "Conf", "Κομφ", "Anal"),
    BookSpec(214, "WORLD_THOUGHT", "eastern_wisdom", "DHAM", "Dham", 4, "Bouddha — Le Dhammapada", "Buda — Dhammapada", "Νταμαπάντα", "Buddha — Dhammapada", "Dham", "Dham", "Νταμ", "Dham"),
    BookSpec(215, "WORLD_THOUGHT", "eastern_wisdom", "GITA", "Gita", 4, "La Bhagavad-Gîtâ & Upanishads", "Bhagavad-Gita y Upanishads", "Μπαγκαβάτ Γκίτα", "Bhagavad Gita & Upanishads", "Gîtâ", "Gita", "Γκίτα", "Gita"),
    BookSpec(216, "WORLD_THOUGHT", "islamic_thought", "QURN", "Quran", 4, "Le Coran (Sourates clés) & Sagesse soufie", "Corán y Sabiduría Sufí", "Κοράνι & Σοφία Σούφι", "Quran (Key Surahs) & Sufi Wisdom", "Cor", "Cor", "Κορ", "Quran"),
    BookSpec(217, "WORLD_THOUGHT", "ancient_wisdom", "ANCW", "Gilg", 3, "Gilgamesh & Maximes de Ptahhotep", "Gilgamesh y Ptahhotep", "Γιλγαμές & Πταχοτέπ", "Gilgamesh & Ptahhotep", "Gilg", "Gilg", "Γιλγ", "Gilg"),
    BookSpec(218, "WORLD_THOUGHT", "modern_philosophy", "MODP", "ModPh", 4, "Philosophie Moderne (Montaigne, Pascal, Spinoza, Kant, Nietzsche)", "Filosofía Moderna", "Νεότερη Φιλοσοφία", "Modern Philosophy", "PhMod", "FilMod", "ΦιλΜ", "ModPh"),
)

EXTENDED_BOOKS_BY_ID: dict[int, BookSpec] = {b.book_id: b for b in EXTENDED_BOOKS}


def build_book_tradition_mappings() -> dict[int, tuple[str, ...]]:
    """Construit la correspondance exacte book_id -> traditions associées."""
    mapping: dict[int, tuple[str, ...]] = {}
    for bid in range(1, 40):
        mapping[bid] = ("christianity", "protestant", "evangelical", "catholic", "orthodox", "judaism")
    for bid in range(40, 67):
        mapping[bid] = ("christianity", "protestant", "evangelical", "catholic", "orthodox")
    for bid in range(101, 108):
        mapping[bid] = ("christianity", "catholic", "orthodox")
    for bid in (108, 109, 111, 112):
        mapping[bid] = ("christianity", "orthodox")
    mapping[110] = ("christianity", "orthodox", "greek_philosophy")
    mapping[201] = ("judaism",)
    mapping[202] = ("toltec",)
    mapping[203] = ("toltec",)
    mapping[204] = ("greek_mythology",)
    mapping[205] = ("greek_mythology",)
    mapping[206] = ("greek_mythology",)
    mapping[207] = ("greek_philosophy",)
    mapping[208] = ("greek_philosophy",)
    mapping[209] = ("greek_philosophy",)
    mapping[210] = ("greek_philosophy",)
    mapping[211] = ("greek_philosophy",)
    mapping[212] = ("eastern_tao_confucian",)
    mapping[213] = ("eastern_tao_confucian",)
    mapping[214] = ("buddhism_hinduism",)
    mapping[215] = ("buddhism_hinduism",)
    mapping[216] = ("islam",)
    mapping[217] = ("ancient_modern_thought",)
    mapping[218] = ("ancient_modern_thought",)
    return mapping


BOOK_TRADITION_IDS: dict[int, tuple[str, ...]] = build_book_tradition_mappings()

EXTENDED_PERSONAS: tuple[PersonaSpec, ...] = (
    PersonaSpec(
        persona_id="ben_sira",
        is_featured=False,
        sort_order=40,
        name_fr="Ben Sira (Siracide)",
        name_es="Ben Sirá (Sirácides)",
        name_el="Σοφός Σειράχ",
        name_en="Ben Sira",
        role_summary_fr="Auteur du livre sapientiel deutérocanonique du Siracide",
        speaker_aliases=(),
        authored_books=("SIR",),
    ),
    PersonaSpec(
        persona_id="rabbi_hillel_avot",
        is_featured=False,
        sort_order=41,
        name_fr="Sages de la Mishna (Hillel, Shammaï)",
        name_es="Sabios de la Mishná (Hilel)",
        name_el="Σοφοί του Αβότ (Χιλέλ)",
        name_en="Mishnah Sages (Hillel, Akiva)",
        role_summary_fr="Maîtres du Pirkei Avot (tradition rabbinique)",
        speaker_aliases=(),
        authored_books=("AVOT",),
    ),
    PersonaSpec(
        persona_id="toltec_sages",
        is_featured=True,
        sort_order=42,
        name_fr="Maîtres & Anciens Toltèques",
        name_es="Sabios Toltecas",
        name_el="Τολτέκοι Σοφοί",
        name_en="Toltec Sages",
        role_summary_fr="Tradition toltèque-nahua : Accords Toltèques (synthèse) & Huehuetlahtolli",
        speaker_aliases=(),
        authored_books=("TOL4", "HUEH"),
    ),
    PersonaSpec(
        persona_id="homer_hesiod",
        is_featured=False,
        sort_order=43,
        name_fr="Homère & Hésiode",
        name_es="Homero y Hesíodo",
        name_el="Όμηρος & Ησίοδος",
        name_en="Homer & Hesiod",
        role_summary_fr="Poètes fondateurs de la mythologie grecque",
        speaker_aliases=(),
        authored_books=("THEO", "HOMI", "HOMO"),
    ),
    PersonaSpec(
        persona_id="socrates",
        is_featured=True,
        sort_order=44,
        name_fr="Socrate",
        name_es="Sócrates",
        name_el="Σωκράτης",
        name_en="Socrates",
        role_summary_fr="Dialogue maïeutique, connaissance de soi et conscience morale",
        speaker_aliases=(),
        authored_books=("PSOC",),
    ),
    PersonaSpec(
        persona_id="plato",
        is_featured=False,
        sort_order=45,
        name_fr="Platon",
        name_es="Platón",
        name_el="Πλάτων",
        name_en="Plato",
        role_summary_fr="Philosophie des Idées, justice, Éros et âme immortelle",
        speaker_aliases=(),
        authored_books=("PREP",),
    ),
    PersonaSpec(
        persona_id="aristotle",
        is_featured=False,
        sort_order=46,
        name_fr="Aristote",
        name_es="Aristóteles",
        name_el="Αριστοτέλης",
        name_en="Aristotle",
        role_summary_fr="Éthique de la vertu, juste milieu et amitié",
        speaker_aliases=(),
        authored_books=("ARIS",),
    ),
    PersonaSpec(
        persona_id="epictetus",
        is_featured=False,
        sort_order=47,
        name_fr="Épictète",
        name_es="Epicteto",
        name_el="Επίκτητος",
        name_en="Epictetus",
        role_summary_fr="Stoïcisme pratique : distinction entre ce qui dépend de nous ou non",
        speaker_aliases=(),
        authored_books=("EPIC",),
    ),
    PersonaSpec(
        persona_id="marcus_aurelius",
        is_featured=True,
        sort_order=48,
        name_fr="Marc Aurèle",
        name_es="Marco Aurelio",
        name_el="Μάρκος Αυρήλιος",
        name_en="Marcus Aurelius",
        role_summary_fr="Stoïcisme impérial : Logos universel, devoir et paix intérieure",
        speaker_aliases=(),
        authored_books=("MAUR",),
    ),
    PersonaSpec(
        persona_id="laozi",
        is_featured=True,
        sort_order=49,
        name_fr="Lao Tseu",
        name_es="Lao-Tse",
        name_el="Λάο Τσε",
        name_en="Laozi",
        role_summary_fr="Auteur du Tao Te King (voie, simplicité, non-agir Wu-Wei)",
        speaker_aliases=(),
        authored_books=("TAOT",),
    ),
    PersonaSpec(
        persona_id="confucius",
        is_featured=False,
        sort_order=50,
        name_fr="Confucius",
        name_es="Confucio",
        name_el="Κομφούκιος",
        name_en="Confucius",
        role_summary_fr="Maître Kong : bienveillance Ren, règle d'or et rites",
        speaker_aliases=(),
        authored_books=("CONF",),
    ),
    PersonaSpec(
        persona_id="buddha",
        is_featured=True,
        sort_order=51,
        name_fr="Bouddha (Siddhartha)",
        name_es="Buda",
        name_el="Βούδας",
        name_en="Buddha",
        role_summary_fr="Dhammapada : maîtrise du mental, non-haine et éveil",
        speaker_aliases=(),
        authored_books=("DHAM",),
    ),
    PersonaSpec(
        persona_id="krishna_gita",
        is_featured=False,
        sort_order=52,
        name_fr="Krishna & Sages védiques",
        name_es="Krishna y Upanishads",
        name_el="Κρίσνα (Γκίτα)",
        name_en="Krishna & Vedic Sages",
        role_summary_fr="Bhagavad-Gîtâ & Upanishads : Dharma, dévotion Bhakti et Atman",
        speaker_aliases=(),
        authored_books=("GITA",),
    ),
    PersonaSpec(
        persona_id="islamic_sufi",
        is_featured=False,
        sort_order=53,
        name_fr="Tradition Coranique & Soufie",
        name_es="Tradición Coránica y Sufí",
        name_el="Ισλαμική & Σούφι Παράδοση",
        name_en="Quranic & Sufi Tradition",
        role_summary_fr="Textes coraniques fondateurs et poétique soufie (Rûmî)",
        speaker_aliases=(),
        authored_books=("QURN",),
    ),
    PersonaSpec(
        persona_id="modern_philosophers",
        is_featured=False,
        sort_order=54,
        name_fr="Penseurs Antiques & Modernes",
        name_es="Pensadores Antiguos y Modernos",
        name_el="Αρχαίοι & Νεότεροι Στοχαστές",
        name_en="Ancient & Modern Thinkers",
        role_summary_fr="Gilgamesh, Ptahhotep, Montaigne, Pascal, Spinoza, Kant, Nietzsche",
        speaker_aliases=(),
        authored_books=("ANCW", "MODP"),
    ),
)
