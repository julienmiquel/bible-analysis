"""Référentiel historique, géographique, contextes contemporains 2026 et axes polaires (100 % stdlib)."""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import quote


@dataclass(frozen=True)
class EraSpec:
    era_slug: str
    era_idx: int
    color_hex: str
    date_range_str: str
    label_fr: str
    label_es: str
    label_el: str
    label_en: str


@dataclass(frozen=True)
class RegionSpec:
    region_slug: str
    region_idx: int
    color_hex: str
    center_lat: float
    center_lon: float
    label_fr: str
    label_es: str
    label_el: str
    label_en: str


@dataclass(frozen=True)
class HistoricalContextSpec:
    context_id: int
    book_id: int
    chapter_start: int
    chapter_end: int
    era_slug: str
    date_start: int
    date_end: int
    region_slug: str
    place_label_fr: str
    place_label_en: str
    latitude: float
    longitude: float
    political_regime_fr: str
    audience_fr: str
    historical_crisis_fr: str
    wiki_title_fr: str
    fallback_extract_fr: str


@dataclass(frozen=True)
class ModernProfileSpec:
    profile_id: str
    sort_order: int
    flag_emoji: str
    label_fr: str
    label_es: str
    label_el: str
    label_en: str
    society_summary_fr: str
    key_tensions_fr: str
    institutions_fr: str


@dataclass(frozen=True)
class PolarAxisSpec:
    axis_key: str
    sort_order: int
    label_fr: str
    label_es: str
    label_el: str
    label_en: str
    pole_neg_fr: str
    pole_pos_fr: str


ERAS: tuple[EraSpec, ...] = (
    EraSpec("patriarchal_bronze", 0, "#92400e", "~2350 – 1300 av. J.-C.", "Âge du Bronze & Traditions originelles", "Edad del Bronce", "Εποχή Χαλκού", "Bronze Age & Origins"),
    EraSpec("exodus_judges_iron1", 1, "#b45309", "~1300 – 1020 av. J.-C.", "Sinaï, Juges & Confédération tribale", "Éxodo y Jueces", "Έξοδος & Κριτές", "Exodus & Judges"),
    EraSpec("united_divided_monarchy", 2, "#d97706", "~1020 – 587 av. J.-C.", "Monarchies d'Israël & Juda · Prophètes pré-exiliques", "Monarquías y Profetas", "Βασιλεία & Προφήτες", "Monarchy & Pre-Exilic Prophets"),
    EraSpec("archaic_classical_greece", 3, "#e11d48", "~750 – 322 av. J.-C.", "Grèce archaïque & Cités classiques", "Grecia Arcaica y Clásica", "Αρχαϊκή & Κλασική Ελλάδα", "Archaic & Classical Greece"),
    EraSpec("axial_asia", 4, "#059669", "~600 – 200 av. J.-C.", "Âge Axial asiatique (Inde & Chine)", "Era Axial Asiática", "Αξονική Εποχή Ασίας", "Asian Axial Age"),
    EraSpec("babylonian_exile", 5, "#7c2d12", "~586 – 538 av. J.-C.", "Exil à Babylone & Diasporas", "Exilio en Babilonia", "Βαβυλώνια Αιχμαλωσία", "Babylonian Exile"),
    EraSpec("persian_postexilic", 6, "#0284c7", "~538 – 332 av. J.-C.", "Empire perse achéménide & Yehoud", "Período Persa", "Περσική Περίοδος", "Persian & Post-Exilic Era"),
    EraSpec("hellenistic_second_temple", 7, "#7c3aed", "~332 – 37 av. J.-C.", "Monde hellénistique & Second Temple", "Período Helenístico", "Ελληνιστική Εποχή", "Hellenistic & Second Temple"),
    EraSpec("apostolic_1st_century", 8, "#2563eb", "~27 – 100 apr. J.-C.", "Judée romaine & Église apostolique (Ier s.)", "Siglo I Apostólico", "Αποστολικός Αιώνας", "1st-Century Apostolic Era"),
    EraSpec("imperial_stoic_rabbinic", 9, "#0d9488", "~70 – 220 apr. J.-C.", "Empire romain stoïcien & Mishna", "Estoicismo y Mishná", "Ρωμαϊκός Στωικισμός & Μίσνα", "Roman Stoic & Rabbinic Era"),
    EraSpec("late_antiquity_mesoamerica", 10, "#15803d", "~610 – 1550 apr. J.-C.", "Arabie VIIe s. & Tradition nahua", "Arabia y Mesoamérica", "Αραβία & Μεσοαμερική", "Early Islam & Nahua Tradition"),
    EraSpec("modern_europe", 11, "#4f46e5", "~1580 – 2000 apr. J.-C.", "Modernité européenne & Synthèses contemporaines", "Modernidad", "Νεότερη Εποχή", "Modernity & Contemporary"),
)
ERAS_BY_SLUG: dict[str, EraSpec] = {e.era_slug: e for e in ERAS}

REGIONS: tuple[RegionSpec, ...] = (
    RegionSpec("canaan_judah_jerusalem", 0, "#2563eb", 31.78, 35.23, "Judée, Galilée & Israël", "Judea y Galilea", "Ιουδαία & Γαλιλαία", "Judah, Galilee & Jerusalem"),
    RegionSpec("sinai_egypt", 1, "#d97706", 29.50, 32.50, "Sinaï, Égypte & Alexandrie", "Sinaí y Egipto", "Σινά & Αίγυπτος", "Sinai & Egypt"),
    RegionSpec("mesopotamia_persia", 2, "#7c2d12", 32.54, 44.42, "Mésopotamie, Babylone & Perse", "Mesopotamia y Persia", "Μεσοποταμία & Περσία", "Mesopotamia & Persia"),
    RegionSpec("asia_minor_syria", 3, "#0284c7", 37.94, 27.36, "Asie Mineure & Syrie (Antioche, Éphèse)", "Asia Menor y Siria", "Μικρά Ασία & Συρία", "Asia Minor & Syria"),
    RegionSpec("greece_aegean", 4, "#0d9488", 37.98, 23.73, "Grèce & Mer Égée (Athènes, Corinthe)", "Grecia y Egeo", "Ελλάδα & Αιγαίο", "Greece & Aegean"),
    RegionSpec("rome_west_empire", 5, "#7c3aed", 41.90, 12.49, "Rome & Occident romain", "Roma y Occidente", "Ρώμη & Δύση", "Rome & Western Empire"),
    RegionSpec("arabia_levant_south", 6, "#15803d", 21.42, 39.82, "Arabie (La Mecque, Médine) & Transjordanie", "Arabia", "Αραβία", "Arabia & Hejaz"),
    RegionSpec("india_ganges", 7, "#ea580c", 25.32, 83.00, "Vallée du Gange (Inde)", "Valle del Ganges", "Κοιλάδα του Γάγγη", "Ganges Valley (India)"),
    RegionSpec("china_yellow_river", 8, "#059669", 35.59, 116.99, "Chine ancienne (Lu / Chu)", "China Antigua", "Αρχαία Κίνα", "Ancient China"),
    RegionSpec("mesoamerica_europe_modern", 9, "#4f46e5", 34.0, -35.0, "Mésoamérique & Europe moderne", "Mesoamérica y Europa", "Μεσοαμερική & Ευρώπη", "Mesoamerica & Modern Europe"),
)
REGIONS_BY_SLUG: dict[str, RegionSpec] = {r.region_slug: r for r in REGIONS}

MODERN_PROFILES_2026: tuple[ModernProfileSpec, ...] = (
    ModernProfileSpec(
        profile_id="fr_2026",
        sort_order=1,
        flag_emoji="🇫🇷",
        label_fr="Français vivant en 2026",
        label_es="Francés en 2026",
        label_el="Γάλλος το 2026",
        label_en="Person in France (2026)",
        society_summary_fr="Société républicaine laïque de droit social, marquée par le droit du travail, les services publics, la transition écologique, les réseaux sociaux et une quête de sens personnelle ou associative.",
        key_tensions_fr="Pouvoir d'achat et précarité, polarisation médiatique, isolement urbain, équilibre entre libertés individuelles et solidarité nationale, fatigue numérique et responsabilité climatique.",
        institutions_fr="Code du travail, Sécurité sociale, hôpital public, municipalité, école laïque, associations de solidarité, plateformes numériques.",
    ),
    ModernProfileSpec(
        profile_id="us_2026",
        sort_order=2,
        flag_emoji="🇺🇸",
        label_fr="Américain vivant en 2026",
        label_es="Estadounidense en 2026",
        label_el="Αμερικανός το 2026",
        label_en="Person in the USA (2026)",
        society_summary_fr="Démocratie fédérale pluraliste à forte culture d'initiative individuelle, communautés religieuses et civiques locales, économie de marché technologique et débats constitutionnels vifs.",
        key_tensions_fr="Polarisation culturelle et algorithmique, coût de la santé et du logement, pression de performance (« hustle culture »), justice raciale et accueil des migrants, dette étudiante et solidarité de proximité.",
        institutions_fr="Entreprise, congrégation ou association locale, tribunal fédéral, réseau de crédit, université, médias et plateformes d'IA.",
    ),
    ModernProfileSpec(
        profile_id="cn_2026",
        sort_order=3,
        flag_emoji="🇨🇳",
        label_fr="Chinois vivant en 2026",
        label_es="Chino en 2026",
        label_el="Κινέζος το 2026",
        label_en="Person in China (2026)",
        society_summary_fr="Métropole hyper-numérisée et connectée, gouvernance centralisée, forte continuité familiale et piété filiale (xiao), éthique de l'effort collectif, du mérite et de l'harmonie sociale.",
        key_tensions_fr="Compétition intense (« neijuan » / involution, rythme de travail) face au désir d'apaisement (« tangping »), pression scolaire, prise en charge des aînés, réputation numérique (« mianzi ») et sens intérieur.",
        institutions_fr="Famille élargie, université et concours, entreprise technologique ou d'État, comité de quartier, super-applications du quotidien.",
    ),
    ModernProfileSpec(
        profile_id="es_latam_2026",
        sort_order=4,
        flag_emoji="🇪🇸",
        label_fr="Hispanophone vivant en 2026",
        label_es="Hispanohablante en 2026",
        label_el="Ισπανόφωνος το 2026",
        label_en="Spanish-speaker in 2026",
        society_summary_fr="Monde hispanique et ibéro-américain traversé par des liens familiaux et communautaires denses, une forte aspiration à la justice sociale, la mémoire culturelle et l'entraide de voisinage.",
        key_tensions_fr="Inégalités économiques, informalité du travail, défis migratoires, protection des plus vulnérables et vitalité de l'engagement citoyen.",
        institutions_fr="Famille, paroisse ou association de quartier, coopérative, droit du travail, université publique.",
    ),
    ModernProfileSpec(
        profile_id="el_med_2026",
        sort_order=5,
        flag_emoji="🇬🇷",
        label_fr="Méditerranéen / Grec en 2026",
        label_es="Mediterráneo / Griego en 2026",
        label_el="Έλληνας / Μεσογειακός το 2026",
        label_en="Mediterranean / Greek in 2026",
        society_summary_fr="Société méditerranéenne héritière de la tradition d'hospitalité (philoxenia), de l'agora civique et des liens intergénérationnels face aux mutations climatiques et économiques européennes.",
        key_tensions_fr="Exode des jeunes diplômés, accueil migratoire en mer Égée, incendies et urgence écologique, solidarité familiale.",
        institutions_fr="Famille intergénérationnelle, commune, société civile, économie maritime et tourisme responsable.",
    ),
    ModernProfileSpec(
        profile_id="neutral_2026",
        sort_order=6,
        flag_emoji="🌐",
        label_fr="Noyau intemporel (Hors-contexte pur)",
        label_es="Núcleo intemporal (Sin contexto)",
        label_el="Διαχρονικός πυρήνας",
        label_en="Timeless Core (Pure Decontextualized)",
        society_summary_fr="Abstraction de tout décor historique antique et de toute projection nationale particulière afin d'isoler la structure éthique, relationnelle ou existentielle pure du propos.",
        key_tensions_fr="Dignité humaine, vérité vs illusion, justice vs intérêt propre, détachement vs peur, amour vs hostilité.",
        institutions_fr="Conscience personnelle, relation à autrui, communauté humaine universelle.",
    ),
)
MODERN_PROFILES_BY_ID: dict[str, ModernProfileSpec] = {m.profile_id: m for m in MODERN_PROFILES_2026}

POLAR_AXES: tuple[PolarAxisSpec, ...] = (
    PolarAxisSpec("retaliation_vs_forgiveness", 1, "Rétaliation ↔ Pardon & Miséricorde", "Talión ↔ Perdón", "Ανταπόδοση ↔ Συγχώρεση", "Retaliation vs Forgiveness", "vengeance œil pour œil punition légitime écraser l'ennemi châtiment", "pardon gratuit aimer ses ennemis miséricorde tendre l'autre joue"),
    PolarAxisSpec("ritual_vs_heart", 2, "Rituel légal ↔ Intériorité du cœur", "Rito ↔ Corazón", "Τελετουργία ↔ Καρδιά", "External Ritual vs Inner Heart", "holocauste sacrifice purifications rites sabbat légalisme temple", "justice miséricorde vérité du cœur intention intérieure esprit"),
    PolarAxisSpec("heroic_pride_vs_humility", 3, "Gloire héroïque / Hybris ↔ Humilité", "Gloria heroica ↔ Humildad", "Ηρωική δόξα ↔ Ταπείνωση", "Heroic Pride vs Humility", "gloire guerrière conquête orgueil renommée force triomphe domination", "humilité douceur serviteur des autres petitesse effacement"),
    PolarAxisSpec("prosperity_vs_suffering_just", 4, "Rétribution terrestre ↔ Juste souffrant", "Prosperidad ↔ Justo sufriente", "Ευημερία ↔ Δίκαιος πάσχων", "Earthly Reward vs Suffering Just", "bénédiction matérielle richesse longue vie récompense immédiate des justes", "épreuve du juste croix persécution fidélité sans récompense immédiate"),
    PolarAxisSpec("exclusivism_vs_universalism", 5, "Frontière identitaire ↔ Universalisme", "Exclusivismo ↔ Universalismo", "Αποκλειστικότητα ↔ Οικουμενικότητα", "Exclusivism vs Universalism", "peuple séparé exclusion des étrangers frontières identitaires conquête", "accueil de l'étranger samaritain ni Juif ni Grec fraternité universelle"),
    PolarAxisSpec("fear_wrath_vs_grace_trust", 6, "Crainte & Colère ↔ Grâce & Confiance", "Temor e ira ↔ Gracia", "Φόβος ↔ Χάρις", "Fear & Wrath vs Grace & Trust", "terreur colère divine malédiction jugement redoutable tremblement", "grâce confiance paix absence de crainte accueil du père aimant"),
    PolarAxisSpec("fatalism_vs_agency", 7, "Destin inexorable ↔ Liberté & Responsabilité", "Destino ↔ Libertad", "Μοίρα ↔ Ελευθερία", "Fatalism vs Moral Agency", "destin inexorable fatum oracles inévitables impuissance humaine", "choix libre responsabilité personnelle conversion maîtrise de soi"),
    PolarAxisSpec("wealth_accumulation_vs_detachment", 8, "Richesse & Pouvoir ↔ Détachement & Partage", "Riqueza ↔ Desapego", "Πλούτος ↔ Αποδέσμευση", "Wealth vs Detachment & Sharing", "trésors abondance palais possessions pouvoir sur autrui", "partage avec le pauvre détachement pauvreté volontaire simplicité"),
    PolarAxisSpec("collective_duty_vs_conscience", 9, "Devoir civique / Loi ↔ Conscience personnelle", "Deber cívico ↔ Conciencia", "Πόλις ↔ Συνείδηση", "Civic Law vs Inner Conscience", "obéissance à la cité piété officielle tradition des anciens ordre établi", "conscience intérieure discernement critique liberté de l'esprit"),
    PolarAxisSpec("speech_weapon_vs_logos", 10, "Parole qui détruit ↔ Parole impeccable (Logos)", "Palabra hiriente ↔ Logos", "Ύβρις ↔ Λόγος", "Destructive Speech vs Logos Truth", "calomnie rumeur serment trompeur condamnation verbale médisance", "parole vraie impeccable silence lucide bénédiction vérité du Logos"),
    PolarAxisSpec("action_striving_vs_non_action", 11, "Action militante ↔ Non-agir & Sérénité", "Acción ↔ No-acción", "Δράση ↔ Αταραξία", "Striving Action vs Non-Action Peace", "zèle combat réforme lutte acharnée conquête effort tendu", "non-agir wu wei ataraxie paix lâcher-prise acceptation sereine"),
    PolarAxisSpec("transcendence_vs_immanence", 12, "Dieu transcendant souverain ↔ Ordre immanent / Sagesse", "Trascendencia ↔ Inmanencia", "Υπερβατικότητα ↔ Εμμένεια", "Transcendence vs Immanence", "Créateur tout-puissant révélation prophétique alliance verticale ciel", "ordre cosmique tao logos nature raison immanente harmonie intérieure"),
)


def _wiki_url(title_fr: str) -> str:
    return f"https://fr.wikipedia.org/wiki/{quote(title_fr.replace(' ', '_'))}"


# Fiches contextuelles pour les 96 livres + découpages chronologiques internes importants
_BOOK_CONTEXT_RAW: list[tuple[int, int, int, str, int, int, str, str, str, float, float, str, str, str, str, str]] = [
    # (book_id, ch_start, ch_end, era_slug, date_start, date_end, region_slug, place_fr, place_en, lat, lon, regime, audience, crisis, wiki_title_fr, fallback_extract)
    (1, 1, 11, "patriarchal_bronze", -2200, -1800, "mesopotamia_persia", "Croissant fertile (Mésopotamie → Canaan)", "Fertile Crescent", 31.32, 45.84, "Récits cosmogoniques & clans pastoraux", "Israël antique en formation", "Origines du monde, violence humaine, altérité face aux mythes mésopotamiens", "Livre de la Genèse", "Première partie de la Genèse (ch. 1–11) consacrée aux origines universelles : création ordonnée, chute morale, déluge et dispersion des nations en regard critique des cosmogonies du Proche-Orient ancien."),
    (1, 12, 50, "patriarchal_bronze", -1900, -1500, "canaan_judah_jerusalem", "Ur, Harân, Canaan & Basse-Égypte", "Canaan & Egypt", 31.53, 35.10, "Clans nomades & cités-États cananéennes", "Lignées familiales hébraïques", "Migration, famines, alliances de clans et hospitalité", "Livre de la Genèse", "Cycles patriarcaux d'Abraham, Isaac, Jacob et Joseph (Genèse 12–50), situés dans l'environnement pastoral du Proche-Orient ancien entre la Haute-Mésopotamie, Canaan et le delta du Nil."),
    (2, 1, 40, "exodus_judges_iron1", -1300, -1200, "sinai_egypt", "Basse-Égypte (Pithom/Ramsès) & Sinaï", "Egypt & Sinai", 28.54, 33.97, "Nouvel Empire égyptien → Alliance tribale", "Hébreux libérés au désert", "Sortie de servitude impériale, fondation juridique et cultuelle au Sinaï", "Livre de l'Exode", "Le Livre de l'Exode relate la libération hors de l'esclavage égyptien sous la conduite de Moïse, le don du Décalogue et du Code de l'Alliance au mont Sinaï, ainsi que l'institution du Sanctuaire portatif."),
    (3, 1, 27, "exodus_judges_iron1", -1250, -500, "canaan_judah_jerusalem", "Désert du Sinaï & Sanctuaire de Jérusalem", "Sinai & Jerusalem", 31.78, 35.23, "Sacerdoce lévitique & Code de sainteté", "Prêtres d'Aaron & assemblée d'Israël", "Pureté rituelle, justice agraire (jubilé) et éthique de proximité", "Lévitique", "Troisième livre du Pentateuque centré sur les lois sacrificielles, les règles de pureté rituelle et le Code de Sainteté (ch. 17–26) incluant le commandement d'aimer son prochain comme soi-même et la justice jubilaire."),
    (4, 1, 36, "exodus_judges_iron1", -1250, -1180, "sinai_egypt", "Sinaï, Qadesh-Barnéa & plaines de Moab", "Sinai & Moab", 30.65, 34.42, "Organisation militaire et tribale du désert", "Génération du désert avant l'entrée en Canaan", "Murmures, révoltes internes, épreuves de traversée", "Livre des Nombres", "Le Livre des Nombres décrit les recensements, l'organisation des douze tribus autour du sanctuaire et quarante années de pérégrination entre le Sinaï et les frontières de Moab."),
    (5, 1, 34, "united_divided_monarchy", -1200, -622, "canaan_judah_jerusalem", "Plaines de Moab & Royaume de Juda (Josias)", "Moab & Judah", 31.80, 35.60, "Réforme centralisée de l'Alliance", "Peuple rassemblé avant le Jourdain", "Mémoire de la délivrance, prévention de l'idolâtrie et protection des vulnérables", "Deutéronome", "Formulé comme une série de grands discours d'adieu de Moïse en Moab, le Deutéronome récapitule la Loi en mettant l'accent sur l'amour du Dieu unique (Shema Israël), la justice sociale et l'intériorité du cœur."),
    (6, 1, 24, "exodus_judges_iron1", -1200, -1050, "canaan_judah_jerusalem", "Jéricho, Sichem & hauts plateaux de Canaan", "Canaan", 31.87, 35.44, "Confédération des douze tribus", "Tribus israélites", "Installation en terre cananéenne et renouvellement d'alliance à Sichem", "Livre de Josué", "Premier livre des Prophètes antérieurs relatant l'entrée en Canaan sous Josué, le partage territorial entre les tribus et l'assemblée d'alliance de Sichem."),
    (7, 1, 21, "exodus_judges_iron1", -1200, -1020, "canaan_judah_jerusalem", "Collines d'Éphraïm, Galilée & Juda", "Hill country of Canaan", 32.22, 35.28, "Chefferie charismatique sans roi central", "Tribus isolées face aux cités voisines", "Cycles d'anarchie politique, crise morale et sauvetages locaux", "Livre des Juges", "Tableau lucide et souvent tragique de la période pré-monarchique en Israël (« en ce temps-là, il n'y avait point de roi en Israël »), marquée par des libérateurs ponctuels tels que Débora, Gédéon ou Samson."),
    (8, 1, 4, "persian_postexilic", -1100, -450, "canaan_judah_jerusalem", "Bethléem de Juda & Moab", "Bethlehem & Moab", 31.70, 35.20, "Droit coutumier rural du rachat familial", "Foyers ruraux judéens", "Famine, solidarité envers la veuve étrangère et ouverture identitaire", "Livre de Ruth", "Récit pastoral situé au temps des Juges (et souvent relu à l'époque post-exilique) qui valorise la fidélité (hesed) de Ruth la Moabite, étrangère intégrée à la lignée de David à Bethléem."),
    (9, 1, 31, "united_divided_monarchy", -1050, -970, "canaan_judah_jerusalem", "Siloh, Gibéa & Juda", "Judah & Benjamin", 32.05, 35.29, "Transition du juge prophète vers la monarchie", "Royaume naissant d'Israël", "Pression philistine, demande d'un roi, rupture entre Saül et David", "Premier livre de Samuel", "Chronique fondatrice de l'instauration de la royauté en Israël autour de Samuel, du règne tragique de Saül et de l'ascension du jeune David."),
    (10, 1, 24, "united_divided_monarchy", -1010, -970, "canaan_judah_jerusalem", "Hébron & Jérusalem (Cité de David)", "Hebron & Jerusalem", 31.77, 35.24, "Monarchie unifiée de David", "Cour royale et tribus unifiées", "Centralisation à Jérusalem, fautes morales du roi et révoltes dynastiques", "Deuxième livre de Samuel", "Règne du roi David à Hébron puis Jérusalem, Alliance davidique (ch. 7), récit réaliste de sa faute avec Bath-Schéba, crise d'Absalom et chant de délivrance."),
    (11, 1, 22, "united_divided_monarchy", -970, -850, "canaan_judah_jerusalem", "Jérusalem & Samarie (Royaume du Nord)", "Jerusalem & Samaria", 32.28, 35.19, "Apogée de Salomon puis schisme Nord/Sud", "Cours de Jérusalem et de Samarie", "Construction du Temple, fiscalité, division en deux royaumes et ministère d'Élie", "Premier livre des Rois", "Relate le règne de Salomon et l'édification du Premier Temple, puis le schisme politique entre Israël (Nord) et Juda (Sud), jusqu'à l'affrontement du prophète Élie contre le culte de Baal."),
    (12, 1, 25, "babylonian_exile", -850, -560, "mesopotamia_persia", "Samarie, Jérusalem & Babylone", "Samaria, Jerusalem & Babylon", 31.77, 35.23, "Crises assyrienne (-722) & babylonienne (-586)", "Exilés de Juda cherchant le sens de la chute", "Chute de Samarie puis destruction de Jérusalem et du Temple", "Deuxième livre des Rois", "Suit le destin parallèle des deux royaumes jusqu'à la chute de Samarie devant l'Assyrie (722 av. J.-C.), la réforme de Josias, puis le siège et la destruction de Jérusalem par Nabuchodonosor II en 586 av. J.-C."),
    (13, 1, 29, "persian_postexilic", -450, -330, "canaan_judah_jerusalem", "Jérusalem (province perse de Yehoud)", "Yehud (Persian Judah)", 31.78, 35.23, "Province théocratique sous tutelle perse", "Communauté post-exilique reconstruisant le Temple", "Relecture liturgique et généalogique centrée sur David", "Livres des Chroniques", "Réécriture sacerdotale et liturgique de l'histoire d'Israël à l'époque perse (IVe s. av. J.-C.), présentant David comme organisateur du culte et des chantres du Temple."),
    (14, 1, 36, "persian_postexilic", -450, -330, "canaan_judah_jerusalem", "Jérusalem (Second Temple)", "Jerusalem", 31.78, 35.23, "Administration du Second Temple", "Fidèles de Yehoud après le retour", "Édit de Cyrus, réformes royales de Juda et responsabilité morale des rois", "Livres des Chroniques", "Histoire des rois de Juda depuis Salomon jusqu'à l'édit de libération de Cyrus (538 av. J.-C.), soulignant la réforme cultuelle, la prière d'humilité et la fidélité au Temple."),
    (15, 1, 10, "persian_postexilic", -538, -400, "canaan_judah_jerusalem", "Suse / Babylone → Jérusalem", "Jerusalem (Yehud)", 31.78, 35.23, "Province achéménide de Transeuphratène", "Rapatriés de Babylone", "Reconstruction de l'autel, opposition régionale et réforme identitaire d'Esdras", "Livre d'Esdras", "Chronique du retour des exilés sous Cyrus et Darius, reconstruction du Second Temple de Jérusalem et mission juridique du scribe Esdras."),
    (16, 1, 13, "persian_postexilic", -445, -400, "canaan_judah_jerusalem", "Suse → Murailles de Jérusalem", "Jerusalem", 31.78, 35.23, "Gouvernorat juif sous Artaxerxès Ier", "Habitants de Jérusalem", "Remparts en ruines, crise de dettes entre riches et pauvres, lecture de la Loi", "Livre de Néhémie", "Mémoires de Néhémie, échanson d'Artaxerxès nommé gouverneur de Judée (~445 av. J.-C.), reconstruisant les murailles et promulguant la remise des dettes sociales avec Esdras."),
    (17, 1, 10, "persian_postexilic", -480, -300, "mesopotamia_persia", "Suse (capitale perse, Iran actuel)", "Susa (Persia)", 32.19, 48.25, "Cour impériale achéménide de Xerxès", "Juifs de la diaspora orientale", "Menace de pogrom administratif en diaspora et survie politique", "Livre d'Esther", "Récit de cour situé à Suse dans l'Empire perse, montrant comment la diaspora juive échappe à un décret d'extermination grâce au courage d'Esther et Mardochée (origine de Pourim)."),
    (18, 1, 42, "persian_postexilic", -600, -350, "canaan_judah_jerusalem", "Pays d'Ouz (Transjordanie / Idumée)", "Land of Uz", 30.80, 35.60, "Cercle sapientiel international du Proche-Orient", "Sages réfléchissant au problème du mal", "Effondrement du juste innocent et remise en cause du dogme de rétribution", "Livre de Job", "Poème philosophique et théologique majeur de la Bible sur la souffrance du juste innocent, contestant la théorie facile de la rétribution immédiate avant la révélation créatrice de Dieu."),
    (19, 1, 150, "united_divided_monarchy", -1000, -300, "canaan_judah_jerusalem", "Jérusalem (Premier & Second Temple)", "Jerusalem Temple", 31.78, 35.23, "Liturgie royale, exilique & pèlerinages", "Fidèles, rois et chantres d'Israël", "Louange cosmique, détresse de l'exil, injustice des puissants et confiance", "Livre des Psaumes", "Recueil de 150 poèmes et hymnes liturgiques composés sur plusieurs siècles (tradition davidique, exil et Second Temple), embrassant lamentation, justice sociale, méditation de la Loi et adoration."),
    (20, 1, 31, "united_divided_monarchy", -950, -350, "canaan_judah_jerusalem", "Cours royales et écoles de scribes de Juda", "Judah", 31.78, 35.23, "Tradition sapientielle scribale", "Jeunes gens et conseillers royaux", "Maîtrise de la langue, équité commerciale et figure de Dame Sagesse", "Livre des Proverbes", "Anthologie de maximes pratiques et de grands poèmes sur la Sagesse personnifiée (ch. 8), reflétant l'éducation morale et civique du Proche-Orient ancien."),
    (21, 1, 12, "hellenistic_second_temple", -300, -200, "canaan_judah_jerusalem", "Jérusalem hellénistique", "Hellenistic Jerusalem", 31.78, 35.23, "Judée lagide / hellénistique", "Sages lucides devant l'absurde", "Futilité de l'agitation humaine, inégalité sociale et temps compté", "Ecclésiaste", "Œuvre sapientielle critique (Qohelet) rédigée probablement au IIIe siècle av. J.-C., méditant sur la fugacité de l'existence (« vanité des vanités »), le travail, la mort et la joie sobre du présent."),
    (22, 1, 8, "persian_postexilic", -950, -300, "canaan_judah_jerusalem", "Jérusalem, Saron, Liban & jardins de Judée", "Jerusalem & Levant", 31.78, 35.23, "Poésie lyrique de cour et de noces", "Époux et traditions nuptiales", "Célébration de l'amour humain mutuel et fidèle", "Cantique des cantiques", "Recueil de chants d'amour lyriques célébrant la beauté, le désir et la fidélité (« l'amour est fort comme la mort »), lu à la fois comme poésie nuptiale et allégorie d'alliance."),
    (23, 1, 39, "united_divided_monarchy", -742, -700, "canaan_judah_jerusalem", "Jérusalem face à l'Empire assyrien", "Jerusalem", 31.78, 35.23, "Monarchie de Juda menacée par l'Assyrie", "Rois Achaz & Ézéchias, élite de Jérusalem", "Injustices sociales, pactes militaires vs foi en Dieu, menace de Sennachérib", "Livre d'Ésaïe", "Premier Ésaïe (ch. 1–39) : prédication du prophète Ésaïe au VIIIe siècle av. J.-C. à Jérusalem face à l'expansion assyrienne, dénonçant le formalisme cultuel sans justice sociale et annonçant le roi messianique."),
    (23, 40, 55, "babylonian_exile", -550, -538, "mesopotamia_persia", "Communauté des exilés à Babylone", "Babylon", 32.54, 44.42, "Fin de l'Empire néo-babylonien devant Cyrus", "Exilés abattus de Juda", "Consolation de l'exil, monothéisme cosmique et figure du Serviteur souffrant", "Livre d'Ésaïe", "Deutéro-Ésaïe (ch. 40–55, « Livre de la Consolation ») : parole prophétique à la fin de l'Exil à Babylone lors de la montée de Cyrus, proclamant le salut universel des nations et le Serviteur souffrant (ch. 53)."),
    (23, 56, 66, "persian_postexilic", -538, -450, "canaan_judah_jerusalem", "Jérusalem post-exilique", "Post-exilic Jerusalem", 31.78, 35.23, "Reconstruction difficile sous domination perse", "Communauté revenue d'exil", "Tensions entre rapatriés et exclus, vrai jeûne libérateur et espérance cosmique", "Livre d'Ésaïe", "Trito-Ésaïe (ch. 56–66) : oracles de la restauration à Jérusalem affirmant que le vrai jeûne consiste à rompre les chaînes de l'injustice et ouvrant la maison de prière à tous les peuples."),
    (24, 1, 52, "babylonian_exile", -627, -580, "canaan_judah_jerusalem", "Anatot, Jérusalem & Égypte", "Jerusalem & Egypt", 31.78, 35.23, "Agonie de Juda entre Égypte et Babylone", "Rois, prêtres et assiégés de Jérusalem", "Siège et chute de Jérusalem (-586), fausse sécurité du Temple, Nouvelle Alliance", "Livre de Jérémie", "Oracles et confessions de Jérémie lors des dernières décennies du royaume de Juda jusqu'à la destruction de Jérusalem (-586), culminant dans la promesse d'une Nouvelle Alliance inscrite dans le cœur (ch. 31)."),
    (25, 1, 5, "babylonian_exile", -586, -550, "canaan_judah_jerusalem", "Ruines de Jérusalem après 586 av. J.-C.", "Ruined Jerusalem", 31.77, 35.23, "Ville dévastée et population déportée", "Survivants en deuil", "Famine, destruction du Temple, deuil collectif et espérance ténue", "Livre des Lamentations", "Cinq poèmes élégiaques acrostiches composant le deuil liturgique de la destruction de Jérusalem et du Premier Temple en 586 av. J.-C."),
    (26, 1, 48, "babylonian_exile", -593, -571, "mesopotamia_persia", "Bords du fleuve Kebar (Tel-Abib, Babylonie)", "Babylonia (Chebar)", 32.12, 45.22, "Colonie de déportés en Babylonie", "Déportés de 597 av. J.-C.", "Perte du Temple, responsabilité personnelle (ch. 18), résurrection d'Israël (ch. 37)", "Livre d'Ézéchiel", "Prophète et prêtre déporté à Babylone en 597 av. J.-C., Ézéchiel réinvente la présence divine loin du Temple, proclame la responsabilité morale individuelle et annonce un cœur nouveau."),
    (27, 1, 12, "hellenistic_second_temple", -580, -164, "mesopotamia_persia", "Babylone / Judée séleucide (Antiochus IV)", "Babylon & Judea", 32.54, 44.42, "Empires néo-babylonien, perse puis séleucide", "Fidèles résistant à l'assimilation", "Persécution religieuse, loyauté sous contrainte impériale et vision apocalyptique", "Livre de Daniel", "Alliant récits de cour fidèles en exil babylonien (ch. 1–6) et grandes visions apocalyptiques des empires successifs jusqu'à la crise séleucide (-167/-164), le livre inaugure la résurrection explicite et la souveraineté finale du Fils d'homme."),
    (28, 1, 14, "united_divided_monarchy", -755, -725, "canaan_judah_jerusalem", "Royaume du Nord (Israël / Samarie)", "Northern Israel", 32.28, 35.19, "Déclin du royaume du Nord avant l'Assyrie", "Israël prospère mais idolâtre", "Injustice, culte syncrétiste de Baal et amour conjugal fidèle de Dieu", "Livre d'Osée", "Prophète du royaume du Nord au VIIIe siècle av. J.-C., Osée exprime l'alliance brisée et pardonnante par la métaphore d'un mariage blessé (« Je veux la miséricorde, et non le sacrifice »)."),
    (29, 1, 3, "persian_postexilic", -500, -350, "canaan_judah_jerusalem", "Jérusalem & Judée", "Jerusalem", 31.78, 35.23, "Communauté agricole de Judée post-exilique", "Paysans et prêtres de Juda", "Invasion de sauterelles, jeûne collectif et effusion universelle de l'Esprit", "Livre de Joël", "Partant d'une crise agricole majeure (nuée de sauterelles), Joël appelle au retournement intérieur (« déchirez vos cœurs et non vos vêtements ») et promet l'effusion de l'Esprit sur toute chair."),
    (30, 1, 9, "united_divided_monarchy", -760, -750, "canaan_judah_jerusalem", "Béthel & Samarie (venu de Teqoa en Juda)", "Bethel & Samaria", 31.93, 35.22, "Prospérité de Jéroboam II avec fortes inégalités", "Élite marchande et sanctuaire royal de Béthel", "Oppression des pauvres, corruption des tribunaux et formalisme religieux", "Livre d'Amos", "Premier prophète écrivain du VIIIe s. av. J.-C., berger de Teqoa envoyé dénoncer au Nord le luxe fondé sur l'exploitation des miséreux (« Que le droit jaillisse comme une eau vive »)."),
    (31, 1, 1, "babylonian_exile", -586, -500, "canaan_judah_jerusalem", "Frontière Judée–Édom", "Edom & Judah", 30.33, 35.44, "Pillage de Jérusalem avec complicité édomite", "Survivants de Juda", "Trahison fraternelle d'Édom lors de la chute de Jérusalem", "Livre d'Abdias", "Plus court livre de l'Ancien Testament (21 versets), prononçant le jugement d'Édom pour avoir profité du sac de Jérusalem par Babylone."),
    (32, 1, 4, "persian_postexilic", -500, -350, "mesopotamia_persia", "Jaffa → Méditerranée → Ninive", "Joppa & Nineveh", 36.36, 43.15, "Souvenir de la capitale assyrienne à l'époque perse", "Public judéen face aux nations païennes", "Refus prophétique d'aller pardonner à l'ennemi étranger", "Livre de Jonas", "Fable prophétique et ironique questionnant le repli nationaliste : Dieu envoie Jonas sauver Ninive, la capitale même de l'oppresseur assyrien, par la repentance de ses habitants."),
    (33, 1, 7, "united_divided_monarchy", -735, -700, "canaan_judah_jerusalem", "Morésheth-Gath & Jérusalem", "Moresheth & Jerusalem", 31.60, 34.88, "Campagne paysanne de Juda écrasée d'impôts", "Peuple rural contre grands propriétaires de Jérusalem", "Expropriation foncière, corruption judiciaire et crise assyrienne", "Livre de Michée", "Contemporain rural d'Ésaïe, Michée défend les paysans ruinés, prédit la chute des puissants et résume toute la Loi en trois exigences : pratiquer la justice, aimer la miséricorde et marcher humblement avec Dieu (6:8)."),
    (34, 1, 3, "united_divided_monarchy", -650, -612, "mesopotamia_persia", "Juda face à Ninive (Assyrie)", "Nineveh (Assyria)", 36.36, 43.15, "Déclin brutal de l'Empire néo-assyrien", "Juda oppressé par l'Assyrie", "Chute de Ninive (612 av. J.-C.) et fin de la terreur militaire assyrienne", "Livre de Nahum", "Poème d'une rare intensité décrivant la chute imminente de Ninive, métropole impériale assyrienne, comme une délivrance pour les peuples vassalisés."),
    (35, 1, 3, "babylonian_exile", -608, -598, "canaan_judah_jerusalem", "Jérusalem sous la montée de Babylone", "Jerusalem", 31.78, 35.23, "Basculement géopolitique vers les Chaldéens", "Croyants troublés par l'injustice impunie", "Comment Dieu peut-il utiliser un oppresseur plus cruel encore ?", "Livre de Habacuc", "Dialogue audacieux entre le prophète et Dieu face au triomphe des empires violents, conclu par la maxime « le juste vivra par sa fidélité/foi »."),
    (36, 1, 3, "united_divided_monarchy", -635, -622, "canaan_judah_jerusalem", "Jérusalem sous le règne du jeune Josias", "Jerusalem", 31.78, 35.23, "Veille de la réforme religieuse de Josias", "Élite corrompue & « humbles du pays »", "Syncrétisme politique et émergence d'un reste humble et vrai", "Livre de Sophonie", "Annonce le « Jour de l'Éternel » contre l'arrogance et l'injustice à Jérusalem, tout en promettant l'affermissement d'un peuple humble et modeste ne pratiquant pas la fraude."),
    (37, 1, 2, "persian_postexilic", -520, -520, "canaan_judah_jerusalem", "Jérusalem (an 2 de Darius Ier)", "Jerusalem", 31.78, 35.23, "Province perse appauvrie après le retour", "Rapatriés découragés négligeant le Temple", "Priorités matérielles privées vs reconstruction communautaire", "Livre d'Aggée", "Quatre exhortations datées de l'an 520 av. J.-C. encourageant Zorobabel et le grand-prêtre Josué à achever le Second Temple malgré la modestie des moyens."),
    (38, 1, 14, "persian_postexilic", -520, -450, "canaan_judah_jerusalem", "Jérusalem (restauration du Second Temple)", "Jerusalem", 31.78, 35.23, "Yehoud achéménide & espoirs davidiques", "Communauté restaurée en attente de paix", "Légitimité sacerdotale et royale, accueil des nations", "Livre de Zacharie", "Visions nocturnes (ch. 1–8) soutenant la reconstruction en 520–518 av. J.-C. (« ni par la puissance ni par la force, mais par mon Esprit ») et oracles messianiques du roi humble sur un ânon (ch. 9–14)."),
    (39, 1, 4, "persian_postexilic", -460, -430, "canaan_judah_jerusalem", "Jérusalem avant Néhémie", "Jerusalem", 31.78, 35.23, "Lassitude religieuse sous l'administration perse", "Prêtres négligents & foyers en crise", "Offrandes avilies, répudiations conjugales et scepticisme sur la justice divine", "Livre de Malachie", "Dernier des douze Petits Prophètes, structuré en six disputes dialoguées dénonçant l'hypocrisie cultuelle, les divorces injustes et promettant le retour d'Élie."),
    (40, 1, 28, "apostolic_1st_century", 70, 90, "asia_minor_syria", "Antioche de Syrie / Galilée", "Antioch & Galilee", 36.20, 36.16, "Empire romain après la destruction du Temple (70)", "Judéo-chrétiens en dialogue/rupture avec la synagogue", "Réinterprétation de la Loi par Jésus comme Nouveau Moïse", "Évangile selon Matthieu", "Évangile ecclésial et catéchétique présentant Jésus comme Messie d'Israël et interprète suprême de la Torah (Sermon sur la montagne, accomplissement des Écritures) dans le climat post-70 apr. J.-C."),
    (41, 1, 16, "apostolic_1st_century", 64, 72, "rome_west_empire", "Rome (ou Syrie) pendant la guerre de Judée", "Rome / Judea", 41.90, 12.49, "Persécution néronienne & crise de Jérusalem", "Chrétiens d'origine païenne sous persécution", "Scandale d'un Messie souffrant et fidélité dans l'épreuve", "Évangile selon Marc", "Plus ancien des quatre Évangiles canoniques, récit vif et centré sur les actes, l'incompréhension des disciples et la Passion du Serviteur qui donne sa vie."),
    (42, 1, 24, "apostolic_1st_century", 75, 90, "greece_aegean", "Monde gréco-romain (Grèce / Achaïe / Antioche)", "Aegean Greco-Roman World", 37.98, 23.73, "Pax Romana urbaine à fortes disparités sociales", "Lecteurs hellénisés cultivés (« Théophile »)", "Ouverture universelle aux pauvres, femmes, étrangers (Samaritains) et oubliés", "Évangile selon Luc", "Œuvre d'historien hellénistique (Luc–Actes) soulignant la compassion universelle de Jésus pour les exclus, les pauvres, les étrangers et la place de l'Esprit et de la prière."),
    (43, 1, 21, "apostolic_1st_century", 90, 100, "asia_minor_syria", "Éphèse (Asie Mineure)", "Ephesus", 37.94, 27.36, "Province d'Asie sous Domitien", "Communautés johanniques expulsées des synagogues", "Dialogue avec la philosophie grecque (Logos) et controverse christologique", "Évangile selon Jean", "Évangile théologique et méditatif (« Au commencement était le Logos »), centré sur les sept signes, les grands discours identitaires de Jésus et le commandement d'amour mutuel."),
    (44, 1, 28, "apostolic_1st_century", 75, 95, "rome_west_empire", "Jérusalem → Antioche → Grèce → Rome", "Jerusalem to Rome", 37.98, 23.73, "Provinces romaines orientales jusqu'à Rome", "Église multi-ethnique issue du judaïsme et des nations", "Transition du judaïsme palestinien vers l'universalisme sans circoncision", "Actes des Apôtres", "Second tome de Luc retraçant l'expansion du christianisme de Jérusalem à Rome à travers Pierre, Étienne et les voyages missionnaires de Paul."),
    (45, 1, 16, "apostolic_1st_century", 56, 58, "rome_west_empire", "Écrite de Corinthe vers les assemblées de Rome", "Corinth → Rome", 41.90, 12.49, "Rome impériale après le retour des Juifs (édit de Claude)", "Chrétiens juifs et païens divisés à Rome", "Comment la justification par la foi unit Juifs et non-Juifs sans supériorité", "Épître aux Romains", "Somme théologique majeure de Paul écrite vers 57 apr. J.-C. avant son voyage à Jérusalem et Rome, exposant la justice de Dieu, la foi d'Abraham, le sort d'Israël et l'éthique civique."),
    (46, 1, 16, "apostolic_1st_century", 54, 56, "greece_aegean", "Corinthe (écrite d'Éphèse)", "Corinth (Greece)", 37.91, 22.88, "Port cosmopolite romain marqué par les inégalités", "Jeune communauté grecque socialement divisée", "Factions, procès civils, liberté vs scandale du faible, repas communautaires, charismes", "Première épître aux Corinthiens", "Lettre pastorale concrète à une Église urbaine traversée de clivages sociaux et spirituels, culminant dans l'hymne à l'agapè (ch. 13) et la résurrection (ch. 15)."),
    (47, 1, 13, "apostolic_1st_century", 55, 57, "greece_aegean", "Macédoine → Corinthe", "Macedonia & Corinth", 40.64, 22.94, "Villes romaines de Grèce", "Communauté de Corinthe réconciliée mais troublée", "Collecte de solidarité pour Jérusalem et défense de la faiblesse apostolique", "Deuxième épître aux Corinthiens", "Lettre la plus personnelle de Paul, exposant la « puissance qui s'accomplit dans la faiblesse », le ministère de la réconciliation et la collecte solidaire entre Églises."),
    (48, 1, 6, "apostolic_1st_century", 49, 55, "asia_minor_syria", "Anatolie centrale (Galatie)", "Galatia (Anatolia)", 39.93, 32.86, "Province romaine de Galatie", "Croyants non-juifs pressés d'adopter les rites mosaïques", "Conflit sur la circoncision, liberté en Christ vs légalisme identitaire", "Épître aux Galates", "Lettre ardente défendant l'égalité sans distinction (« il n'y a plus ni Juif ni Grec, ni esclave ni libre ») et la liberté portée par la foi et l'Esprit."),
    (49, 1, 6, "apostolic_1st_century", 60, 80, "asia_minor_syria", "Éphèse & vallée du Méandre", "Ephesus (Asia Minor)", 37.94, 27.36, "Province prospère d'Asie Mineure", "Assemblées gentiles d'Asie", "Réconciliation cosmique entre Juifs et nations (« mur abattu »), vie domestique", "Épître aux Éphésiens", "Méditation ecclésiologique et cosmique sur l'unité du corps du Christ abattant les barrières ethniques et appelant à revêtir l'armure spirituelle de paix et de vérité."),
    (50, 1, 4, "apostolic_1st_century", 60, 62, "greece_aegean", "Colonie romaine de Philippes (Macédoine)", "Philippi (Macedonia)", 41.01, 24.28, "Colonie de vétérans romains", "Petite Église fidèle et persécutée", "Paul emprisonné encourageant à la joie, l'humilité (hymne ch. 2) et le détachement", "Épître aux Philippiens", "Lettre d'amitié écrite depuis la prison, célébrant la kénose (abaissement volontaire) du Christ et une paix intérieure supérieure aux circonstances matérielles."),
    (51, 1, 4, "apostolic_1st_century", 60, 75, "asia_minor_syria", "Colosses (Phrygie, Anatolie)", "Colossae (Phrygia)", 37.79, 29.26, "Cité phrygienne multireligieuse", "Chrétiens attirés par un syncrétisme ascétique", "Culte des puissances élémentaires vs plénitude du Christ", "Épître aux Colossiens", "Hymne à la primauté cosmique du Christ sur les puissances et invitation à une éthique renouvelée rejetant les tabous rituels purement humains."),
    (52, 1, 5, "apostolic_1st_century", 50, 51, "greece_aegean", "Thessalonique (port de Macédoine)", "Thessalonica", 40.64, 22.94, "Capitale provinciale romaine", "Artisans nouvellement convertis sous hostilité civique", "Attente eschatologique, deuil des morts et éthique du travail quotidien", "Première épître aux Thessaloniciens", "Plus ancien texte écrit du Nouveau Testament (~50–51 apr. J.-C.), encourageant une communauté soumise à l'hostilité locale et appelant à une vie paisible, fraternelle et laborieuse."),
    (53, 1, 3, "apostolic_1st_century", 51, 75, "greece_aegean", "Thessalonique", "Thessalonica", 40.64, 22.94, "Cité macédonienne romaine", "Fidèles troublés par des rumeurs de fin imminente", "Oisiveté eschatologique et persévérance", "Deuxième épître aux Thessaloniciens", "Mise au point contre l'effervescence apocalyptique hâtive (« si quelqu'un ne veut pas travailler, qu'il ne mange pas non plus »)."),
    (54, 1, 6, "apostolic_1st_century", 64, 95, "asia_minor_syria", "Éphèse", "Ephesus", 37.94, 27.36, "Assemblées structurées en contexte impérial", "Responsables locaux (Timothée)", "Gouvernance communautaire, faux docteurs et intégration civique", "Première épître à Timothée", "Épître pastorale traitant de l'organisation des assemblées, des critères moraux des anciens et diacres, du soin des veuves et de l'avertissement contre l'amour de l'argent."),
    (55, 1, 4, "apostolic_1st_century", 65, 95, "rome_west_empire", "Rome (cachot) → Éphèse", "Rome → Ephesus", 41.90, 12.49, "Répression impériale romaine", "Relève pastorale (Timothée)", "Solitude du prisonnier, transmission du dépôt et endurance dans l'épreuve", "Deuxième épître à Timothée", "Testament spirituel adressé à Timothée face à l'imminence du martyre, appelant à transmettre fidèlement l'enseignement sans céder à l'esprit de crainte."),
    (56, 1, 3, "apostolic_1st_century", 64, 95, "greece_aegean", "Île de Crète", "Crete", 35.24, 24.81, "Villes crétoises romanisées", "Jeunes Églises de Crète", "Intégrité publique, accueil et distinction face aux querelles verbales", "Épître à Tite", "Instructions organisationnelles pour les communautés de Crète centrées sur les bonnes œuvres visibles et l'éthique civique."),
    (57, 1, 1, "apostolic_1st_century", 60, 62, "asia_minor_syria", "Rome / Éphèse → Colosses", "Colossae", 37.79, 29.26, "Droit esclavagiste romain", "Un maître chrétien (Philémon) et son esclave en fuite (Onésime)", "Subversion fraternelle de l'esclavage antique sans révolution juridique directe", "Épître à Philémon", "Billet le plus court de Paul (25 versets) plaidant avec tact pour qu'Onésime, esclave fugitif, soit accueilli non plus comme esclave mais comme frère bien-aimé."),
    (58, 1, 13, "apostolic_1st_century", 65, 90, "rome_west_empire", "Diaspora hellénistique (Rome / Alexandrie)", "Rome / Alexandria", 41.90, 12.49, "Persécution morale & question du Temple disparu", "Chrétiens d'origine juive tentés de revenir aux rites anciens", "Transition du sacerdoce lévitique vers la Nouvelle Alliance intérieure", "Épître aux Hébreux", "Homélie oratoire hellénistique reliant l'Ancien Testament (Psaumes, Jérémie 31) à l'accomplissement spirituel du sacerdoce et proposant la célèbre galerie des témoins de la foi (ch. 11)."),
    (59, 1, 5, "apostolic_1st_century", 48, 85, "canaan_judah_jerusalem", "Jérusalem & Diaspora des douze tribus", "Jerusalem & Diaspora", 31.78, 35.23, "Tensions socio-économiques en Judée et diaspora", "Assemblées judéo-chrétiennes pauvres face aux notables riches", "Favoritisme envers les riches, salaires retenus des moissonneurs, maîtrise de la langue", "Épître de Jacques", "Écrit sapientiel chrétien héritier d'Amos et des Proverbes, unissant foi vivante et justice sociale concrète (« la foi sans les œuvres est morte ») et avertissant des ravages de la langue."),
    (60, 1, 5, "apostolic_1st_century", 63, 85, "asia_minor_syria", "Rome (« Babylone ») → Anatolie du Nord", "Pontus, Galatia, Cappadocia", 40.55, 34.95, "Provinces impériales d'Anatolie", "Chrétiens marginalisés et calomniés (« étrangers et voyageurs »)", "Comment répondre aux insultes sociales par la douceur sans reniement", "Première épître de Pierre", "Lettre pastorale de consolation aux communautés dispersées d'Asie Mineure appelées à répondre à l'hostilité civique par l'hospitalité, l'honneur et la douceur."),
    (61, 1, 3, "apostolic_1st_century", 66, 110, "asia_minor_syria", "Monde gréco-romain", "Greco-Roman East", 37.94, 27.36, "Début du IIe siècle / mémoire apostolique", "Assemblées troublées par le scepticisme", "Délai perçu de l'attente eschatologique et dérives libertines", "Deuxième épître de Pierre", "Exhortation testamentaire soulignant la patience de Dieu (« un jour est comme mille ans ») et l'appel à croître dans la maîtrise de soi et l'amour fraternel."),
    (62, 1, 5, "apostolic_1st_century", 90, 105, "asia_minor_syria", "Asie Mineure (Éphèse)", "Ephesus (Asia)", 37.94, 27.36, "Communautés johanniques à la fin du Ier siècle", "Fidèles secoués par un schisme interne", "Séparation communautaire, docétisme naissant et preuve concrète de l'amour", "Première épître de Jean", "Méditation sur Dieu comme Lumière et Amour (agapè), refusant toute spiritualité désincarnée qui ignorerait le frère dans le besoin."),
    (63, 1, 1, "apostolic_1st_century", 90, 105, "asia_minor_syria", "Asie Mineure", "Asia Minor", 37.94, 27.36, "Réseaux d'Églises domestiques", "Une Église locale (« la Dame élue »)", "Prudence dans l'accueil de prédicateurs itinérants", "Deuxième épître de Jean", "Court billet pastoral rappelant l'équilibre entre hospitalité fraternelle et fidélité doctrinale à l'amour et à la vérité."),
    (64, 1, 1, "apostolic_1st_century", 90, 105, "asia_minor_syria", "Asie Mineure", "Asia Minor", 37.94, 27.36, "Églises locales autonomes", "Gaïus, hôte généreux face à Diotrèphe", "Conflit d'autorité locale et accueil des missionnaires étrangers", "Troisième épître de Jean", "Instantané précieux de la vie matérielle et des tensions de leadership dans les premières Églises domestiques."),
    (65, 1, 1, "apostolic_1st_century", 65, 95, "canaan_judah_jerusalem", "Syrie / Palestine", "Syria / Judea", 32.70, 35.30, "Milieu judéo-chrétien familier des écrits d'Hénoch", "Communautés menacées de division morale", "Contestation de la grâce transformée en prétexte de dissolution", "Épître de Jude", "Billet polémique puisant dans les traditions apocryphes d'Hénoch pour exhorter à la persévérance et à la miséricorde lucide."),
    (66, 1, 22, "apostolic_1st_century", 92, 96, "asia_minor_syria", "Île de Patmos → Sept Églises d'Asie", "Patmos & Seven Churches", 37.31, 26.55, "Culte impérial romain sous Domitien", "Chrétiens d'Asie sous pression économique et cultuelle", "Résistance non-violente à l'idolâtrie impériale (« Babylone »)", "Apocalypse", "Grande fresque apocalyptique écrite à Patmos pour soutenir sept Églises d'Asie Mineure face à l'hégémonie économique et religieuse de l'Empire romain."),
    # --- DEUTEROCANONIQUES & SEPTANTE (101..112) ---
    (101, 1, 14, "hellenistic_second_temple", -250, -175, "mesopotamia_persia", "Diaspora orientale (Ninive / Ecbatane)", "Nineveh & Ecbatana", 35.70, 48.51, "Diaspora juive fidèle en milieu étranger", "Familles juives dispersées", "Solidarité familiale, ensevelissement des morts et confiance dans l'épreuve", "Livre de Tobie", "Roman édifiant de diaspora situant dans la Ninive ancienne une histoire d'entraide familiale, de prière et d'accompagnement providentiel (l'ange Raphaël)."),
    (102, 1, 16, "hellenistic_second_temple", -175, -100, "canaan_judah_jerusalem", "Béthulie (Samarie / Galilée)", "Bethulia (Judea)", 32.45, 35.30, "Résistance nationale maccabéenne", "Peuple judéen encerclé", "Asymétrie militaire extrême contre l'invasion impériale", "Livre de Judith", "Récit patriotique et théologique composé à l'époque hasmonéenne illustrant comment le courage et la foi d'une veuve déjouent la superpuissance impériale."),
    (103, 1, 19, "hellenistic_second_temple", -50, 30, "sinai_egypt", "Alexandrie (Égypte lagide / romaine)", "Alexandria", 31.20, 29.92, "Cité cosmopolite hellénistique d'Alexandrie", "Juifs hellénisés éduqués dans la philosophie grecque", "Dialogue entre Torah juive, platonisme, stoïcisme et cultes égyptiens", "Livre de la Sagesse", "Œuvre maîtresse du judaïsme alexandrin en grec (Ier s. av. J.-C.), dialoguant directement avec la philosophie grecque autour de l'immortalité de l'âme et de la Sagesse cosmique."),
    (104, 1, 51, "hellenistic_second_temple", -190, -130, "canaan_judah_jerusalem", "Jérusalem (traduit à Alexandrie)", "Jerusalem & Alexandria", 31.78, 35.23, "Judée sous transition lagide-séleucide", "Jeunes scribes et familles", "Intégration mesurée de la culture grecque sans perdre la Sagesse biblique", "Ecclésiastique (Siracide)", "Grand traité de sagesse pratique composé en hébreu vers 180 av. J.-C. par Jésus Ben Sira à Jérusalem, traduit en grec à Alexandrie, couvrant amitié, humilité, médecine et crainte de Dieu."),
    (105, 1, 6, "hellenistic_second_temple", -200, -100, "mesopotamia_persia", "Babylone & Jérusalem", "Babylon & Jerusalem", 32.54, 44.42, "Diaspora juive méditative", "Exilés et communauté de Jérusalem", "Repentance collective, éloge de la Sagesse et satire des idoles", "Livre de Baruch", "Recueil liturgique attribué au secrétaire de Jérémie contenant une confession pénitentielle collective et une satire célèbre des idoles inertes."),
    (106, 1, 16, "hellenistic_second_temple", -167, -100, "canaan_judah_jerusalem", "Modîn & Jérusalem", "Modein & Jerusalem", 31.90, 35.01, "Révolte hasmonéenne contre les Séleucides", "Judéens attachés à la Loi", "Interdiction du culte, profanation du Temple et reconquête de la liberté religieuse", "Premier livre des Maccabées", "Chronique historique majeure relatant le soulèvement de Mattathias et Judas Maccabée contre l'hellénisation forcée d'Antiochus IV Épiphane (~167–134 av. J.-C.)."),
    (107, 1, 15, "hellenistic_second_temple", -180, -120, "canaan_judah_jerusalem", "Jérusalem & Alexandrie", "Jerusalem & Alexandria", 31.78, 35.23, "Diaspora égyptienne soutenant Jérusalem", "Juifs hellénistiques", "Martyre volontaire, création ex nihilo et foi en la résurrection des justes", "Deuxième livre des Maccabées", "Histoire théologique en grec soulignant le martyre fidèle (mère et sept fils) et l'espérance explicite de la résurrection corporelle."),
    (108, 1, 9, "hellenistic_second_temple", -200, -100, "canaan_judah_jerusalem", "Jérusalem / Alexandrie", "Jerusalem / Alexandria", 31.20, 29.92, "Second Temple en traduction grecque", "Lecteurs de la Septante", "Souveraineté de la Vérité sur le vin, le roi et la force", "Livre d'Esdras (grec)", "Version grecque parallèle de Chroniques–Esdras–Néhémie célèbre pour la joute de sagesse des trois gardes à la cour perse : « Au-dessus de tout triomphe la Vérité »."),
    (109, 1, 7, "hellenistic_second_temple", -100, -30, "sinai_egypt", "Alexandrie lagide", "Alexandria", 31.20, 29.92, "Royaume ptolémaïque", "Communauté juive d'Égypte", "Tensions entre loyauté civique et intégrité religieuse en Égypte", "Troisième livre des Maccabées", "Récit alexandrin mettant en scène la préservation miraculeuse des Juifs d'Égypte face à l'hostilité de Ptolémée IV Philopator."),
    (110, 1, 18, "apostolic_1st_century", 20, 100, "asia_minor_syria", "Antioche ou Alexandrie", "Antioch / Alexandria", 36.20, 36.16, "Cité grecque romaine", "Juifs cultivés formés à la rhétorique stoïcienne", "Maîtrise des passions par la « pieuse raison » face à la torture", "Quatrième livre des Maccabées", "Discours philosophique en grec classique fusionnant l'idéal stoïcien de maîtrise des passions (apatheia) avec la fidélité des martyrs d'Israël."),
    (111, 1, 1, "hellenistic_second_temple", -200, -50, "mesopotamia_persia", "Juda / Babylonie", "Juda / Babylon", 32.54, 44.42, "Pénitence royale & liturgie", "Croyants cherchant la miséricorde après la faute", "Comment le plus coupable des rois peut-il être pardonné ?", "Prière de Manassé", "Court psaume pénitentiel de 15 versets illustrant la repentance sans réserve et la miséricorde infinie de Dieu."),
    (112, 1, 1, "hellenistic_second_temple", -300, -100, "canaan_judah_jerusalem", "Jérusalem / Qumrân", "Qumran / Jerusalem", 31.74, 35.46, "Tradition liturgique de la Septante et de Qumrân", "Chantres de la LXX", "Élection du plus humble frère parmi les bergers", "Psaume 151", "Psaume autobiographique conservé dans la Septante (et en hébreu à Qumrân) célébrant l'humble appel du jeune berger David."),
    # --- TEXTES DES TRADITIONS & COURANTS DE PENSÉE (201..218) ---
    (201, 1, 6, "imperial_stoic_rabbinic", -200, 220, "canaan_judah_jerusalem", "Jérusalem & Galilée (Tibériade / Sepphoris)", "Galilee (Mishnah)", 32.79, 35.53, "Judaïsme pharisien puis rabbinique post-70", "Disciples et académies rabbiniques", "Survie du judaïsme par l'étude, la justice et la bienveillance sans le Temple", "Pirkei Avot", "Traité éthique de la Mishna recueillant les maximes des Sages (Hillel, Shammaï, Rabbi Akiva) sur l'étude désintéressée, l'équilibre civique (« Si je ne suis pas pour moi, qui le sera ? Si je ne suis que pour moi, que suis-je ? ») et le droit."),
    (202, 1, 5, "modern_europe", 1997, 2010, "mesoamerica_europe_modern", "Synthèse contemporaine inspirée de l'héritage mésoaméricain", "Contemporary (Nahua-inspired)", 19.43, -99.13, "Société contemporaine globalisée", "Lecteurs en quête de liberté psychologique et d'éthique relationnelle", "Libération des conditionnements collectifs, parole impeccable et intégrité personnelle", "Les Quatre Accords toltèques", "Synthèse analytique et comparative des cinq principes d'éthique personnelle (parole impeccable, ne pas réagir personnellement, ne pas faire de suppositions, faire de son mieux, discernement) dialoguant ici avec l'éthique biblique."),
    (203, 1, 3, "late_antiquity_mesoamerica", 1400, 1560, "mesoamerica_europe_modern", "Vallée de Mexico (Tenochtitlan / Texcoco)", "Valley of Mexico", 19.43, -99.13, "Société nahua (avant et au début du contact colonial)", "Jeunes générations nahuas éduquées au Calmecac", "Transmission de l'humilité, du respect des aînés et de la sobriété morale", "Huehuetlahtolli", "Discours moraux traditionnels nahuas (« paroles des anciens ») recueillis au XVIe siècle, transmettant les valeurs de maîtrise de soi, de douceur et de solidarité civique."),
    (204, 1, 4, "archaic_classical_greece", -750, -680, "greece_aegean", "Béotie (Ascra, Grèce archaïque)", "Boeotia (Greece)", 38.32, 23.09, "Grèce archaïque agraire et aristocratique", "Paysans et auditoire des sanctuaires grecs", "Arbitraire des « rois mangeurs de présents », labeur agricole et justice (Dikè)", "Hésiode", "Poèmes fondateurs d'Hésiode (Théogonie, Les Travaux et les Jours) codifiant le panthéon grec tout en exaltant le travail juste contre l'hybris et les juges corrompus."),
    (205, 1, 4, "archaic_classical_greece", -800, -700, "asia_minor_syria", "Ionie & Troade (Asie Mineure)", "Ionia & Troy", 39.96, 26.24, "Société héroïque grecque archaïque", "Banquets civiques et panhellénisme", "Colère héroïque, gloire guerrière (kléos) vs compassion devant la mort (Priam/Achille)", "Iliade", "Épopée archaïque attribuée à Homère explorant les ravages de la colère d'Achille, le poids du destin, l'honneur guerrier et l'humanité finale du deuil partagé."),
    (206, 1, 4, "archaic_classical_greece", -750, -680, "greece_aegean", "Ithaque, îles ioniennes & Méditerranée", "Ionians & Mediterranean", 38.37, 20.68, "Expansion maritime archaïque grecque", "Cités maritimes grecques", "Exil, hospitalité sacrée (xenia), ruse endurante et nostalgie du foyer", "Odyssée", "Récit du long retour d'Ulysse vers Ithaque mettant au centre l'hospitalité sacrée envers l'étranger, l'ingéniosité patiente et la fidélité domestique."),
    (207, 1, 3, "archaic_classical_greece", -399, -380, "greece_aegean", "Athènes (procès de 399 av. J.-C.)", "Athens", 37.98, 23.73, "Démocratie athénienne restaurée après les Trente Tyrans", "Citoyens et juges d'Athènes", "Procès de Socrate : obéir à sa conscience morale et à la vérité plutôt qu'à la foule", "Apologie de Socrate", "Défense de Socrate écrite par Platon affirmant qu'il vaut mieux subir l'injustice que la commettre et qu'une vie sans examen critique ne vaut pas d'être vécue."),
    (208, 1, 4, "archaic_classical_greece", -385, -360, "greece_aegean", "Académie d'Athènes", "Athens (Academy)", 37.99, 23.71, "Crise de la cité-État athénienne", "Disciples philosophes", "Qu'est-ce que la justice en soi indépendamment des apparences ?", "La République (Platon)", "Dialogues platoniciens (République, Banquet, Phédon) analysant l'âme juste, l'allégorie de la Caverne, l'élévation vers le Bien et l'immortalité rationnelle."),
    (209, 1, 3, "archaic_classical_greece", -340, -322, "greece_aegean", "Lycée d'Athènes & Macédoine", "Athens (Lyceum)", 37.97, 23.74, "Fin de l'indépendance des cités face à la Macédoine", "Citoyens libres cherchant le bonheur civique (eudaimonia)", "Comment former la vertu éthique par l'habitude, la mesure et l'amitié (philia) ?", "Éthique à Nicomaque", "Traité fondateur d'Aristote définissant le bonheur comme activité de l'âme selon la vertu, le juste milieu raisonné et l'amitié civique accomplie."),
    (210, 1, 3, "imperial_stoic_rabbinic", 90, 130, "greece_aegean", "Rome → Nicopolis (Épire, Grèce)", "Nicopolis (Greece)", 39.01, 20.73, "Empire romain (ancien esclave affranchi)", "Jeunes élites et citoyens romains", "Exil des philosophes sous Domitien ; liberté intérieure d'un ancien esclave", "Épictète", "Enseignements stoïciens pratiques recueillis par Arrien, fondant la sérénité sur la distinction rigoureuse entre ce qui dépend de nous (jugement, désir) et ce qui n'en dépend pas."),
    (211, 1, 4, "imperial_stoic_rabbinic", 170, 180, "rome_west_empire", "Campagnes militaires du Danube (Carnuntum) & Rome", "Danube Frontier / Rome", 48.11, 16.86, "Pouvoir impérial absolu en temps de peste et guerre", "L'empereur lui-même dans ses carnets intimes", "Gouverner un empire tout en restant humble, cosmopolite et maître de ses jugements", "Pensées pour moi-même", "Journal philosophique privé de l'empereur Marc Aurèle, rappelant l'unité cosmopolite du genre humain, la brièveté de la gloire et la rectitude intérieure."),
    (212, 1, 4, "axial_asia", -550, -300, "china_yellow_river", "Chine des Royaumes combattants (État de Chu)", "China (Warring States)", 31.20, 112.60, "Guerres féodales incessantes et instabilité politique", "Souverains et sages en quête d'harmonie", "Comment apaiser la violence et gouverner sans contrainte excessive ?", "Tao Te King", "Texte fondateur du taoïsme attribué à Lao Tseu, enseignant le retour à la Voie (Tao), la souplesse de l'eau face à la dureté et l'action non-coercitive (wu wei)."),
    (213, 1, 3, "axial_asia", -500, -400, "china_yellow_river", "Qufu (État de Lu, Chine)", "Qufu (China)", 35.59, 116.99, "Déclin rituel de la dynastie Zhou", "Lettrés, conseillers politiques et familles", "Restaurer la confiance civique par l'humanité (Ren), le rite et l'exemplarité morale", "Entretiens de Confucius", "Recueil fondateur des paroles de Confucius formulant la Règle d'or en miroir (« Ne fais pas à autrui ce que tu ne voudrais pas qu'on te fasse ») et la responsabilité exemplaire du dirigeant."),
    (214, 1, 4, "axial_asia", -480, -250, "india_ganges", "Nord de l'Inde (Bassin du Gange)", "Ganges Basin (India)", 25.32, 83.00, "Essor urbain et réforme ascétique en Inde ancienne", "Moines et laïcs sur la Voie du Milieu", "Sortir du cycle de la souffrance et surmonter la haine sans violence", "Dhammapada", "Anthologie célèbre de strophes bouddhiques affirmant que « la haine ne cesse jamais par la haine, mais par la bienveillance » et plaçant la vigilance de l'esprit à la source de tout acte."),
    (215, 1, 4, "axial_asia", -400, 100, "india_ganges", "Plaine indo-gangétique (Kurukshetra)", "North India", 29.97, 76.88, "Synthèse brahmanique et bhakti naissante", "Guerriers, ascètes et dévots", "Conflit intérieur entre devoir social (dharma), action désintéressée et détachement des fruits", "Bhagavad-Gita", "Dialogue philosophique au cœur du Mahâbhârata enseignant le karma-yoga : accomplir son devoir avec équanimité sans s'attacher aux fruits de l'action."),
    (216, 1, 4, "late_antiquity_mesoamerica", 610, 632, "arabia_levant_south", "La Mecque & Médine (Hedjaz, Arabie)", "Mecca & Medina", 21.42, 39.82, "Tribus marchandes du Hedjaz puis cité de Médine", "Croyants dans l'Arabie du VIIe siècle", "Rupture avec le polythéisme tribal, justice envers l'orphelin et affirmation du Dieu unique", "Coran", "Sélection thématique de sourates et de maximes sapientielles soufies (lumière, miséricorde, figures d'Abraham et de Marie/Jésus) contextualisées dans l'Arabie du VIIe siècle."),
    (217, 1, 2, "patriarchal_bronze", -2100, -1200, "mesopotamia_persia", "Uruk & Mésopotamie suméro-akkadienne", "Uruk (Mesopotamia)", 31.32, 45.64, "Premières cités-États urbaines mésopotamiennes", "Scribes et élites d'Uruk et Babylone", "Quête vaine de l'immortalité face à la condition mortelle et récit du déluge", "Épopée de Gilgamesh", "Plus ancienne grande épopée littéraire de l'humanité : amitié de Gilgamesh et Enkidu, deuil, récit du déluge (Utanapishtim) et acceptation sage des limites humaines."),
    (217, 3, 3, "patriarchal_bronze", -2400, -1900, "sinai_egypt", "Memphis (Ancien Empire égyptien)", "Memphis (Egypt)", 29.85, 31.25, "Administration royale de l'Ancien Empire", "Jeunes administrateurs égyptiens", "Écoute bienveillante, humilité devant le faible et justice (Maât)", "Enseignement de Ptahhotep", "L'un des plus anciens traités de sagesse écrite d'Égypte ancienne (~2350 av. J.-C.), conseillant l'écoute humble, l'équité envers l'inférieur et la sobriété de la parole."),
    (218, 1, 1, "modern_europe", 1572, 1592, "mesoamerica_europe_modern", "Périgord / Bordeaux (guerres de Religion)", "Bordeaux (France)", 44.84, -0.58, "Guerres de Religion en France", "Lecteur humaniste sceptique devant le fanatisme", "Intolérance meurtrière, lucidité sur nos préjugés (« Que sais-je ? »)", "Essais (Montaigne)", "Chapitre consacré aux Essais de Montaigne : critique du fanatisme au cœur des guerres de Religion, examen honnête de soi et ouverture sceptique à l'altérité."),
    (218, 2, 2, "modern_europe", 1656, 1662, "mesoamerica_europe_modern", "Paris / Port-Royal", "Paris (France)", 48.86, 2.35, "Grand Siècle scientifique et janséniste", "Libertins et scientifiques modernes", "Solitude de l'homme dans l'espace infini, grandeur pensante et raison du cœur", "Pensées (Pascal)", "Fragments de Blaise Pascal confrontant misère et grandeur de l'homme (« roseau pensant »), critique des divertissements et ordre de la charité."),
    (218, 3, 3, "modern_europe", 1670, 1788, "mesoamerica_europe_modern", "Amsterdam & Königsberg (Lumières)", "Amsterdam & Königsberg", 52.37, 4.90, "Lumières européennes naissantes", "Citoyens rationnels en quête d'autonomie morale", "Liberté de pensée politique (Spinoza) et personne humaine comme fin (Kant)", "Emmanuel Kant", "Jalon des Lumières réunissant la critique de la superstition et la liberté de conscience (Spinoza) à l'impératif catégorique de dignité humaine (Kant)."),
    (218, 4, 4, "modern_europe", 1882, 1887, "mesoamerica_europe_modern", "Sils-Maria / Turin (fin XIXe s.)", "Europe (19th century)", 46.43, 9.76, "Europe industrielle et crise des valeurs", "Esprits critiques de la modernité", "Épuisement du formalisme moral et défi de la création de valeurs (Nietzsche)", "Friedrich Nietzsche", "Contrepoint critique de la modernité tardive (Généalogie de la morale, Zarathoustra) interrogeant le ressentiment et mettant à l'épreuve l'authenticité des valeurs morales."),
]


def _build_historical_specs() -> tuple[HistoricalContextSpec, ...]:
    specs: list[HistoricalContextSpec] = []
    for idx, row in enumerate(_BOOK_CONTEXT_RAW, start=1):
        (
            bid, c0, c1, era_slug, d0, d1, reg_slug, place_fr, place_en,
            lat, lon, regime, audience, crisis, wiki_t, fallback,
        ) = row
        specs.append(
            HistoricalContextSpec(
                context_id=idx,
                book_id=bid,
                chapter_start=c0,
                chapter_end=c1,
                era_slug=era_slug,
                date_start=d0,
                date_end=d1,
                region_slug=reg_slug,
                place_label_fr=place_fr,
                place_label_en=place_en,
                latitude=lat,
                longitude=lon,
                political_regime_fr=regime,
                audience_fr=audience,
                historical_crisis_fr=crisis,
                wiki_title_fr=wiki_t,
                fallback_extract_fr=fallback,
            )
        )
    return tuple(specs)


HISTORICAL_CONTEXT_SPECS: tuple[HistoricalContextSpec, ...] = _build_historical_specs()


def find_context_spec_for(book_id: int, chapter: int = 1) -> HistoricalContextSpec | None:
    """Retourne la fiche contextuelle exacte correspondant à (book_id, chapter)."""
    best: HistoricalContextSpec | None = None
    for spec in HISTORICAL_CONTEXT_SPECS:
        if spec.book_id == book_id and spec.chapter_start <= chapter <= spec.chapter_end:
            return spec
        if spec.book_id == book_id and best is None:
            best = spec
    return best
