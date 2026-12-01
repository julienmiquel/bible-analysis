"""Configuration des chemins de données, du serveur et du corpus MT-TR-66."""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
REPO_ROOT = PACKAGE_DIR.parent
WEB_DIR = PACKAGE_DIR / "web"

USB_MOUNT_POINT = Path("/mnt/usb_vfat")
USB_DATA_DEFAULT = USB_MOUNT_POINT / "bible-analysis"

CANON_STANDARD = "MT-TR-66"


def resolve_default_port() -> int:
    """Résout le port HTTP par défaut depuis $PORT (Cloud Run) ou 8085."""
    raw = os.environ.get("PORT", "").strip()
    if raw.isdigit():
        val = int(raw)
        if 1 <= val <= 65535:
            return val
    return 8085


DEFAULT_PORT = resolve_default_port()


def is_mountpoint(path: Path) -> bool:
    """Vérifie de façon sûre si un chemin est un point de montage actif."""
    if not path.exists():
        return False
    try:
        res = subprocess.run(
            ["mountpoint", "-q", str(path)],
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return res.returncode == 0
    except OSError:
        return os.path.ismount(path)


def resolve_data_dir(explicit: str | Path | None = None) -> Path:
    """Résout le répertoire de données en respectant la priorité USB -> env -> repo/data."""
    if explicit:
        return Path(explicit).expanduser().resolve()
    env_dir = os.environ.get("BIBLE_DATA_DIR")
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    local_data = REPO_ROOT / "data"
    if local_data.exists():
        return local_data.resolve()
    if is_mountpoint(USB_MOUNT_POINT):
        return USB_DATA_DEFAULT
    return local_data


def resolve_db_path(data_dir: Path | None = None, db_path: str | Path | None = None) -> Path:
    """Résout le chemin vers le fichier SQLite principal."""
    if db_path:
        return Path(db_path).expanduser().resolve()
    env_db = os.environ.get("BIBLE_DB_PATH")
    if env_db:
        return Path(env_db).expanduser().resolve()
    base = data_dir if data_dir is not None else resolve_data_dir()
    return base / "bible_analysis.db"


@dataclass(frozen=True)
class EditionSpec:
    """Spécification d'une édition biblique homogène MT-TR-66."""

    lang_code: str
    name_native: str
    name_fr: str
    edition_code: str
    edition_title: str
    source_tradition: str
    priority_tier: int
    direction: str  # "LTR" ou "RTL"
    scope: str      # "ALL", "OT", "NT"
    source_kind: str  # "scrollmapper_json", "ebible_txt", "getbible_json"
    url: str
    filename: str
    fts_indexed: bool = False


# Toutes les traductions respectent strictement le texte traditionnel :
# Texte Massorétique (AT, 39 livres) + Textus Receptus (NT, 27 livres), canon 66 livres.
EDITION_SPECS: tuple[EditionSpec, ...] = (
    # --- PRIORITÉ 1 : Français, Espagnol, Grec moderne + Grec Koïné TR ---
    EditionSpec(
        lang_code="fr",
        name_native="Français",
        name_fr="Français",
        edition_code="FOB",
        edition_title="La Sainte Bible — Ostervald (FOB, MT+TR)",
        source_tradition="MT+TR (Ostervald / Révision biblique)",
        priority_tier=1,
        direction="LTR",
        scope="ALL",
        source_kind="ebible_txt",
        url="https://raw.githubusercontent.com/BibleNLP/ebible/main/corpus/fra-fra_fob.txt",
        filename="fra-fra_fob.txt",
        fts_indexed=True,
    ),
    EditionSpec(
        lang_code="es",
        name_native="Español",
        name_fr="Espagnol",
        edition_code="RV1909",
        edition_title="Santa Biblia — Reina-Valera (1909, MT+TR)",
        source_tradition="MT+TR (Reina-Valera 1909)",
        priority_tier=1,
        direction="LTR",
        scope="ALL",
        source_kind="scrollmapper_json",
        url="https://raw.githubusercontent.com/scrollmapper/bible_databases/master/formats/json/SpaRV.json",
        filename="SpaRV.json",
        fts_indexed=True,
    ),
    EditionSpec(
        lang_code="el",
        name_native="Ελληνικά",
        name_fr="Grec (Vamvas)",
        edition_code="VAMVAS1850",
        edition_title="Η Αγία Γραφή — Μετάφραση Νεοφύτου Βάμβα (1850, MT+TR)",
        source_tradition="MT+TR (Neophytos Vamvas 1850)",
        priority_tier=1,
        direction="LTR",
        scope="ALL",
        source_kind="scrollmapper_json",
        url="https://raw.githubusercontent.com/scrollmapper/bible_databases/master/formats/json/GreVamvas.json",
        filename="GreVamvas.json",
        fts_indexed=True,
    ),
    EditionSpec(
        lang_code="grc",
        name_native="Ελληνική Κοινή (TR)",
        name_fr="Grec Koïné (Textus Receptus)",
        edition_code="TR1550",
        edition_title="Ἡ Καινὴ Διαθήκη — Textus Receptus (Stephanus 1550 / Scrivener 1894)",
        source_tradition="Textus Receptus (Texte source NT)",
        priority_tier=1,
        direction="LTR",
        scope="NT",
        source_kind="ebible_txt",
        url="https://raw.githubusercontent.com/BibleNLP/ebible/main/corpus/grc-grctr.txt",
        filename="grc-grctr.txt",
        fts_indexed=True,
    ),
    # --- PRIORITÉ 2 : Grandes langues mondiales & Texte source hébreu ---
    EditionSpec(
        lang_code="en",
        name_native="English",
        name_fr="Anglais",
        edition_code="KJV1769",
        edition_title="King James Version (1769, MT+TR)",
        source_tradition="MT+TR (Authorized King James Version)",
        priority_tier=2,
        direction="LTR",
        scope="ALL",
        source_kind="scrollmapper_json",
        url="https://raw.githubusercontent.com/scrollmapper/bible_databases/master/formats/json/KJV.json",
        filename="KJV.json",
        fts_indexed=True,
    ),
    EditionSpec(
        lang_code="de",
        name_native="Deutsch",
        name_fr="Allemand",
        edition_code="SCH1951",
        edition_title="Die Schlachter-Bibel (1951, MT+TR)",
        source_tradition="MT+TR (Schlachter 1951)",
        priority_tier=2,
        direction="LTR",
        scope="ALL",
        source_kind="ebible_txt",
        url="https://raw.githubusercontent.com/BibleNLP/ebible/main/corpus/deu-deu1951.txt",
        filename="deu-deu1951.txt",
        fts_indexed=False,
    ),
    EditionSpec(
        lang_code="it",
        name_native="Italiano",
        name_fr="Italien",
        edition_code="DIODATI",
        edition_title="Sacra Bibbia — Giovanni Diodati (1649/1885, MT+TR)",
        source_tradition="MT+TR (Giovanni Diodati)",
        priority_tier=2,
        direction="LTR",
        scope="ALL",
        source_kind="getbible_json",
        url="https://api.getbible.net/v2/giovanni.json",
        filename="giovanni.json",
        fts_indexed=False,
    ),
    EditionSpec(
        lang_code="pt",
        name_native="Português",
        name_fr="Portugais",
        edition_code="BLIVRETR",
        edition_title="Bíblia Livre — Textus Receptus (MT+TR)",
        source_tradition="MT+TR (Bíblia Livre TR)",
        priority_tier=2,
        direction="LTR",
        scope="ALL",
        source_kind="scrollmapper_json",
        url="https://raw.githubusercontent.com/scrollmapper/bible_databases/master/formats/json/PorBLivreTR.json",
        filename="PorBLivreTR.json",
        fts_indexed=False,
    ),
    EditionSpec(
        lang_code="ru",
        name_native="Русский",
        name_fr="Russe",
        edition_code="SYNODAL1876",
        edition_title="Синодальный перевод (1876, MT+TR 66 livres)",
        source_tradition="MT+TR (Synodal 1876 filtré 66 livres)",
        priority_tier=2,
        direction="LTR",
        scope="ALL",
        source_kind="ebible_txt",
        url="https://raw.githubusercontent.com/BibleNLP/ebible/main/corpus/rus-russyn.txt",
        filename="rus-russyn.txt",
        fts_indexed=False,
    ),
    EditionSpec(
        lang_code="ar",
        name_native="العربية",
        name_fr="Arabe",
        edition_code="SVD1865",
        edition_title="الكتاب المقدس — فان دايك (Smith & Van Dyck 1865, MT+TR)",
        source_tradition="MT+TR (Smith & Van Dyck 1865)",
        priority_tier=2,
        direction="RTL",
        scope="ALL",
        source_kind="getbible_json",
        url="https://api.getbible.net/v2/arabicsv.json",
        filename="arabicsv.json",
        fts_indexed=False,
    ),
    EditionSpec(
        lang_code="zh",
        name_native="中文",
        name_fr="Chinois",
        edition_code="CUV",
        edition_title="和合本聖經 (Chinese Union Version)",
        source_tradition="MT+TR (Chinese Union Version)",
        priority_tier=2,
        direction="LTR",
        scope="ALL",
        source_kind="scrollmapper_json",
        url="https://raw.githubusercontent.com/scrollmapper/bible_databases/master/formats/json/ChiUn.json",
        filename="ChiUn.json",
        fts_indexed=False,
    ),
    EditionSpec(
        lang_code="ko",
        name_native="한국어",
        name_fr="Coréen",
        edition_code="HKJV",
        edition_title="한글 킹제임스 성경 (Hangul KJV, MT+TR)",
        source_tradition="MT+TR (Hangul KJV)",
        priority_tier=2,
        direction="LTR",
        scope="ALL",
        source_kind="scrollmapper_json",
        url="https://raw.githubusercontent.com/scrollmapper/bible_databases/master/formats/json/KorHKJV.json",
        filename="KorHKJV.json",
        fts_indexed=False,
    ),
    EditionSpec(
        lang_code="pl",
        name_native="Polski",
        name_fr="Polonais",
        edition_code="GDANSKA",
        edition_title="Biblia Gdańska (1632, MT+TR)",
        source_tradition="MT+TR (Biblia Gdańska)",
        priority_tier=2,
        direction="LTR",
        scope="ALL",
        source_kind="scrollmapper_json",
        url="https://raw.githubusercontent.com/scrollmapper/bible_databases/master/formats/json/PolGdanska.json",
        filename="PolGdanska.json",
        fts_indexed=False,
    ),
    EditionSpec(
        lang_code="he",
        name_native="עברית",
        name_fr="Hébreu (Massorétique AT)",
        edition_code="WLC",
        edition_title="Westminster Leningrad Codex (Texte Massorétique AT)",
        source_tradition="Texte Massorétique (Texte source AT)",
        priority_tier=2,
        direction="RTL",
        scope="OT",
        source_kind="scrollmapper_json",
        url="https://raw.githubusercontent.com/scrollmapper/bible_databases/master/formats/json/WLC.json",
        filename="WLC.json",
        fts_indexed=False,
    ),
)

AUXILIARY_DATASETS: dict[str, tuple[str, str]] = {
    "vref": (
        "https://raw.githubusercontent.com/BibleNLP/ebible/main/metadata/vref.txt",
        "vref.txt",
    ),
    "topical_bible": (
        "https://raw.githubusercontent.com/christianpure/bible-data/main/topical-bible/topical-bible.csv",
        "topical-bible.csv",
    ),
    "naves_topical": (
        "https://raw.githubusercontent.com/BradyStephenson/bible-data/main/NavesTopicalDictionary.csv",
        "NavesTopicalDictionary.csv",
    ),
    "speaker_projections": (
        "https://raw.githubusercontent.com/Clear-Bible/speaker-quotations/main/tsv/Clear-Aligned-Projections.tsv",
        "Clear-Aligned-Projections.tsv",
    ),
    "character_detail": (
        "https://raw.githubusercontent.com/Clear-Bible/speaker-quotations/main/tsv/character_detail.semantic_data.tsv",
        "character_detail.semantic_data.tsv",
    ),
    "person_verse": (
        "https://raw.githubusercontent.com/BradyStephenson/bible-data/main/BibleData-PersonVerse.csv",
        "BibleData-PersonVerse.csv",
    ),
}

# Versets diagnostiques présents dans le Textus Receptus et absents/tronqués dans le Texte Critique alexandrin.
TR_DIAGNOSTIC_REFS: tuple[str, ...] = (
    "MAT 17:21",
    "MAT 18:11",
    "MAT 23:14",
    "MRK 7:16",
    "MRK 9:44",
    "MRK 9:46",
    "MRK 11:26",
    "MRK 15:28",
    "LUK 17:36",
    "LUK 23:17",
    "JHN 5:4",
    "ACT 8:37",
    "ACT 15:34",
    "ACT 24:7",
    "ACT 28:29",
    "ROM 16:24",
)
