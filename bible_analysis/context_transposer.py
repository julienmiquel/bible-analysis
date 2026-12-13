"""Moteur déterministe de lecture actualisée 2026 (soustraction du contexte antique + projection contemporaine)."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Any

from bible_analysis.historical_data import MODERN_PROFILES_BY_ID


@dataclass(frozen=True)
class CulturalSchema:
    key: str
    label_fr: str
    ancient_role_fr: str
    pattern: re.Pattern[str]
    equivalents: dict[str, str]


def _pat(words: list[str]) -> re.Pattern[str]:
    joined = "|".join(words)
    return re.compile(rf"\b(?:{joined})\b", re.IGNORECASE | re.UNICODE)


CULTURAL_SCHEMAS: tuple[CulturalSchema, ...] = (
    CulturalSchema(
        "servant_labor",
        "Travail subordonné / Esclavage antique",
        "Statut juridique domestique ou agricole du serviteur/esclave dans la maisonnée antique",
        _pat([r"serviteurs?", r"servantes?", r"esclaves?", r"journaliers?", r"mercenaires?", r"maîtres?", r"servants?", r"slaves?"]),
        {
            "fr_2026": "collaborateur salarié, intérimaire ou stagiaire soumis au lien de subordination",
            "us_2026": "employé précaire, gig-worker ou subordonné sous contrat",
            "cn_2026": "salarié sous pression managériale (« 996 » / sous-traitant)",
            "es_latam_2026": "trabajador contratado o colaborador en situación vulnerable",
            "el_med_2026": "εργαζόμενος ou collaborateur dépendant d'une entreprise",
            "neutral_2026": "toute personne placée sous l'autorité économique ou hiérarchique d'une autre",
        },
    ),
    CulturalSchema(
        "sabbath_rest",
        "Sabbat / Repos sacré institué",
        "Arrêt rituel et social du travail hebdomadaire protégeant humains, subordonnés et animaux",
        _pat([r"sabbats?", r"repos", r"septième jour", r"sabbaths?"]),
        {
            "fr_2026": "droit effectif à la déconnexion, au repos hebdomadaire et à un temps non marchand",
            "us_2026": "déconnexion consciente loin du rythme « 24/7 hustle culture »",
            "cn_2026": "arrêt volontaire face à l'hyper-compétition (« neijuan ») pour retrouver la vie familiale",
            "es_latam_2026": "descanso semanal y tiempo comunitario libre de explotación",
            "el_med_2026": "temps gratuit de repos partagé avec la famille et la communauté",
            "neutral_2026": "limite posée à la productivité utilitaire pour préserver l'intégrité humaine",
        },
    ),
    CulturalSchema(
        "livestock_assets",
        "Cheptel agricole (bœuf, âne, brebis)",
        "Outil de production et capital vital d'une société agraire",
        _pat([r"bœufs?", r"boeu[fs]?", r"ânes?", r"ânesses?", r"brebis", r"troupeaux?", r"taureaux?", r"oxen", r"donkeys?", r"sheep"]),
        {
            "fr_2026": "outil de travail, véhicule professionnel ou patrimoine productif",
            "us_2026": "capital économique, équipement professionnel ou fonds de commerce",
            "cn_2026": "moyen de subsistance familiale ou actif numérique/professionnel",
            "es_latam_2026": "herramienta de trabajo o sustento patrimonial familiar",
            "el_med_2026": "bien matériel familial ou outil d'artisan",
            "neutral_2026": "bien matériel ou instrument de subsistance appartenant à autrui",
        },
    ),
    CulturalSchema(
        "stranger_sojourner",
        "Étranger résident / Samaritain",
        "Non-citoyen privé de clan protecteur ou membre d'une communauté historiquement rivale",
        _pat([r"étrangers?", r"samaritains?", r"strangers?", r"sojourners?", r"samaritans?"]),
        {
            "fr_2026": "personne exilée, demandeur d'asile ou concitoyen issu d'un autre milieu/territoire",
            "us_2026": "migrant, voisin d'une autre origine sociale ou adversaire partisan",
            "cn_2026": "travailleur migrant intérieur (« waidiren ») ou personne hors du cercle familier",
            "es_latam_2026": "persona migrante o alguien ajeno a tu propio círculo cultural",
            "el_med_2026": "personne réfugiée ou voyageur accueilli selon la philoxenia",
            "neutral_2026": "l'autre qui ne partage ni notre appartenance ni notre groupe d'intérêt",
        },
    ),
    CulturalSchema(
        "widow_orphan_poor",
        "Veuve, orphelin & indigent",
        "Catégories privées de représentation juridique dans les tribunaux de la cité antique",
        _pat([r"veuves?", r"orphelins?", r"pauvres?", r"indigents?", r"misérables?", r"affligés?", r"widows?", r"orphans?", r"poor"]),
        {
            "fr_2026": "personnes en grande précarité, sans réseau ni défense juridique face aux institutions",
            "us_2026": "personnes sans couverture sociale, endettées ou marginalisées du système économique",
            "cn_2026": "aînés isolés sans soutien familial ou foyers ruraux fragilisés",
            "es_latam_2026": "personas en exclusión económica y sin respaldo institucional",
            "el_med_2026": "familles vulnérables et personnes âgées isolées",
            "neutral_2026": "toute personne vulnérable dépourvue de pouvoir de réciprocité",
        },
    ),
    CulturalSchema(
        "idols_images",
        "Idoles & statues taillées",
        "Représentations cultuelles matérialisées supposées garantir sécurité, fertilité ou pouvoir",
        _pat([r"idoles?", r"images? taillées?", r"veaux? d'or", r"statues?", r"baals?", r"idols?", r"graven images?"]),
        {
            "fr_2026": "absolus de substitution (argent, statut social, idéologie, emprise numérique)",
            "us_2026": "idoles contemporaines de réussite matérielle, de pouvoir partisan ou de renommée",
            "cn_2026": "culte exclusif de la réussite statutaire, du rang social (« mianzi ») ou du gain",
            "es_latam_2026": "ídolos modernos del dinero, el poder o las apariencias",
            "el_med_2026": "faux absolus matériels ou idéologiques qui aliènent la liberté",
            "neutral_2026": "tout substitut matériel ou symbolique érigé en absolu",
        },
    ),
    CulturalSchema(
        "sacrifices_altar",
        "Sacrifices, holocaustes & autel",
        "Rite d'offrande animale destiné à expier ou honorer la divinité au Sanctuaire",
        _pat([r"sacrifices?", r"holocaustes?", r"offrandes?", r"autels?", r"victimes?", r"sacrifices?", r"burnt offerings?", r"altars?"]),
        {
            "fr_2026": "gestes rituels extérieurs ou dons ostentatoires (sans réforme réelle des actes)",
            "us_2026": "pratiques religieuses de façade, philanthropie d'image ou conformisme moral",
            "cn_2026": "formalisme rituel extérieur sans transformation éthique concrète",
            "es_latam_2026": "ritos religiosos exteriores desconectados de la justicia real",
            "el_med_2026": "formalités cultuelles séparées de la droiture envers autrui",
            "neutral_2026": "pratique extérieure codifiée censée remplacer la justice ou l'engagement intérieur",
        },
    ),
    CulturalSchema(
        "false_witness_city_gate",
        "Faux témoignage & jugement aux portes",
        "Déposition orale scellant le destin d'un accusé devant les anciens à la porte de la ville",
        _pat([r"faux témoignages?", r"témoins?", r"portes?", r"anciens?", r"jugements?", r"tribunaux?", r"false witness", r"gates?"]),
        {
            "fr_2026": "désinformation, diffamation en ligne, dénonciation calomnieuse ou procès d'opinion",
            "us_2026": "désinformation virale, attaque réputationnelle publique ou parjure civique",
            "cn_2026": "rumeur destructrice de réputation en ligne (« cyberharcèlement ») ou délation injuste",
            "es_latam_2026": "calumnia pública, desinformación o injusticia en redes y tribunales",
            "el_med_2026": "calomnie publique ou jugement injuste sur la place civique",
            "neutral_2026": "altération délibérée de la vérité portant préjudice à la dignité ou aux droits d'autrui",
        },
    ),
    CulturalSchema(
        "imperial_power_sword",
        "Rois, César, Pharaon & char/épée",
        "Appareil souverain, fiscal et militaire antique (Égypte, Assyrie, Babylone, Rome)",
        _pat([r"césar", r"pharaons?", r"rois?", r"princes?", r"empereurs?", r"épées?", r"chars?", r"glaives?", r"caesar", r"pharaoh", r"kings?", r"swords?"]),
        {
            "fr_2026": "pouvoir politique, appareil d'État, rapport de force institutionnel ou géopolitique",
            "us_2026": "puissance gouvernementale, levier exécutif ou rivalités géopolitiques",
            "cn_2026": "autorité institutionnelle publique, hiérarchie administrative ou puissance étatique",
            "es_latam_2026": "poder político estatal o fuerzas hegemónicas",
            "el_med_2026": "autorité politique et équilibre civique",
            "neutral_2026": "puissance souveraine ou contrainte politique dominante",
        },
    ),
    CulturalSchema(
        "egypt_babylon_exile",
        "Égypte (maison de servitude) / Babylone / Exil",
        "Expérience historique de l'asservissement impérial et du déracinement en terre étrangère",
        _pat([r"égypte", r"babylone", r"servitude", r"captivité", r"exil", r"egypt", r"babylon", r"bondage"]),
        {
            "fr_2026": "systèmes d'aliénation économiques, psychologiques ou dépendance collective",
            "us_2026": "structures d'aliénation, endettement contraignant ou déracinement",
            "cn_2026": "pression aliénante du système ou sensation de déracinement intérieur",
            "es_latam_2026": "estructuras de opresión o experiencia del desarraigo",
            "el_med_2026": "épreuve historique d'asservissement et exil",
            "neutral_2026": "toute condition d'oppression ou d'aliénation dont la conscience doit être libérée",
        },
    ),
    CulturalSchema(
        "roman_mile_garment",
        "Mille romain / Tunique & manteau",
        "Réquisition militaire romaine (angaria d'un mille) et vêtement de nuit du journalier",
        _pat([r"tunique", r"manteau", r"mille", r"joue", r"coat", r"cloak", r"mile", r"cheek"]),
        {
            "fr_2026": "réponse créative et non-violente à une exigence injuste, sans céder à l'engrenage de la vengeance",
            "us_2026": "désamorçage non-violent d'une contrainte ou provocation hostile, gardant l'initiative morale",
            "cn_2026": "maîtrise digne et pacifique face à une pression injuste, désarmant le conflit",
            "es_latam_2026": "respuesta generosa y no violenta que desarma la imposición",
            "el_med_2026": "dignité pacifique refusant l'escalade de l'humiliation",
            "neutral_2026": "réponse pacifique libre qui brise la symétrie de la contrainte et de la vengeance",
        },
    ),
    CulturalSchema(
        "shepherd_flock",
        "Berger & pâturages",
        "Guide veillant de nuit et de jour sur la survie d'un troupeau en zone aride",
        _pat([r"bergers?", r"pasteurs?", r"pâturages?", r"houlette", r"bâton", r"shepherds?", r"pastures?"]),
        {
            "fr_2026": "responsable attentif, soignant ou accompagnateur protecteur dans les périodes d'incertitude",
            "us_2026": "guide fiable et protecteur qui veille sur chaque personne au milieu des crises",
            "cn_2026": "guide bienveillant et stable offrant repères et sérénité dans l'incertitude",
            "es_latam_2026": "guía cercano que cuida y protege en medio de la incertidumbre",
            "el_med_2026": "protecteur vigilant guidant en terrain escarpé",
            "neutral_2026": "présence guidante et protectrice assurant orientation et sécurité",
        },
    ),
    CulturalSchema(
        "coins_debt_wage",
        "Denier / Usure / Salaire retenu",
        "Monnaie journalière, dette agraire à taux écrasant ou retenue salariale antique",
        _pat([r"deniers?", r"talents?", r"usure", r"salaires?", r"riches?", r"trésors?", r"mammon", r"wealth", r"wages?"]),
        {
            "fr_2026": "rémunération juste, transparence financière, refus de la spéculation prédatrice",
            "us_2026": "éthique salariale, crédit équitable, indépendance vis-à-vis du culte de l'argent",
            "cn_2026": "équité économique, salaire versé sans délai, sobriété face à l'accumulation",
            "es_latam_2026": "salario justo, ética financiera y libertad frente a la codicia",
            "el_med_2026": "rémunération loyale et sobriété économique",
            "neutral_2026": "juste usage des ressources matérielles subordonné à la dignité humaine",
        },
    ),
    CulturalSchema(
        "honor_parents_house",
        "Père, mère & maison",
        "Solidarité intergénérationnelle assurant la survie et la transmission dans la famille élargie",
        _pat([r"pères?", r"mères?", r"parents?", r"fils", r"enfants?", r"frères?", r"prochain", r"fathers?", r"mothers?", r"neighbors?"]),
        {
            "fr_2026": "respect actif des aînés (lutte contre l'isolement des seniors) et responsabilité envers nos proches",
            "us_2026": "soutien concret aux parents vieillissants et engagement loyal dans la communauté proche",
            "cn_2026": "piété filiale renouvelée (soin concret des parents et équilibre respectueux entre générations)",
            "es_latam_2026": "cuidado activo de los mayores y solidaridad fraterna cotidiana",
            "el_med_2026": "solidarité intergénérationnelle vivante envers les aînés et le prochain",
            "neutral_2026": "reconnaissance et responsabilité concrète envers ceux qui nous ont précédés et nous entourent",
        },
    ),
    CulturalSchema(
        "covenant_law",
        "Loi, alliance & commandements",
        "Charte relationnelle fondatrice structurant le vivre-ensemble éthique d'un peuple",
        _pat([r"alliances?", r"commandements?", r"lois?", r"préceptes?", r"statuts?", r"ordonnances?", r"covenants?", r"commandments?", r"laws?"]),
        {
            "fr_2026": "pacte éthique fondateur et principes directeurs garants du bien commun",
            "us_2026": "charte morale fondatrice protégeant les libertés et la responsabilité mutuelle",
            "cn_2026": "règle de justesse intérieure reliant rectitude personnelle et harmonie collective",
            "es_latam_2026": "pacto ético fundador al servicio de la dignidad común",
            "el_med_2026": "alliance morale fondant l'équilibre de la cité",
            "neutral_2026": "engagement normatif universel garantissant la justice et la relation droite",
        },
    ),
    CulturalSchema(
        "logos_speech_truth",
        "Parole, Logos & vérité",
        "Verbe créateur, rationalité structurante ou parole engageant l'intégrité morale",
        _pat([r"paroles?", r"verbes?", r"vérités?", r"langues?", r"serments?", r"logos", r"words?", r"truths?", r"tongues?"]),
        {
            "fr_2026": "parole fiable et responsable à l'ère de la post-vérité, du bruit médiatique et des IA génératives",
            "us_2026": "intégrité de la parole publique et privée au milieu de la polarisation numérique",
            "cn_2026": "parole pondérée, sincère et constructive préservant la confiance collective",
            "es_latam_2026": "palabra veraz, coherente y constructora de confianza",
            "el_med_2026": "Logos véridique fondant le dialogue humain",
            "neutral_2026": "langage accordé à la réalité et au respect de l'autre",
        },
    ),
    CulturalSchema(
        "agronomy_seed_vineyard",
        "Semence, moisson, vigne, levain & ivraie",
        "Métaphores agraires et artisanales de croissance patiente, fécondité ou maturation cachée",
        _pat([r"semences?", r"semeurs?", r"graines?", r"sénevé", r"ivraies?", r"moissons?", r"vignes?", r"vignerons?", r"sarments?", r"figuiers?", r"levains?", r"sowers?", r"mustard", r"weeds?", r"tares?", r"vineyards?", r"branches?", r"leaven"]),
        {
            "fr_2026": "dynamiques discrètes à long terme (éducation, soin patient, transition intérieure) qui transforment un milieu de l'intérieur sans tapage médiatique",
            "us_2026": "compounding quiet habits, patient community-building, and organic integrity resisting instant-gratification metrics",
            "cn_2026": "maturation patiente et fidélité quotidienne respectant l'ordre naturel (shùnrán) plutôt que l'agitation hâtive",
            "es_latam_2026": "procesos pacientes que transforman lo cotidiano desde abajo con perseverancia",
            "el_med_2026": "patient enracinement spirituel portant fruit en sa saison",
            "neutral_2026": "croissance progressive et féconde demandant temps, soin et accueil",
        },
    ),
    CulturalSchema(
        "banquet_lamp_pearl",
        "Festin de noces, lampes à huile, perle & trésor caché",
        "Images d'hospitalité festive, préparation nocturne ou découverte d'une priorité vitale",
        _pat([r"festins?", r"noces?", r"banquets?", r"convives?", r"lampes?", r"huiles?", r"vierges?", r"perles?", r"trésors?", r"feasts?", r"weddings?", r"banquets?", r"lamps?", r"pearls?", r"treasures?"]),
        {
            "fr_2026": "disponibilité à la joie partagée, tri lucide des priorités et réserves de vie intérieure pour traverser les crises",
            "us_2026": "ruthless clarity about what truly matters plus inner preparedness you cannot outsource at midnight",
            "cn_2026": "vigilance prévoyante dans la conduite ordinaire et accueil sincère du lien humain",
            "es_latam_2026": "hospitalidad abierta sin acepción de rango y discernimiento del verdadero tesoro",
            "el_med_2026": "table commune partagée et veille intérieure attentive",
            "neutral_2026": "discernement de l'essentiel, hospitalité et vigilance préparée",
        },
    ),
)


# Transpositions verset-à-verset dédiées aux chapitres clés les plus consultés
CURATED_2026_PASSAGES: dict[str, dict[str, dict[str, str]]] = {
    "EXO 20:2": {
        "invariant": "Toute norme éthique découle d'une libération préalable : l'être humain n'est pas défini par son asservissement, mais par sa dignité reconnue.",
        "fr_2026": "Avant toute règle ou contrainte légale, rappelle-toi que ta valeur humaine ne se réduit jamais à tes dettes, ton statut social ou ton rendement : l'éthique naît d'une liberté reçue.",
        "us_2026": "Before any moral demand, remember that your identity is rooted in liberation from dehumanizing pressure—never reduce yourself or others to pure economic output.",
        "cn_2026": "En 2026, même dans un environnement ultra-compétitif, souviens-toi que ton existence ne se réduit ni à un classement scolaire ou professionnel ni à une pression aliénante : la dignité précède le devoir.",
    },
    "EXO 20:8": {
        "invariant": "Instituer un temps hebdomadaire soustrait au rendement utilitaire afin que chacun, même le plus subordonné, retrouve la gratuité d'exister.",
        "fr_2026": "Sanctuarise chaque semaine un vrai temps de déconnexion et de gratuité : ni toi, ni tes collègues, ni aucun prestataire sous contrat ne doivent vivre en disponibilité permanente.",
        "us_2026": "Guard one day a week completely free from emails, side hustles, and productivity metrics—ensuring rest for yourself, your employees, and every worker around you.",
        "cn_2026": "Prends un temps hebdomadaire non négociable hors du rythme « 996 » et des écrans pour restaurer ta paix intérieure, ta famille et ceux qui travaillent avec toi.",
    },
    "EXO 20:12": {
        "invariant": "Assurer la reconnaissance, le soutien matériel et la dignité des générations qui nous ont portés.",
        "fr_2026": "Honore concrètement tes parents et les aînés : refuse la relégation ou l'isolement des personnes âgées, même lorsque la vie professionnelle pousse à tout accélérer.",
        "us_2026": "Care actively for aging parents and elders—building genuine presence and support rather than outsourcing family bonds to busyness.",
        "cn_2026": "Pratique en 2026 une piété filiale sincère et apaisée : soutiens concrètement tes parents âgés dans la durée, en unissant affection réelle et respect mutuel.",
    },
    "EXO 20:16": {
        "invariant": "Ne jamais détruire la vie sociale ou morale d'autrui par une parole mensongère ou calomnieuse.",
        "fr_2026": "Ne participe ni aux rumeurs virales, ni aux jugements expéditifs sur les réseaux sociaux, ni aux biais de réputation au travail : protège la vérité des faits envers ton prochain.",
        "us_2026": "Refuse viral slander, algorithmic outrage, and dishonest framing against your neighbor—speak only what stands up to truth and fairness.",
        "cn_2026": "Ne porte pas atteinte à autrui par des rumeurs numériques, du harcèlement de réputation ou des propos détournés : garde une parole juste et vérifiée.",
    },
    "MAT 5:3": {
        "invariant": "Celui qui reconnaît sa propre vulnérabilité sans suffisance s'ouvre à une plénitude que l'autosuffisance ignore.",
        "fr_2026": "Heureux ceux qui n'essaient pas de cacher leurs fragilités derrière une image parfaite : la justesse d'âme commence dans la lucidité sans masque.",
        "us_2026": "Blessed are those who drop the armor of self-made perfection and acknowledge their need—true wholeness belongs to the humble, not the boastful.",
        "cn_2026": "Heureux ceux qui acceptent leurs limites sans se comparer sans fin aux réussites affichées : en eux réside une paix que la compétition ne peut offrir.",
    },
    "MAT 5:39": {
        "invariant": "Répondre à l'offense par une dignité lucide qui brise le cycle automatique de la vengeance.",
        "fr_2026": "Face à une provocation ou une humiliation publique, refuse d'alimenter l'escalade symétrique : garde ta dignité sans renvoyer coup pour coup.",
        "us_2026": "When provoked or publicly attacked, refuse to mirror the aggression—break the cycle of retaliation through calm moral agency.",
        "cn_2026": "Face à une provocation ou une perte de face injuste, ne réponds pas par la représaille émotionnelle : ta maîtrise sereine désarme l'engrenage.",
    },
    "MAT 5:44": {
        "invariant": "Étendre la bienveillance active au-delà de notre cercle d'affinité jusqu'à ceux qui nous sont hostiles.",
        "fr_2026": "Ne limite pas ton empathie à ceux qui partagent tes idées politiques, culturelles ou sociales : souhaite le bien et reste juste même envers ceux qui te considèrent comme un adversaire.",
        "us_2026": "Refuse tribal dehumanization: wish well and act fairly even toward political opponents, hostile critics, and those outside your camp.",
        "cn_2026": "Élargis ta bienveillance au-delà de ton cercle proche (« guanxi ») : demeure juste et apaisé même envers ceux qui te jugent ou entrent en rivalité avec toi.",
    },
    "JHN 1:1": {
        "invariant": "À l'origine de toute réalité réside un Sens intelligible et relationnel (Logos), et non le chaos aveugle.",
        "fr_2026": "À l'ère des flots automatisés d'information et de bruit, ce prologue affirme que la Parole vraie (Logos) est fondatrice de sens, de relation et de lumière.",
        "us_2026": "Amid endless algorithmic noise and artificial text, reality is anchored in a living Word (Logos)—truthful meaning inseparable from love and light.",
        "cn_2026": "Là où la tradition du Tao pressentait l'ordre profond de l'univers, ce texte nomme le Logos créateur : une Parole vivante qui donne cohérence, clarté et relation.",
    },
    "LUK 10:33": {
        "invariant": "La proximité humaine ne dépend ni de l'origine ni de l'appartenance religieuse, mais du secours concret porté à celui qui souffre.",
        "fr_2026": "Ton véritable prochain n'est pas défini par la nationalité ou l'étiquette d'origine : il est celui que tu décides de secourir concrètement sur ton chemin quotidien sans détourner le regard.",
        "us_2026": "Neighborliness crosses every cultural and partisan divide: it is shown not by passing commentary, but by costly practical care for the person in front of you.",
        "cn_2026": "La solidarité authentique dépasse les frontières géographiques ou sociales : elle se prouve par l'aide concrète apportée à l'inconnu blessé au bord de la route.",
    },
    "TOL4 1:1": {
        "invariant": "Utiliser le langage avec droiture pour bâtir la vérité et non la peur ou la division.",
        "fr_2026": "Que ta parole sur les réseaux comme au quotidien reste fiable, lucide et exempte de médisance : un esprit libéré commence par une langue qui ne blesse pas.",
        "us_2026": "Keep your words free from toxic cynicism, online outrage, and self-judgment—speak truth cleanly in direction of trust.",
        "cn_2026": "Parle avec sincérité et retenue bienveillante, en préservant la confiance sans nourrir ni rumeur ni auto-dénigrement.",
    },
    "2SA 12:7": {
        "invariant": "Le miroir narratif perce les défenses de l'orgueil : voir sa propre injustice au lieu de ne juger que celle des autres.",
        "fr_2026": "Quand l'indignation contre les puissants ou les voisins retombe soudain sur nos propres actes : le courage commence à l'instant où l'on accepte le « Tu es cet homme-là ! ».",
        "us_2026": "Moral outrage at someone else's abuse instantly becomes personal accountability when truth drops the mirror: 'You are that person.'",
        "cn_2026": "Reconnaître lucide sa propre faute à travers le miroir du conseil juste évite que l'orgueil du pouvoir ne ruine l'harmonie.",
    },
    "MAT 7:24": {
        "invariant": "Passer de l'écoute ou du discours inspirant à l'acte concret forge des fondations résistantes aux crises.",
        "fr_2026": "Ne confonds pas liker ou applaudir une belle morale et la mettre réellement en pratique au quotidien : seule l'éthique vécue résiste quand la crise secoue la maison.",
        "us_2026": "Listening to inspiring talks isn't building bedrock—only acting on truth puts real foundation under your feet before a crisis hits.",
        "cn_2026": "Mettre sincèrement en pratique ce que l'on a entendu bâtit une demeure solide capable de résister aux intempéries de l'existence.",
    },
    "MAT 13:23": {
        "invariant": "La même vérité produit une fécondité multipliée dès qu'elle rencontre une attention disponible et persévérante.",
        "fr_2026": "Au milieu du vacarme permanent, libérer un sol attentif pour écouter et mettre en œuvre transforme un simple mot juste en impact concret au centuple.",
        "us_2026": "Protect deep, unhurried attention from burnout and distraction—the same seed yields thirty, sixty, even a hundredfold when the ground is clear.",
        "cn_2026": "Un cœur apaisé qui accueille et comprend l'enseignement porte naturellement des fruits multiples au fil des saisons.",
    },
    "MAT 18:33": {
        "invariant": "Celui qui a bénéficié d'une remise gratuite ne peut légitimement exiger une dureté implacable envers ses pairs.",
        "fr_2026": "Rappelle-toi combien d'erreurs on t'a déjà pardonnées gratuitement avant d'étrangler un collègue ou un proche pour une maladresse mineure.",
        "us_2026": "Remember how much grace got you this far before holding someone else hostage over a petty resentment.",
        "cn_2026": "Après avoir reçu une grande indulgence, exercer à son tour la bienveillance envers son compagnon préserve l'équité humaine.",
    },
    "MAT 20:15": {
        "invariant": "La générosité accordée à autrui n'enlève rien à ce qui nous est dû ; l'envie devant le bien d'un autre révèle l'étroitesse du cœur.",
        "fr_2026": "Pourquoi s'indigner qu'un arrivant tardif ou un précaire reçoive autant d'attention et de dignité si ton propre dû reste pleinement honoré ?",
        "us_2026": "Why begrudge someone else's unexpected second chance when nothing promised to you has been taken away?",
        "cn_2026": "L'envie devant la bonté accordée au prochain blesse la paix commune ; la juste générosité soutient chacun à sa mesure.",
    },
    "MAT 25:40": {
        "invariant": "Le geste gratuit posé envers la vulnérabilité anonyme engage directement notre rapport au sacré.",
        "fr_2026": "Ce n'est pas l'étiquette morale affichée mais l'aide discrète portée au précaire, à l'étranger, au malade ou au prisonnier qui révèle ce que vaut notre humanité.",
        "us_2026": "Real faith and ethics show up in unglamorous care for the hungry, estranged, sick, and incarcerated when no cameras are rolling.",
        "cn_2026": "Secourir concrètement le plus modeste dans sa faim ou sa détresse manifeste la plus haute droiture humaine (rén).",
    },
    "LUK 15:7": {
        "invariant": "La valeur irréductible d'un seul être retrouvé dépasse la comptabilité froide des quatre-vingt-dix-neuf restés en sûreté.",
        "fr_2026": "Refuser la logique purement statistique du '99 % satisfaisant' : retrouver et relever l'unique personne isolée ou décrochée mérite toute notre attention.",
        "us_2026": "Algorithms settle for 99% retention; genuine love leaves the safe metrics to bring home the single isolated person.",
        "cn_2026": "Ne laisser personne au bord du chemin et célébrer sincèrement celui qui revient vers la droiture renouvelle la joie commune.",
    },
    "LUK 15:20": {
        "invariant": "La miséricorde authentique devance l'humiliation du retour par un accueil gratuit et immédiat.",
        "fr_2026": "Avant même les grands discours d'excuse, courir à la rencontre de celui qui revient brisé lui rend sa dignité et désamorce la honte.",
        "us_2026": "Reconciliation drops pride and runs out to meet the returning stranger halfway before humiliation finishes setting in.",
        "cn_2026": "L'affection paternelle qui s'avance avec compassion devant le repentir restaure la famille sans rancune ni humiliation.",
    },
    "LUK 18:14": {
        "invariant": "La lucidité modeste ouvre la porte au relèvement intérieur, tandis que la vertu comparative enferme dans l'orgueil.",
        "fr_2026": "Cesser de se comparer pour se glorifier sur les réseaux comme dans la vie : la paix intérieure commence avec une sincérité désarmée.",
        "us_2026": "Humble self-honesty beats performative righteousness every single time—pride isolates while humility frees.",
        "cn_2026": "Celui qui s'élève en méprisant autrui se diminue ; la modestie sincère qui reconnaît ses failles retrouve dignité et harmonie.",
    },
}


def _strip_fold(txt: str) -> str:
    nfd = unicodedata.normalize("NFD", txt.lower())
    return "".join(c for c in nfd if unicodedata.category(c) != "Mn")


def transpose_verse_to_2026(
    usfm_ref: str,
    texts: dict[str, str],
    hist_ctx: dict[str, Any] | None,
    profile_id: str,
    ctx_load_pct: float = 0.0,
    resonance_2026_pct: float = 0.0,
) -> dict[str, Any]:
    """Produit une lecture actualisée 2026 déterministe sans modifier le texte source."""
    prof = MODERN_PROFILES_BY_ID.get(profile_id)
    if prof is None:
        prof = MODERN_PROFILES_BY_ID["fr_2026"]
        profile_id = "fr_2026"

    src_text = texts.get("fr") or texts.get("en") or next(iter(texts.values()), "")
    detected_markers: list[dict[str, Any]] = []
    used_spans: list[tuple[int, int]] = []

    for sch in CULTURAL_SCHEMAS:
        for m in sch.pattern.finditer(src_text):
            s_pos, e_pos = m.span()
            if any(not (e_pos <= us or s_pos >= ue) for us, ue in used_spans):
                continue
            used_spans.append((s_pos, e_pos))
            eq = sch.equivalents.get(profile_id) or sch.equivalents["neutral_2026"]
            detected_markers.append({
                "schema_key": sch.key,
                "label_fr": sch.label_fr,
                "matched_text": m.group(0),
                "start_pos": s_pos,
                "end_pos": e_pos,
                "ancient_role_fr": sch.ancient_role_fr,
                "modern_equivalent": eq,
            })
            if len(detected_markers) >= 4:
                break
        if len(detected_markers) >= 4:
            break

    curated = CURATED_2026_PASSAGES.get(usfm_ref.upper())
    era_lbl = (hist_ctx or {}).get("era_label_fr") or "contexte antique"
    place_lbl = (hist_ctx or {}).get("place_label_fr") or "Méditerranée / Orient ancien"

    if curated:
        invariant_fr = curated.get("invariant") or src_text
        actualized = curated.get(profile_id)
        if not actualized:
            if profile_id == "neutral_2026":
                actualized = invariant_fr
            else:
                # Adapte la fiche curée ou prolonge vers le profil linguistique 2026 ciblé
                base_fr = curated.get("fr_2026") or invariant_fr
                actualized = f"[{prof.flag_emoji} {prof.label_fr}] {base_fr}"
    else:
        if detected_markers:
            # Transposition compositionnelle claire : isole les marqueurs antiques détectés puis projette en 2026
            adapted = src_text
            # Remplacement prudent de droite à gauche pour garder les indices intacts
            for mk in sorted(detected_markers, key=lambda x: x["start_pos"], reverse=True):
                s_p, e_p = mk["start_pos"], mk["end_pos"]
                adapted = f"{adapted[:s_p]}« {mk['modern_equivalent']} »{adapted[e_p:]}"
            if profile_id == "neutral_2026":
                invariant_fr = f"En retirant le décor de {era_lbl} ({place_lbl}), l'énoncé devient : {adapted}"
                actualized = adapted
            else:
                invariant_fr = (
                    f"Noyau invariant (hors décor {era_lbl}) : "
                    + ", ".join(f"{m['matched_text']} → principe transposable" for m in detected_markers)
                    + "."
                )
                actualized = f"[{prof.flag_emoji} Horizon {prof.label_fr}] {adapted}"
        else:
            # Passage à faible charge matérielle antique (déjà largement universel)
            if profile_id == "neutral_2026":
                invariant_fr = f"Charge contextuelle antique modérée ({round(ctx_load_pct)} %) : le principe est déjà formulé de façon directement transposable."
                actualized = src_text
            else:
                invariant_fr = f"Faible dépendance au décor de {place_lbl} ({round(ctx_load_pct)} %) : principe universel."
                actualized = (
                    f"[{prof.flag_emoji} Lecture {prof.label_fr}] {src_text} "
                    f"→ Enjeux 2026 activés : {prof.key_tensions_fr.split(',')[0].strip()}."
                )

    return {
        "profile_id": profile_id,
        "profile_label_fr": prof.label_fr,
        "flag_emoji": prof.flag_emoji,
        "ctx_load_pct": round(ctx_load_pct, 1),
        "resonance_2026_pct": round(resonance_2026_pct, 1),
        "source_era_fr": era_lbl,
        "source_place_fr": place_lbl,
        "detected_markers": detected_markers,
        "invariant_principle_fr": invariant_fr,
        "actualized_text_fr": actualized,
    }
