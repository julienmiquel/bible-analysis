# Analyse des Paraboles — Du *Māšāl* antique à l'Horizon 2026

Ce dossier documente l'architecture philologique, mathématique et herméneutique du module **Atelier & Atlas des Paraboles** intégré dans **Bible Analysis** (`bible_analysis/parables.py`, `bible_analysis/repository.py`, `bible_analysis/server.py`, interface `#parablesModal`).

---

## 1. Archéologie d'un genre transversal : *Māšāl*, *Parabolē*, *Paroimia* et Sagesses comparées

Une parabole n'est ni une simple fable moralisatrice ni une énigme ésotérique fermée : c'est un **récit analogique incarné dans le quotidien concret d'une époque** conçu pour contourner les défenses idéologiques de l'auditeur et déclencher une prise de conscience intérieure.

Le corpus curé couvre **39 paraboles et allégories vérifiées sur la base SQLite** selon 4 strates historiques et littéraires :

| Strate | Effectif | Terme source principal | Exemples emblématiques |
|---|---:|---|---|
| **Ancien Testament (*Māšāl*)** | 4 | `מָשָׁל` (*māšāl*) / `חִידָה` | Fable des arbres de Jotham (`JDG 9:8-15`), Brebis du pauvre par Nathan (`2SA 12:1-7`), Chant de la Vigne (`ISA 5:1-7`), Deux Aigles et le Cep (`EZK 17:2-10`) |
| **Évangiles Synoptiques** | 28 | `παραβολή` (*parabolē*) / `ὁμοία` | Bon Samaritain (`LUK 10:25-37`), Fils prodigue (`LUK 15:11-32`), Semeur (`MAT 13:3-9`), Ouvriers de la onzième heure (`MAT 20:1-16`), Talents (`MAT 25:14-30`) |
| **Figures johanniques** | 2 | `παροιμία` (*paroimia*) | Bon Berger (`JHN 10:1-16`), Cep et Sarments (`JHN 15:1-8`) |
| **Sagesses & Philosophie comparées** | 5 | `מָשָׁל` rabbinique / `εἰκών` / `譬喻` / `Opamma` | Pirkei Avot (`AVOT 2:15-16`, `4:16-17`), Caverne de Platon (`PREP 2:2-7`), Eau du Tao (`TAOT 2:2-5`), Toit & Bouvier (`DHAM 1:3-4`) |

---

## 2. Les 6 familles typologiques & les 4 couches herméneutiques

Les 39 récits sont organisés en **6 familles** (`PARABLE_CATEGORIES`) et analysés selon **4 couches explicites** :

1. **Image matérielle antique (`material_image_fr`)** : le support socio-économique réel de l'époque (route Jérusalem–Jéricho, métayage viticole de Galilée, dette astronomique de 10 000 talents vs 100 deniers, maison sans fenêtre balayée à la lampe, antichambre de palais rabbinique, caverne souterraine platonicienne).
2. **Choc d'auditoire & Renversement (`audience_shock_fr`)** : la rupture exacte qui surprenait l'auditeur antique (le Samaritain hérétique devient le sauveur ; le père oriental court humblement ; l'intendant rusé est loué pour sa lucidité stratégique ; Rabbi Jacob place une heure de repentir ici-bas au-dessus de l'éternité future).
3. **Noyau invariant hors-contexte (`invariant_kernel_fr`)** : le principe éthique, spirituel ou relationnel universel qui demeure intact une fois soustrait le décor agricole, impérial ou rituel.
4. **Table de décodage des métaphores (`key_metaphors`)** : correspondance structurée *(Symbole du récit → Réalité antique → Équivalent 2026)*.

Répartition des **6 familles** :

- 🕊️ **Miséricorde, Grâce & Perdus retrouvés** (`mercy_grace` — 7 paraboles)
- 🤝 **Prochain, Justice sociale & Richesse** (`neighbor_justice` — 6 paraboles)
- 🌾 **Semences, Croissance du Royaume & Écoute** (`kingdom_growth` — 7 paraboles)
- 🕯️ **Vigilance, Intendance & Responsabilité** (`vigilance_stewardship` — 8 paraboles)
- 📜 **Mashal prophétique AT (`מָשָׁל`) & Allégories johanniques (`παροιμία`)** (`ot_mashal_johannine` — 6 paraboles)
- 🌍 **Paraboles & Allégories des Sagesses comparées** (`world_analogues` — 5 paraboles)

---

## 3. Soustraction mathématique du contexte (`64-D` pur & 12 axes axiomatiques)

Une difficulté classique de lecture des paraboles vient de leur **double niveau sémantique** :
- Dans l'espace vectoriel **brut (`verse_umap.vec_q8`, 64-D)**, *Le Semeur* (`MAT 13`) voisine surtout avec d'autres textes agricoles (Moïse, Psaumes agraires), tandis que *Les Deux Maisons* (`MAT 7`) voisine avec des textes d'architecture et *Le Dhammapada* (`DHAM 1:3`) avec des textes de pluie/habitation.
- Une fois **soustrait le vecteur du contexte historique et géographique (`verse_umap_pure.vec_pure_q8`, 64-D)** dans `BibleRepository._get_parables_analytics_store`, les centroïdes comparés révèlent leurs **paraboles sœurs** (`similar_parables`, matrice `39 × 39` mesurant `raw_sim`, `pure_sim` et `context_gain = pure_sim - raw_sim`), projettent chaque parabole sur les **12 axes axiomatiques** (`polar_axes_embeddings`), et extraient les **échos doctrinaux non-paraboliques** (`teaching_echoes`) dans les Épîtres, Psaumes, Proverbes ou sagesses comparées.

Le **11e prisme de lecture (`parables_mashal`)** met par ailleurs en surbrillance multilingue (`fr`, `es`, `el`, `grc`, `he`, `en`) les marqueurs de comparaison (`παραβολ*`, `משל*`, `semence`, `vigne`, `brebis`, `talents`, `festin`) directement dans le lecteur parallèle.

---

## 4. Lire les paraboles aujourd'hui : grille comparée Horizon 2026

Chaque parabole dispose d'une lecture actualisée dédiée (`resolve_parable_reading_2026`) et de schémas culturels dédiés dans `context_transposer.py` (`agronomy_seed_vineyard`, `banquet_lamp_pearl`, et 9 versets-chutes emblématiques de `2SA 12:7` à `LUK 18:14`), articulés selon **6 profils contemporains** (`fr_2026`, `us_2026`, `cn_2026`, `es_latam_2026`, `el_med_2026`, `neutral_2026`) :

| Parabole | Noyau invariant | 🇫🇷 Français 2026 | 🇺🇸 Américain 2026 | 🇨🇳 Chinois 2026 |
|---|---|---|---|---|
| **Le Bon Samaritain** (`LUK 10:25-37`) | La fraternité se prouve par le soin actif, sans frontière identitaire | Refuser de changer de trottoir devant l'exclu ou le précaire, même hors de notre camp | Cross bitter partisan/tribal divides to care for someone bleeding on the road | La bienveillance (*rén*) authentique dépasse le clan pour soulager la détresse concrète |
| **Les Ouvriers de la 11e heure** (`MAT 20:1-16`) | La dignité donnée à l'autre n'appauvrit pas ce qui nous est dû | Questionner le ressentiment méritocratique devant l'accueil d'un arrivant tardif | Reject scarcity mindset: someone else's breakthrough doesn't rob your contract | L'envie devant la générosité accordée à autrui blesse la concorde commune |
| **Le Fils prodigue & l'Aîné** (`LUK 15:11-32`) | Grâce gratuite qui guérit autant la fuite rebelle que le moralisme amer | Deux égarements : brûler ses repères ou devenir irréprochable mais aigri | Grace welcomes back both reckless failure and resentful rule-keeping | La piété fraternelle véritable entre dans la joie du retour sans rancune comptable |
| **Platon : La Caverne** (`PREP 2:2-7`) | Se détourner des ombres fabriquées puis redescendre servir la cité | Sortir de nos flux d'images numériques fabriquées et revenir éclairer sans mépris | Unplug from algorithmic wall shadows and go back down to serve | Se détourner des illusions collectives puis mettre sa clarté au service de tous |

---

## 5. Accès API, Interface & Export

- **Catalogue filtrable** : `GET /api/parables?category=&q=&modern_profile=fr_2026`
- **Fiche détaillée complète** : `GET /api/parables/<parable_id>?modern_profile=fr_2026&langs=fr,en`
- **Détection automatique au chapitre** : champ `chapter_parables` sur `GET /api/passage` + ruban `#readerParablesStrip` dans le lecteur
- **Export Markdown** : section automatique `## Analyse herméneutique des paraboles du chapitre` sur `GET /api/export/markdown` lorsque le chapitre contient au moins une parabole
- **Navigation croisée** : boutons `📖 Lire dans le chapitre` et `🌌 Localiser en 3D` (WebGL `verses_umap`) directement dans `#parablesModal` (desktop double colonne & bottom-sheet mobile `<= 860px`).
