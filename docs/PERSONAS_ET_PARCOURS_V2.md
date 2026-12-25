# Bible Analysis v2 — Architecture de Navigation, Personas & User Journeys

Ce document formalise la refonte complète de l'expérience de navigation de **Bible Analysis v2**, tout en conservant intacte l'instance `v1` figée sur le tag Git [`v1`](https://github.com/julienmiquel/bible-analysis/releases/tag/v1).

| Version | Service Cloud Run (`us-central1`) | URL publique | État |
|---|---|---|---|
| **v1** *(figée)* | `bible-analysis` (`bible-analysis-00006-fzs`) | https://bible-analysis-lj6pnv7fna-uc.a.run.app | Inchangée |
| **v2** *(refonte)* | `bible-analysis-v2` (`bible-analysis-v2-00001-vrk`) | https://bible-analysis-v2-lj6pnv7fna-uc.a.run.app | Active |

---

## 1. Bilan de la navigation `v1` → Architecture cognitive `v2`

| Limite constatée en `v1` | Réponse architecturale `v2` |
|---|---|
| En-tête dense (~230 px) mêlant filtres permanents, langues, onglets et recherche | **Topbar épurée (58 px)** avec palette universelle **`⌘K` / `Ctrl+K`**, posture active et tiroir **Périmètre & Langues** escamotable |
| 6 onglets à plat sans hiérarchie ni point d'entrée selon le profil | **Rail latéral gauche rétractable en 4 pôles cognitifs** (*Boussole*, *Lire & Méditer*, *Explorer & Relier*, *Comparer & Auditer*) + **Hub d'accueil `🧭 Parcours & Personas`** |
| Pas de parcours guidé reliant paraboles, lecteur, contexte, graphe 2D et 3D | **6 Personas × 3 User Journeys = 18 parcours interactifs** pilotés par un **stepper persistant (`#activeJourneyBar`)** |
| 6 petits onglets serrés en bas d'écran mobile (`<= 860px`) | **Barre mobile 5 pôles** (*Parcours*, *Lire*, *Explorer*, *Comparer*, *Sources*) avec sous-commutateur contextuel `#v2SubpoleSwitch` |
| Filtres actifs peu visibles une fois le tiroir fermé | **Barre de contexte `#v2ContextBar`** affichant les filtres actifs sous forme de puces supprimables en 1 clic (`×`) |

```mermaid
flowchart LR
  A["Topbar v2 (58 px) + ⌘K + Posture + Périmètre"] --> B["Boussole: Parcours & Personas (6 × 3)"]
  A --> C["Lire & Méditer: Lecteur + 39 Paraboles"]
  A --> D["Explorer & Relier: Graphe 2D + 3D UMAP + Fresque"]
  A --> E["Comparer & Auditer: Labo Hors-Contexte + LangExtract + MT-TR-66"]
  B -->|"User Journey guidé"| F["Stepper persistant #activeJourneyBar"]
  F --> C
  F --> D
  F --> E
```

---

## 2. Définition des 6 Personas (`bible_analysis/personas_journeys.py`)

### 1. 🧭 L'Explorateur en quête de sens (`seeker_meaning`)
- **Archétype** : celui qui s'interroge sans prérequis religieux ou académique.
- **Questions clés** : par où commencer ? Que disent ces récits sur la peur, le pardon ou la justice en 2026 ? Comment décoder les paraboles ?
- **Friction v1 résolue** : remplace l'arrivée sur un graphe dense par une lecture fluide en français, l'Horizon Français 2026 et les portes d'entrée existentielles.
- **Configuration auto (`default_config`)** : `tradition="all"`, `langs=["fr"]`, `reader_layout="fluid"`, `modern_profile="fr_2026"`, `space3d_alpha=0.5`, `font_px=18`.
- **3 Parcours** :
  1. *Comprendre le pardon et la seconde chance* (`4` étapes : Fils prodigue → Luc 15 en 2026 → Storyline Pardon → 3D UMAP).
  2. *Apaiser l'inquiétude et retrouver la paix intérieure* (`3` étapes : Matthieu 6 Liberté & Paix → Semence de Marc 4 → 3D Paix & Sérénité).
  3. *Qui est mon prochain dans un monde polarisé ?* (`3` étapes : Bon Samaritain FR/US/CN → Prisme Compassion → Graphe).

### 2. 📖 Le Disciple-Étudiant & Lecteur méditatif (`faithful_student`)
- **Archétype** : le croyant qui veut étudier en profondeur, méditer et relier l'Ancien au Nouveau Testament.
- **Questions clés** : comment un thème se déploie-t-il de la Genèse à l'Apocalypse ? Quels parallèles éclairent le chapitre lu ? Comment exporter des notes ?
- **Configuration auto** : `tradition="christianity"`, `langs=["fr", "en"]`, `reader_layout="fluid"`, `prism_id="love_mercy"`, `context_banner_open=True`.
- **3 Parcours** :
  1. *De l'Alliance du Sinaï à la Grâce évangélique* (`4` étapes : Fresque `covenant,salvation,faith` → Exode 34 → Jean 1 → Storyline Alliance).
  2. *Étudier les 7 Paraboles du Royaume (Matthieu 13)* (`3` étapes : Matthieu 13 → Trésor & Perle → Graphe Royaume).
  3. *Méditer les Béatitudes et les paroles de Jésus* (`3` étapes : Matthieu 5 audio → Deux Maisons → Comparateur Moïse vs Jésus).

### 3. 🏛️ L'Exégète & Théologien philologue (`theologian_exegete`)
- **Archétype** : le théologien, bibliste ou pasteur travaillant sur l'hébreu, le grec et la critique textuelle.
- **Questions clés** : quel lemme hébreu/grec sous-tend le texte ? Où le *Textus Receptus* diverge-t-il du `SBLGNT` ? Quels glissements lexical/théologique existent ?
- **Configuration auto** : `tradition="christianity"`, `langs=["fr", "grc", "grc_sbl", "he"]`, `reader_layout="parallel"`, `interlinear=True`, `modern_profile=""`.
- **3 Parcours** :
  1. *Nuances lexicales grecques & aplatissements de traduction* (`3` étapes : Audit `lexical_flattening` → Jean 21 `ἀγαπάω`/`φιλέω` → `ot_nt_quote_shift`).
  2. *Critique textuelle `TR ↔ SBLGNT` & comparaison des canons (66 / 73 / 78)* (`3` étapes : 40 `textual_variant` → Catholique vs Protestant → Matrice `MT-TR-66`).
  3. *Exégèse intertextuelle : Ésaïe 5 → Jean 15* (`3` étapes : Ésaïe 5 WLC → Parabole du Cep → Jean 15 grec + export `.md`).

### 4. 🌍 L'Humaniste & Philosophe comparatiste (`universal_humanist`)
- **Archétype** : le non-croyant ou libre-penseur qui explore l'universalité des concepts humains par-delà les dogmes.
- **Questions clés** : que reste-t-il après soustraction mathématique du contexte antique ? Quelles convergences existent entre Évangiles, Platon, Stoïcisme, Tao, Bouddhisme et Accords Toltèques ?
- **Configuration auto** : `tradition="all"`, `langs=["fr", "en"]`, `modern_profile="neutral_2026"`, `space3d_alpha=1.0`, `space3d_color="tradition"`, `cmp_mode="lab"`, `cmp_alpha=1.0`.
- **3 Parcours** :
  1. *Extraire les invariants éthiques universels* (`4` étapes : 3D `α = 100 %` → Labo Christianisme vs Philo grecque → Caverne de Platon → Asie Axiale vs Évangiles).
  2. *Parole juste & liberté intérieure* (`3` étapes : Labo Toltèques vs Stoïcisme → Prisme Parole Impeccable & Logos → Eau du Tao).
  3. *L'éthique universelle du soin envers l'inconnu vulnérable* (`3` étapes : Matthieu 25 Noyau pur → Pirkei Avot 2 → 3D Justice & Dignité).

### 5. 🏺 L'Historien des textes & des milieux antiques (`historian_contextualist`)
- **Archétype** : passionné d'histoire, de géopolitique antique et de l'évolution chronologique des idées.
- **Configuration auto** : `tradition="all"`, `langs=["fr", "en"]`, `context_banner_open=True`, `space3d_color="era"`.
- **3 Parcours** : *Crises impériales (Babylone → Rome)*, *Trajectoire chrono-géographique de la Justice*, *Carrefour hellénistique (Septante & Philosophie grecque)*.

### 6. 🎓 Le Pédagogue, Formateur & Animateur (`educator_communicator`)
- **Archétype** : enseignant, médiateur culturel, prédicateur ou animateur préparant un support clair et partageable.
- **Configuration auto** : `tradition="all"`, `langs=["fr", "es", "en"]`, `reader_layout="fluid"`, `modern_profile="fr_2026"`, `font_px=18`.
- **3 Parcours** : *Atelier complet sur une parabole + Fiche `.md`*, *Support visuel Amour · Grâce · Loi*, *Atelier interculturel FR / US / CN 2026*.

---

## 3. Les 6 Portes d'entrée directes & API `v2`

- **Portes d'entrée rapides** (`#v2EntryDoorsGrid`) : *Pardon & Seconde chance*, *Justice & Prochain vulnérable*, *Paix intérieure & Anxiété*, *Invariants universels (`α = 100 %`)*, *Sources Hébreu / Grec & `TR ↔ SBLGNT`*, *Grande Fresque Alliance, Loi & Grâce*.
- **Endpoint backend** : `GET /api/navigation/personas` (retourne `nav_poles`, `personas`, `entry_doors`, `stats` et résout les `topic_id` en base).
- **Version exposée sur `/api/meta`** : `"app_version": "2.0.0"`.
