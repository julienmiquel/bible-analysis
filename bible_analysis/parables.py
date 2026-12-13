"""Curated Parables, Mashal & Comparative Allegories catalogue (100% Python stdlib)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ParableCategorySpec:
    category_id: str
    sort_order: int
    emoji: str
    color_hex: str
    label_fr: str
    label_es: str
    label_el: str
    label_en: str
    summary_fr: str

    def label(self, lang: str = "fr") -> str:
        mapping = {
            "fr": self.label_fr,
            "es": self.label_es,
            "el": self.label_el,
            "en": self.label_en,
        }
        return mapping.get(lang, self.label_fr)


@dataclass(frozen=True)
class ParableSpec:
    parable_id: str
    sort_order: int
    category_id: str
    book_id: int
    chapter: int
    verse_start: int
    verse_end: int
    usfm_span: str
    source_term: str
    title_fr: str
    title_es: str
    title_el: str
    title_en: str
    synoptic_parallels: tuple[tuple[int, int, str], ...]
    material_image_fr: str
    audience_shock_fr: str
    invariant_kernel_fr: str
    key_metaphors: tuple[tuple[str, str, str], ...]
    readings_2026: dict[str, str]

    def title(self, lang: str = "fr") -> str:
        mapping = {
            "fr": self.title_fr,
            "es": self.title_es,
            "el": self.title_el,
            "en": self.title_en,
        }
        return mapping.get(lang, self.title_fr)


PARABLE_CATEGORIES: tuple[ParableCategorySpec, ...] = (
    ParableCategorySpec(
        category_id="mercy_grace",
        sort_order=1,
        emoji="🕊️",
        color_hex="#059669",
        label_fr="Miséricorde, Grâce & Perdus retrouvés",
        label_es="Misericordia, Gracia y Perdidos hallados",
        label_el="Έλεος, Χάρη & Ευρεθέντα",
        label_en="Mercy, Grace & Lost Found",
        summary_fr=(
            "Récits qui renversent la comptabilité du mérite religieux et dévoilent une générosité "
            "qui cherche activement ce qui semblait irrécupérable."
        ),
    ),
    ParableCategorySpec(
        category_id="neighbor_justice",
        sort_order=2,
        emoji="🤝",
        color_hex="#0284c7",
        label_fr="Prochain, Justice sociale & Richesse",
        label_es="Prójimo, Justicia social y Riqueza",
        label_el="Πλησίον, Κοινωνική Δικαιοσύνη & Πλούτος",
        label_en="Neighbor, Social Justice & Wealth",
        summary_fr=(
            "Paraboles qui fissurent les frontières identitaires et interrogent l'usage des biens, "
            "de l'hospitalité et du pouvoir face à la vulnérabilité humaine."
        ),
    ),
    ParableCategorySpec(
        category_id="kingdom_growth",
        sort_order=3,
        emoji="🌾",
        color_hex="#d97706",
        label_fr="Semences, Croissance du Royaume & Écoute",
        label_es="Semillas, Crecimiento del Reino y Escucha",
        label_el="Σπόρος, Ανάπτυξη της Βασιλείας & Ακοή",
        label_en="Seeds, Kingdom Growth & Listening",
        summary_fr=(
            "Images agraires et artisanales décrivant une transformation discrète, patiente mais "
            "irréversible malgré des commencements infimes."
        ),
    ),
    ParableCategorySpec(
        category_id="vigilance_stewardship",
        sort_order=4,
        emoji="🕯️",
        color_hex="#7c3aed",
        label_fr="Vigilance, Intendance & Responsabilité",
        label_es="Vigilancia, Mayordomía y Responsabilidad",
        label_el="Εγρήγορση, Οικονομία & Ευθύνη",
        label_en="Vigilance, Stewardship & Responsibility",
        summary_fr=(
            "Appels à une fidélité lucide dans la durée : discernement entre parole et acte, "
            "initiative créatrice et préparation intérieure face aux crises."
        ),
    ),
    ParableCategorySpec(
        category_id="ot_mashal_johannine",
        sort_order=5,
        emoji="📜",
        color_hex="#b45309",
        label_fr="Mashal prophétique AT (מָשָׁל) & Allégories johanniques (παροιμία)",
        label_es="Mashal profético AT y Alegorías joánicas",
        label_el="Παλαιοδιαθηκικό Μαshάλ & Ιωάννειες Παροιμίες",
        label_en="OT Prophetic Mashal & Johannine Allegories",
        summary_fr=(
            "Fables politiques et chants prophétiques d'Israël (māšāl) prolongés par les grandes "
            "figures johanniques d'intimité vitale (paroimia)."
        ),
    ),
    ParableCategorySpec(
        category_id="world_analogues",
        sort_order=6,
        emoji="🌍",
        color_hex="#0d9488",
        label_fr="Paraboles & Allégories des Sagesses comparées",
        label_es="Parábolas y Alegorías de Sabidurías comparadas",
        label_el="Παραβολές & Αλληγορίες Συγκριτικής Σοφίας",
        label_en="Comparative Wisdom Parables & Allegories",
        summary_fr=(
            "Récits analogiques rabbiniques, grecs, taoïstes et bouddhiques permettant de mesurer "
            "les convergences et écarts une fois le décor culturel soustrait."
        ),
    ),
)

PARABLE_CATEGORIES_BY_ID: dict[str, ParableCategorySpec] = {
    cat.category_id: cat for cat in PARABLE_CATEGORIES
}


PARABLES: tuple[ParableSpec, ...] = (
    # =========================================================================
    # AT MASHAL (4)
    # =========================================================================
    ParableSpec(
        parable_id="jotham_trees",
        sort_order=1,
        category_id="ot_mashal_johannine",
        book_id=7,
        chapter=9,
        verse_start=8,
        verse_end=15,
        usfm_span="JDG 9:8-15",
        source_term="מָשָׁל (māšāl — fable politique)",
        title_fr="Les Arbres cherchant un roi (Fable de Jotham)",
        title_es="Los Árboles que buscan un rey (Fábula de Jotán)",
        title_el="Τα Δένδρα που ζητούν βασιλιά (Μύθος του Ιωθάμ)",
        title_en="The Trees Seeking a King (Jotham's Fable)",
        synoptic_parallels=(),
        material_image_fr=(
            "Vergers méditerranéens (olivier produisant l'huile d'onction, figuier donnant ses fruits, "
            "vigne donnant le vin) comparés au buisson d'épines stérile et inflammable des garigues."
        ),
        audience_shock_fr=(
            "Ceux qui produisent réellement du fruit refusent le pouvoir ; seul l'arbuste inutile "
            "accepte de régner et menace d'embraser même les grands cèdres si on résiste à son ombre illusoire."
        ),
        invariant_kernel_fr=(
            "Les êtres créateurs se consacrent à nourrir et servir ; l'appétit nu de domination séduit "
            "surtout les médiocres dont l'autorité finit par détruire ceux qui les ont couronnés."
        ),
        key_metaphors=(
            ("Olivier, figuier, vigne", "Arbres utiles refusant de 'planer' au-dessus des autres", "Experts, artisans et citoyens constructifs fuyant l'ego politique"),
            ("Le buisson d'épines (אטד)", "Ronce sans fruit ni véritable ombre protectrice", "Démagogue bruyant sans œuvre ni bilan réel"),
            ("Feu sortant de l'épine", "Incendie estival ravageant les cèdres du Liban", "Destruction institutionnelle déclenchée par le cynisme au pouvoir"),
        ),
        readings_2026={
            "fr_2026": "Quand les personnes compétentes désertent l'engagement civique par fatigue ou confort, elles laissent le champ libre aux imposteurs bruyants qui promettent une protection bidon avant d'incendier la cohésion publique.",
            "us_2026": "Competent builders stay in their productive lanes while loud, zero-substance personalities chase unchecked executive control—turning public trust into collateral fire.",
            "cn_2026": "La gouvernance saine repose sur ceux qui ont déjà prouvé leur service concret envers la communauté ; confier l'autorité à qui ne produit ni huile ni fruit brise l'harmonie de tous.",
        },
    ),
    ParableSpec(
        parable_id="nathan_ewe_lamb",
        sort_order=2,
        category_id="ot_mashal_johannine",
        book_id=10,
        chapter=12,
        verse_start=1,
        verse_end=7,
        usfm_span="2SA 12:1-7",
        source_term="מָשָׁל (māšāl — parabole judiciaire)",
        title_fr="La Brebis du pauvre (Parabole de Nathan à David)",
        title_es="La Cordera del pobre (Parábola de Natán a David)",
        title_el="Η Αμνάδα του πτωχού (Παραβολή του Νάθαν)",
        title_en="The Poor Man's Ewe Lamb (Nathan's Parable)",
        synoptic_parallels=(),
        material_image_fr=(
            "Justice rendue par le roi à la porte de la ville : un grand propriétaire possédant d'innombrables "
            "troupeaux saisit l'unique brebis choyée de son voisin pauvre pour honorer un hôte de passage."
        ),
        audience_shock_fr=(
            "En condamnant avec indignation le personnage fictif qu'il croit extérieur à lui, le roi prononce "
            "sans le savoir sa propre sentence avant le coup de théâtre : « Tu es cet homme-là ! »"
        ),
        invariant_kernel_fr=(
            "La fiction analogique contourne les défenses de l'orgueil et révèle nos propres angles morts moraux "
            "là où le reproche frontal nous braquerait."
        ),
        key_metaphors=(
            ("Le riche aux troupeaux", "Puissant doté de toutes les ressources légitimes", "Responsable influent abusant de sa position dominante"),
            ("L'unique petite brebis", "Bien affectif vital d'un sans-pouvoir", "Dignité et foyer du subordonné sacrifiés au caprice d'en haut"),
            ("« Tu es cet homme-là ! »", "Effondrement du miroir narratif devant le juge-coupable", "Prise de conscience lucide : l'indignation morale envers autrui révèle notre propre faute"),
        ),
        readings_2026={
            "fr_2026": "Nous sommes prompts à nous indigner des abus d'élite sur les réseaux, jusqu'au moment où un récit miroir nous oblige à voir quand nous utilisons notre propre pouvoir ou statut aux dépens d'un plus vulnérable.",
            "us_2026": "Outrage at other people's corruption comes effortlessly; true moral courage starts when an honest friend holds up a story and says: 'You are that person in your own organization.'",
            "cn_2026": "Le miroir indirect d'une histoire préserve d'abord la dignité de l'écoute, puis permet à celui qui gouverne de reconnaître sa faute devant la justice avant que le désordre ne ruine sa maison.",
        },
    ),
    ParableSpec(
        parable_id="isaiah_vineyard",
        sort_order=3,
        category_id="ot_mashal_johannine",
        book_id=23,
        chapter=5,
        verse_start=1,
        verse_end=7,
        usfm_span="ISA 5:1-7",
        source_term="שִׁיר / מָשָׁל (Chant de la vigne)",
        title_fr="Le Chant de la Vigne aux raisins sauvages",
        title_es="El Canto de la Viña",
        title_el="Το Άσμα του Αμπελώνος",
        title_en="The Song of the Vineyard",
        synoptic_parallels=((40, 21, "MAT 21:33-41"),),
        material_image_fr=(
            "Terroir en coteau défoncé, épierré, clôturé, équipé d'une tour de garde et d'un pressoir taillé "
            "dans le roc pour accueillir des ceps de choix, qui ne livrent pourtant que des baies âpres."
        ),
        audience_shock_fr=(
            "Ce qui commence comme une chanson d'amour champêtre bascule en procès social tranchant par un jeu "
            "de mots hébreu implacable : espérer le droit (mishpāṭ) et trouver le sang versé (mispāḥ)."
        ),
        invariant_kernel_fr=(
            "Recevoir des conditions de vie et de culture exceptionnelles crée une responsabilité directe de "
            "justice envers autrui ; sans fruit éthique, les privilèges deviennent un réquisitoire."
        ),
        key_metaphors=(
            ("Coteau fertile, tour, pressoir", "Investissement patient et protection contre les prédateurs", "Éducation, institutions solides, infrastructures reçues en héritage"),
            ("Raisins sauvages (בְּאֻשִׁים)", "Fruits acides inutilisables malgré la meilleure culture", "Inégalités, mépris juridique et dureté au cœur d'une société prospère"),
            ("Clôture abattue", "Retrait de la protection divine sur l'enceinte", "Érosion naturelle de la confiance sociale quand le droit cesse d'être juste"),
        ),
        readings_2026={
            "fr_2026": "Une société ou un individu comblés d'atouts historiques, éducatifs et institutionnels trahissent leur raison d'être s'ils ne produisent au bout du compte que de l'aigreur sociale et l'oubli des fragiles.",
            "us_2026": "Abundant resources, strong laws, and heritage mean nothing if the actual harvest is exploitation and ignored cries for justice.",
            "cn_2026": "Lorsqu'un terroir a reçu les meilleurs soins mais ne produit que des fruits âpres, le propriétaire ne manque pas de patience par caprice : c'est la cohérence morale du lien social qui se rompt.",
        },
    ),
    ParableSpec(
        parable_id="ezekiel_eagles_vine",
        sort_order=4,
        category_id="ot_mashal_johannine",
        book_id=26,
        chapter=17,
        verse_start=2,
        verse_end=10,
        usfm_span="EZK 17:2-10",
        source_term="חִידָה / מָשָׁל (énigme & parabole)",
        title_fr="Les Deux Aigles et le Cep de vigne",
        title_es="Las Dos Águilas y la Vid",
        title_el="Οι Δύο Αετοί και το Κλήμα",
        title_en="The Two Eagles and the Vine",
        synoptic_parallels=(),
        material_image_fr=(
            "Deux aigles géants, un sommet de cèdre emporté vers une cité marchande, et un modeste cep planté près "
            "des eaux mais qui détourne ses racines vers le second aigle dans l'illusion d'une protection plus facile."
        ),
        audience_shock_fr=(
            "Pour les notables misant sur l'alliance égyptienne contre Babylone, le prophète dévoile que le reniement "
            "des engagements jurés dessèche de l'intérieur un plant pourtant bien irrigué."
        ),
        invariant_kernel_fr=(
            "La stabilité ne vient pas du double jeu opportuniste entre puissances rivales, mais de la fidélité "
            "à la parole donnée et de l'enracinement patient là où l'on est planté."
        ),
        key_metaphors=(
            ("Cèdre vs cep modeste près des eaux", "Passage d'un prestige souverain à une survie réaliste", "Savoir accepter une condition humble mais fertile sans mégalomanie"),
            ("Racines tendues vers le 2e aigle", "Trahison diplomatique pour séduire un nouvel allié", "Rupture de loyauté ou de contrat par illusion de gain rapide"),
            ("Vent d'orient desséchant", "Sécheresse brûlante détruisant le feuillage déraciné", "Conséquence mécanique de l'inconstance et des promesses trahies"),
        ),
        readings_2026={
            "fr_2026": "Quitter un sol fécond et renier ses engagements de confiance dès qu'une puissance concurrente fait miroiter un prestige rapide finit par assécher nos propres racines.",
            "us_2026": "Playing rival superpowers or patrons against each other while breaking your given word hollows out your actual foundation.",
            "cn_2026": "La constance dans la loyauté et l'enracinement dans son propre devoir valent mieux que les manœuvres fluctuantes entre grandes puissances.",
        },
    ),

    # =========================================================================
    # SYNOPTICS (28)
    # =========================================================================
    ParableSpec(
        parable_id="two_builders",
        sort_order=5,
        category_id="vigilance_stewardship",
        book_id=40,
        chapter=7,
        verse_start=24,
        verse_end=27,
        usfm_span="MAT 7:24-27",
        source_term="ὁμοιωθήσεται (être comparé à)",
        title_fr="Les Deux Maisons (sur le Roc et sur le Sable)",
        title_es="Los Dos Cimientos (Roca y Arena)",
        title_el="Οι Δύο Οικοδόμοι (Πέτρα & Άμμος)",
        title_en="The Wise and Foolish Builders",
        synoptic_parallels=((42, 6, "LUK 6:47-49"),),
        material_image_fr=(
            "Oueds secs de Galilée que l'on peut prendre l'été pour un terrain plat et commode, mais que les "
            "crues subites d'hiver ravinent jusqu'à emporter toute maçonnerie dépourvue de fondation creusée jusqu'au roc."
        ),
        audience_shock_fr=(
            "Les deux maisons semblent identiques de l'extérieur sous le soleil ; la différence invisible — creuser "
            "péniblement ou construire vite — n'apparaît que le jour où l'orage frappe simultanément les deux."
        ),
        invariant_kernel_fr=(
            "Écouter un enseignement inspirant sans le traduire en actes crée une façade fragile ; seule la mise en "
            "pratique creusée dans le réel résiste aux tempêtes existentielles."
        ),
        key_metaphors=(
            ("Fondation sur le roc", "Effort souterrain invisible avant d'élever les murs", "Habitudes éthiques quotidiennes et cohérence hors caméra"),
            ("Terrain sablonneux", "Chantier rapide sans coût préparatoire", "Spiritualité de slogan, valeurs affichées sans mise à l'épreuve"),
            ("Pluie, torrents, vents", "Crue soudaine testant l'intégrité structurelle", "Deuil, crise économique, rupture ou tentation révélant ce qui tient"),
        ),
        readings_2026={
            "fr_2026": "Nos belles convictions morales sur les réseaux sociaux s'effondrent au premier revers si elles ne reposent pas sur des engagements concrets, patients et souvent invisibles dans la vie réelle.",
            "us_2026": "Consuming podcasts and inspiring quotes feels like building—only disciplined daily practice puts real bedrock beneath you before life's storm hits.",
            "cn_2026": "Sous un ciel calme, deux familles paraissent égales ; seule la rigueur patiente de la fondation morale empêche la ruine lorsque surviennent les bouleversements.",
        },
    ),
    ParableSpec(
        parable_id="sower",
        sort_order=6,
        category_id="kingdom_growth",
        book_id=40,
        chapter=13,
        verse_start=3,
        verse_end=9,
        usfm_span="MAT 13:3-9",
        source_term="παραβολή (parabolē)",
        title_fr="Le Semeur et les quatre terres",
        title_es="El Sembrador y los cuatro terrenos",
        title_el="Ο Σπορεύς και τα τέσσαρα εδάφη",
        title_en="The Parable of the Sower",
        synoptic_parallels=((41, 4, "MRK 4:3-9"), (42, 8, "LUK 8:5-8")),
        material_image_fr=(
            "Semailles palestiniennes à la volée avant même le labour complet : le grain tombe indiscutablement sur le "
            "sentier piétiné, les dalles calcaires couvertes d'une mince couche d'humus, les ronces et la bonne terre."
        ),
        audience_shock_fr=(
            "Malgré trois quarts apparents de pertes — qui auraient découragé tout paysan économe — le semeur continue "
            "de lancer sans compter, et la seule bonne terre compense au centuple."
        ),
        invariant_kernel_fr=(
            "La même parole créatrice donne des fruits radicalement opposés selon la disponibilité intérieure qui "
            "l'accueille ; l'échec fréquent n'invalide ni la graine ni la patience du don."
        ),
        key_metaphors=(
            ("Chemin durci", "Sol tassé par les allées et venues constantes", "Esprit saturé d'alertes et de préjugés sans espace de silence"),
            ("Sol pierreux", "Adhésion enthousiaste vite brûlée par le soleil", "Ferveur éphémère qui cède dès la première contradiction"),
            ("Épines étouffantes", "Racines vivaces partageant les nutriments", "Anxiété matérielle, surcharge mentale et soif de statut"),
            ("Bonne terre (30, 60, 100)", "Terre labourée accueillant la croissance sur la durée", "Écoute attentive traduite en fécondité relationnelle"),
        ),
        readings_2026={
            "fr_2026": "Dans un quotidien saturé de notifications, d'anxiété financière et d'indignations fugaces, le problème n'est pas le manque d'idées justes mais la rareté d'une attention profonde prête à mûrir dans la durée.",
            "us_2026": "Same message, four inner ecosystems: scroll fatigue, shallow hype, burnout over wealth/status, or quiet deep focus that scales thirty- to hundred-fold.",
            "cn_2026": "Avant de chercher de nouvelles semences à l'extérieur, il importe d'ameublir la terre du cœur en écartant la précipitation et les convoitises qui étouffent l'essentiel.",
        },
    ),
    ParableSpec(
        parable_id="wheat_and_weeds",
        sort_order=7,
        category_id="kingdom_growth",
        book_id=40,
        chapter=13,
        verse_start=24,
        verse_end=30,
        usfm_span="MAT 13:24-30",
        source_term="παραβολή (parabolē)",
        title_fr="Le Bon Grain et l'Ivraie",
        title_es="El Trigo y la Cizaña",
        title_el="Ο Καλός Σπόρος και τα Ζιζάνια",
        title_en="The Wheat and the Weeds (Tares)",
        synoptic_parallels=(),
        material_image_fr=(
            "Lolium temulentum (ivraie enivrante), plante quasi indiscernable du jeune blé pendant des semaines et "
            "dont les racines s'emmêlent étroitement à celles du froment avant la maturation de l'épi."
        ),
        audience_shock_fr=(
            "Alors que les ouvriers veulent purifier immédiatement le champ par une purge radicale, le maître interdit "
            "l'arrachage prématuré de peur de déraciner le blé encore en croissance."
        ),
        invariant_kernel_fr=(
            "Bien et mal cohabitent provisoirement dans l'histoire comme en chaque cœur ; le zèle impatient d'épuration "
            "immédiate détruit souvent le fragile avec le nuisible."
        ),
        key_metaphors=(
            ("Ivraie ressemblant au blé", "Mauvaise herbe aux racines entrelacées au grain", "Ambiguïtés humaines mêlant intentions nobles et failles"),
            ("Zèle des serviteurs", "Volonté d'arracher immédiatement l'impureté", "Puritanisme militant, censure expéditive ou chasse aux hérétiques"),
            ("Attendre la moisson", "Différer le tri jusqu'à la maturité pleine", "Humilité face au jugement hâtif : laisser mûrir avant de trancher"),
        ),
        readings_2026={
            "fr_2026": "Résister à la tentation moderne d'épurer instantanément chaque espace social ou numérique : le tri trop brutal arrache aussi les pousses fragiles qui avaient besoin de temps pour mûrir.",
            "us_2026": "Cancel-fast zeal tries to purge the whole field overnight; patient wisdom protects fragile good from collateral destruction until fruit matures.",
            "cn_2026": "Le discernement pacifique accepte que l'imperfection et la vertu grandissent longtemps côte à côte ; agir avec précipitation nuit plus au blé qu'à l'ivraie.",
        },
    ),
    ParableSpec(
        parable_id="mustard_seed",
        sort_order=8,
        category_id="kingdom_growth",
        book_id=40,
        chapter=13,
        verse_start=31,
        verse_end=32,
        usfm_span="MAT 13:31-32",
        source_term="παραβολή (parabolē)",
        title_fr="Le Grain de sénevé",
        title_es="El Grano de mostaza",
        title_el="Ο Κόκκος του σινάπεως",
        title_en="The Mustard Seed",
        synoptic_parallels=((41, 4, "MRK 4:30-32"), (42, 13, "LUK 13:18-19")),
        material_image_fr=(
            "Graine minuscule de Brassica nigra de Galilée (environ 1 mm), semée au potager comme plante annuelle "
            "ordinaire mais devenant assez ligneuse en une saison pour abriter des oiseaux dans ses branches."
        ),
        audience_shock_fr=(
            "Un royaume n'est comparé ni au cèdre impérial du Liban ni au chêne sacré, mais à un modeste condiment "
            "presque envahissant dont l'ampleur déjoue la petitesse initiale — et qui abrite tous les oiseaux de passage."
        ),
        invariant_kernel_fr=(
            "Les transformations historiques durables commencent par des gestes minuscules sans prestige, puis deviennent "
            "un refuge ouvert à ceux qui n'étaient pas attendus."
        ),
        key_metaphors=(
            ("Graine minuscule", "Début imperceptible à l'échelle impériale", "Geste discret de vérité ou d'entraide sans budget ni visibilité"),
            ("Arbuste de jardin", "Croissance modeste mais vigoureuse hors des palais", "Réseau local solidaire plus vivant que les monuments figés"),
            ("Oiseaux nichant dans les rameaux", "Étrangers venus trouver abri (écho d'Ézéchiel 17)", "Hospitalité ouverte au-delà des frontières d'origine"),
        ),
        readings_2026={
            "fr_2026": "À l'heure où seuls les méga-projets spectaculaires semblent compter, l'impact véritable naît souvent d'initiatives modestes et tenaces qui deviennent un abri concret pour d'autres.",
            "us_2026": "Don't despise humble beginnings in a culture obsessed with overnight viral scale: small faithful acts grow into real shelter.",
            "cn_2026": "L'arbre qui offre abri aux oiseaux vient d'une graine minuscule ; la constance quotidienne des petits actes justes bâtit l'harmonie durable.",
        },
    ),
    ParableSpec(
        parable_id="leaven",
        sort_order=9,
        category_id="kingdom_growth",
        book_id=40,
        chapter=13,
        verse_start=33,
        verse_end=33,
        usfm_span="MAT 13:33",
        source_term="παραβολή (parabolē)",
        title_fr="Le Levain enfoui dans trois mesures de farine",
        title_es="La Levadura en la masa",
        title_el="Η Ζύμη εις αλεύρου σάτα τρία",
        title_en="The Parable of the Leaven",
        synoptic_parallels=((42, 13, "LUK 13:20-21"),),
        material_image_fr=(
            "Une femme enfouit une poignée de pâte fermentée dans trois satas (~40 litres !) de farine — de quoi "
            "nourrir une centaine de personnes lors d'une grande fête — jusqu'à fermentation silencieuse de toute la masse."
        ),
        audience_shock_fr=(
            "Dans la tradition biblique, le levain évoquait souvent la corruption ; ici il incarne l'action discrète "
            "d'une femme transformant une quantité démesurée de pâte sans bruit ni spectacle."
        ),
        invariant_kernel_fr=(
            "Une force spirituelle ou éthique authentique ne s'impose pas par contrainte extérieure : mêlée patiemment "
            "au tissu ordinaire, elle le soulève de l'intérieur."
        ),
        key_metaphors=(
            ("Poignée de levain enfouie", "Présence invisible travaillant par contact", "Intégrité silencieuse transformant un milieu de travail ou un quartier"),
            ("Trois mesures de farine (~40 L)", "Masse énorme au regard du ferment", "Société entière renouvelée par une minorité bienveillante"),
            ("Tout finit par lever", "Transformation irréversible sans violence", "Contagion pacifique de la confiance et du bien"),
        ),
        readings_2026={
            "fr_2026": "Plutôt que d'opposer frontalement slogans et clivages, l'éthique du levain travaille patiemment de l'intérieur des institutions, des familles et des métiers.",
            "us_2026": "Lasting cultural renewal works quietly from within daily communities, not through loud polarization.",
            "cn_2026": "Comme le ferment mêlé à la farine, la droiture silencieuse imprègne et élève tout l'entourage sans bruit ni contrainte.",
        },
    ),
    ParableSpec(
        parable_id="treasure_and_pearl",
        sort_order=10,
        category_id="kingdom_growth",
        book_id=40,
        chapter=13,
        verse_start=44,
        verse_end=46,
        usfm_span="MAT 13:44-46",
        source_term="ὁμοία ἐστὶν (le Royaume est semblable)",
        title_fr="Le Trésor caché et la Perle de grand prix",
        title_es="El Tesoro escondido y la Perla de gran precio",
        title_el="Ο Θησαυρός εν τω αγρώ και ο Μαργαρίτης",
        title_en="The Hidden Treasure and the Pearl of Great Price",
        synoptic_parallels=(),
        material_image_fr=(
            "Deux découvreurs : un ouvrier agricole qui bute par hasard sur une jarre enfouie lors d'une guerre antique, "
            "et un négociant averti de pierres précieuses qui écume les comptoirs avant de tout liquider pour l'unique joyau."
        ),
        audience_shock_fr=(
            "Aucun devoir triste dans ce renoncement : les deux hommes vendent tous leurs anciens biens « dans leur joie » "
            "parce que l'objet découvert rend obsolètes leurs anciennes assurances."
        ),
        invariant_kernel_fr=(
            "Quand une vérité vitale est enfin reconnue — par surprise ou au terme d'une longue quête — les sacrifices "
            "antérieurs cessent d'apparaître comme une perte et deviennent liberté joyeuse."
        ),
        key_metaphors=(
            ("Trésor trouvé par hasard", "Découverte gratuite au cœur du travail ordinaire", "Épiphanie inattendue donnant un sens neuf à la routine"),
            ("Marchand de perles", "Chercheur lucide comparant les valeurs", "Quête intellectuelle et spirituelle exigeante trouvant son axe"),
            ("Tout vendre avec joie", "Réorganisation libre des priorités", "Simplifier sa vie et renoncer au superflu pour ce qui compte vraiment"),
        ),
        readings_2026={
            "fr_2026": "À l'ère de l'accumulation et du zapping permanent, découvrir ce pour quoi l'on veut vraiment vivre libère de l'angoisse de tout garder et permet de trier joyeusement ses priorités.",
            "us_2026": "Decluttering your calendar and status symbols isn't grim asceticism once you find what actually deserves your whole heart.",
            "cn_2026": "Lorsque le cœur a reconnu la valeur authentique, abandonner le superflu se fait avec sérénité et joie plutôt qu'à regret.",
        },
    ),
    ParableSpec(
        parable_id="dragnet",
        sort_order=11,
        category_id="kingdom_growth",
        book_id=40,
        chapter=13,
        verse_start=47,
        verse_end=50,
        usfm_span="MAT 13:47-50",
        source_term="παραβολή (parabolē)",
        title_fr="Le Filet jeté dans la mer",
        title_es="La Red echada al mar",
        title_el="Η Σαγήνη η βληθείσα εις την θάλασσαν",
        title_en="The Parable of the Dragnet",
        synoptic_parallels=(),
        material_image_fr=(
            "Grande senne lestée de plombs et tendue par des flotteurs sur le lac de Tibériade, ramenée ensuite au "
            "rivage où les pêcheurs trient dans des paniers espèces consommables (pures) et prises impropres."
        ),
        audience_shock_fr=(
            "La phase de capture rassemble aveuglément « de tout genre » sans exclusivisme préalable ; mais l'ouverture "
            "radicale au départ ne supprime pas un discernement final sur la qualité réelle des existences."
        ),
        invariant_kernel_fr=(
            "L'accueil inconditionnel de tous dans une communauté humaine n'abolit pas la responsabilité morale : tôt "
            "ou tard la vérité révèle la consistance de nos choix."
        ),
        key_metaphors=(
            ("Filet ramassant tout", "Accueil large sans sélection élitaire préalable", "Ouverture universelle de la parole à tous les milieux"),
            ("Tri sur le rivage", "Séparation finale entre ce qui nourrit et ce qui gâte", "Heure de vérité morale devant les conséquences réelles de nos actes"),
        ),
        readings_2026={
            "fr_2026": "Une communauté ouverte doit accueillir chacun sans barrière d'origine, sans confondre cette hospitalité généreuse avec l'indifférence entre justice et prédation.",
            "us_2026": "Radical inclusion at the front door doesn't erase eventual accountability for integrity and truth.",
            "cn_2026": "Accueillir largement sans préjugés va de pair avec le discernement patient qui distingue à la fin ce qui édifie de ce qui nuit.",
        },
    ),
    ParableSpec(
        parable_id="growing_seed",
        sort_order=12,
        category_id="kingdom_growth",
        book_id=41,
        chapter=4,
        verse_start=26,
        verse_end=29,
        usfm_span="MRK 4:26-29",
        source_term="οὕτως ἐστὶν (c'est ainsi que)",
        title_fr="La Semence qui pousse d'elle-même",
        title_es="La Semilla que crece por sí sola",
        title_el="Ο Σπόρος ο αυτομάτως βλαστάνων",
        title_en="The Growing Seed (Seed Growing Secretly)",
        synoptic_parallels=(),
        material_image_fr=(
            "Le paysan sème puis dort la nuit et vaque à ses jours ; « automatiquement » (αὐτομάτη), la terre donne "
            "d'abord l'herbe, puis l'épi, puis le grain plein sans que l'homme sache expliquer le mécanisme intime."
        ),
        audience_shock_fr=(
            "Contrairement à l'activisme impatient qui croit devoir forcer l'avènement par l'épée ou l'agitation, "
            "le semeur doit accepter de dormir et de laisser agir une maturation qui ne dépend pas de son contrôle."
        ),
        invariant_kernel_fr=(
            "La fécondité morale et intérieure possède ses rythmes propres (herbe, épi, grain) ; l'humilité consiste à "
            "faire sa part fidèlement sans vouloir tout maîtriser par l'anxiété."
        ),
        key_metaphors=(
            ("Dormir et se lever sans forcer", "Confiance dans les cycles naturels après le geste juste", "Lâcher prise créateur après avoir agi avec probité"),
            ("D'elle-même (αὐτομάτη)", "Dynamique vivante intrinsèque au réel", "Croissance relationnelle et maturité impossible à hâter artificiellement"),
            ("Herbe → épi → blé formé", "Étapes progressives respectant le temps", "Évolution patiente plutôt que rendement immédiat"),
        ),
        readings_2026={
            "fr_2026": "Contre la culture du micro-management permanent et de l'épuisement anxieux, savoir semer honnêtement puis dormir en laissant mûrir ce qui échappe à notre contrôle.",
            "us_2026": "Hustle culture insists growth stops if you sleep; Marc reminds us real organic fruit matures silently through stages we can nurture but never force.",
            "cn_2026": "Faire son geste juste au moment opportun puis respecter le rythme naturel de germination (wuwei actif) évite de déraciner la pousse par impatience.",
        },
    ),
    ParableSpec(
        parable_id="unforgiving_servant",
        sort_order=13,
        category_id="mercy_grace",
        book_id=40,
        chapter=18,
        verse_start=23,
        verse_end=35,
        usfm_span="MAT 18:23-35",
        source_term="ὡμοιώθη (être comparé à)",
        title_fr="Le Serviteur impitoyable (Dix mille talents vs cent deniers)",
        title_es="El Siervo despiadado",
        title_el="Ο Ανελεήμων Δούλος",
        title_en="The Unforgiving Servant",
        synoptic_parallels=(),
        material_image_fr=(
            "Contraste astronomique entre 10 000 talents (des siècles de salaire journalier, littéralement le budget "
            "d'une province entière) remis gratuitement par un roi, et 100 deniers (~3 mois d'un ouvrier) réclamés à la gorge."
        ),
        audience_shock_fr=(
            "À peine bénéficiaire d'une grâce impensable, l'homme étrangle son pair pour une somme minuscule ; la grâce "
            "annulée révèle que recevoir sans transmettre enferme dans la pire dureté."
        ),
        invariant_kernel_fr=(
            "La miséricorde que nous refusons d'exercer envers les petites fautes d'autrui prouve que nous n'avons pas "
            "compris l'immensité de ce qui nous a déjà été pardonné."
        ),
        key_metaphors=(
            ("10 000 talents", "Dette impayable à vie humaine", "Torts existentiels et grâce gratuite reçue dans notre histoire"),
            ("100 deniers", "Tort réel mais proportionnellement mineur", "Maladresse, vexation ou petite injustice d'un proche ou collègue"),
            ("Saisir à la gorge", "Exigence juridique sans pitié après grâce reçue", "Double standard moral : indulgence infinie pour soi, rigueur absolue pour autrui"),
        ),
        readings_2026={
            "fr_2026": "Nous attendons tous droit à l'erreur, seconde chance et indulgence pour nos propres fautes, mais refusons parfois à nos proches ou collègues le moindre droit à l'imperfection.",
            "us_2026": "Demanding unlimited grace for our own failures while holding others hostage to minor grudges collapses our own moral standing.",
            "cn_2026": "Celui qui a bénéficié d'une grande bienveillance et se montre mesquin envers les petits manquements d'un compagnon brise lui-même l'équilibre de justice.",
        },
    ),
    ParableSpec(
        parable_id="workers_vineyard",
        sort_order=14,
        category_id="mercy_grace",
        book_id=40,
        chapter=20,
        verse_start=1,
        verse_end=16,
        usfm_span="MAT 20:1-16",
        source_term="ὁμοία ἐστὶν (le Royaume est semblable)",
        title_fr="Les Ouvriers de la onzième heure",
        title_es="Los Obreros de la última hora",
        title_el="Οι Εργάται του αμπελώνος",
        title_en="The Workers in the Vineyard",
        synoptic_parallels=(),
        material_image_fr=(
            "Marché journalier des bras sans emploi fixe à l'heure des vendanges : un denier représente strictement la "
            "subsistance journalière d'une famille modeste ; embaucher à 17h et payer d'abord les derniers au tarif plein."
        ),
        audience_shock_fr=(
            "Personne n'est lésé sur son contrat, mais l'égalité généreuse accordée aux exclus tardifs rend furieux "
            "ceux qui ont porté le poids du jour : « Ton œil est-il mauvais parce que je suis bon ? »"
        ),
        invariant_kernel_fr=(
            "La dignité vitale accordée à l'autre n'appauvrit pas ce qui m'est dû ; la jalousie devant la générosité "
            "trahit une morale comptable qui mesure sa propre valeur au rabaissement d'autrui."
        ),
        key_metaphors=(
            ("Ouvriers de la 1re heure", "Méritants réguliers fiers de leur labeur", "Anciens ou initiés convaincus d'avoir plus de droits que les nouveaux"),
            ("Ouvriers de 17h restés sans embauche", "Précaires exclus faute d'avoir été choisis", "Personnes marginalisées ou converties tardivement cherchant de quoi vivre"),
            ("Un denier pour chacun", "Minimum vital garanti sans hiérarchie humiliante", "Valeur égale de la dignité humaine au-delà des calculs méritocratiques"),
        ),
        readings_2026={
            "fr_2026": "Une question directe face aux crispations méritocratiques et sociales : pourquoi l'aide accordée à un arrivant tardif ou à un précaire provoquerait-elle notre ressentiment si notre propre dû reste intact ?",
            "us_2026": "Scarcity mindset makes another person's undeserved breakthrough feel like theft against us, even when nothing was taken from our own agreement.",
            "cn_2026": "La bienveillance du maître garantit à chaque foyer sa subsistance du soir ; l'envie qui s'indigne de la bonté accordée à autrui blesse la concorde.",
        },
    ),
    ParableSpec(
        parable_id="two_sons",
        sort_order=15,
        category_id="vigilance_stewardship",
        book_id=40,
        chapter=21,
        verse_start=28,
        verse_end=32,
        usfm_span="MAT 21:28-32",
        source_term="τί δὲ ὑμῖν δοκεῖ (que vous en semble ?)",
        title_fr="Les Deux Fils envoyés à la vigne",
        title_es="Los Dos Hijos",
        title_el="Οι Δύο Υιοί",
        title_en="The Parable of the Two Sons",
        synoptic_parallels=(),
        material_image_fr=(
            "Un père de famille paysanne demande à ses deux fils de travailler à la vigne : le premier répond sèchement "
            "« Non ! » avant de se raviser et d'y aller ; le second dit poliment « Oui, Seigneur ! » sans bouger."
        ),
        audience_shock_fr=(
            "Face aux élites irréprochables dans leurs réponses pieuses mais immobiles, les marginaux (publicains et "
            "prostituées) qui avaient d'abord dit non par leur vie précèdent les dévots par leur repentir concret."
        ),
        invariant_kernel_fr=(
            "La conversion réelle exprimée en actes l'emporte toujours sur la courtoisie verbale ou l'adhésion "
            "théorique restée stérile."
        ),
        key_metaphors=(
            ("« Non ! » suivi du travail réel", "Résistance franche puis changement de trajectoire", "Personne imparfaite mais honnête qui passe finalement à l'action"),
            ("« Oui Seigneur » sans bouger", "Obéissance de façade et respectabilité", "Discours institutionnel impeccable couvrant l'inaction concrète"),
        ),
        readings_2026={
            "fr_2026": "Moins de chartes morales impeccables signées sans suite ; ce qui compte finalement est ce que l'on fait concrètement quand on a fini de parler.",
            "us_2026": "Performative agreement ('thoughts and prayers', virtuous pledges) loses every time to someone who initially pushed back, thought honestly, and actually showed up to do the work.",
            "cn_2026": "La sincérité se vérifie à la fidélité des actes (xìn), non à l'élégance des promesses polies restées sans exécution.",
        },
    ),
    ParableSpec(
        parable_id="wicked_tenants",
        sort_order=16,
        category_id="vigilance_stewardship",
        book_id=40,
        chapter=21,
        verse_start=33,
        verse_end=41,
        usfm_span="MAT 21:33-41",
        source_term="ἄλλην παραβολὴν ἀκούσατε",
        title_fr="Les Vignerons homicides",
        title_es="Los Labradores malvados",
        title_el="Οι Κακοί Γεωργοί",
        title_en="The Parable of the Wicked Tenants",
        synoptic_parallels=((41, 12, "MRK 12:1-9"), (42, 20, "LUK 20:9-16")),
        material_image_fr=(
            "Grand domaine viticole de Galilée affermé sous métayage à des exploitants locaux pendant l'absence du "
            "propriétaire, qui envoie à la récolte ses messagers puis son propre fils réclamer sa part des fruits."
        ),
        audience_shock_fr=(
            "Les métayers se comportent en propriétaires absolus de ce qui ne leur a été que confié, jusqu'à tuer "
            "l'héritier dans le calcul absurde de garder le domaine."
        ),
        invariant_kernel_fr=(
            "Tout pouvoir spirituel, politique ou économique n'est qu'une gérance temporaire devant rendre des fruits ; "
            "confondre l'intendance reçue avec une possession propre conduit à la violence et à la destitution."
        ),
        key_metaphors=(
            ("Domaine affermé (ἐξέδετο)", "Responsabilité déléguée sous contrat de confiance", "Mandat public, héritage institutionnel ou bien commun confié"),
            ("Serviteurs puis héritier frappés", "Rejet violent de toute voix qui rappelle la redevance", "Censure des lanceurs d'alerte, prophètes et contre-pouvoirs"),
            ("Pierre rejetée devenue angulaire", "Renversement du bâtisseur orgueilleux", "Ce que le système méprise devient le socle du renouveau"),
        ),
        readings_2026={
            "fr_2026": "Qu'il s'agisse d'écologie, de mandat public ou de transmission institutionnelle, nul n'est propriétaire de ce qu'il gère : étouffer les alertes pour confisquer l'héritage finit par faire passer le bail à d'autres.",
            "us_2026": "Leaders are tenants, not owners; silencing truth-tellers to capture the platform ends in losing stewardship altogether.",
            "cn_2026": "Nul responsable n'est propriétaire absolu du mandat qui lui est confié : oublier l'obligation de rendre des fruits justes détruit la légitimité.",
        },
    ),
    ParableSpec(
        parable_id="ten_virgins",
        sort_order=17,
        category_id="vigilance_stewardship",
        book_id=40,
        chapter=25,
        verse_start=1,
        verse_end=13,
        usfm_span="MAT 25:1-13",
        source_term="ὁμοιωθήσεται (être comparé à)",
        title_fr="Les Dix Vierges (Prévoyantes et Insensées)",
        title_es="Las Diez Vírgenes",
        title_el="Αι Δέκα Παρθένοι",
        title_en="The Parable of the Ten Virgins",
        synoptic_parallels=(),
        material_image_fr=(
            "Cortège nuptial nocturne de village : des flambeaux à huile doivent briller tard dans la nuit si "
            "l'époux tarde, et certaines jeunes filles n'ont pris aucune fiole d'huile de réserve."
        ),
        audience_shock_fr=(
            "Les prévoyantes refusent de partager leur huile au dernier moment — non par dureté arbitraire, mais "
            "parce qu'une flamme insuffisante laisserait tout le cortège dans le noir — signifiant l'incommunicabilité "
            "de la préparation intérieure."
        ),
        invariant_kernel_fr=(
            "Personne ne peut prêter au dernier instant sa maturité morale, sa résilience ni son attention fidèle : "
            "certaines ressources intérieures doivent être cultivées à l'avance."
        ),
        key_metaphors=(
            ("Lampe visible en façade", "Engagement extérieur apparent au départ", "Image publique, diplôme ou enthousiasme initial"),
            ("Fiole d'huile en réserve", "Carburant invisible tenant dans les longs retards", "Vie intérieure, compétence réelle et réserves de caractère"),
            ("Huile non transférable à minuit", "Limite de la procuration dans les crises", "On n'emprunte pas l'intégrité ou le courage de son voisin le jour de l'épreuve"),
        ),
        readings_2026={
            "fr_2026": "Dans les longues crises (personnelles, civiques, écologiques), on ne tient pas sur l'apparence ni sur la solidarité improvisée de dernière minute : il faut entretenir d'avance sa réserve intérieure.",
            "us_2026": "You can share tools and money, but you cannot borrow someone else's inner resilience, preparedness, or character when a sudden midnight crisis hits.",
            "cn_2026": "La préparation patiente et silencieuse durant les temps ordinaires est la seule garantie de rester lucide et disponible quand survient le moment décisif.",
        },
    ),
    ParableSpec(
        parable_id="talents",
        sort_order=18,
        category_id="vigilance_stewardship",
        book_id=40,
        chapter=25,
        verse_start=14,
        verse_end=30,
        usfm_span="MAT 25:14-30",
        source_term="ὥσπερ γὰρ (il en est comme)",
        title_fr="Les Talents (et l'enfouissement par peur)",
        title_es="Los Talentos",
        title_el="Τα Τάλαντα",
        title_en="The Parable of the Talents",
        synoptic_parallels=((42, 19, "LUK 19:12-27"),),
        material_image_fr=(
            "Un talent correspondait à environ 34 kg d'argent (~15 à 20 ans de salaire d'un manœuvre !) confiés selon "
            "la capacité de chacun ; le troisième serviteur enterre prudemment son trésor dans le sol par peur de son maître."
        ),
        audience_shock_fr=(
            "Le serviteur prudent n'a pourtant ni volé ni gaspillé : il est jugé sévèrement pour avoir paralysé sa vie "
            "sous l'effet d'une image terrorisante de l'autorité (« Je savais que tu es dur, et j'ai eu peur »)."
        ),
        invariant_kernel_fr=(
            "La vraie fidélité n'est pas la conservation stérile dictée par la peur de l'échec, mais le risque fécond "
            "de mettre en circulation les dons reçus pour autrui."
        ),
        key_metaphors=(
            ("5, 2 et 1 talents selon chacun", "Inégalité des dons mais confiance réelle faite à tous", "Capacités singulières de chacun sans comparaison stérile"),
            ("Enfouir dans la terre", "Sécurité zéro-risque immobilisant la ressource", "Autocensure, immobilisme et refus de s'engager par crainte de l'erreur"),
            ("« J'ai eu peur »", "Fausse représentation paranoïaque du donateur", "La peur paralyse toute créativité là où la confiance invite à oser"),
        ),
        readings_2026={
            "fr_2026": "Ne rien tenter pour éviter tout faux pas — enfouir son savoir, son temps ou son talent par crainte du jugement social — revient à stériliser ce qui nous a été confié.",
            "us_2026": "Zero-risk stagnation driven by fear of criticism is treated not as safety but as wasted trust; stewardship means putting what you have in play.",
            "cn_2026": "Chacun reçoit selon sa mesure ; enfouir ses aptitudes par crainte paralyse la contribution que l'on devait apporter au bien commun.",
        },
    ),
    ParableSpec(
        parable_id="sheep_and_goats",
        sort_order=19,
        category_id="neighbor_justice",
        book_id=40,
        chapter=25,
        verse_start=31,
        verse_end=46,
        usfm_span="MAT 25:31-46",
        source_term="ὥσπερ ὁ ποιμήν (comme le berger sépare)",
        title_fr="Le Jugement des nations (Brebis et Boucs)",
        title_es="El Juicio de las naciones (Ovejas y Cabras)",
        title_el="Η Κρίσις των εθνών (Πρόβατα & Ερίφια)",
        title_en="The Sheep and the Goats (Final Judgment)",
        synoptic_parallels=(),
        material_image_fr=(
            "Scène pastorale quotidienne du soir en Palestine : brebis blanches et chèvres noires pâturent mêlées le jour "
            "puis sont séparées la nuit par le berger selon leurs besoins thermiques distincts ; ici transposée en assise royale."
        ),
        audience_shock_fr=(
            "Ni les justes ni les rejetés n'ont reconnu le Roi sous les traits des vulnérables ! La frontière morale "
            "passe exclusivement par six gestes concrets envers l'affamé, l'assoiffé, l'étranger, le dénudé, le malade et le prisonnier."
        ),
        invariant_kernel_fr=(
            "Ce qui est fait ou refusé au plus oublié des êtres humains est posé directement devant le sacré : l'amour "
            "désintéressé se vérifie à l'accueil concret de la détresse anonyme."
        ),
        key_metaphors=(
            ("Six vulnérabilités quotidiennes", "Faim, soif, errance, dénuement, maladie, prison", "Précarité matérielle, isolement, exil, santé mentale, détention"),
            ("« Quand t'avons-nous vu ? »", "Bonté humble dénuée de calcul religieux ou d'image", "Éthique incarnée posée sans attendre ni caméra ni médaille"),
            ("« Au plus petit de mes frères »", "Identification totale du Roi aux sans-voix", "Sacralité inaliénable de toute personne en situation de fragilité"),
        ),
        readings_2026={
            "fr_2026": "Aucun discours sur les valeurs ne compense l'indifférence devant la précarité concrète (alimentation, accueil de l'étranger, visite des isolés ou des détenus) : c'est là que se joue la vérité humaine.",
            "us_2026": "Forget ideological labels: ultimate moral worth comes down to how you treated people who were hungry, undocumented, sick, or incarcerated when nobody was keeping score.",
            "cn_2026": "La vertu véritable (rén) ignore l'ostentation : secourir sans calcul celui qui souffre de faim, d'isolement ou de captivité fonde la dignité de toute société.",
        },
    ),
    ParableSpec(
        parable_id="two_debtors",
        sort_order=20,
        category_id="mercy_grace",
        book_id=42,
        chapter=7,
        verse_start=41,
        verse_end=43,
        usfm_span="LUK 7:41-43",
        source_term="εἶπεν δὲ Σίμωνι (histoire des deux débiteurs)",
        title_fr="Les Deux Débiteurs (500 et 50 deniers)",
        title_es="Los Dos Deudores",
        title_el="Οι Δύο Χρεοφειλέται",
        title_en="The Parable of the Two Debtors",
        synoptic_parallels=(),
        material_image_fr=(
            "Deux hommes endettés envers un même créancier (l'un de 500 deniers — près de deux ans de salaire — "
            "l'autre de 50) reçoivent tous deux remise pure et simple de leur créance parce qu'aucun des deux ne peut payer."
        ),
        audience_shock_fr=(
            "Adressée à Simon le pharisien choqué par les pleurs d'une femme méprisée, la parabole relie la froideur "
            "religieuse au sentiment de n'avoir besoin d'aucun pardon."
        ),
        invariant_kernel_fr=(
            "Plus l'on a conscience de sa propre fragilité guérie gratuitement, plus naît une gratitude chaleureuse ; "
            "l'illusion de perfection rend sec et méprisant."
        ),
        key_metaphors=(
            ("Aucun des deux ne pouvait payer", "Insolvabilité commune au-delà des montants", "Égalité foncière de tous face au besoin de grâce"),
            ("500 vs 50 deniers", "Écart apparent des fautes visibles", "Péché spectaculaire vs respectabilité froide"),
            ("« Celui à qui on a remis davantage »", "Profondeur de gratitude proportionnelle", "Tendresse née de la vulnérabilité reconnue plutôt que de l'autosatisfaction"),
        ),
        readings_2026={
            "fr_2026": "Ceux qui s'estiment moralement irreprochables deviennent souvent secs et jugeants ; reconnaître combien nous devons à l'indulgence et à la patience d'autrui rend infiniment plus attentif aux autres.",
            "us_2026": "Self-righteous superiority kills warmth; remembering how much mercy pulled you back makes you genuinely compassionate.",
            "cn_2026": "Se croire exempt de toute dette morale durcit le cœur envers le prochain ; la lucidité sur nos propres limites nourrit la gratitude et la douceur.",
        },
    ),
    ParableSpec(
        parable_id="good_samaritan",
        sort_order=21,
        category_id="neighbor_justice",
        book_id=42,
        chapter=10,
        verse_start=25,
        verse_end=37,
        usfm_span="LUK 10:25-37",
        source_term="ὑπολαβὼν ὁ Ἰησοῦς (en réponse à : Qui est mon prochain ?)",
        title_fr="Le Bon Samaritain",
        title_es="El Buen Samaritano",
        title_el="Ο Καλός Σαμαρείτης",
        title_en="The Good Samaritan",
        synoptic_parallels=(),
        material_image_fr=(
            "Route escarpée et désertique de 27 km descendant de Jérusalem (750 m) vers Jéricho (-250 m), repaire "
            "notoire de brigands ; un prêtre et un lévite passent de l'autre côté pour éviter la souillure rituelle d'un cadavre."
        ),
        audience_shock_fr=(
            "Pour l'auditeur juif qui attendait un laïc israélite en troisième figure après prêtre et lévite, le sauveur "
            "est l'hérétique étranger méprisé — le Samaritain — qui renverse la question : « De qui te fais-tu le prochain ? »"
        ),
        invariant_kernel_fr=(
            "La fraternité ne se définit pas par l'appartenance ethnique, religieuse ou idéologique, mais par la capacité "
            "à s'arrêter, à se laisser émouvoir et à prendre soin concrètement à ses frais."
        ),
        key_metaphors=(
            ("Prêtre et lévite pressés", "Priorité donnée à la norme rituelle sur la vie blessée", "Conformisme professionnel, peur juridique ou confort pressé passant outre"),
            ("Le Samaritain méprisé", "Étranger ennemi pris d'une compassion viscérale (ἐσπλαγχνίσθη)", "Allié inattendu issu d'un autre camp qui secourt sans sectarisme"),
            ("Huile, vin, auberge et deux deniers", "Soins immédiats + continuité financée dans la durée", "Solidarité structurée combinant urgence humaine et relais concret"),
        ),
        readings_2026={
            "fr_2026": "Au-delà de nos appartenances culturelles, religieuses ou politiques, devenir « prochain » aujourd'hui signifie refuser de changer de trottoir devant l'exclu, le précaire ou l'agressé, même et surtout quand l'aide vient de quelqu'un que notre camp méprise.",
            "us_2026": "Stop sorting the world into tribes before helping: true neighborliness crosses bitter political or cultural divides to care for someone bleeding on the road.",
            "cn_2026": "La bienveillance authentique (rén) ne s'arrête pas aux frontières du clan ou du groupe social : l'étranger qui soulage la détresse d'autrui avec constance incarne la vraie droiture.",
        },
    ),
    ParableSpec(
        parable_id="friend_at_midnight",
        sort_order=22,
        category_id="vigilance_stewardship",
        book_id=42,
        chapter=11,
        verse_start=5,
        verse_end=8,
        usfm_span="LUK 11:5-8",
        source_term="τίς ἐξ ὑμῶν ἕξει φίλον (qui d'entre vous aura un ami)",
        title_fr="L'Ami importun à minuit",
        title_es="El Amigo inoportuno a medianoche",
        title_el="Ο Εν μεσονυκτίω φίλος",
        title_en="The Friend at Midnight",
        synoptic_parallels=(),
        material_image_fr=(
            "Maison paysanne palestinienne d'une seule pièce où toute la famille dort ensemble sur une natte surélevée "
            "avec la porte verrouillée d'une barre ; réveiller l'ami à minuit oblige à lever tout le foyer pour trois pains."
        ),
        audience_shock_fr=(
            "L'ami ne demande même pas pour lui-même mais pour un voyageur arrivé tard, et obtient tout par « impudence "
            "sans gêne » (ἀναίδεια) — montrant que l'hospitalité solidaire prime sur le confort nocturne."
        ),
        invariant_kernel_fr=(
            "Intercéder avec audace et ténacité pour les besoins concrets de quelqu'un d'autre fait céder les portes "
            "fermées là où la timidité polie renonce trop vite."
        ),
        key_metaphors=(
            ("Trois pains demandés à minuit", "Urgence imprévue d'accueillir un voyageur démuni", "Besoin pressant d'un tiers pour qui l'on ose déranger"),
            ("Porte close et enfants au lit", "Inertie légitime du confort domestique", "Obstacles bureaucratiques ou lassitude face aux appels à l'aide"),
            ("Persévérance sans honte (ἀναίδεια)", "Insistance confiante en solidarité d'amitié", "Plaidoyer tenace pour autrui plutôt que résignation polie"),
        ),
        readings_2026={
            "fr_2026": "Quand il s'agit de dépanner quelqu'un en difficulté réelle, oser frapper et insister avec persévérance malgré la gêne vaut mille fois mieux qu'une discrétion résignée.",
            "us_2026": "Shameless persistence on behalf of a friend in need breaks through inconvenience when polite hesitation leaves people empty-handed.",
            "cn_2026": "L'obligation d'hospitalité et d'entraide entre voisins passe avant le dérangement nocturne ; la constance désintéressée finit toujours par ouvrir la porte.",
        },
    ),
    ParableSpec(
        parable_id="rich_fool",
        sort_order=23,
        category_id="neighbor_justice",
        book_id=42,
        chapter=12,
        verse_start=16,
        verse_end=21,
        usfm_span="LUK 12:16-21",
        source_term="παραβολὴν (parabole du riche insensé)",
        title_fr="L'Homme riche aux greniers agrandis",
        title_es="El Rico insensato",
        title_el="Ο Άφρων Πλούσιος",
        title_en="The Parable of the Rich Fool",
        synoptic_parallels=(),
        material_image_fr=(
            "Une récolte exceptionnellement abondante conduit un propriétaire à abattre ses greniers pour en construire "
            "de plus vastes et dialoguer uniquement avec son propre « moi » : « Mon âme, repose-toi, mange et bois ! »"
        ),
        audience_shock_fr=(
            "L'homme n'est ni voleur ni corrompu — sa terre a simplement bien produit — mais il ne parle jamais au "
            "pluriel ni ne mentionne aucun voisin ; son illusion de sécurité absolue s'effondre « cette nuit même »."
        ),
        invariant_kernel_fr=(
            "La vie humaine ne consiste pas dans le surplus accumulé pour se rassurer seul : confondre sécurité "
            "matérielle et sens de l'existence expose au vide total au seuil de la finitude."
        ),
        key_metaphors=(
            ("Agrandir ses propres greniers", "Thésaurisation solitaire d'un surplus collectif", "Hyper-accumulation financière coupée de tout partage social"),
            ("Monologue (« mes biens, mon âme »)", "Enfermement narcissique sans « tu » ni « nous »", "Individualisme sécuritaire cherchant à tout contrôler"),
            ("« Cette nuit même »", "Rappel brutal de la précarité mortelle", "Vanité des plans exclusivement patrimoniaux face au temps compté"),
        ),
        readings_2026={
            "fr_2026": "Passer sa vie à optimiser ses réserves financières et à sécuriser son confort en solitaire (« j'assure mes arrières pour vingt ans ») laisse totalement démuni le jour où l'on quitte tout.",
            "us_2026": "Mistaking a bigger retirement hoard and self-contained comfort for real life guarantees a sudden existential audit when time runs out tonight.",
            "cn_2026": "Accumuler sans mesure pour son seul agrément dans l'oubli d'autrui appauvrit intérieurement ; partager à temps les fruits reçus préserve la paix du cœur.",
        },
    ),
    ParableSpec(
        parable_id="barren_fig_tree",
        sort_order=24,
        category_id="vigilance_stewardship",
        book_id=42,
        chapter=13,
        verse_start=6,
        verse_end=9,
        usfm_span="LUK 13:6-9",
        source_term="ἔλεγεν δὲ ταύτην τὴν παραβολήν",
        title_fr="Le Figuier stérile laissé encore une année",
        title_es="La Higuera estéril",
        title_el="Η Άκαρπος Συκή",
        title_en="The Parable of the Barren Fig Tree",
        synoptic_parallels=(),
        material_image_fr=(
            "Un figuier planté dans l'enceinte privilégiée d'une vigne monopolise soleil et sol depuis trois ans sans "
            "donner de fruit ; le vigneron négocie un ultime répit d'un an pour bêcher alentour et apporter du fumier."
        ),
        audience_shock_fr=(
            "Entre la patience passive qui tolère la stérilité indéfiniment et la coupe brutale immédiate, surgit une "
            "troisième voie : un délai exigeant accompagné de soins intensifs."
        ),
        invariant_kernel_fr=(
            "Le temps supplémentaire accordé devant nos stérilités n'est pas un droit acquis au statu quo, mais un "
            "sursis actif offert pour permettre une réelle transformation."
        ),
        key_metaphors=(
            ("Trois ans sans figues", "Constat prolongé d'infertilité éthique", "Habitudes ou structures persistant sans impact positif"),
            ("Un an de sursis + engrais", "Patience active associée à un accompagnement concret", "Seconde chance accompagnée d'efforts et de remise en question"),
            ("« S'il porte du fruit à l'avenir… »", "Responsabilité ouverte après l'aide reçue", "Toute miséricorde authentique appelle un fructifier concret"),
        ),
        readings_2026={
            "fr_2026": "Chaque crise traversée sans naufrage nous accorde une année supplémentaire non pour continuer à l'identique, mais pour travailler la terre de nos habitudes et porter enfin du fruit.",
            "us_2026": "Grace is a fertilized second season, not an infinite excuse to keep taking up soil without producing real change.",
            "cn_2026": "Recevoir un délai supplémentaire oblige à bêcher sérieusement ses défauts avec humilité plutôt que de gaspiller le temps accordé.",
        },
    ),
    ParableSpec(
        parable_id="great_banquet",
        sort_order=25,
        category_id="neighbor_justice",
        book_id=42,
        chapter=14,
        verse_start=15,
        verse_end=24,
        usfm_span="LUK 14:15-24",
        source_term="ἄνθρωπός τις ἐποίει δεῖπνον μέγα",
        title_fr="Le Grand Festin et les invités de la rue",
        title_es="La Gran Cena",
        title_el="Το Μέγα Δείπνον",
        title_en="The Parable of the Great Banquet",
        synoptic_parallels=((40, 22, "MAT 22:1-14"),),
        material_image_fr=(
            "Double invitation du Protocole antique (annonce préalable puis rappel quand le repas est prêt) : trois "
            "notables déclinent soudain à cause d'un champ acheté, de cinq paires de bœufs et d'un mariage ; l'hôte "
            "fait entrer pauvres, estropiés, aveugles et gens des chemins."
        ),
        audience_shock_fr=(
            "Ceux qui occupaient le sommet de la liste mondaine s'auto-excluent pour gérer leurs biens légitimes, "
            "tandis que les laissés-pour-compte des haies et ruelles remplissent la salle du banquet royal."
        ),
        invariant_kernel_fr=(
            "Les préoccupations matérielles légitimes deviennent des alibis mortels lorsqu'elles nous rendent "
            "indisponibles pour l'appel essentiel à la communion joyeuse ; la table s'ouvre alors aux exclus."
        ),
        key_metaphors=(
            ("Champ, bœufs, affaires privées", "Priorités légitimes transformées en excuses absolues", "Carrière, achats, surmenage et repli domestique fermant l'écoute"),
            ("Estropiés, boiteux, aveugles", "Exclus incapables de rendre l'invitation (v. 14)", "Marginalisés accueillis sans contrepartie ni réseau d'influence"),
            ("Places des haies et ruelles", "Extension au-delà des remparts de la ville", "Hospitalité ouverte hors des cercles sociaux établis"),
        ),
        readings_2026={
            "fr_2026": "Combien de rendez-vous humains essentiels manquons-nous sous le prétexte raisonnable de nos dossiers, investissements ou obligations familiales closes, laissant la joie partagée à ceux qui savent encore accueillir ?",
            "us_2026": "Legitimate assets and busy schedules politely excuse us out of the most meaningful feast—leaving the seats to outsiders hungry enough to say yes.",
            "cn_2026": "Se laisser absorber par ses affaires privées jusqu'à dédaigner l'invitation commune ferme le cercle, tandis que les plus humbles savent recevoir la grâce de la table partagée.",
        },
    ),
    ParableSpec(
        parable_id="lost_sheep",
        sort_order=26,
        category_id="mercy_grace",
        book_id=42,
        chapter=15,
        verse_start=3,
        verse_end=7,
        usfm_span="LUK 15:3-7",
        source_term="παραβολὴν (parabole de la brebis perdue)",
        title_fr="La Brebis perdue et les quatre-vingt-dix-neuf",
        title_es="La Oveja perdida",
        title_el="Το Απολωλός Πρόβατον",
        title_en="The Parable of the Lost Sheep",
        synoptic_parallels=((40, 18, "MAT 18:12-14"),),
        material_image_fr=(
            "Un berger responsable de cent têtes laisse les 99 en sécurité relative au désert (probablement avec des "
            "compagnons) pour chercher une seule brebis égarée jusqu'à la charger lui-même sur ses épaules en fêtant."
        ),
        audience_shock_fr=(
            "En logique statistique ou économique, perdre 1 % du troupeau ne justifie jamais de risquer le reste ni de "
            "dépenser plus en fête que ne vaut la bête ; ici, chaque être unique a une valeur infinie."
        ),
        invariant_kernel_fr=(
            "L'éthique véritable refuse d'accepter les « pertes acceptables » dès qu'il s'agit d'une personne vivante : "
            "la solidarité active va vers celle qui manque jusqu'au retour joyeux."
        ),
        key_metaphors=(
            ("99 vs 1 seule égarée", "Calcul statistique contre valeur irréductible d'un être", "Refus de considérer un élève, collègue ou citoyen isolé comme quantité négligeable"),
            ("Charger sur ses épaules", "Le berger porte lui-même celle qui n'a plus la force", "Aide concrète sans reproche moralisateur envers celui qui s'est égaré"),
            ("Joie partagée avec les voisins", "Réinsertion collective célébrée", "Retour dans la communauté accueilli comme une victoire commune"),
        ),
        readings_2026={
            "fr_2026": "Contre une gestion purement statistique du « taux de succès à 99 % », la justice humaine se mesure à l'attention obstinée envers l'unique personne laissée seule au bord du chemin.",
            "us_2026": "Algorithmic optimization writes off the 1% outlier; real care drops metrics to go find the single lost person and carry them home without shame.",
            "cn_2026": "Une harmonie collective qui abandonne un seul des siens reste inachevée ; aller relever celui qui s'est égaré réjouit tout le voisinage.",
        },
    ),
    ParableSpec(
        parable_id="lost_coin",
        sort_order=27,
        category_id="mercy_grace",
        book_id=42,
        chapter=15,
        verse_start=8,
        verse_end=10,
        usfm_span="LUK 15:8-10",
        source_term="ἢ τίς γυνὴ δραχμὰς ἔχουσα δέκα",
        title_fr="La Drachme perdue et la lampe allumée",
        title_es="La Moneda (Dracma) perdida",
        title_el="Η Απολεσθείσα Δραχμή",
        title_en="The Parable of the Lost Coin",
        synoptic_parallels=(),
        material_image_fr=(
            "Dans une maison galiléenne sombre de basalte sans fenêtres au sol de terre battue, une femme allume une "
            "lampe à huile et balaye avec soin pour retrouver l'unique drachme d'argent (~1 journée de vie) sur dix."
        ),
        audience_shock_fr=(
            "Juste après le berger masculin, Luc place une paysanne pauvre comme figure même de la recherche active et "
            "de la joie des anges, soulignant l'égale dignité des chercheurs de vie."
        ),
        invariant_kernel_fr=(
            "Retrouver ce qui est précieux mais tombé dans l'obscurité demande lumière, patience méthodique (balayer) "
            "et réjouissance communautaire lorsque le lien est restauré."
        ),
        key_metaphors=(
            ("Lampe dans une maison sombre", "Clarté volontaire dans la routine domestique", "Attention lucide portée aux détails oubliés d'une maison ou équipe"),
            ("Balayer avec soin (ἐπιμελῶς)", "Persévérance modeste jusque dans la poussière", "Travail concret et humble de réconciliation ou de soin"),
            ("Fête des voisines", "Célébration disproportionnée par rapport à une drachme", "Valeur inestimable de chaque personne retrouvée"),
        ),
        readings_2026={
            "fr_2026": "La persévérance quotidienne qui éclaire et cherche patiemment un lien abîmé ou une personne oubliée dans l'ombre vaut davantage que les grands discours abstraits.",
            "us_2026": "Turn on the lamp and sweep the dark corners of your own household—nothing valuable in human relationship is small enough to write off.",
            "cn_2026": "La vigilance patiente dans l'espace familial et quotidien retrouve ce qui semblait perdu et restaure la joie entre voisines.",
        },
    ),
    ParableSpec(
        parable_id="prodigal_son",
        sort_order=28,
        category_id="mercy_grace",
        book_id=42,
        chapter=15,
        verse_start=11,
        verse_end=32,
        usfm_span="LUK 15:11-32",
        source_term="ἄνθρωπός τις εἶχεν δύο υἱούς",
        title_fr="Le Fils prodigue, le Père miséricordieux et le Frère aîné",
        title_es="El Hijo pródigo y el Padre misericordioso",
        title_el="Ο Άσωτος Υιός και ο Εύσπλαγχνος Πατήρ",
        title_en="The Prodigal Son (Two Lost Sons)",
        synoptic_parallels=(),
        material_image_fr=(
            "Demander sa part d'héritage du vivant du père équivaut socialement à souhaiter sa mort ; déchu en "
            "pays étranger jusqu'à envier les caroubes des porcs (impurs), le cadet rentre pour être simple salarié."
        ),
        audience_shock_fr=(
            "Double subversion : d'abord un patriarche oriental qui trousse sa robe et court publiquement au-devant "
            "du fils déshonorant ; ensuite le drame laissé ouvert de l'aîné irréprochable qui refuse d'entrer à la fête."
        ),
        invariant_kernel_fr=(
            "On peut s'éloigner autant par la rébellion prodigue que par la fidélité morose et jalouse ; la grâce "
            "véritable restaure gratuitement la filiation et invite aussi le vertueux amer à aimer."
        ),
        key_metaphors=(
            ("Part d'héritage dissipée", "Liberté réduite à la consommation et l'errance", "Autonomie illusoire s'achevant dans l'isolement et la pénurie de sens"),
            ("Le père qui court (ἔδραμεν)", "Abandon du décorum honorifique pour accueillir", "Miséricorde prenant l'initiative avant la fin des excuses"),
            ("Robe, anneau, sandales, fête", "Rétablissement complet contre le statut d'esclave salarié", "Restauration de dignité sans probation humiliante"),
            ("Le frère aîné au-dehors", "Service irréprochable devenu ressentiment froid", "Moralisme jaloux qui oublie que tout bien reçu est déjà partagé"),
        ),
        readings_2026={
            "fr_2026": "Le récit pointe deux égarements très actuels : celui qui brûle ses repères dans la fuite en avant, et celui qui reste irréprochable mais aigri, incapable de se réjouir quand l'exclu s'en sort.",
            "us_2026": "Whether you wrecked your life through reckless rebellion or hardened your heart through resentful rule-keeping, grace runs out to restore belonging over transactional pride.",
            "cn_2026": "La véritable piété filiale et fraternelle ne consiste pas à exécuter les règles comme un esclave amer, mais à entrer dans la joie commune quand celui qui était perdu revient vivre en paix.",
        },
    ),
    ParableSpec(
        parable_id="shrewd_manager",
        sort_order=29,
        category_id="vigilance_stewardship",
        book_id=42,
        chapter=16,
        verse_start=1,
        verse_end=9,
        usfm_span="LUK 16:1-9",
        source_term="παραβολὴ τοῦ οἰκονόμου τῆς ἀδικίας",
        title_fr="L'Intendant avisé",
        title_es="El Mayordomo astuto",
        title_el="Ο Φρόνιμος Οικονόμος",
        title_en="The Parable of the Shrewd Manager",
        synoptic_parallels=(),
        material_image_fr=(
            "Avant de rendre ses registres après licenciement, un gérant diminue rapidement les reconnaissances de dette "
            "des fermiers (renonçant probablement à sa propre commission usuraire sur l'huile et le blé) pour s'assurer accueil."
        ),
        audience_shock_fr=(
            "Parabole dérangeante où le maître loue non la malhonnêteté de l'intendant, mais sa lucidité stratégique "
            "face à l'urgence d'une fin d'époque : « Les fils de ce monde sont plus avisés que les fils de la lumière. »"
        ),
        invariant_kernel_fr=(
            "Savoir employer sans naïveté les ressources financières provisoires avant qu'elles ne nous échappent "
            "pour bâtir des liens humains durables et solidaires."
        ),
        key_metaphors=(
            ("Réduction des dettes (100→50, 100→80)", "Sacrifice d'un profit personnel pour soulager autrui", "Utiliser argent et marges de manœuvre pour créer amitié et allègement réel"),
            ("Urgence avant le renvoi", "Lucidité sur la brièveté de toute fonction", "Prendre des décisions courageuses tant qu'on a encore autorité"),
            ("« Mammon d'iniquité » mis au service", "Argent transformé de maître en simple outil relationnel", "Investissement éthique créant des relations qui survivent aux crises"),
        ),
        readings_2026={
            "fr_2026": "À rebours des belles intentions naïves et immobiles, faire preuve d'intelligence pratique avec les moyens financiers présents pour alléger les dettes et créer de vraies solidarités avant qu'il ne soit tard.",
            "us_2026": "Stop being naive about money while pragmatic people act fast: leverage temporary financial influence today to create lasting human goodwill.",
            "cn_2026": "Prévoir avec lucidité la suite des événements et employer ses ressources passagères à alléger le fardeau d'autrui assure une demeure durable dans la confiance.",
        },
    ),
    ParableSpec(
        parable_id="rich_man_and_lazarus",
        sort_order=30,
        category_id="neighbor_justice",
        book_id=42,
        chapter=16,
        verse_start=19,
        verse_end=31,
        usfm_span="LUK 16:19-31",
        source_term="ἄνθρωπος δέ τις ἦν πλούσιος (Le Riche et Lazare)",
        title_fr="L'Homme riche et Lazare (le Seuil oublié)",
        title_es="El Rico y Lázaro",
        title_el="Ο Πλούσιος και ο Λάζαρος",
        title_en="The Rich Man and Lazarus",
        synoptic_parallels=(),
        material_image_fr=(
            "Pourpre impériale, fin lin et festins somptueux à l'intérieur ; juste devant le portail (πυλών), un mendiant "
            "nommé — Lazare, seul personnage nommé d'une parabole — couvert d'ulcères espère les miettes tombant de table."
        ),
        audience_shock_fr=(
            "Le riche n'a ni frappé ni expulsé Lazare : son péché tient à l'invisibilité quotidienne d'un seuil pourtant "
            "franchi chaque matin ; et même dans l'au-delà il traite encore Lazare en domestique à envoyer."
        ),
        invariant_kernel_fr=(
            "Le vrai abîme se creuse ici-bas chaque fois que l'abondance s'habitue à vivre juste derrière un portail "
            "sans jamais voir celui qui souffre à sa porte ; aucun miracle spectaculaire ne réveille qui refuse déjà d'écouter."
        ),
        key_metaphors=(
            ("Pourpre et festin quotidien", "Consommation opulente fermée sur elle-même", "Bulle de confort protégée par l'indifférence polie"),
            ("Le portail avec Lazare nommé", "Proximité physique et séparation sociale totale", "Inégalité côtoyée au quotidien dans nos villes sans rencontre vraie"),
            ("Le grand abîme fixé", "Fossé d'indifférence devenu infranchissable", "Conséquence tragique d'une cécité morale volontaire"),
        ),
        readings_2026={
            "fr_2026": "L'injustice n'a pas besoin de cruauté active : il lui suffit de passer chaque jour devant son portail sans jamais connaître le prénom ni le besoin de ceux qui dorment dehors ou vivent en grande détresse.",
            "us_2026": "You don't have to kick someone to fail morally—just normalize stepping over severe poverty right outside your gated daily life.",
            "cn_2026": "Quand l'opulence s'habitue à la misère étendue à sa propre porte sans éprouver de sollicitude, le fossé moral devient un gouffre impossible à combler par des signes tardifs.",
        },
    ),
    ParableSpec(
        parable_id="persistent_widow",
        sort_order=31,
        category_id="neighbor_justice",
        book_id=42,
        chapter=18,
        verse_start=1,
        verse_end=8,
        usfm_span="LUK 18:1-8",
        source_term="ἔλεγεν δὲ παραβολὴν (nécessité de prier sans se lasser)",
        title_fr="La Veuve importune et le Juge inique",
        title_es="La Viuda persistente y el Juez injusto",
        title_el="Η Χήρα και ο Κριτής της αδικίας",
        title_en="The Parable of the Persistent Widow",
        synoptic_parallels=(),
        material_image_fr=(
            "Dans une cité méditerranéenne où les juges recevaient volontiers pots-de-vin des notables, une veuve sans "
            "patron ni ressources revient chaque matin réclamer droit contre son adversaire auprès d'un juge cynique."
        ),
        audience_shock_fr=(
            "Le juge lui-même finit par céder pour qu'elle ne « vienne pas lui casser la tête » (ὑπωπιάζῃ — litt. "
            "mettre un œil au beurre noir !), illustrant la force civique et spirituelle de celle qui refuse de renoncer au droit."
        ),
        invariant_kernel_fr=(
            "La persévérance obstinée des sans-pouvoir finit par fissurer même les systèmes indifférents ; se lasser "
            "face à l'injustice est la vraie défaite."
        ),
        key_metaphors=(
            ("Juge sans crainte ni respect", "Pouvoir cynique insensible aux principes", "Bureaucratie froide ou institution bloquée"),
            ("La veuve isolée", "Vulnérabilité sans argent ni appui influent", "Citoyenne ou victime seule face à une machine administrative"),
            ("Revenir inlassablement", "Ténacité non-violente refusant le silence", "Endurance morale et juridique jusqu'à obtenir réparation"),
        ),
        readings_2026={
            "fr_2026": "Même face à des institutions lentes ou indifférentes, ne pas baisser les bras devant un déni de droit — tenir bon sans violence mais sans relâche.",
            "us_2026": "Quiet, relentless civic and spiritual persistence from someone with zero institutional leverage eventually forces even cynical gatekeepers to act.",
            "cn_2026": "La persévérance droite d'une personne sans appui ni richesse finit par faire céder la négligence de ceux qui exercent la charge publique.",
        },
    ),
    ParableSpec(
        parable_id="pharisee_and_tax_collector",
        sort_order=32,
        category_id="mercy_grace",
        book_id=42,
        chapter=18,
        verse_start=9,
        verse_end=14,
        usfm_span="LUK 18:9-14",
        source_term="πρός τινας τοὺς πεποιθότας ἐφ' ἑαυτοῖς",
        title_fr="Le Pharisien et le Publicain au Temple",
        title_es="El Fariseo y el Publicano",
        title_el="Ο Φαρισαίος και ο Τελώνης",
        title_en="The Pharisee and the Tax Collector",
        synoptic_parallels=(),
        material_image_fr=(
            "À l'heure de la prière au Temple de Jérusalem : un pharisien exemplaire prie debout en citant ses dîmes et "
            "jeûnes au-delà de la Loi ; loin derrière, un collaborateur fiscal romain n'ose lever les yeux et se frappe la poitrine."
        ),
        audience_shock_fr=(
            "Tous les chiffres moraux donnaient raison au pharisien ; pourtant c'est le publicain — avec sa seule prière "
            "de six mots (« Sois apaisé envers moi, pécheur ») — qui repart « justifié »."
        ),
        invariant_kernel_fr=(
            "Se comparer à autrui pour s'ériger en modèle détruit l'humilité véritable ; la vérité commence lorsqu'on "
            "cesse de se contempler soi-même pour reconnaître lucidement sa fragilité."
        ),
        key_metaphors=(
            ("« Je ne suis pas comme les autres »", "Prière transformée en auto-félicitation comparative", "Supériorité morale servant à rabaisser le voisin sur les réseaux"),
            ("Se tenir au loin, regard baissé", "Absence totale d'alibi devant la vérité", "Lucidité désarmée qui ouvre la porte à la guérison réelle"),
            ("Qui s'élève / qui s'abaisse", "Loi constante du renversement des postures", "L'orgueil ferme la croissance, l'humilité rend libre"),
        ),
        readings_2026={
            "fr_2026": "Faire de sa propre vertu ou de ses causes morales un podium pour mépriser « le reste des gens » ferme intérieurement ; l'humilité lucide remet debout beaucoup plus sûrement que l'autosatisfaction.",
            "us_2026": "Moral superiority disguises pride behind good habits; honest self-awareness without comparison is where real justification begins.",
            "cn_2026": "Célébrer sa propre vertu en méprisant autrui détruit le mérite même de la discipline ; reconnaître ses manquements avec droiture rétablit la paix.",
        },
    ),

    # =========================================================================
    # JOHANNINE PAROIMIA (2)
    # =========================================================================
    ParableSpec(
        parable_id="good_shepherd",
        sort_order=33,
        category_id="ot_mashal_johannine",
        book_id=43,
        chapter=10,
        verse_start=1,
        verse_end=16,
        usfm_span="JHN 10:1-16",
        source_term="παροιμία (paroimia — figure allégorique)",
        title_fr="Le Bon Berger et le Mercenaire",
        title_es="El Buen Pastor y el Asalariado",
        title_el="Ο Καλός Ποιμήν",
        title_en="The Good Shepherd and the Hireling",
        synoptic_parallels=((42, 15, "LUK 15:3-7"),),
        material_image_fr=(
            "Bergerie commune en pierre où plusieurs troupeaux passent la nuit sous la garde d'un portier : au matin "
            "chaque berger appelle ses propres brebis par leur nom ; le salarié de passage abandonne le troupeau dès qu'approche le loup."
        ),
        audience_shock_fr=(
            "Contraste implacable entre l'autorité légitime qui connaît personnellement et risque sa vie jusqu'au bout "
            "et le gestionnaire mercenaire (« ce ne sont pas ses brebis ») qui fuit à la première crise."
        ),
        invariant_kernel_fr=(
            "La véritable autorité protectrice se reconnaît à la fidélité personnelle dans le péril, non à l'usage "
            "opportuniste du troupeau quand tout va bien."
        ),
        key_metaphors=(
            ("Appeler par son nom", "Relation singulière opposée à la masse anonyme", "Leadership attentif à chaque individu plutôt qu'aux seuls chiffres"),
            ("Le mercenaire qui fuit le loup", "Gérant motivé uniquement par sa rétribution", "Responsable qui déserte la solidarité dès qu'apparaît un coût ou risque"),
            ("Donner sa vie librement", "Engagement volontaire jusqu'au bout (v. 18)", "Confiance durable fondée sur le dévouement gratuit"),
        ),
        readings_2026={
            "fr_2026": "En entreprise, en politique comme en amitié, la crise sépare instantanément ceux qui connaissent et portent les personnes de ceux qui gèrent tant que la conjoncture paie.",
            "us_2026": "Real leadership knows people by name and stays when the wolves show up; transactional hirelings vanish as soon as crisis hurts their upside.",
            "cn_2026": "Celui qui veille véritablement sur les personnes qui lui sont confiées les connaît individuellement et ne les abandonne pas quand surgit le danger.",
        },
    ),
    ParableSpec(
        parable_id="true_vine",
        sort_order=34,
        category_id="ot_mashal_johannine",
        book_id=43,
        chapter=15,
        verse_start=1,
        verse_end=8,
        usfm_span="JHN 15:1-8",
        source_term="παροιμία (allégorie du cep et des sarments)",
        title_fr="Le Cep et les Sarments",
        title_es="La Vid verdadera y los Pámpanos",
        title_el="Η Άμπελος η αληθινή και τα Κλήματα",
        title_en="The True Vine and the Branches",
        synoptic_parallels=((23, 5, "ISA 5:1-7"),),
        material_image_fr=(
            "Viticulture : un sarment détaché du cep ne sert même plus à fabriquer une cheville de bois mais se dessèche "
            "en bois mort bon à brûler ; même les sarments vivants doivent être émondés (καθαίρει) pour ne pas s'épuiser en feuillage."
        ),
        audience_shock_fr=(
            "La taille (émondage) éprouvée comme une perte par le sarment fertile est en réalité la condition d'un "
            "fruit plus dense : « Hors de moi vous ne pouvez rien faire. »"
        ),
        invariant_kernel_fr=(
            "Aucune action féconde et durable ne pousse en autonomie isolée : la vitalité dépend d'une communion "
            "continue à la source et d'une simplification élaguant l'inutile."
        ),
        key_metaphors=(
            ("Demeurer (μένειν) dans le cep", "Circulation continue de sève intérieure", "Ancrage profond dans une source de sens contre la dispersion"),
            ("Émondage (καθαίρειν)", "Coupure de rameaux parasites sur la branche féconde", "Renoncer à l'hyperactivité dispersée pour gagner en profondeur"),
            ("Bois sec détaché", "Apparence encore verte qui se fane vite", "Activisme coupé de toute vie intérieure durable"),
        ),
        readings_2026={
            "fr_2026": "L'épuisement moderne vient souvent de vouloir produire sans demeurer relié à rien ; accepter d'être « émondé » de ses distractions redonne un fruit authentique.",
            "us_2026": "Severed branches look productive for a week and then dry out; enduring impact requires deep rootedness and pruning away busy noise.",
            "cn_2026": "Sans lien vivant à la racine et sans élagage patient des désirs superflus, l'effort le plus agité demeure stérile.",
        },
    ),

    # =========================================================================
    # WORLD WISDOM & COMPARATIVE ALLEGORIES (5)
    # =========================================================================
    ParableSpec(
        parable_id="avot_workers_master",
        sort_order=35,
        category_id="world_analogues",
        book_id=201,
        chapter=2,
        verse_start=15,
        verse_end=16,
        usfm_span="AVOT 2:15-16",
        source_term="מָשָׁל (Mashal rabbinique — Rabbi Tarfon)",
        title_fr="Pirkei Avot : Le Jour est court et l'Œuvre immense",
        title_es="Pirkei Avot: El Día es corto y la Tarea inmensa",
        title_el="Περκέι Αβότ: Η Ημέρα βραχεία και το Έργον πολύ",
        title_en="Pirkei Avot: The Day Is Short and the Work Is Great",
        synoptic_parallels=((40, 20, "MAT 20:1-16"),),
        material_image_fr=(
            "Chantier agricole avant le crépuscule : journée brève, tâche gigantesque, ouvriers tentés de flâner, "
            "mais un Maître d'ouvrage fidèle garantit l'intégralité du salaire promis."
        ),
        audience_shock_fr=(
            "L'équilibre paradoxal de Rabbi Tarfon libère à la fois de la mégalomanie et de la démission : « Il ne "
            "t'incombe pas d'achever l'œuvre, mais tu n'es pas non plus libre de t'y soustraire. »"
        ),
        invariant_kernel_fr=(
            "L'ampleur des problèmes humains ne nous oblige pas à tout résoudre seuls, mais ne nous dispense pas non "
            "plus d'accomplir fidèlement notre part quotidienne."
        ),
        key_metaphors=(
            ("Le jour est court", "Finitude réelle du temps d'une vie humaine", "Urgence paisible face au temps limité sans procrastination"),
            ("Ne pas avoir à tout achever", "Acceptation saine de nos limites historiques", "Antidote au burn-out messianique : faire sa pierre sans vouloir tout porter"),
            ("Ni libre de s'y soustraire", "Devoir d'engagement personnel concret", "Refus du fatalisme cynique face aux maux du monde"),
        ),
        readings_2026={
            "fr_2026": "Devant l'ampleur des crises climatiques, sociales ou numériques qui écrasent le moral, la maxime de Tarfon guérit deux excès jumeaux : vouloir sauver la planète seul jusqu'à l'épuisement, ou tout abandonner par impuissance.",
            "us_2026": "You are not obligated to fix all of history single-handedly, neither are you free to shrug and drop out: pick up your daily piece faithfully.",
            "cn_2026": "Devant une œuvre immense et une vie courte, ni l'orgueil épuisant de tout achever seul ni la paresse qui renonce n'ont raison : chaque jour demande son pas juste.",
        },
    ),
    ParableSpec(
        parable_id="avot_vestibule_palace",
        sort_order=36,
        category_id="world_analogues",
        book_id=201,
        chapter=4,
        verse_start=16,
        verse_end=17,
        usfm_span="AVOT 4:16-17",
        source_term="מָשָׁל (Mashal du Vestibule — Rabbi Jacob)",
        title_fr="Pirkei Avot : Le Vestibule devant la Salle du banquet",
        title_es="Pirkei Avot: El Vestíbulo ante el Palacio",
        title_el="Περκέι Αβότ: Ο Προθάλαμος προ του Παλατίου",
        title_en="Pirkei Avot: The Vestibule Before the Banquet Hall",
        synoptic_parallels=((40, 25, "MAT 25:1-13"),),
        material_image_fr=(
            "Antichambre d'un palais où les invités ajustent leurs vêtements et préparent leur tenue avant que ne "
            "s'ouvrent les portes intérieures de la salle du festin."
        ),
        audience_shock_fr=(
            "Après avoir comparé l'ici-bas à un simple vestibule préparatoire, Rabbi Jacob renverse immédiatement la "
            "balance au v. 17 : une seule heure de retour moral et d'actes justes ici vaut plus que toute la vie à venir."
        ),
        invariant_kernel_fr=(
            "L'existence présente n'est ni une fin close ni un décor sans valeur : c'est l'unique atelier irremplaçable "
            "où la transformation morale concrète reste encore libre et possible."
        ),
        key_metaphors=(
            ("Le vestibule (פרוזדור)", "Lieu de passage et d'ajustement avant d'entrer", "La vie présente envisagée avec lucidité mais sans attachement crispé"),
            ("Une heure de repentir et d'actes", "Irremplaçable chance de transformation libre", "Valeur unique de chaque journée actuelle pour réparer et aimer"),
        ),
        readings_2026={
            "fr_2026": "Ni fuite hors du réel ni obsession de tout consommer avant de mourir : la seule richesse irremplaçable d'aujourd'hui est de pouvoir encore changer de cap et poser un acte juste.",
            "us_2026": "This life isn't a closed warehouse nor meaningless shadow—one real hour of moral courage and generosity right now outranks endless passive speculation.",
            "cn_2026": "Préparer sa conduite dès maintenant avec rectitude donne à une seule heure d'action bienveillante une valeur que rien ne remplace plus tard.",
        },
    ),
    ParableSpec(
        parable_id="plato_cave",
        sort_order=37,
        category_id="world_analogues",
        book_id=208,
        chapter=2,
        verse_start=2,
        verse_end=7,
        usfm_span="PREP 2:2-7",
        source_term="εἰκών / ἀλληγορία (Allégorie de la Caverne)",
        title_fr="Platon : L'Allégorie de la Caverne et le retour",
        title_es="Platón: La Alegoría de la Caverna",
        title_el="Πλάτων: Η Αλληγορία του Σπηλαίου",
        title_en="Plato: The Allegory of the Cave",
        synoptic_parallels=((42, 11, "LUK 11:34-36"),),
        material_image_fr=(
            "Captifs enchaînés depuis l'enfance face à une paroi où un feu souterrain projette les ombres de figurines "
            "manipulées derrière un muret, jusqu'à la montée douloureuse et éblouissante vers le soleil réel."
        ),
        audience_shock_fr=(
            "La liberté commence par une douleur d'éblouissement, et celui qui a contemplé le soleil a le devoir civique "
            "de « redescendre dans la caverne » servir les captifs au risque d'être moqué et incompris."
        ),
        invariant_kernel_fr=(
            "Nos habitudes collectives nous font souvent prendre des reflets fabriqués pour toute la réalité ; "
            "l'émancipation vraie exige de retourner tout le regard et de redescendre solidairement vers les autres."
        ),
        key_metaphors=(
            ("Ombres sur la paroi", "Copies projetées tenues pour réelles par consensus", "Flux algorithmiques, rumeurs et chambres d'écho médiatiques"),
            ("Douleur de se retourner", "Conversion intellectuelle (περιαγωγή) pénible au début", "Effort exigeant de sortir de ses biais de confirmation"),
            ("Redescendre parmi les prisonniers", "Devoir éthique de ne pas s'isoler dans son savoir", "Mettre sa lucidité au service de la cité sans mépris"),
        ),
        readings_2026={
            "fr_2026": "À l'ère des flux algorithmiques et des images fabriquées sur nos écrans, croire que nos ombres numériques sont le réel enferme dans la caverne ; se libérer oblige ensuite à revenir éclairer sans arrogance.",
            "us_2026": "Algorithmic feeds project endlessly convincing wall shadows; unplugging your neck hurts at first, and real wisdom always goes back down to serve people still trapped inside.",
            "cn_2026": "Se détourner des illusions collectives demande d'abord courage et patience, puis celui qui accède à la clarté revient humblement éclairer et servir ses concitoyens.",
        },
    ),
    ParableSpec(
        parable_id="tao_water",
        sort_order=38,
        category_id="world_analogues",
        book_id=212,
        chapter=2,
        verse_start=2,
        verse_end=5,
        usfm_span="TAOT 2:2-5",
        source_term="譬喻 (Pìyù — La bonté suprême semblable à l'eau)",
        title_fr="Tao Te King : La Parabole de l'Eau souveraine",
        title_es="Tao Te Ching: La Parábola del Agua",
        title_el="Τάο Τε Τσινγκ: Η Παραβολή του Ύδατος",
        title_en="Tao Te Ching: The Parable of Water",
        synoptic_parallels=((40, 5, "MAT 5:5"),),
        material_image_fr=(
            "L'eau vivifie les dix mille êtres sans rivaliser avec aucun d'eux, choisit spontanément les lieux bas "
            "que tous dédaignent, et par sa souplesse même finit par entamer la pierre la plus dure."
        ),
        audience_shock_fr=(
            "À l'encontre de toutes les éthiques viriles de conquête et d'ascension vers le haut, le plus fécond choisit "
            "le lieu le plus bas et vainc la rigidité dure par sa non-rivalité fluide."
        ),
        invariant_kernel_fr=(
            "La puissance durable ne réside pas dans la dureté autoritaire ni la compétition anxieuse pour la première "
            "place, mais dans la souplesse bienveillante qui irrigue sans écraser."
        ),
        key_metaphors=(
            ("Choisir les lieux bas", "Humilité spontanée hors compétition d'ego", "Servir là où personne ne cherche les projecteurs"),
            ("Ne pas rivaliser", "Fécondité sans guerre ni comparaison", "Coopération qui enrichit tout l'écosystème"),
            ("Le souple entame le dur", "Force patiente de l'eau sur la roche", "Douceur persévérante venant à bout des blocages rigides"),
        ),
        readings_2026={
            "fr_2026": "Contre l'épuisement de la compétition permanente et de la dureté verbale, irriguer sans écraser et tenir bon avec souplesse dissout à la longue les rigidités les plus tenaces.",
            "us_2026": "In an aggressive status race, water feeds everyone from the lowest valley without fighting—and quietly outlasts brittle rigidity.",
            "cn_2026": "Suivre l'exemple de l'eau (shàng shàn ruò shuǐ) : servir les dix mille êtres sans rivalité en habitant modestement les lieux bas, où la souplesse vient à bout de toute dureté.",
        },
    ),
    ParableSpec(
        parable_id="dhammapada_roof_cowherd",
        sort_order=39,
        category_id="world_analogues",
        book_id=214,
        chapter=1,
        verse_start=3,
        verse_end=4,
        usfm_span="DHAM 1:3-4",
        source_term="Opamma (Comparaisons bouddhiques du toit et du bouvier)",
        title_fr="Dhammapada : Le Toit mal couvert et le Bouvier",
        title_es="Dhammapada: El Techo mal cubierto y el Vaquero",
        title_el="Νταμαπάντα: Η Ασκεπής Στέγη και ο Βουκόλος",
        title_en="Dhammapada: The Ill-Thatched Roof and the Cowherd",
        synoptic_parallels=((40, 7, "MAT 7:24-27"),),
        material_image_fr=(
            "Deux comparaisons de village indien : la pluie de mousson traverse immédiatement un toit de chaume négligé "
            "; et un simple bouvier salarié compte chaque soir les troupeaux d'un propriétaire sans jamais goûter le lait."
        ),
        audience_shock_fr=(
            "Accumuler ou réciter de brillants textes sacrés sans les incarner revient à compter les vaches de "
            "quelqu'un d'autre : érudition vide sans transformation réelle de la convoitise ni de l'esprit."
        ),
        invariant_kernel_fr=(
            "La vigilance intérieure quotidienne protège le cœur contre l'envahissement des passions, et seule la mise "
            "en pratique concrète fait goûter le fruit réel d'une sagesse."
        ),
        key_metaphors=(
            ("Toit de chaume disjoint", "Négligence dans l'entretien attentif de l'esprit", "Attention dispersée laissant entrer anxiété et avidité"),
            ("Bouvier comptant les bêtes d'autrui", "Érudition verbale sans appropriation vécue", "Savoir citer mille textes sans pratiquer la moindre bienveillance"),
        ),
        readings_2026={
            "fr_2026": "Lire ou commenter brillamment des livres de sagesse ou d'éthique sans rien changer à sa vie quotidienne revient à compter les troupeaux d'autrui pendant que la pluie traverse son propre toit.",
            "us_2026": "Quoting wisdom threads online without practicing calm integrity leaves you counting someone else's cattle while rain pours straight through your own roof.",
            "cn_2026": "Veiller sur la discipline de son propre esprit protège comme un toit bien couvert ; répéter beaucoup de mots sans les mettre en acte laisse le cœur privé de paix.",
        },
    ),
)


PARABLES_BY_ID: dict[str, ParableSpec] = {p.parable_id: p for p in PARABLES}


def resolve_parable_reading_2026(spec: ParableSpec, profile_id: str) -> str:
    """Resolve an actualized 2026 reading for any supported profile ID cleanly."""
    pid = (profile_id or "fr_2026").strip() or "fr_2026"
    direct = spec.readings_2026.get(pid)
    if direct:
        return direct
    if pid == "neutral_2026":
        return spec.invariant_kernel_fr
    if pid == "es_latam_2026":
        base = spec.readings_2026.get("fr_2026") or spec.invariant_kernel_fr
        return (
            f"Horizonte Hispanoamérica 2026 — {spec.title_es} ({spec.usfm_span}) : "
            f"{spec.invariant_kernel_fr} En contextos comunitarios marcados por la desigualdad y la búsqueda de "
            f"dignidad cotidiana : {base}"
        )
    if pid == "el_med_2026":
        base = spec.readings_2026.get("fr_2026") or spec.invariant_kernel_fr
        return (
            f"Horizon Méditerranée 2026 — {spec.title_el} ({spec.usfm_span}) : "
            f"{spec.invariant_kernel_fr} Face à l'hospitalité, aux tensions mémorielles et à l'ancrage civique : {base}"
        )
    return spec.readings_2026.get("fr_2026") or spec.invariant_kernel_fr


def find_parables_in_chapter(
    book_id: int,
    chapter: int,
    *,
    include_parallels: bool = True,
) -> list[dict[str, object]]:
    """Return ordered parable hits appearing in ``(book_id, chapter)``."""
    primary: list[dict[str, object]] = []
    parallels: list[dict[str, object]] = []
    for p in PARABLES:
        if p.book_id == book_id and p.chapter == chapter:
            primary.append(
                {
                    "spec": p,
                    "is_parallel": False,
                    "matched_span": p.usfm_span,
                    "verse_start": p.verse_start,
                    "verse_end": p.verse_end,
                }
            )
            continue
        if include_parallels:
            for p_bid, p_ch, p_span in p.synoptic_parallels:
                if p_bid == book_id and p_ch == chapter:
                    v0, v1 = p.verse_start, p.verse_end
                    if ":" in p_span:
                        tail = p_span.split(":", 1)[1]
                        if "-" in tail:
                            a, b = tail.split("-", 1)
                            if a.isdigit() and b.isdigit():
                                v0, v1 = int(a), int(b)
                        elif tail.isdigit():
                            v0 = v1 = int(tail)
                    parallels.append(
                        {
                            "spec": p,
                            "is_parallel": True,
                            "matched_span": p_span,
                            "verse_start": v0,
                            "verse_end": v1,
                        }
                    )
                    break
    primary.sort(key=lambda item: (int(item["verse_start"]), item["spec"].sort_order))
    parallels.sort(key=lambda item: (int(item["verse_start"]), item["spec"].sort_order))
    return primary + parallels
