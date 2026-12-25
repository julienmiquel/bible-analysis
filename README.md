# Bible Analysis v2 — Atlas Thématique Multilingue (MT-TR-66)

> - **Version `v2` (Refonte Personas, 18 User Journeys & Navigation 4 pôles)** : https://bible-analysis-v2-lj6pnv7fna-uc.a.run.app (`bible-analysis-v2-00001-vrk`)
> - **Version `v1` figée** ([tag & release GitHub `v1`](https://github.com/julienmiquel/bible-analysis/releases/tag/v1)) : https://bible-analysis-lj6pnv7fna-uc.a.run.app (`bible-analysis-00006-fzs`)

**Bible Analysis** est un projet d'exploration thématique, linguistique, morphologique et canonique de la Bible dans **15 éditions alignées**, avec une priorité complète sur le **Français (`fr`)**, l'**Espagnol (`es`)** et le **Grec (`el` moderne, `grc` Textus Receptus, `grc_sbl` SBLGNT critique)** ainsi que l'**Hébreu (`he` WLC)**.

Il permet de visualiser les **liens entre tous les sujets topiques**, d'observer précisément **à quel endroit du corpus chaque thème s'applique et se croise avec d'autres**, et de filtrer l'ensemble des analyses par :
- **Tradition / Canon / Courant de pensée** (**13 traditions** + vue globale `all`, couvrant **96 livres** et **36 812 entrées**) : *Christianisme (78)*, *Protestant (66)*, *Évangélique (66)*, *Catholique (73, +7 Deutérocanoniques)*, *Orthodoxe / Septante (78, +12 LXX)*, *Judaïsme (40 : Tanakh + Pirkei Avot)*, *Sagesse Toltèque (synthèse analytique des Accords Toltèques + Huehuetlahtolli nahuas)*, *Mythologie grecque (Hésiode, Iliade, Odyssée)*, *Philosophie grecque & Stoïcisme (4 Maccabées, Platon, Aristote, Épictète, Marc Aurèle)*, *Taoïsme & Confucianisme*, *Bouddhisme & Hindouisme*, *Islam & Sagesse soufie*, et *Sagesses antiques & Philosophie moderne* ;
- **Testament** (`Ancien Testament`, `Nouveau Testament`, `Deutérocanoniques`, `Textes extra-bibliques`, ou ensemble complet) ;
- **Livre individuel** (les 66 livres `MT-TR-66` de la Genèse à l'Apocalypse + les 30 corpus étendus `101..112` et `201..218`) ;
- **Personnage / penseur** et ses propos / écrits (ex. **Moïse**, **Jésus**, **Jean**, **Luc**, **Pierre**, **Paul**, **David**, **Dieu**, **Socrate**, **Marc Aurèle**, **Lao Tseu**, **Bouddha**, **Anciens Toltèques**, etc.).

---

## 1. Garantie d'Homogénéité Textuelle (`MT-TR-66`)

Pour ne **jamais mélanger différentes interprétations ou canons divergents** entre les langues, toutes les traductions intégrées reposent sur un seul socle textuel homogène et vérifié automatiquement :
- **Ancien Testament (39 livres)** : **Texte Massorétique (MT)**
- **Nouveau Testament (27 livres)** : **Textus Receptus (TR)**
- **Canon & Versification** : **66 livres**, **31 102 versets canoniques** alignés verset pour verset (`verse_id 1..31102`), avec vérification automatique de présence des 16 versets diagnostiques propres au Textus Receptus (`MAT 17:21`, `ACT 8:37`, etc.).

### Langues & Éditions intégrées

| Priorité | Code | Langue | Édition homogène `MT-TR-66` | Portée |
|---|---|---|---|---|
| **P1** | `fr` | Français | **La Sainte Bible — Ostervald (FOB)** | 66 livres (AT + NT) |
| **P1** | `es` | Español | **Santa Biblia — Reina-Valera (1909)** | 66 livres (AT + NT) |
| **P1** | `el` | Ελληνικά | **Μετάφραση Νεοφύτου Βάμβα (1850)** | 66 livres (AT + NT) |
| **P1** | `grc` | Ελληνική Κοινή | **Textus Receptus (Stephanus 1550 / Scrivener 1894)** | 27 livres (NT source) |
| **P1** | `grc_sbl` | Ελληνική Κοινή (SBLGNT) | **SBL Greek New Testament — Texte Critique Alexandrin** | 27 livres (NT, apparat `TR ↔ SBLGNT`) |
| **P2** | `en` | English | King James Version (1769) | 66 livres |
| **P2** | `de` | Deutsch | Schlachter-Bibel (1951) | 66 livres |
| **P2** | `it` | Italiano | Sacra Bibbia — Giovanni Diodati | 66 livres |
| **P2** | `pt` | Português | Bíblia Livre — Textus Receptus | 66 livres |
| **P2** | `ru` | Русский | Синодальный перевод (1876, filtré 66 livres) | 66 livres |
| **P2** | `ar` | العربية | Smith & Van Dyck (1865, RTL) | 66 livres |
| **P2** | `zh` | 中文 | Chinese Union Version (和合本) | 66 livres |
| **P2** | `ko` | 한국어 | Hangul King James Version | 66 livres |
| **P2** | `pl` | Polski | Biblia Gdańska (1632) | 66 livres |
| **P2** | `he` | עברית | Westminster Leningrad Codex (RTL) | 39 livres (AT source) |

---

## 2. Sources Thématiques & Attribution des Personnages

- **Index topique (`christianpure/bible-data` / OpenBible.info, CC BY 4.0)** : 6 699 sujets topiques normalisés et classés en **16 macro-domaines** avec étiquettes multilingues (`FR / ES / EL / EN`) et extraction automatique des mots-clés discriminants (PMI × √TF) directement depuis les textes parallèles.
- **Dictionnaire de Nave (`BradyStephenson/bible-data`, CC BY 4.0)** : résumés thématiques historiques complémentaires.
- **Attribution des discours et écrits (`Clear-Bible/speaker-quotations` + attributions canoniques)** :
  - `spoken` : citations directes (*Jésus*, *Moïse*, *Pierre*, *Jean*, *Paul*, *David*, *Dieu*, etc.) ;
  - `authored` : livres/écrits rédigés (*Moïse* → Pentateuque + Ps 90 ; *Luc* → Luc + Actes ; *Jean* → Jean, 1–3 Jean, Apocalypse ; *Pierre* → 1–2 Pierre ; *Paul* → 13 Épîtres ; *David* → Psaumes davidiques) ;
  - `propos` *(défaut)* : union `spoken ∪ authored` ;
  - `mentioned` : apparitions narratives (`BibleData-PersonVerse.csv`).

---

## 3. Visualisation de Graphe, Prismes de Lecture & Audit LangExtract

L'application combine un **socle déterministe et SQLite/FTS5** (zéro LLM en temps réel, zéro hallucination sur les textes `MT-TR-66`) avec deux couches d'analyse sémantique et philologique produites hors ligne :

1. **Ancrage canonique Sujet ↔ Verset** : les sujets d'OpenBible (après filtrage des plages démesurées `> 28` versets) et les références USFM explicites extraites de *Nave's Topical Dictionary* sont projetés sur la grille `verse_id` `1..31102` (`7 713` sujets, `261 925` liens versets), garantissant une correspondance exacte entre les 14 langues.
2. **Graphe thématique lisible (`TopicGraphCanvas`)** : disposition par **grappes de 16 domaines** (`domain_clusters`), orbite radiale (`radial`) ou ressorts libres (`force`), élagage topologique par **ossature MST + Top-2** (`backbone`), relations sémantiques curées (`typed`) ou complètes (`all`), courbes de Bézier quadratiques, étiquettes pillules anti-chevauchement, zoom et recherche instantanée.
3. **Prismes de lecture théologiques & lexicaux (`bible_analysis/prisms.py`)** : **11 prismes prédéfinis** (dont *Amour & Miséricorde*, *Dieu qui punit & Colère*, *Dualité Amour ↔ Châtiment*, *Parole Impeccable & Logos*, *Liberté Intérieure & Détachement*, *Paraboles, Métaphores du Royaume & Mashal*, *Traductions discutables*) et prismes libres simples ou duals (`"amour vs jugement"`), distribués sur les 96 livres via FTS5 et surlignés au caractère près (`CharInterval`).
4. **Détection des traductions inexactes, apparat critique `TR ↔ SBLGNT` & [`google/langextract`](https://github.com/google/langextract)** :
   - Agent philologique [.agents/agents/bible-philology-extractor.md](.agents/agents/bible-philology-extractor.md) (`97` passages curés), scanner corpus (`bible_analysis/divergence_scanner.py`), `26` divergences deutérocanoniques/inter-traditions et **`40` variantes critiques `Textus Receptus ↔ SBLGNT`** → **`249` divergences** et **`801` spans `CharInterval` validés** (`0` span rejeté) ;
   - Export officiel `lx.io.save_annotated_documents` ([`langextract_divergences.jsonl`](bible_analysis/data_curated/langextract_divergences.jsonl)) et rapport interactif `lx.visualize()` ([`/api/langextract/visualize`](https://bible-analysis-lj6pnv7fna-uc.a.run.app/api/langextract/visualize)).
5. **Canons étendus (73/78 livres), Courants de pensée & Interface mobile** :
   - Le socle `MT-TR-66` (`book_id 1..66`, `verse_id 1..31102`, 14 éditions MT/TR) reste intact et est complété en parallèle par l'édition critique alexandrine `grc_sbl` (`SBLGNT`, `7 925` versets NT) ; une ingestion incrémentale (`bible_analysis/etl/build_traditions.py`) ajoute **`5 271` versets deutérocanoniques/LXX** (`book_id 101..112`, alignés via `BibleNLP/ebible` `vref.txt` en `fr`, `es`, `el`/`grc`, `en`) et **`439` passages multilingues** curés par [.agents/agents/tradition-corpus-curator.md](.agents/agents/tradition-corpus-curator.md) répartis sur **18 œuvres mondiales** (`book_id 201..218`) — soit **`96` livres**, **`36 812` entrées**, **`280 794` liens sujet-verset**, **`63 299` agrégats `book_topics`** et **`810 014` arêtes globales** ;
   - **Garantie droits d'auteur (Tradition toltèque)** : `202 TOL4` (*Les Accords Toltèques*) est une **synthèse analytique et comparative originale** (aucune reproduction verbatim d'ouvrage sous copyright), associée aux discours nahuas du domaine public *Huehuetlahtolli* (`203 HUEH`) ;
   - **Comparateur inter-traditions** (`tradition:catholic` vs `tradition:protestant`, `tradition:toltec` vs `tradition:greek_philosophy`, etc.) et interface web adaptative mobile (`styles.css`, barre `#traditionBar` / sélecteur `#traditionSelect`).
6. **Curation multilingue (`bible-topic-curator`)** : **420 sujets prioritaires** et **100 arêtes de co-occurrence typées** (`fulfillment`, `contrast`, `cause_effect`, `complement`, `attribute`, `illustration`), calculées sur versets partagés (`810 014` arêtes globales).
7. **Interlinéaire Hébreu/Grec (`MorphHB` + `MorphGNT SBLGNT` + Strong's)** ([morphology.py](bible_analysis/morphology.py), [build_morphology.py](bible_analysis/etl/build_morphology.py)) : **`14 197` entrées Strong's** (`H1..H8674`, `G1..G5624`) et **`31 097` versets analysés mot à mot** avec lemme, translittération, décodage grammatical en français, modale Strong's et bannières d'apparat `TR ↔ SBLGNT` dans le lecteur (`/api/interlinear`, `/api/strongs`).
8. **Espace Conceptuel & UMAP 3D WebGL (`36 812` versets individuels, [embeddings_3d.js](bible_analysis/web/embeddings_3d.js) & [build_embeddings.py](bible_analysis/etl/build_embeddings.py))** :
   - **Niveau entités (`256-D`, `gemini-embedding-001`)** : **`9 293` entités** (`1 431` chapitres, `7 713` sujets, `96` livres, `53` personnages/penseurs) et **`137 570` ponts cosinus**, projetés sur `16` constellations K-Means ;
   - **Niveau verset UMAP WebGL (`64-D`, `gemini-embedding-001`)** : les **`36 812` versets du corpus** projetés individuellement par **UMAP 3D** et regroupés en **`24` constellations**, transférés en binaire compact (`16 o/verset` Base64 `<IhhhHBBBB` via `/api/embeddings/verses-umap`) et rendus en **WebGL** natif à 60 FPS avec recherche sémantique libre instantanée (`vocab_embeddings`, **`20 000` tokens** pondérés IDF, zéro appel API au runtime) et voisinage cosinus (`/api/embeddings/verse-neighbors`).
9. **Accessibilité Inclusive & Export d'Étude** : menu `♿` (espacement typographique Dyslexie + contraste élevé **WCAG AAA**), synthèse vocale multilingue Web Speech API (`🔊 Écouter` chapitre ou verset), tables tabulaires **ARIA** (`📋 Table accessible`) sur le graphe 2D et l'espace 3D, export direct en **Markdown** (`GET /api/export/markdown`, `📥 Fiche .md`) et feuille de style d'impression **PDF** (`@media print`).
10. **Contexte Historique Wikipédia, Récit & Mode Hors-Contexte 2026** ([historical_data.py](bible_analysis/historical_data.py), [context_transposer.py](bible_analysis/context_transposer.py), [build_context.py](bible_analysis/etl/build_context.py), [context_map.js](bible_analysis/web/context_map.js)) :
    - **Fiches historiques & carte SVG (`103` segments, `96` livres)** : résumés Wikipédia FR (`CC BY-SA 4.0`), datation, lieu géographique, régime politique, auditoire et crise historique dans le lecteur (`/api/context`) ;
    - **Appropriation & Storyline du concept (`🧭 Récit & Appropriation`, `/api/topic/<id>/storyline`)** : décomposition en 4 facettes (*Fondations, Pratique, Accomplissement, Tensions*), trajectoire chrono-géographique SVG et séparation **Noyau invariant vs Enseignement situé** ;
    - **Décontextualisation mathématique (`α ∈ [0, 1]`)** : soustraction orthogonale SVD + Gram-Schmidt sur les `36 812` versets (`verse_umap_pure`) et `9 293` entités (`concept_embeddings_pure`), alignement Procrustes SO(3) avec morphing WebGL 60 FPS, `28 371` liens convergents/opposés trans-époques et **Labo Hors-Contexte** sur `12` axes axiomatiques (`/api/compare/decontextualized`) ;
    - **Lecture actualisée 2026 (`fr_2026`, `us_2026`, `cn_2026`, `es_latam_2026`, `el_med_2026`, `neutral_2026`)** : transposition contemporaine sans jamais modifier les éditions `MT-TR-66` originales, avec indicateurs `% contexte antique` et `% résonance 2026`.
11. **Atelier & Atlas des Paraboles (`39` paraboles, [parables.py](bible_analysis/parables.py), [ANALYSE_DES_PARABOLES.md](docs/ANALYSE_DES_PARABOLES.md))** :
    - **Corpus transversal vérifié** : **4 *māšāl* AT** (`מָשָׁל`), **28 paraboles synoptiques** (`παραβολή`), **2 allégories johanniques** (`παροιμία`) et **5 analogues comparés** (*Pirkei Avot*, Platon *Caverne*, *Tao Te King*, *Dhammapada*) classés en **6 familles** ;
    - **Analyse à 4 couches + vectorisation 64-D pure** : *Image matérielle antique*, *Choc d'auditoire*, *Noyau invariant hors-contexte*, table de décodage des métaphores, profil sur `12` axes axiomatiques, top `5` paraboles sœurs (matrice `39 × 39` brute/pure), top `6` échos doctrinaux non-paraboliques, lecture `2026` comparative et détection automatique dans le lecteur (`chapter_parables`, ruban `#readerParablesStrip`, export Markdown `/api/export/markdown`, modale `#parablesModal` desktop + mobile, routes `GET /api/parables` et `GET /api/parables/<parable_id>`).
12. **Navigation repensée `v2` — 6 Personas & 18 User Journeys ([personas_journeys.py](bible_analysis/personas_journeys.py), [PERSONAS_ET_PARCOURS_V2.md](docs/PERSONAS_ET_PARCOURS_V2.md))** :
    - **Topbar épurée (58 px)** avec palette universelle **`⌘K` / `Ctrl+K`**, posture active et tiroir escamotable *Périmètre & Langues* (desktop + mobile) ;
    - **Rail latéral rétractable en 4 pôles cognitifs** (*Boussole*, *Lire & Méditer*, *Explorer & Relier*, *Comparer & Auditer*) et navigation mobile inférieure à 5 pôles avec sous-commutateur contextuel ;
    - **6 Personas** (*Explorateur en quête de sens*, *Disciple-Étudiant*, *Exégète & Théologien philologue*, *Humaniste & Philosophe comparatiste*, *Historien des milieux antiques*, *Pédagogue & Formateur*), **18 parcours guidés pas-à-pas** (`#activeJourneyBar`) et **6 portes d'entrée thématiques** exposés via `GET /api/navigation/personas`.

> Voir la documentation complète dans **[docs/PERSONAS_ET_PARCOURS_V2.md](docs/PERSONAS_ET_PARCOURS_V2.md)** (personas, parcours v2 et architecture de navigation), **[docs/METHODOLOGIE_ET_EVOLUTIONS.md](docs/METHODOLOGIE_ET_EVOLUTIONS.md)** (formules, LangExtract, embeddings), **[docs/ANALYSE_DES_PARABOLES.md](docs/ANALYSE_DES_PARABOLES.md)** (typologie des 39 paraboles, *māšāl* et lecture 2026) et **[docs/ANALYSE_COMPARATIVE_ET_CAS_USAGE.md](docs/ANALYSE_COMPARATIVE_ET_CAS_USAGE.md)** (projets similaires, bilan critique, cas d'usage théologiques et accessibilité des Commandements).

---

## 4. Démarrage Rapide

Les dépendances de base sont en Python standard library ; l'audit interactif `langextract` s'appuie sur le virtualenv isolé `.venv` (`uv pip install langextract`, exclu de Git). Les données volumineuses sont stockées hors du dépôt dans `data/` (pointant vers `/mnt/usb_vfat/bible-analysis`).

```bash
# 1. Télécharger le corpus MT-TR-66 et construire la base SQLite
python3 -m bible_analysis ingest --tier full

# 2. Ajouter de façon incrémentale les canons catholique/orthodoxe (eBible) et les 18 courants de pensée
.venv/bin/python -m bible_analysis build-traditions

# 3. Générer et ancrer les divergences LangExtract (JSONL, HTML & tables SQLite)
.venv/bin/python -m bible_analysis build-divergences

# 4. Ingérer le lexique Strong's (14 197), MorphHB, MorphGNT SBLGNT et variantes TR ↔ SBLGNT
.venv/bin/python -m bible_analysis build-morphology

# 5. Générer les embeddings 256-D & UMAP 3D 64-D sur 36 812 versets (Vertex AI ou --backend svd)
.venv/bin/python -m bible_analysis build-embeddings --backend vertex --project VOTRE_PROJECT_ID

# 6. Construire le contexte Wikipédia FR, la décontextualisation mathématique et les profils 2026
.venv/bin/python -m bible_analysis build-context --backend vertex --project VOTRE_PROJECT_ID

# 7. Auditer l'homogénéité MT-TR-66, les traditions (13), Strong/SBLGNT, l'UMAP 3D et les contextes
.venv/bin/python -m bible_analysis validate

# 8. Lancer l'interface web interactive (port 8085 par défaut)
.venv/bin/python -m bible_analysis serve --port 8085
```

Ouvrir ensuite **<http://localhost:8085>** (ou **<http://dietpi.lan:8085>** / IP locale sur le port `8085`).

### Commandes CLI complémentaires

```bash
# Statistiques du corpus
.venv/bin/python -m bible_analysis stats

# Re-calculer rapidement les sujets et co-occurrences curées sans re-parser les 14 Bibles
.venv/bin/python -m bible_analysis refresh-topics

# Exécuter les tests unitaires et d'intégration complets (y compris corpus réel MT-TR-66)
BIBLE_RUN_CORPUS_TESTS=1 .venv/bin/python -m unittest discover -s tests -p "test_*.py" -v
```

---

## 5. Déploiement Cloud Run Free Tier (`us-central1`)

Le projet est prêt pour **Google Cloud Run Always Free Tier** sans dépendances Python externes au runtime (`python:3.12-slim`, base SQLite embarquée en lecture seule `BIBLE_DB_IMMUTABLE=1`, compression HTTP `gzip` activée au-dessus de `1 Ko` pour préserver le quota d'egress `1 Go/mois`) :

- **Région & ressources** : `us-central1`, `min-instances=0`, `max-instances=1`, `1 vCPU`, `512Mi` RAM, `concurrency=40`, `--cpu-throttling`, port `$PORT` (`8080`).
- **Stockage Artifact Registry Free Tier (`< 0,5 Go`)** : le script nettoie automatiquement les anciennes révisions d'image pour conserver un stockage sous le seuil gratuit (image active `~204 Mio` compressés).
- **Instance publique `v2` (nouveau service `bible-analysis-v2`)** : https://bible-analysis-v2-lj6pnv7fna-uc.a.run.app (`bible-analysis-v2-00001-vrk`)
- **Instance publique `v1` (figée, tag `v1`)** : https://bible-analysis-lj6pnv7fna-uc.a.run.app (`bible-analysis-00006-fzs`)

```bash
# Se connecter une fois puis déployer en une commande :
gcloud auth login --no-launch-browser
./deploy/deploy_cloud_run.sh VOTRE_PROJECT_ID
```
