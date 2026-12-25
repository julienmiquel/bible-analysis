"""Personas utilisateurs, Parcours guidés (User Journeys) & Portes d'entrée de Bible Analysis v2 (100 % stdlib)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

APP_VERSION = "2.0.0"

NAV_POLES: tuple[dict[str, Any], ...] = (
    {
        "pole_id": "discover",
        "sort_order": 1,
        "emoji": "🧭",
        "label_fr": "Boussole & Parcours",
        "label_es": "Brújula y Recorridos",
        "label_el": "Πυξίδα & Διαδρομές",
        "label_en": "Compass & Journeys",
        "description_fr": "Choisir sa posture de lecture, lancer un parcours guidé pas-à-pas ou ouvrir une grande question humaine.",
        "views": ["discover"],
    },
    {
        "pole_id": "read",
        "sort_order": 2,
        "emoji": "📖",
        "label_fr": "Lire & Méditer",
        "label_es": "Leer y Meditar",
        "label_el": "Ανάγνωση & Μελέτη",
        "label_en": "Read & Meditate",
        "description_fr": "Lire en texte fluide ou parallèle (15 éditions), activer un prisme, l'interlinéaire Strong's, l'Horizon 2026 ou l'Atelier des 39 Paraboles.",
        "views": ["reader", "parables"],
    },
    {
        "pole_id": "explore",
        "sort_order": 3,
        "emoji": "🌌",
        "label_fr": "Explorer & Relier",
        "label_es": "Explorar y Conectar",
        "label_el": "Εξερεύνηση & Σύνδεση",
        "label_en": "Explore & Connect",
        "description_fr": "Naviguer visuellement dans le Graphe thématique 2D, l'Univers sémantique 3D WebGL (36 812 versets) et la Fresque des livres.",
        "views": ["network", "space3d", "map"],
    },
    {
        "pole_id": "analyze",
        "sort_order": 4,
        "emoji": "⚖️",
        "label_fr": "Comparer & Auditer",
        "label_es": "Comparar y Auditar",
        "label_el": "Σύγκριση & Έλεγχος",
        "label_en": "Compare & Audit",
        "description_fr": "Soustraire le contexte historique (Labo hors-contexte 12 axes), comparer les traditions et auditer les divergences philologiques (LangExtract).",
        "views": ["compare", "divergences", "corpus"],
    },
)


@dataclass(frozen=True)
class JourneyStepSpec:
    step_order: int
    title_fr: str
    title_en: str
    instruction_fr: str
    target_tab: str
    action_payload: dict[str, Any]


@dataclass(frozen=True)
class UserJourneySpec:
    journey_id: str
    title_fr: str
    title_es: str
    title_el: str
    title_en: str
    duration_label: str
    goal_fr: str
    steps: tuple[JourneyStepSpec, ...]


@dataclass(frozen=True)
class UserPersonaSpec:
    persona_key: str
    sort_order: int
    emoji: str
    color_hex: str
    name_fr: str
    name_es: str
    name_el: str
    name_en: str
    archetype_fr: str
    profile_fr: str
    questions_fr: tuple[str, ...]
    v1_friction_fr: str
    v2_solution_fr: str
    recommended_views: tuple[str, ...]
    default_config: dict[str, Any]
    journeys: tuple[UserJourneySpec, ...]


USER_PERSONAS: tuple[UserPersonaSpec, ...] = (
    UserPersonaSpec(
        persona_key="seeker_meaning",
        sort_order=1,
        emoji="🧭",
        color_hex="#0284c7",
        name_fr="L'Explorateur en quête de sens",
        name_es="El Explorador en busca de sentido",
        name_el="Ο Αναζητητής Νοήματος",
        name_en="The Meaning Seeker & Inquirer",
        archetype_fr="Celui qui s'interroge sans prérequis religieux ou académique",
        profile_fr=(
            "Lecteur curieux en questionnement personnel ou existentiel qui aborde les textes à partir "
            "d'expériences vécues (pardon, anxiété, injustice, dignité) et souhaite comprendre leur portée aujourd'hui."
        ),
        questions_fr=(
            "Par où commencer face à 96 livres sans me perdre dans le jargon ?",
            "Que disent ces récits sur la peur, le pardon ou le rapport à l'autre en 2026 ?",
            "Comment décoder le sens réel d'une parabole derrière ses images agricoles antiques ?",
        ),
        v1_friction_fr=(
            "Arrivée brutale sur un graphe technique de 75 nœuds et plusieurs barres d'options philologiques simultanées."
        ),
        v2_solution_fr=(
            "Lecture fluide épurée en français, activation directe de l'Horizon Français 2026, entrée par grandes "
            "questions humaines et décodage guidé des paraboles."
        ),
        recommended_views=("discover", "reader", "parables", "space3d"),
        default_config={
            "tradition": "all",
            "testament": "all",
            "langs": ["fr"],
            "reader_layout": "fluid",
            "interlinear": False,
            "show_topics": True,
            "modern_profile": "fr_2026",
            "prism_id": "",
            "context_banner_open": False,
            "space3d_alpha": 0.5,
            "space3d_color": "domain",
            "font_px": 18,
        },
        journeys=(
            UserJourneySpec(
                journey_id="seeker_forgiveness_second_chance",
                title_fr="Comprendre le pardon et la seconde chance",
                title_es="Comprender el perdón y la segunda oportunidad",
                title_el="Κατανόηση της συγχώρεσης και της δεύτερης ευκαιρίας",
                title_en="Understanding Forgiveness & Second Chances",
                duration_label="4 étapes · ~6 min",
                goal_fr="Découvrir comment le récit du Fils prodigue renverse la logique du mérite et résonne en 2026.",
                steps=(
                    JourneyStepSpec(
                        step_order=1,
                        title_fr="Décoder la parabole du Fils prodigue",
                        title_en="Decode the Prodigal Son parable",
                        instruction_fr="Observez le triptyque (Image antique, Choc d'auditoire, Noyau invariant) et la lecture actualisée 2026.",
                        target_tab="reader",
                        action_payload={"book_id": 42, "chapter": 15, "modern_profile": "fr_2026", "open_parable": "prodigal_son"},
                    ),
                    JourneyStepSpec(
                        step_order=2,
                        title_fr="Lire Luc 15 en texte fluide + Horizon 2026",
                        title_en="Read Luke 15 with 2026 actualization",
                        instruction_fr="Parcourez le chapitre complet en mode fluide : chaque verset clé affiche son principe invariant et son équivalent 2026.",
                        target_tab="reader",
                        action_payload={"book_id": 42, "chapter": 15, "modern_profile": "fr_2026", "reader_layout": "fluid", "close_modals": True},
                    ),
                    JourneyStepSpec(
                        step_order=3,
                        title_fr="Suivre le récit global du concept « Pardon »",
                        title_en="Follow the Forgiveness concept storyline",
                        instruction_fr="Explorez les 4 facettes du pardon et sa trajectoire historique à travers les textes.",
                        target_tab="network",
                        action_payload={"topic_query": "forgiveness", "open_storyline": True, "storyline_profile": "fr_2026"},
                    ),
                    JourneyStepSpec(
                        step_order=4,
                        title_fr="Projeter le pardon dans l'Univers 3D",
                        title_en="Project forgiveness in the 3D Universe",
                        instruction_fr="Observez les constellations de versets proches dans l'espace vectoriel 3D (avec 50 % de décontextualisation).",
                        target_tab="space3d",
                        action_payload={"space3d_mode": "verses_umap", "space3d_alpha": 0.5, "space3d_query": "pardon miséricorde réconciliation", "close_modals": True},
                    ),
                ),
            ),
            UserJourneySpec(
                journey_id="seeker_peace_anxiety",
                title_fr="Apaiser l'inquiétude et retrouver la paix intérieure",
                title_es="Calmar la ansiedad y hallar la paz interior",
                title_el="Γαλήνη απέναντι στην αγωνία",
                title_en="Finding Inner Peace Amid Anxiety",
                duration_label="3 étapes · ~5 min",
                goal_fr="Croiser les paroles évangéliques sur l'inquiétude avec les sagesses stoïciennes et orientales.",
                steps=(
                    JourneyStepSpec(
                        step_order=1,
                        title_fr="Lire Matthieu 6 sous le prisme Liberté & Paix",
                        title_en="Read Matthew 6 with Inner Freedom prism",
                        instruction_fr="Le prisme met en relief les passages sur le lâcher-prise et la confiance face au lendemain.",
                        target_tab="reader",
                        action_payload={"book_id": 40, "chapter": 6, "prism_id": "inner_freedom_detachment", "modern_profile": "fr_2026", "reader_layout": "fluid"},
                    ),
                    JourneyStepSpec(
                        step_order=2,
                        title_fr="Parabole de la semence qui pousse d'elle-même",
                        title_en="The Seed Growing Secretly (Mark 4)",
                        instruction_fr="Découvrez comment Marc 4:26-29 répond à l'obsession moderne du contrôle permanent.",
                        target_tab="reader",
                        action_payload={"book_id": 41, "chapter": 4, "open_parable": "growing_seed"},
                    ),
                    JourneyStepSpec(
                        step_order=3,
                        title_fr="Explorer la constellation « Paix & Sérénité » en 3D",
                        title_en="Explore Peace & Equanimity in 3D",
                        instruction_fr="Repérez comment Psaumes, Philippiens 4, Épictète et le Tao Te King convergent sur l'apaisement intérieur.",
                        target_tab="space3d",
                        action_payload={"space3d_mode": "verses_umap", "space3d_alpha": 0.85, "space3d_color": "tradition", "space3d_query": "paix inquiétude sérénité coeur", "close_modals": True},
                    ),
                ),
            ),
            UserJourneySpec(
                journey_id="seeker_who_is_neighbor",
                title_fr="Qui est mon prochain dans un monde polarisé ?",
                title_es="¿Quién es mi prójimo en un mundo polarizado?",
                title_el="Ποιος είναι ο πλησίον μου σήμερα;",
                title_en="Who Is My Neighbor in a Polarized World?",
                duration_label="3 étapes · ~5 min",
                goal_fr="Partir du Bon Samaritain pour comparer sa lecture actualisée en France, aux États-Unis et en Chine.",
                steps=(
                    JourneyStepSpec(
                        step_order=1,
                        title_fr="Ouvrir l'analyse du Bon Samaritain (Luc 10)",
                        title_en="Analyze the Good Samaritan",
                        instruction_fr="Comparez dans la carte Horizon 2026 les transpositions Française 🇫🇷, Américaine 🇺🇸 et Chinoise 🇨🇳.",
                        target_tab="reader",
                        action_payload={"book_id": 42, "chapter": 10, "open_parable": "good_samaritan"},
                    ),
                    JourneyStepSpec(
                        step_order=2,
                        title_fr="Parcourir les versets de compassion à travers le corpus",
                        title_en="Scan Compassion across Scripture",
                        instruction_fr="Le prisme Amour & Miséricorde rassemble les sommets d'hospitalité et de soin du vulnérable.",
                        target_tab="reader",
                        action_payload={"book_id": 42, "chapter": 10, "prism_id": "love_mercy", "reader_mode": "bible_top", "close_modals": True},
                    ),
                    JourneyStepSpec(
                        step_order=3,
                        title_fr="Visualiser le réseau autour de la Compassion",
                        title_en="Inspect Compassion in the Topic Graph",
                        instruction_fr="Cliquez sur les courbes autour du sujet pour lire les versets où Justice et Miséricorde se croisent.",
                        target_tab="network",
                        action_payload={"topic_query": "compassion"},
                    ),
                ),
            ),
        ),
    ),
    UserPersonaSpec(
        persona_key="faithful_student",
        sort_order=2,
        emoji="📖",
        color_hex="#059669",
        name_fr="Le Disciple-Étudiant & Lecteur méditatif",
        name_es="El Discípulo-Estudiante y Lector meditativo",
        name_el="Ο Μελετητής Πιστός",
        name_en="The Devoted Bible Student",
        archetype_fr="Le croyant qui veut étudier en profondeur, méditer et relier l'Ancien au Nouveau Testament",
        profile_fr=(
            "Lecteur attaché aux Écritures souhaitant nourrir son étude quotidienne ou son groupe biblique : "
            "suivre l'accomplissement d'une promesse, comparer deux traductions fidèles et exporter ses notes."
        ),
        questions_fr=(
            "Comment un thème biblique (Alliance, Grâce, Royaume) se déploie-t-il de la Genèse à l'Apocalypse ?",
            "Quels passages parallèles éclairent le chapitre que je médite aujourd'hui ?",
            "Comment garder une trace claire en Markdown ou PDF pour mon étude personnelle ?",
        ),
        v1_friction_fr=(
            "Difficulté à enchaîner lecture priante d'un chapitre, fresque inter-testaments et synthèse thématique."
        ),
        v2_solution_fr=(
            "Périmètre chrétien préconfiguré, bilingue FR/EN, prisme Amour & Grâce prêt à l'emploi, accès direct "
            "à la Fresque canonique et à l'export Fiche d'étude."
        ),
        recommended_views=("reader", "map", "parables", "network"),
        default_config={
            "tradition": "christianity",
            "testament": "all",
            "langs": ["fr", "en"],
            "reader_layout": "fluid",
            "interlinear": False,
            "show_topics": True,
            "modern_profile": "",
            "prism_id": "love_mercy",
            "context_banner_open": True,
            "space3d_alpha": 0.0,
            "space3d_color": "testament",
            "font_px": 17,
        },
        journeys=(
            UserJourneySpec(
                journey_id="student_covenant_to_grace",
                title_fr="De l'Alliance du Sinaï à la Grâce évangélique",
                title_es="De la Alianza del Sinaí a la Gracia",
                title_el="Από τη Διαθήκη του Σινά στη Χάρη",
                title_en="From Sinai Covenant to Gospel Grace",
                duration_label="4 étapes · ~8 min",
                goal_fr="Observer comment Alliance, Salut et Foi relient la Torah, les Prophètes, Jean et les Épîtres.",
                steps=(
                    JourneyStepSpec(
                        step_order=1,
                        title_fr="Épingler Alliance · Salut · Foi sur la Fresque des 66 livres",
                        title_en="Pin Covenant, Salvation & Faith on the Canonical Map",
                        instruction_fr="Observez les arcs lumineux reliant le Pentateuque, Ésaïe, Jean, Romains et Hébreux.",
                        target_tab="map",
                        action_payload={"map_preset": "covenant,salvation,faith"},
                    ),
                    JourneyStepSpec(
                        step_order=2,
                        title_fr="Méditer Exode 34 sous le prisme Dualité Amour ↔ Justice",
                        title_en="Read Exodus 34 with Love/Justice Duality prism",
                        instruction_fr="Remarquez dans Exode 34:6-7 comment miséricorde et justice cohabitent dans le même verset fondateur.",
                        target_tab="reader",
                        action_payload={"book_id": 2, "chapter": 34, "prism_id": "duality_love_punishment", "reader_layout": "parallel"},
                    ),
                    JourneyStepSpec(
                        step_order=3,
                        title_fr="Lire l'écho johannique en Jean 1 (« Grâce et Vérité »)",
                        title_en="Read the Johannine fulfillment in John 1",
                        instruction_fr="Comparez Jean 1:14-17 avec la révélation du Sinaï et ouvrez le contexte historique du chapitre.",
                        target_tab="reader",
                        action_payload={"book_id": 43, "chapter": 1, "prism_id": "love_mercy", "context_banner_open": True},
                    ),
                    JourneyStepSpec(
                        step_order=4,
                        title_fr="Parcourir le Récit complet du concept « Alliance »",
                        title_en="Open the Covenant Storyline",
                        instruction_fr="Naviguez d'étape en étape sur la carte chrono-géographique, puis utilisez 📥 Fiche .md dans le lecteur.",
                        target_tab="network",
                        action_payload={"topic_query": "covenant", "open_storyline": True},
                    ),
                ),
            ),
            UserJourneySpec(
                journey_id="student_kingdom_parables_mat13",
                title_fr="Étudier les 7 Paraboles du Royaume (Matthieu 13)",
                title_es="Estudiar las Parábolas del Reino (Mateo 13)",
                title_el="Μελέτη των Παραβολών της Βασιλείας (Ματθ. 13)",
                title_en="Studying the Kingdom Parables (Matthew 13)",
                duration_label="3 étapes · ~7 min",
                goal_fr="Approfondir Matthieu 13 en croisant lecture du chapitre, décodage des paraboles et échos dans les Épîtres.",
                steps=(
                    JourneyStepSpec(
                        step_order=1,
                        title_fr="Ouvrir Matthieu 13 avec détection automatique des paraboles",
                        title_en="Open Matthew 13 with automatic parable strip",
                        instruction_fr="Repérez sous la bannière de contexte le ruban listant toutes les paraboles détectées dans le chapitre.",
                        target_tab="reader",
                        action_payload={"book_id": 40, "chapter": 13, "prism_id": "parables_mashal", "reader_layout": "fluid"},
                    ),
                    JourneyStepSpec(
                        step_order=2,
                        title_fr="Inspecter le Trésor caché et la Perle de grand prix",
                        title_en="Inspect Hidden Treasure & Pearl of Great Price",
                        instruction_fr="Examinez ses paraboles sœurs en 64-D et ses échos doctrinaux dans les Épîtres et Proverbes.",
                        target_tab="reader",
                        action_payload={"book_id": 40, "chapter": 13, "open_parable": "treasure_and_pearl"},
                    ),
                    JourneyStepSpec(
                        step_order=3,
                        title_fr="Explorer la grappe « Royaume de Dieu » sur le Graphe",
                        title_en="Explore Kingdom of God on the Topic Graph",
                        instruction_fr="Observez comment Foi, Repentance, Semence et Espérance s'articulent autour du Royaume.",
                        target_tab="network",
                        action_payload={"topic_query": "kingdom", "close_modals": True},
                    ),
                ),
            ),
            UserJourneySpec(
                journey_id="student_sermon_on_mount",
                title_fr="Méditer les Béatitudes et les paroles de Jésus",
                title_es="Meditar las Bienaventuranzas y palabras de Jesús",
                title_el="Μελέτη της Επί του Όρους Ομιλίας",
                title_en="Meditating on the Sermon on the Mount",
                duration_label="3 étapes · ~6 min",
                goal_fr="Isoler les paroles directes de Jésus, écouter Matthieu 5-7 et comparer la Loi mosaïque à l'accomplissement évangélique.",
                steps=(
                    JourneyStepSpec(
                        step_order=1,
                        title_fr="Lire Matthieu 5 (possibilité d'écoute audio 🔊)",
                        title_en="Read or listen to Matthew 5",
                        instruction_fr="Utilisez le bouton 🔊 Écouter ou A+ pour une lecture méditative confortable des Béatitudes.",
                        target_tab="reader",
                        action_payload={"book_id": 40, "chapter": 5, "reader_layout": "fluid", "prism_id": ""},
                    ),
                    JourneyStepSpec(
                        step_order=2,
                        title_fr="Analyser la conclusion : Les Deux Maisons (Matthieu 7:24-27)",
                        title_en="Analyze the Wise & Foolish Builders",
                        instruction_fr="Voyez pourquoi l'écoute sans mise en pratique équivaut à bâtir sur un oued sablonneux.",
                        target_tab="reader",
                        action_payload={"book_id": 40, "chapter": 7, "open_parable": "two_builders"},
                    ),
                    JourneyStepSpec(
                        step_order=3,
                        title_fr="Comparer les thèmes de Moïse et de Jésus",
                        title_en="Compare Moses and Jesus thematically",
                        instruction_fr="Observez les thèmes partagés (Alliance, Loi, Sainteté) et l'inflexion propre aux Évangiles (Grâce, Royaume).",
                        target_tab="compare",
                        action_payload={"cmp_mode": "theme", "cmp_left": "persona:moses", "cmp_right": "persona:jesus", "close_modals": True},
                    ),
                ),
            ),
        ),
    ),
    UserPersonaSpec(
        persona_key="theologian_exegete",
        sort_order=3,
        emoji="🏛️",
        color_hex="#7c3aed",
        name_fr="L'Exégète & Théologien philologue",
        name_es="El Exégeta y Teólogo filólogo",
        name_el="Ο Εξηγητής & Θεολόγος Φιλόλογος",
        name_en="The Theologian & Philological Exegete",
        archetype_fr="Le théologien, bibliste ou pasteur travaillant sur l'hébreu, le grec et la critique textuelle",
        profile_fr=(
            "Spécialiste exigeant l'exactitude des langues sources (Hébreu massorétique WLC, Grec Textus Receptus "
            "face à l'édition critique SBLGNT), la morphologie Strong's, l'audit des aplatissements de traduction et la comparaison des canons."
        ),
        questions_fr=(
            "Quel lemme hébreu ou grec précis (Strong's, temps verbal, voix) sous-tend cette traduction ?",
            "Où le Textus Receptus diverge-t-il du texte critique alexandrin SBLGNT (40 variantes majeures) ?",
            "Quels glissements sémantiques ou théologiques les traductions vernaculaires introduisent-elles ?",
        ),
        v1_friction_fr=(
            "Activation manuelle répétitive des colonnes GRC / SBLGNT / HE et de l'interlinéaire à chaque session."
        ),
        v2_solution_fr=(
            "Mode parallèle quadrilingue (FR + GRC TR + SBLGNT + HE WLC) et ruban interlinéaire Strong's activés d'office, "
            "sans filtre 2026, reliés directement à l'Audit LangExtract."
        ),
        recommended_views=("reader", "divergences", "compare", "corpus"),
        default_config={
            "tradition": "christianity",
            "testament": "all",
            "langs": ["fr", "grc", "grc_sbl", "he"],
            "reader_layout": "parallel",
            "interlinear": True,
            "show_topics": True,
            "modern_profile": "",
            "prism_id": "",
            "context_banner_open": True,
            "space3d_alpha": 0.0,
            "space3d_color": "domain",
            "font_px": 16,
        },
        journeys=(
            UserJourneySpec(
                journey_id="exegete_greek_love_nuances",
                title_fr="Nuances lexicales grecques & aplatissements de traduction",
                title_es="Matices léxicos griegos y aplanamientos de traducción",
                title_el="Λεξικές αποχρώσεις του ελληνικού κειμένου",
                title_en="Greek Lexical Nuances & Translation Flattening",
                duration_label="3 étapes · ~7 min",
                goal_fr="Auditer les cas où un seul mot français recouvre plusieurs concepts grecs ou hébreux distincts.",
                steps=(
                    JourneyStepSpec(
                        step_order=1,
                        title_fr="Ouvrir l'Audit Philologique sur les aplatissements lexicaux",
                        title_en="Filter Divergences by Lexical Flattening",
                        instruction_fr="Inspectez les spans ancrés au caractère près (CharInterval) entre WLC/TR et traductions modernes.",
                        target_tab="divergences",
                        action_payload={"div_category": "lexical_flattening", "div_severity": ""},
                    ),
                    JourneyStepSpec(
                        step_order=2,
                        title_fr="Examiner Jean 21 en parallèle FR / GRC / SBLGNT avec Interlinéaire",
                        title_en="Examine John 21 with Greek Interlinear & Strong's",
                        instruction_fr="Cliquez sur un numéro Strong (ex. G25 ἀγαπάω vs G5368 φιλέω en Jean 21:15-17) pour ouvrir le lexique.",
                        target_tab="reader",
                        action_payload={"book_id": 43, "chapter": 21, "reader_layout": "parallel", "interlinear": True, "langs": ["fr", "grc", "grc_sbl", "en"]},
                    ),
                    JourneyStepSpec(
                        step_order=3,
                        title_fr="Explorer les tensions théologiques & citations AT ↔ NT",
                        title_en="Audit OT-to-NT Quotation Shifts (MT/LXX)",
                        instruction_fr="Filtrez les divergences de citations entre Texte Massorétique, Septante et Nouveau Testament.",
                        target_tab="divergences",
                        action_payload={"div_category": "ot_nt_quote_shift", "div_severity": ""},
                    ),
                ),
            ),
            UserJourneySpec(
                journey_id="exegete_tr_sblgnt_and_canons",
                title_fr="Critique textuelle TR ↔ SBLGNT & comparaison des canons (66 / 73 / 78)",
                title_es="Crítica textual TR ↔ SBLGNT y comparación de cánones",
                title_el="Κριτική κειμένου TR ↔ SBLGNT & Κανόνες",
                title_en="Textual Criticism (TR ↔ SBLGNT) & Canon Comparison",
                duration_label="3 étapes · ~7 min",
                goal_fr="Comparer la tradition byzantine (Textus Receptus) au texte critique alexandrin et mesurer l'apport deutérocanonique/LXX.",
                steps=(
                    JourneyStepSpec(
                        step_order=1,
                        title_fr="Auditer les 40 variantes manuscrites TR ↔ SBLGNT",
                        title_en="Audit the 40 TR vs SBLGNT textual variants",
                        instruction_fr="Repérez le Comma Johanneum, Marc 16, Jean 7:53-8:11 ou Actes 8:37 avec analyse critique détaillée.",
                        target_tab="divergences",
                        action_payload={"div_category": "textual_variant", "div_severity": ""},
                    ),
                    JourneyStepSpec(
                        step_order=2,
                        title_fr="Comparer le Canon Catholique (73) et le Canon Protestant (66)",
                        title_en="Compare Catholic (73) vs Protestant (66) Canons",
                        instruction_fr="Observez le poids thématique spécifique des livres deutérocanoniques (Sagesse, Siracide, Maccabées).",
                        target_tab="compare",
                        action_payload={"cmp_mode": "theme", "cmp_left": "tradition:catholic", "cmp_right": "tradition:protestant"},
                    ),
                    JourneyStepSpec(
                        step_order=3,
                        title_fr="Vérifier la matrice d'homogénéité des 15 éditions MT-TR-66",
                        title_en="Verify the 15-edition MT-TR-66 Homogeneity Matrix",
                        instruction_fr="Contrôlez les scores de signature Textus Receptus (16/16) sur chaque édition linguistique.",
                        target_tab="reader",
                        action_payload={"open_corpus_modal": True},
                    ),
                ),
            ),
            UserJourneySpec(
                journey_id="exegete_mashal_to_paroimia",
                title_fr="Exégèse intertextuelle : de la Vigne d'Ésaïe 5 au Cep de Jean 15",
                title_es="Exégesis intertextual: de Isaías 5 a Juan 15",
                title_el="Διακειμενική εξήγηση: Ησαΐας 5 έως Ιωάννης 15",
                title_en="Intertextual Exegesis: Isaiah 5 Vineyard to John 15 True Vine",
                duration_label="3 étapes · ~6 min",
                goal_fr="Suivre la reprise christologique du māšāl hébraïque de la vigne dans la paroimia johannique.",
                steps=(
                    JourneyStepSpec(
                        step_order=1,
                        title_fr="Lire Ésaïe 5:1-7 avec l'hébreu WLC et l'interlinéaire MorphHB",
                        title_en="Read Isaiah 5 with WLC Hebrew & MorphHB Interlinear",
                        instruction_fr="Examinez le jeu de mots hébreu mishpāṭ (droit) / mispāḥ (sang versé) au verset 7.",
                        target_tab="reader",
                        action_payload={"book_id": 23, "chapter": 5, "langs": ["fr", "he", "en"], "reader_layout": "parallel", "interlinear": True},
                    ),
                    JourneyStepSpec(
                        step_order=2,
                        title_fr="Comparer dans l'Atelier des Paraboles : Ésaïe 5 → Jean 15",
                        title_en="Compare Isaiah 5 and John 15 in the Parables Studio",
                        instruction_fr="Observez comment Jean 15 déplace l'image nationale de la vigne vers le « demeurer » personnel.",
                        target_tab="reader",
                        action_payload={"book_id": 43, "chapter": 15, "open_parable": "true_vine"},
                    ),
                    JourneyStepSpec(
                        step_order=3,
                        title_fr="Lire Jean 15 en grec (TR / SBLGNT) prêt pour export .md",
                        title_en="Read John 15 in Greek & export exegetical .md",
                        instruction_fr="Inspectez μένω (demeurer) et καθαίρω (émonder), puis cliquez 📥 Fiche .md pour exporter le dossier.",
                        target_tab="reader",
                        action_payload={"book_id": 43, "chapter": 15, "langs": ["fr", "grc", "grc_sbl"], "interlinear": True, "close_modals": True},
                    ),
                ),
            ),
        ),
    ),
    UserPersonaSpec(
        persona_key="universal_humanist",
        sort_order=4,
        emoji="🌍",
        color_hex="#0d9488",
        name_fr="L'Humaniste & Philosophe comparatiste",
        name_es="El Humanista y Filósofo comparatista",
        name_el="Ο Ουμανιστής & Συγκριτικός Φιλόσοφος",
        name_en="The Universal Humanist & Comparative Philosopher",
        archetype_fr="Le non-croyant ou libre-penseur qui explore l'universalité des concepts humains par-delà les dogmes",
        profile_fr=(
            "Lecteur rationnel, agnostique, athée ou philosophe curieux de comprendre ce qui rapproche ou distingue "
            "mathématiquement l'éthique biblique de Platon, du Stoïcisme, du Taoïsme, du Bouddhisme et des sagesses autochtones "
            "une fois soustrait le cadre théologique et historique."
        ),
        questions_fr=(
            "Que reste-t-il d'un enseignement antique quand on soustrait mathématiquement son époque et son décor religieux ?",
            "Quels concepts éthiques convergent entre Jésus, Socrate, Épictète, Lao Tseu, le Bouddha et les Accords Toltèques ?",
            "Sur quels axes axiomatiques précis (Immanence/Transcendance, Grâce/Loi, Individu/Collectif) s'opposent-ils ?",
        ),
        v1_friction_fr=(
            "Le mode hors-contexte (α = 100 %), le Labo 12 axes et les 18 œuvres philosophiques mondiales étaient dispersés dans des sous-menus."
        ),
        v2_solution_fr=(
            "Corpus complet des 13 traditions (96 livres) activé d'emblée, curseur de décontextualisation α réglé à 100 %, "
            "Noyau intemporel activé et accès direct au Labo Hors-Contexte."
        ),
        recommended_views=("space3d", "compare", "parables", "reader"),
        default_config={
            "tradition": "all",
            "testament": "all",
            "langs": ["fr", "en"],
            "reader_layout": "parallel",
            "interlinear": False,
            "show_topics": True,
            "modern_profile": "neutral_2026",
            "prism_id": "",
            "context_banner_open": True,
            "space3d_alpha": 1.0,
            "space3d_color": "tradition",
            "cmp_mode": "lab",
            "cmp_alpha": 1.0,
            "font_px": 16,
        },
        journeys=(
            UserJourneySpec(
                journey_id="humanist_decontextualized_ethics",
                title_fr="Extraire les invariants éthiques universels (Grèce, Asie & Évangiles)",
                title_es="Extraer los invariantes éticos universales (Grecia, Asia y Evangelios)",
                title_el="Εξαγωγή καθολικών ηθικών σταθερών",
                title_en="Extracting Universal Ethical Invariants Across Civilizations",
                duration_label="4 étapes · ~7 min",
                goal_fr="Soustraire le contexte historique (α = 100 %) pour observer comment les grandes sagesses convergent et se distinguent.",
                steps=(
                    JourneyStepSpec(
                        step_order=1,
                        title_fr="Projeter les 36 812 versets hors-contexte (α = 100 %) en 3D",
                        title_en="Project 36,812 verses at α = 100% pure core in 3D",
                        instruction_fr="Les points sont colorés par Tradition : observez comment les sagesses grecques, asiatiques et bibliques se rejoignent.",
                        target_tab="space3d",
                        action_payload={"space3d_mode": "verses_umap", "space3d_alpha": 1.0, "space3d_color": "tradition", "space3d_query": "sagesse vérité justice maîtrise"},
                    ),
                    JourneyStepSpec(
                        step_order=2,
                        title_fr="Labo Hors-Contexte : Christianisme vs Philosophie grecque",
                        title_en="Decontextualized Lab: Christianity vs Greek Philosophy",
                        instruction_fr="Comparez le cosinus brut vs pur (α = 100 %), les concepts convergents et les 12 axes axiomatiques.",
                        target_tab="compare",
                        action_payload={"cmp_mode": "lab", "cmp_left": "tradition:christianity", "cmp_right": "tradition:greek_philosophy", "cmp_alpha": 1.0},
                    ),
                    JourneyStepSpec(
                        step_order=3,
                        title_fr="Explorer l'Allégorie de la Caverne de Platon et ses sœurs 64-D",
                        title_en="Explore Plato's Cave & its 64-D Sister Parables",
                        instruction_fr="Observez quelles paraboles évangéliques ou orientales voisinent avec Platon une fois le décor soustrait.",
                        target_tab="reader",
                        action_payload={"book_id": 208, "chapter": 2, "open_parable": "plato_cave", "modern_profile": "neutral_2026"},
                    ),
                    JourneyStepSpec(
                        step_order=4,
                        title_fr="Comparer Asie Axiale (Tao, Bouddha, Confucius) vs Évangiles",
                        title_en="Compare Axial Asia vs 1st-Century Gospels",
                        instruction_fr="Mesurez la convergence sur la douceur et le détachement, et la divergence sur l'axe Immanence ↔ Transcendance.",
                        target_tab="compare",
                        action_payload={"cmp_mode": "lab", "cmp_left": "era:axial_asia", "cmp_right": "era:apostolic_1st_century", "cmp_alpha": 1.0, "close_modals": True},
                    ),
                ),
            ),
            UserJourneySpec(
                journey_id="humanist_speech_and_inner_freedom",
                title_fr="Parole juste & liberté intérieure : Toltèques, Stoïciens et Sagesse biblique",
                title_es="Palabra impecable y libertad interior: Toltecas, Estoicos y Biblia",
                title_el="Λόγος & Εσωτερική Ελευθερία: Τολτέκοι, Στωικοί & Γραφή",
                title_en="Impeccable Speech & Inner Freedom: Toltec, Stoic & Biblical Wisdom",
                duration_label="3 étapes · ~6 min",
                goal_fr="Étudier l'éthique du langage et la maîtrise des représentations à travers trois civilisations indépendantes.",
                steps=(
                    JourneyStepSpec(
                        step_order=1,
                        title_fr="Labo Hors-Contexte : Sagesse Toltèque vs Stoïcisme grec",
                        title_en="Decontextualized Lab: Toltec Wisdom vs Greek Philosophy",
                        instruction_fr="Observez l'alignement remarquable entre le refus des suppositions toltèque et le jugement chez Épictète.",
                        target_tab="compare",
                        action_payload={"cmp_mode": "lab", "cmp_left": "tradition:toltec", "cmp_right": "tradition:greek_philosophy", "cmp_alpha": 1.0},
                    ),
                    JourneyStepSpec(
                        step_order=2,
                        title_fr="Scanner le corpus sous le prisme « Parole Impeccable & Logos »",
                        title_en="Scan corpus with Impeccable Word & Logos prism",
                        instruction_fr="Comparez côte à côte Accords Toltèques 1, Proverbes 18, Jacques 3 et Platon.",
                        target_tab="reader",
                        action_payload={"prism_id": "impeccable_word_logos", "reader_mode": "bible_top", "modern_profile": "neutral_2026"},
                    ),
                    JourneyStepSpec(
                        step_order=3,
                        title_fr="Parabole de l'Eau (Tao Te King) vs Béatitudes",
                        title_en="Parable of Water (Tao Te Ching) vs Beatitudes",
                        instruction_fr="Examinez pourquoi la force non-rivale qui choisit les lieux bas traverse Taoïsme et Évangiles.",
                        target_tab="reader",
                        action_payload={"book_id": 212, "chapter": 2, "open_parable": "tao_water"},
                    ),
                ),
            ),
            UserJourneySpec(
                journey_id="humanist_universal_compassion",
                title_fr="L'éthique universelle du soin envers l'inconnu vulnérable",
                title_es="La ética universal del cuidado hacia el vulnerable",
                title_el="Η καθολική ηθική της φροντίδας του ευάλωτου",
                title_en="Universal Ethics of Care for the Vulnerable Stranger",
                duration_label="3 étapes · ~5 min",
                goal_fr="Analyser comment Matthieu 25 et Pirkei Avot fondent une éthique d'action indépendante des étiquettes identitaires.",
                steps=(
                    JourneyStepSpec(
                        step_order=1,
                        title_fr="Analyser Matthieu 25:31-46 en mode Noyau intemporel",
                        title_en="Analyze Sheep & Goats in Timeless Core mode",
                        instruction_fr="Dans ce récit, les justes agissent sans calcul religieux envers l'affamé, l'étranger, le malade et le détenu.",
                        target_tab="reader",
                        action_payload={"book_id": 40, "chapter": 25, "open_parable": "sheep_and_goats", "modern_profile": "neutral_2026"},
                    ),
                    JourneyStepSpec(
                        step_order=2,
                        title_fr="Lire Rabbi Tarfon (Pirkei Avot 2:15-16) sur la responsabilité finie",
                        title_en="Read Rabbi Tarfon on finite human responsibility",
                        instruction_fr="« Il ne t'incombe pas d'achever l'œuvre, mais tu n'es pas non plus libre de t'y soustraire. »",
                        target_tab="reader",
                        action_payload={"book_id": 201, "chapter": 2, "open_parable": "avot_workers_master"},
                    ),
                    JourneyStepSpec(
                        step_order=3,
                        title_fr="Cartographier Justice & Dignité dans l'espace 3D pur",
                        title_en="Map Justice & Human Dignity in Pure 3D Space",
                        instruction_fr="Explorez les ponts sémantiques reliant Prophètes, Droits humains modernes (MODP) et Sagesses antiques.",
                        target_tab="space3d",
                        action_payload={"space3d_mode": "verses_umap", "space3d_alpha": 1.0, "space3d_color": "tradition", "space3d_query": "étranger affamé dignité justice fraternité", "close_modals": True},
                    ),
                ),
            ),
        ),
    ),
    UserPersonaSpec(
        persona_key="historian_contextualist",
        sort_order=5,
        emoji="🏺",
        color_hex="#b45309",
        name_fr="L'Historien des textes & des milieux antiques",
        name_es="El Historiador de textos y contextos antiguos",
        name_el="Ο Ιστορικός Κειμένων & Αρχαίου Κόσμου",
        name_en="The Historical & Cultural Contextualist",
        archetype_fr="Passionné d'histoire, de géopolitique antique et de l'évolution chronologique des idées",
        profile_fr=(
            "Lecteur attaché à replacer chaque texte dans son milieu précis (Âge du Bronze, monarchie, Exil babylonien, "
            "période hellénistique, Judée romaine) à l'aide des cartes géographiques, datations et synthèses Wikipédia."
        ),
        questions_fr=(
            "Dans quelle crise politique et devant quel auditoire ce chapitre a-t-il été rédigé ?",
            "Comment une même idée se transforme-t-elle entre -1200 (Sinaï), -587 (Babylone) et +60 (Rome) ?",
            "Quelle est la part de charge contextuelle antique dans un passage donné ?",
        ),
        v1_friction_fr=(
            "La carte historique Wikipédia était repliée par défaut et la coloration par époque en 3D peu visible."
        ),
        v2_solution_fr=(
            "Bannière Contexte historique & Carte Wikipédia déployée automatiquement à chaque chapitre, "
            "et coloration de l'Univers 3D par Époque historique (12 ères)."
        ),
        recommended_views=("reader", "space3d", "compare", "network"),
        default_config={
            "tradition": "all",
            "testament": "all",
            "langs": ["fr", "en"],
            "reader_layout": "parallel",
            "interlinear": False,
            "show_topics": True,
            "modern_profile": "",
            "prism_id": "",
            "context_banner_open": True,
            "space3d_alpha": 0.0,
            "space3d_color": "era",
            "font_px": 16,
        },
        journeys=(
            UserJourneySpec(
                journey_id="historian_imperial_crises",
                title_fr="Lire les textes au miroir des crises impériales (Babylone → Rome)",
                title_es="Leer los textos frente a las crisis imperiales (Babilonia → Roma)",
                title_el="Ανάγνωση μέσα από τις αυτοκρατορικές κρίσεις",
                title_en="Reading Texts Through Imperial Crises (Babylon to Rome)",
                duration_label="3 étapes · ~6 min",
                goal_fr="Comprendre comment l'Exil babylonien puis la domination romaine façonnent le langage codé des textes.",
                steps=(
                    JourneyStepSpec(
                        step_order=1,
                        title_fr="Ouvrir Ézéchiel 17 avec Carte de l'Exil babylonien & Wikipédia",
                        title_en="Open Ezekiel 17 with Babylonian Exile Map & Wikipedia",
                        instruction_fr="Consultez la carte géographique, le régime géopolitique (-597/-587) et la notice Wikipédia intégrée.",
                        target_tab="reader",
                        action_payload={"book_id": 26, "chapter": 17, "context_banner_open": True},
                    ),
                    JourneyStepSpec(
                        step_order=2,
                        title_fr="Décoder l'énigme diplomatique des Deux Aigles (Babylone vs Égypte)",
                        title_en="Decode the Two Eagles diplomatic mashal",
                        instruction_fr="Voyez comment les deux grands aigles désignent Nabuchodonosor et le Pharaon face à Sédécias.",
                        target_tab="reader",
                        action_payload={"book_id": 26, "chapter": 17, "open_parable": "ezekiel_eagles_vine"},
                    ),
                    JourneyStepSpec(
                        step_order=3,
                        title_fr="Comparer Sinaï (-1300) vs Ier siècle apostolique (+60)",
                        title_en="Compare Iron Age Sinai vs 1st-Century Apostolic Era",
                        instruction_fr="Mesurez dans le Labo ce qui relève du contexte d'époque et ce qui demeure invariant sur 13 siècles.",
                        target_tab="compare",
                        action_payload={"cmp_mode": "lab", "cmp_left": "era:exodus_judges_iron1", "cmp_right": "era:apostolic_1st_century", "cmp_alpha": 1.0, "close_modals": True},
                    ),
                ),
            ),
            UserJourneySpec(
                journey_id="historian_justice_trajectory",
                title_fr="Suivre la trajectoire chrono-géographique de la Justice",
                title_es="Seguir la trayectoria crono-geográfica de la Justicia",
                title_el="Χρονο-γεωγραφική πορεία της Δικαιοσύνης",
                title_en="Chrono-Geographical Trajectory of Justice",
                duration_label="3 étapes · ~6 min",
                goal_fr="Parcourir sur carte SVG le déplacement des foyers d'écriture de la Mésopotamie à Rome.",
                steps=(
                    JourneyStepSpec(
                        step_order=1,
                        title_fr="Ouvrir la trajectoire chrono-géographique du thème « Justice »",
                        title_en="Open the Justice Chrono-Geographical Storyline",
                        instruction_fr="Cliquez sur les repères numérotés de la carte SVG pour suivre le thème d'époque en époque.",
                        target_tab="network",
                        action_payload={"topic_query": "justice", "open_storyline": True},
                    ),
                    JourneyStepSpec(
                        step_order=2,
                        title_fr="Lire la fable politique antique de Jotham (Juges 9:8-15)",
                        title_en="Read Jotham's Iron-Age Political Fable (Judges 9)",
                        instruction_fr="Plus ancienne fable politique d'Israël (-1150) dénonçant la royauté prédatrice d'Abimélec à Sichem.",
                        target_tab="reader",
                        action_payload={"book_id": 7, "chapter": 9, "open_parable": "jotham_trees"},
                    ),
                    JourneyStepSpec(
                        step_order=3,
                        title_fr="Explorer l'Univers 3D coloré par les 12 Époques historiques",
                        title_en="Explore 3D Space colored by 12 Historical Eras",
                        instruction_fr="Faites glisser le curseur 🧮 Hors-contexte de 0 % à 100 % pour voir les strates historiques fusionner.",
                        target_tab="space3d",
                        action_payload={"space3d_mode": "verses_umap", "space3d_alpha": 0.0, "space3d_color": "era", "space3d_query": "", "close_modals": True},
                    ),
                ),
            ),
            UserJourneySpec(
                journey_id="historian_hellenistic_jewish_bridge",
                title_fr="Le carrefour hellénistique : Septante, Sagesse & Philosophie grecque",
                title_es="La encrucijada helenística: Septuaginta y Filosofía griega",
                title_el="Το ελληνιστικό σταυροδρόμι: Ο΄ & Ελληνική Φιλοσοφία",
                title_en="The Hellenistic Crossroads: Septuagint & Greek Thought",
                duration_label="3 étapes · ~5 min",
                goal_fr="Observer la rencontre entre judaïsme alexandrin (Sagesse de Salomon, 4 Maccabées) et philosophie grecque.",
                steps=(
                    JourneyStepSpec(
                        step_order=1,
                        title_fr="Filtrer l'Univers 3D par Foyer géographique (Alexandrie, Athènes, Judée)",
                        title_en="Color 3D UMAP by Geographic Region",
                        instruction_fr="Identifiez comment les 10 bassins géographiques structurent le vocabulaire des œuvres.",
                        target_tab="space3d",
                        action_payload={"space3d_mode": "chapters", "space3d_color": "region", "space3d_alpha": 0.3},
                    ),
                    JourneyStepSpec(
                        step_order=2,
                        title_fr="Comparer Judaïsme (Tanakh + Avot) et Philosophie grecque",
                        title_en="Compare Judaism and Greek Philosophy",
                        instruction_fr="Repérez les ponts autour de la Sagesse (Sophia / Chokmah), de la tempérance et de la loi.",
                        target_tab="compare",
                        action_payload={"cmp_mode": "lab", "cmp_left": "tradition:judaism", "cmp_right": "tradition:greek_philosophy", "cmp_alpha": 0.8},
                    ),
                    JourneyStepSpec(
                        step_order=3,
                        title_fr="Lire le Livre de la Sagesse (Deutérocanon / LXX) avec contexte d'Alexandrie",
                        title_en="Read Wisdom of Solomon with Alexandrian Context",
                        instruction_fr="Ouvrez Sagesse 7 (book 103) et consultez sa notice historique sur le judaïsme hellénistique.",
                        target_tab="reader",
                        action_payload={"book_id": 103, "chapter": 7, "context_banner_open": True, "langs": ["fr", "el", "en"]},
                    ),
                ),
            ),
        ),
    ),
    UserPersonaSpec(
        persona_key="educator_communicator",
        sort_order=6,
        emoji="🎓",
        color_hex="#d97706",
        name_fr="Le Pédagogue, Formateur & Animateur",
        name_es="El Pedagogo, Formador y Animador",
        name_el="Ο Παιδαγωγός & Εμψυχωτής",
        name_en="The Educator, Teacher & Study Leader",
        archetype_fr="Enseignant, médiateur culturel, prédicateur ou animateur préparant un support clair et partageable",
        profile_fr=(
            "Professionnel ou bénévole de la transmission qui cherche des synthèses visuelles parlantes, des tableaux "
            "de correspondance Antique → 2026 multiculturels et des exports prêts à distribuer (.md / PDF)."
        ),
        questions_fr=(
            "Comment expliquer simplement une métaphore du Ier siècle à un public français, américain ou asiatique de 2026 ?",
            "Comment produire en 2 minutes une fiche pédagogique propre à imprimer ou partager ?",
            "Quels visuels synthétiques projeter en cours ou en conférence (Fresque, Graphe, Table ARIA) ?",
        ),
        v1_friction_fr=(
            "Les outils de médiation (Paraboles, Horizon 2026, Export .md, Impression PDF, Tables ARIA) n'étaient pas reliés en flux de préparation."
        ),
        v2_solution_fr=(
            "Typographie agrandie confortable (18px), trilingue FR/ES/EN, Horizon 2026 actif et parcours orientés "
            "production de fiches pédagogiques."
        ),
        recommended_views=("parables", "reader", "map", "network"),
        default_config={
            "tradition": "all",
            "testament": "all",
            "langs": ["fr", "es", "en"],
            "reader_layout": "fluid",
            "interlinear": False,
            "show_topics": True,
            "modern_profile": "fr_2026",
            "prism_id": "",
            "context_banner_open": True,
            "space3d_alpha": 0.5,
            "space3d_color": "domain",
            "font_px": 18,
        },
        journeys=(
            UserJourneySpec(
                journey_id="educator_parable_workshop_export",
                title_fr="Préparer un atelier complet sur une parabole + Fiche .md",
                title_es="Preparar un taller sobre una parábola + Ficha .md",
                title_el="Προετοιμασία εργαστηρίου παραβολής + εξαγωγή .md",
                title_en="Prepare a Complete Parable Workshop & Export .md",
                duration_label="3 étapes · ~5 min",
                goal_fr="Construire une séance autour des Ouvriers de la 11e heure (mérite, solidarité, jalousie sociale) et exporter le support.",
                steps=(
                    JourneyStepSpec(
                        step_order=1,
                        title_fr="Étudier la table de décodage des Ouvriers de la 11e heure",
                        title_en="Study the Metaphor Decoding Table (Matthew 20)",
                        instruction_fr="Notez l'équivalence du denier journalier (subsistance vitale) et comparez les regards 🇫🇷 / 🇺🇸 / 🇨🇳 2026.",
                        target_tab="reader",
                        action_payload={"book_id": 40, "chapter": 20, "open_parable": "workers_vineyard", "modern_profile": "fr_2026"},
                    ),
                    JourneyStepSpec(
                        step_order=2,
                        title_fr="Afficher Matthieu 20 annoté en 2026 dans le Lecteur",
                        title_en="Open annotated Matthew 20 in Reader",
                        instruction_fr="Cliquez sur « 📥 Fiche .md » ou « 🖨️ PDF » dans la barre du lecteur pour générer la fiche incluant l'analyse de la parabole.",
                        target_tab="reader",
                        action_payload={"book_id": 40, "chapter": 20, "modern_profile": "fr_2026", "reader_layout": "fluid", "close_modals": True},
                    ),
                    JourneyStepSpec(
                        step_order=3,
                        title_fr="Ouvrir le parallèle rabbinique (Pirkei Avot 2:15-16)",
                        title_en="Compare with Rabbinic parallel in Pirkei Avot 2",
                        instruction_fr="Enrichissez votre cours avec l'analogie de Rabbi Tarfon sur les ouvriers et le Maître d'ouvrage.",
                        target_tab="reader",
                        action_payload={"book_id": 201, "chapter": 2, "open_parable": "avot_workers_master"},
                    ),
                ),
            ),
            UserJourneySpec(
                journey_id="educator_visual_course_map",
                title_fr="Créer un support visuel sur Amour · Grâce · Loi",
                title_es="Crear un soporte visual sobre Amor · Gracia · Ley",
                title_el="Οπτική παρουσίαση Αγάπη · Χάρη · Νόμος",
                title_en="Build a Visual Presentation on Love, Grace & Law",
                duration_label="3 étapes · ~5 min",
                goal_fr="Combiner la Fresque matricielle des 66 livres et le Graphe thématique accessible pour une présentation.",
                steps=(
                    JourneyStepSpec(
                        step_order=1,
                        title_fr="Projeter le triptyque Amour · Grâce · Loi sur la Fresque",
                        title_en="Project Love · Grace · Law on the Canonical Map",
                        instruction_fr="Montrez d'un coup d'œil la répartition et les zones d'intersection (A ∩ B) à travers les 66 livres.",
                        target_tab="map",
                        action_payload={"map_preset": "love,grace,law"},
                    ),
                    JourneyStepSpec(
                        step_order=2,
                        title_fr="Afficher l'ossature lisible du Graphe & sa Table accessible",
                        title_en="Show Backbone Topic Graph & Accessible Table",
                        instruction_fr="Utilisez le bouton « 📋 Table accessible » pour obtenir le classement chiffré exportable.",
                        target_tab="network",
                        action_payload={"topic_query": "grace"},
                    ),
                    JourneyStepSpec(
                        step_order=3,
                        title_fr="Activer le mode Contraste élevé ou Dyslexie pour l'auditoire",
                        title_en="Preview Inclusive Accessibility Modes (♿)",
                        instruction_fr="Le bouton ♿ en haut à droite adapte instantanément polices et contrastes WCAG AAA pour la projection.",
                        target_tab="reader",
                        action_payload={"book_id": 45, "chapter": 13, "reader_layout": "fluid"},
                    ),
                ),
            ),
            UserJourneySpec(
                journey_id="educator_multicultural_2026_lens",
                title_fr="Atelier interculturel : lire un même texte à Paris, New York et Pékin en 2026",
                title_es="Taller intercultural: leer el mismo texto en 2026",
                title_el="Διαπολιτισμικό εργαστήριο ανάγνωσης 2026",
                title_en="Cross-Cultural 2026 Reading Workshop (FR / US / CN)",
                duration_label="3 étapes · ~5 min",
                goal_fr="Illustrer comment un même noyau invariant s'incarne différemment selon les tensions sociétales contemporaines.",
                steps=(
                    JourneyStepSpec(
                        step_order=1,
                        title_fr="Lire Exode 20 (Décalogue) avec l'Horizon Français 2026 🇫🇷",
                        title_en="Read Exodus 20 with French 2026 Horizon",
                        instruction_fr="Observez comment le repos du sabbat se transpose face à l'hyper-connexion numérique et au droit à la déconnexion.",
                        target_tab="reader",
                        action_payload={"book_id": 2, "chapter": 20, "modern_profile": "fr_2026", "reader_layout": "fluid"},
                    ),
                    JourneyStepSpec(
                        step_order=2,
                        title_fr="Basculer le même chapitre sur l'Horizon Chinois 2026 🇨🇳",
                        title_en="Switch to Chinese 2026 Horizon",
                        instruction_fr="Notez la constance du principe invariant et l'adaptation des marqueurs culturels contemporains.",
                        target_tab="reader",
                        action_payload={"book_id": 2, "chapter": 20, "modern_profile": "cn_2026", "reader_layout": "fluid"},
                    ),
                    JourneyStepSpec(
                        step_order=3,
                        title_fr="Comparer Les Deux Maisons (Matthieu 7) et le Toit du Dhammapada",
                        title_en="Compare Two Builders (Matt 7) & Dhammapada's Roof",
                        instruction_fr="Montrez comment deux cultures distantes utilisent l'architecture face à la pluie pour illustrer la pratique réelle.",
                        target_tab="reader",
                        action_payload={"book_id": 214, "chapter": 1, "open_parable": "dhammapada_roof_cowherd"},
                    ),
                ),
            ),
        ),
    ),
)

USER_PERSONAS_BY_KEY: dict[str, UserPersonaSpec] = {
    p.persona_key: p for p in USER_PERSONAS
}


ENTRY_DOORS: tuple[dict[str, Any], ...] = (
    {
        "door_id": "door_forgiveness",
        "emoji": "🕊️",
        "color_hex": "#059669",
        "title_fr": "Pardon, Dette & Seconde chance",
        "title_en": "Forgiveness, Debt & Second Chances",
        "subtitle_fr": "Luc 15 · Matthieu 18 · Récit du Pardon",
        "persona_hint": "seeker_meaning",
        "journey_id": "seeker_forgiveness_second_chance",
    },
    {
        "door_id": "door_justice",
        "emoji": "🤝",
        "color_hex": "#0284c7",
        "title_fr": "Justice, Richesse & Prochain vulnérable",
        "title_en": "Justice, Wealth & the Vulnerable Neighbor",
        "subtitle_fr": "Bon Samaritain · Matthieu 25 · Ésaïe 5",
        "persona_hint": "seeker_meaning",
        "journey_id": "seeker_who_is_neighbor",
    },
    {
        "door_id": "door_peace",
        "emoji": "🌿",
        "color_hex": "#0d9488",
        "title_fr": "Paix intérieure, Anxiété & Lâcher-prise",
        "title_en": "Inner Peace, Anxiety & Detachment",
        "subtitle_fr": "Matthieu 6 · Épictète · Tao Te King · Dhammapada",
        "persona_hint": "seeker_meaning",
        "journey_id": "seeker_peace_anxiety",
    },
    {
        "door_id": "door_universal_wisdom",
        "emoji": "🌍",
        "color_hex": "#0f766e",
        "title_fr": "Invariants universels (Hors-contexte α = 100 %)",
        "title_en": "Universal Ethical Invariants (α = 100%)",
        "subtitle_fr": "Platon · Stoïcisme · Asie Axiale · Évangiles",
        "persona_hint": "universal_humanist",
        "journey_id": "humanist_decontextualized_ethics",
    },
    {
        "door_id": "door_philology",
        "emoji": "🏛️",
        "color_hex": "#7c3aed",
        "title_fr": "Sources Hébreu / Grec & Variantes TR ↔ SBLGNT",
        "title_en": "Hebrew/Greek Sources & TR ↔ SBLGNT Variants",
        "subtitle_fr": "Strong's · MorphGNT · 249 divergences LangExtract",
        "persona_hint": "theologian_exegete",
        "journey_id": "exegete_tr_sblgnt_and_canons",
    },
    {
        "door_id": "door_covenant_story",
        "emoji": "📜",
        "color_hex": "#d97706",
        "title_fr": "Grande Fresque : Alliance, Loi & Grâce",
        "title_en": "Canonical Fresco: Covenant, Law & Grace",
        "subtitle_fr": "Sinaï → Prophètes → Jean → Épîtres",
        "persona_hint": "faithful_student",
        "journey_id": "student_covenant_to_grace",
    },
)


def serialize_personas_navigation() -> dict[str, Any]:
    """Sérialise l'architecture cognitive v2, les 6 Personas, 18 Parcours et 6 Portes d'entrée."""
    personas_out: list[dict[str, Any]] = []
    total_journeys = 0
    for p in USER_PERSONAS:
        j_list: list[dict[str, Any]] = []
        for j in p.journeys:
            total_journeys += 1
            j_list.append({
                "journey_id": j.journey_id,
                "title_fr": j.title_fr,
                "title_es": j.title_es,
                "title_el": j.title_el,
                "title_en": j.title_en,
                "duration_label": j.duration_label,
                "goal_fr": j.goal_fr,
                "steps": [
                    {
                        "step_order": s.step_order,
                        "title_fr": s.title_fr,
                        "title_en": s.title_en,
                        "instruction_fr": s.instruction_fr,
                        "target_tab": s.target_tab,
                        "action_payload": dict(s.action_payload),
                    }
                    for s in j.steps
                ],
            })
        personas_out.append({
            "persona_key": p.persona_key,
            "sort_order": p.sort_order,
            "emoji": p.emoji,
            "color_hex": p.color_hex,
            "name_fr": p.name_fr,
            "name_es": p.name_es,
            "name_el": p.name_el,
            "name_en": p.name_en,
            "archetype_fr": p.archetype_fr,
            "profile_fr": p.profile_fr,
            "questions_fr": list(p.questions_fr),
            "v1_friction_fr": p.v1_friction_fr,
            "v2_solution_fr": p.v2_solution_fr,
            "recommended_views": list(p.recommended_views),
            "default_config": dict(p.default_config),
            "journeys": j_list,
        })

    return {
        "app_version": APP_VERSION,
        "v1_cloud_run_url": "https://bible-analysis-lj6pnv7fna-uc.a.run.app",
        "nav_poles": [dict(pole) for pole in NAV_POLES],
        "stats": {
            "persona_count": len(personas_out),
            "journey_count": total_journeys,
            "entry_door_count": len(ENTRY_DOORS),
        },
        "personas": personas_out,
        "entry_doors": [dict(d) for d in ENTRY_DOORS],
    }
