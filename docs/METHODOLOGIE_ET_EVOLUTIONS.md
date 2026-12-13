# Méthodologie d'Analyse des Sujets & Pistes d'Évolution (LLM & NLP)

Ce document décrit en détail **comment fonctionne actuellement le moteur d'analyse thématique de Bible Analysis** (100 % déterministe et statistique, sans LLM) et présente les **pistes concrètes d'amélioration** avec des LLM (*batch offline* ou GraphRAG) ainsi qu'avec des techniques NLP/philologiques déterministes, tout en préservant :

1. **L'homogénéité textuelle `MT-TR-66`** (aucun mélange entre variantes textuelles ou canons divergents) ;
2. **La sobriété matérielle** (exécution fluide en < 1,2 s sur Raspberry Pi 3B avec ~954 MiB de RAM et base SQLite sur stockage USB).

---

## 1. Architecture actuelle : pipeline 100 % déterministe (sans LLM)

Aucun modèle de langage génératif (LLM) ni réseau neuronal n'est utilisé, ni lors de la construction de la base (`ingest`), ni au moment des requêtes (`serve` / `query`).

```mermaid
flowchart LR
    D["1. Téléchargement<br/>(download.py)"] --> B["2. Index canonique MT-TR-66<br/>(parse_bibles.py : 31 102 versets)"]
    B --> T["3a. Sujets OpenBible + Nave<br/>(parse_topics.py : 6 699 sujets)"]
    B --> P["3b. Personnages & Propos<br/>(parse_personas.py : 38 profils)"]
    B --> M["4. Modélisation lexicale PMI<br/>(multilingual_topics.py : FR/ES/EL/GRC/EN)"]
    T --> M
    M --> C["5. Étiquettes & 16 Macro-domaines<br/>(topic_lexicon.py + build_db.py)"]
    T --> DB["6. SQLite analytique + FTS5<br/>(bible_analysis.db : 178,8 Mo)"]
    P --> DB
    C --> DB
    DB --> R["API REST & Cache mémoire<br/>(repository.py / server.py)"]
```

---

### 1.1 Socle canonique homogène (`MT-TR-66`)

Avant toute analyse thématique, [parse_bibles.py](../bible_analysis/etl/parse_bibles.py) projette toutes les traductions sur une grille unique de **66 livres** et **31 102 versets canoniques** (`verse_id` `1..31102`) issue de l'indexation traditionnelle Texte Massorétique (AT, 39 livres) + Textus Receptus (NT, 27 livres) :

- **Fichiers `scrollmapper_json` et `getbible_json`** : mappage direct par `(book_id, chapter, verse)`.
- **Fichiers `ebible_txt`** (`fra-fra_fob.txt`, `grc-grctr.txt`, `deu-deu1951.txt`, `rus-russyn.txt`) : alignement ligne par ligne contre `vref.txt` (41 899 lignes incluant titres de Psaumes et deutérocanoniques ignorés hors canon 66), avec gestion explicite des marqueurs `<range>` rattachés au verset précédent du même chapitre (`↳ ...`).
- **Audit philologique automatique** ([validate_corpus.py](../bible_analysis/validate_corpus.py)) : contrôle la présence des **16 versets diagnostiques du Textus Receptus** (`MAT 17:21`, `ACT 8:37`, `1JN 5:7` non retenu si absent — liste `TR_DIAGNOSTIC_REFS` — sur `16/16` points de contrôle dans toutes les éditions contenant le NT), ainsi que `WLC` pour l'AT hébreu (`23 011` versets).

---

### 1.2 Ancrage Sujet ↔ Verset (concordances humaines ouvertes)

Dans [parse_topics.py](../bible_analysis/etl/parse_topics.py) :

- **Source principale** : `topical-bible.csv` (`christianpure/bible-data` / OpenBible.info, CC BY 4.0) fournit **6 699 sujets** et leurs références OSIS associées à un score communautaire de pertinence (`openbible_score` → `weight`).
- **Résolution canonique** : chaque référence ou plage OSIS (ex. `John.3.16-John.3.18`) est étendue par `VerseIndex.expand_osis_spec()` en `verse_id` canoniques (avec déduplication en conservant le poids maximal), produisant **221 272 liens `(topic_id, verse_id, weight)`** (`0` référence non résolue).
- **Source complémentaire** : `NavesTopicalDictionary.csv` (CC BY 4.0) enrichit la colonne `nave_summary` (jusqu'à 5 lignes / 380 caractères par sujet correspondant).

**Propriété clé** : parce que chaque sujet pointe vers des **`verse_id` canoniques** plutôt que vers des mots dans une seule langue, le même sujet s'applique instantanément et sans dérive sémantique aux **14 traductions alignées**.

---

### 1.3 Signatures lexicales multilingues : score $\text{PMI} \times \sqrt{\text{TF}}$

Dans [multilingual_topics.py](../bible_analysis/multilingual_topics.py) (`compute_multilingual_signatures`), pour chacune des 5 langues prioritaires/analytiques (`fr`, `es`, `el`, `grc`, `en`) :

1. **Normalisation & filtrage lexical** :
   - Mise en minuscules, décomposition Unicode NFD et suppression des marques diacritiques (`Mn`) via `strip_diacritics()`, plus normalisation du sigma final grec (`ς` → `σ`) ;
   - Rejet des mots de moins de 3 caractères normalisés et des *stopwords* bibliques spécifiques aux éditions anciennes (`etoit`, `saith`, `οτι`, `γαρ`, `mas`, etc.) ;
   - Conservation de la forme fléchie de surface majoritaire (`best_surface`) pour un affichage lisible.
2. **Plafonnement statistique** : pour chaque sujet, seuls les **120 versets les mieux pondérés** sont conservés afin de borner le calcul en mémoire (< 60 Mo sur Pi 3B).
3. **Calcul de spécificité lexicale** : chaque terme $w$ apparaissant dans le sujet $T$ (avec au moins 2 occurrences globales dans le corpus si le sujet compte plus d'un verset) est noté par une **Information Mutuelle Ponctuelle (PMI) lissée** multipliée par $\sqrt{\text{tf}_{w,T}}$ :

$$p(w \mid T) = \frac{\text{tf}_{w,T} + 0{,}5}{N_T + 5{,}0}, \qquad p(w) = \frac{\text{cf}_w + 1{,}0}{N_{\text{corpus}} + 10{,}0}$$

$$\text{score}(w, T) = \ln\!\left(\frac{p(w \mid T)}{p(w)}\right) \times \sqrt{\text{tf}_{w,T}}$$

Les 5 termes ayant le score positif le plus élevé sont stockés dans `keywords_fr`, `keywords_es`, `keywords_el`, `keywords_grc` et `keywords_en`.

---

### 1.4 Étiquettes multilingues et classification en 16 macro-domaines

Dans [topic_lexicon.py](../bible_analysis/topic_lexicon.py), [multilingual_topics.py](../bible_analysis/multilingual_topics.py) et [build_db.py](../bible_analysis/etl/build_db.py) :

- **Traduction des intitulés (`translate_topic_labels`)** en cascade à 3 niveaux :
  1. **Dictionnaire curé (`CURATED_TOPICS`)** : traductions théologiques exactes en `FR / ES / EL / EN` pour les thèmes fondamentaux (*La Grâce*, *L'Alliance*, *Nouvelle naissance*, *Sermon sur la montagne*, etc.) ;
  2. **Traduction compositionnelle (`_compose_from_glossary`)** : découpage de l'intitulé anglais et traduction mot à mot via `THEOLOGICAL_GLOSSARY` + `CONNECTORS` :
     - Si couverture $\ge 99\,\%$ des mots pleins → libellé traduit seul ;
     - Si couverture entre $50\,\%$ et $99\,\%$ → libellé traduit enrichi des **2 meilleurs mots-clés PMI** de la langue entre parenthèses (ex. `Tomber out de amour (incrédule, sarment)`) ;
  3. **Repli contextuel** : titre anglais accompagné des 2 premiers mots-clés PMI extraits des versets dans la langue cible.
- **Classification en 16 macro-domaines (`MACRO_DOMAINS`)** en 2 passes :
  - **Passe 1 (`classify_domain`)** : recherche dans `CURATED_TOPICS`, puis appariement par règles de radicaux anglais (`DOMAIN_KEYWORD_RULES`) ;
  - **Passe 2 ([build_db.py](../bible_analysis/etl/build_db.py#L258-L268))** : les sujets tombés dans le domaine par défaut (`wisdom_ethics`) sont réaffectés par **vote majoritaire des domaines de leurs voisins co-occurrents** sur les 25 premiers versets du sujet.

---

### 1.5 Attribution des personnages et de leurs propos

Dans [personas.py](../bible_analysis/personas.py) et [parse_personas.py](../bible_analysis/etl/parse_personas.py), **38 personnages normalisés** sont modélisés avec 4 périmètres distincts :

| Rôle | Source & règle d'attribution | Exemples clés |
|---|---|---|
| `spoken` | `Clear-Aligned-Projections.tsv` (`Clear-Bible`) + désambiguïsation contextuelle AT/NT (`Saul` → Saül en AT vs Paul en NT, séparation Jean apôtre / Jean-Baptiste) | Paroles directes de Jésus (`1 949` v.), Dieu (`4 063` v.), Pierre, Paul, Moïse |
| `authored` | Livres & Psaumes canoniquement attribués (`FEATURED_AND_CORE_PERSONAS`) | Moïse (`GEN`..`DEU`, `PSA 90`), Luc (`LUK`, `ACT` = `2 158` v.), Jean (`JHN`, `1-3JN`, `REV`), Pierre (`1-2PE`), Paul (13 épîtres), David (Psaumes davidiques) |
| `propos` *(défaut)* | Union ensembliste `spoken ∪ authored` | Moïse (`5 866`), Paul (`2 196`), Luc (`2 158`), Jésus (`1 949`), Jean apôtre (`1 430`), David (`403`), Pierre (`315`) |
| `mentioned` | `BibleData-PersonVerse.csv` | Apparitions narratives dans l'ensemble du canon |

---

### 1.6 Graphe de co-occurrences, carte canonique, comparateur & FTS5

Dans [build_db.py](../bible_analysis/etl/build_db.py) et [repository.py](../bible_analysis/repository.py) :

- **Graphe global pré-calculé (`topic_edges_global`)** : **826 641 arêtes** entre paires de sujets partageant au moins 2 versets (`shared >= 2`), pondérées par :

$$J(A, B) = \frac{|V_A \cap V_B|}{|V_A| + |V_B| - |V_A \cap V_B|}, \qquad \text{PMI}(A, B) = \ln\!\left(\frac{|V_A \cap V_B| \cdot |V_{\text{total}}|}{|V_A| \cdot |V_B|}\right)$$

- **Graphe filtré dynamique (`/api/network`)** : sélection des `max_nodes` principaux sujets du sous-corpus filtré (`_filtered_verse_sql` + ensemble `verse_id` en mémoire), puis lecture directe par clé primaire `(topic_id, verse_id)` de `verse_topics` et comptage combinatoire des co-occurrences (`itertools.combinations` + `Counter`), avec cache LRU borné (64 entrées).
- **Carte canonique (`/api/bible-map`)** : agrégation sur les 66 livres, matrice thermique `Top 16 sujets × 66 livres` et calcul d'arcs inter-livres pondérés (`×1,6` pour les ponts transversaux AT ↔ NT).
- **Comparateur (`/api/compare`)** : contraste deux sous-corpus (ex. `persona:moses` vs `persona:jesus`) par **log-odds lissé** :

$$\text{log\_ratio}(T) = \ln\!\left(\frac{(c_L + 0{,}5)/(V_L + 5)}{(c_R + 0{,}5)/(V_R + 5)}\right)$$

- **Recherche plein texte (`verses_fts`, `topics_fts`)** : indexation SQLite **FTS5** (`tokenize = 'unicode61 remove_diacritics 2'`) permettant des recherches tolérantes aux accents sur `fr`, `es`, `el`, `grc`, `en`.

---

### 1.7 Synthèse : forces et limites de l'approche actuelle

| Forces actuelles | Limites identifiées |
|---|---|
| **0 hallucination, 100 % traçable** : chaque lien remonte à OpenBible/Nave + un `verse_id` exact. | **Intitulés hybrides** : hors `CURATED_TOPICS`, les sujets composés restent partiellement en anglais (ex. *Our first amour*). |
| **Multilinguisme strictement aligné `MT-TR-66`** : les mêmes versets dans 14 langues. | **Formes fléchies non lemmatisées** : en grec/hébreu/français, *amour / aimer / aima* ou `ἀγάπη / ἀγάπης` fragmentent les comptes PMI. |
| **Empreinte minimale** : ~1 s par requête sur Raspberry Pi 3B, 0 dépendance. | **Co-occurrence limitée au verset isolé** : ne relie pas deux thèmes présents dans deux versets adjacents d'une même parabole ou reliés par typologie AT ↔ NT. |
| **Reproductible et rapide** : base reconstruite sans coût d'API. | **Thèmes implicites absents** : les récits illustrant un concept sans en prononcer le mot-clé peuvent échapper aux concordances lexicales. |

---

## 2. Pistes d'amélioration avec LLM

Pour préserver l'intégrité textuelle `MT-TR-66` et la réactivité sur Raspberry Pi 3B, la stratégie recommandée consiste à utiliser les LLM **en mode *batch offline* lors de l'ETL** (génération de fichiers JSON/CSV audités et versionnés dans le dépôt, ingérés dans SQLite), plutôt qu'en temps réel sur le texte biblique. Un mode RAG optionnel peut s'y ajouter en bout de chaîne.

### L1 — Traduction idiomatique et résumés courts des 6 699 sujets *(Quick Win)*

- **Principe** : lancer une passe *batch* unique sur les 6 699 `topic_key` pour produire un dictionnaire JSON statique (`topic_translations.json`) contenant pour chaque sujet :
  - un intitulé idiomatique exact en `fr`, `es`, `el` ;
  - une définition théologique neutre de 1 phrase.
- **Ancrage textuel obligatoire** : fournir au prompt les **3 versets les plus pondérés du sujet dans `FOB`, `RV1909`, `Vamvas` et `TR1550`**, afin que la traduction adopte le vocabulaire exact de nos éditions (ex. *miséricorde*, *alliance*, *repentance*, *sainteté*).
- **Impact** : supprime instantanément tous les libellés mixtes anglais/français tout en gardant un coût fixe ponctuel très faible (~quelques centimes / minutes en batch).

### L2 — Taxonomie hiérarchique et fusion des quasi-doublons

- **Problème résolu** : OpenBible contient de nombreux quasi-synonymes fragmentant le graphe (`gods-love` vs `love-of-god`, `10-commandments` vs `ten-commandments`, `born-again` vs `being-born-again`).
- **Approche** : faire regrouper par un LLM les sujets proches (identifiés préalablement par fort chevauchement Jaccard des versets) en une **ontologie à 3 niveaux** (`16 macro-domaines → ~400 concepts canoniques → sous-thèmes`).
- **Bénéfice** : graphe de co-occurrences beaucoup plus lisible au niveau macro et navigation zoomable du concept général vers ses déclinaisons précises.

### L3 — Typage sémantique des relations entre sujets

- **Problème résolu** : aujourd'hui une arête `(A, B)` indique seulement que $A$ et $B$ partagent des versets, pas *pourquoi* ni *comment*.
- **Approche** : demander en *batch* à un LLM d'étiqueter les principales arêtes globales (à partir des versets partagés) selon une typologie structurée :
  - `fulfillment` *(accomplissement prophétique AT → NT)* ;
  - `contrast` *(tension ou antithèse, ex. Loi vs Grâce, Orgueil vs Humilité)* ;
  - `cause_effect` *(ex. Repentance → Pardon)* ;
  - `illustration` *(parabole ou métaphore)* ;
  - `attribute` *(attribut divin ou corollaire moral)*.
- **Schéma cible** : ajout d'une colonne `relation_type` et `rationale_fr` dans `topic_edges_global` avec références `USFM` vérifiées programmatiquement.

### L4 — Détection de thèmes implicites à l'échelle de la péricope

- **Problème résolu** : certains chapitres ou paraboles traitent intensément d'un thème sans le nommer explicitement à chaque verset (ex. la *Providence* dans le livre d'Esther, le *Pardon et la Miséricorde du Père* dans `Luc 15:11-32`).
- **Approche** : découper le texte en péricopes (épisodes/paraboles) et proposer via LLM des sujets candidats issus de la liste fermée des 6 699 sujets, avec score de confiance et versets justificatifs.
- **Garde-fou indispensable** : stocker ces liens dans `verse_topics` avec une colonne de provenance explicite (`source = 'openbible' | 'llm_pericope'`, `confidence`) et exposer un filtre UI permettant à l'utilisateur de basculer entre **« Concordance stricte uniquement »** et **« Concordance + analyse contextuelle »**.

### L5 — Assistant GraphRAG optionnel (`/api/ask`) ancré sur SQLite

- **Principe** : ajouter un endpoint optionnel relié à une API LLM distante qui **n'interroge jamais la mémoire du modèle**, mais reçoit exclusivement le contexte JSON extrait de `BibleRepository` (`get_network`, `get_compare`, `get_cooccurrence`, `get_passage`).
- **Contrainte de réponse** : toute synthèse générée doit citer les références exactes (`USFM`) présentes dans la réponse JSON transmise et signaler si la traduction affichée relève de `FOB`, `RV1909`, `Vamvas` ou `TR1550`.

---

## 3. Pistes d'amélioration sans LLM (NLP & philologie déterministe)

Ces évolutions renforcent la précision linguistique et analytique tout en restant **100 % déterministes, auditables et gratuites à l'usage**.

### N1 — Lemmatisation morphologique Grec (`TR`) / Hébreu (`WLC`) & numéros de Strong

- **Constats** :
  - Une même racine grecque (`ἀγαπάω`) apparaît sous des dizaines de formes fléchies (`ἠγάπησεν`, `ἀγαπᾶτε`, `ἀγάπης`), dispersant le score PMI actuel ;
  - Inversement, un même mot français (*amour* ou *aimer*) peut recouvrir plusieurs mots grecs distincts (`ἀγάπη` vs `φιλία`).
- **Amélioration** :
  - Aligner les versets `grc` (Textus Receptus) et `he` (WLC) avec des lexiques ouverts morphologiques / numéros de **Strong** (ex. datasets morphologiques STEPBible / OpenGNT / morphhb compatibles MT+TR) ;
  - Calculer les signatures PMI et les recherches FTS5 sur les **lemmes** et **codes Strong**, permettant de tracer un thème par sa racine originale grecque/hébraïque dans les 14 langues.

### N2 — Recherche sémantique par embeddings quantifiés (`int8`) pré-calculés

- **Principe** : calculer une seule fois hors ligne (sur machine hôte) des embeddings multilingues tronqués en 256 dimensions (modèles Matryoshka comme `multilingual-e5` ou `BGE-M3`) sur les 31 102 versets et les 6 699 sujets, puis les quantifier en **`int8`** :
  - `31 102 × 256 octets ≈ 8 Mo` pour toute la Bible ;
  - `6 699 × 256 octets ≈ 1,7 Mo` pour tous les sujets.
- **Exécution sur Raspberry Pi** : stockage en `BLOB` dans SQLite et recherche par produit scalaire pur Python/C (`array`/`bytes` sans PyTorch ni FAISS), permettant de trouver des versets conceptuellement proches même lorsqu'aucun mot exact ne correspond dans FTS5.

### N3 — Graphe des renvois croisés inter-versets (*Treasury of Scripture Knowledge* — TSK)

- **Problème résolu** : actuellement, la co-occurrence exige que deux sujets figurent dans le **même** verset. Or de grands thèmes bibliques se répondent **d'un livre ou d'un testament à l'autre** (citation d'Isaïe dans les Évangiles, typologie Exode ↔ Hébreux).
- **Approche** : ingérer les renvois croisés du domaine public *Treasury of Scripture Knowledge* (~340 000 paires $(v_1, v_2)$) pour calculer un second graphe d'arêtes **inter-versets / inter-testamentaires** : si le verset $v_1$ porte le sujet $A$ et renvoie à $v_2$ qui porte le sujet $B$, on quantifie le lien typologique $A \leftrightarrow B$ sur l'ensemble du canon.

### N4 — Péricopes et structure fine des discours (`Clear-Bible`)

- **Approche** : exploiter les métadonnées additionnelles déjà présentes dans `Clear-Bible` (`character_detail.semantic_data.tsv`, destinataires / interlocuteurs et niveaux d'enchâssement de citations) et un découpage canonique en péricopes :
  - Filtrer non seulement **qui parle** (*Jésus*, *Moïse*, *Pierre*), mais aussi **à qui** (*disciples*, *pharisiens*, *foules*, *Israël*) ;
  - Calculer des co-occurrences à l'échelle de la péricope ou d'une fenêtre glissante ($\pm 2$ versets) en complément de la co-occurrence stricte au verset.

---

## 4. Feuille de route recommandée

| Priorité | Piste | Type | Bénéfice utilisateur | Coût / Complexité | Impact Pi 3B |
|---|---|---|---|---|---|
| **1** | **L1** — Traduction & résumés de sujets | Agent custom *batch offline* | ✅ **Déployé (420 sujets prioritaires via `bible-topic-curator`)** — extensibles aux 7 713 | Très faible | Nul (statique en DB) |
| **2** | **N1** — Lemmes Grec TR / Hébreu WLC + Strong | NLP déterministe | ✅ **Déployé (`14 197` entrées Strong's, `31 097` versets MorphHB/SBLGNT + apparat `TR ↔ SBLGNT`)** | Moyen | Faible (index SQLite) |
| **3** | **N3** — Renvois croisés TSK (AT ↔ NT) | Graphe déterministe | Vrais ponts inter-livres | Faible | Faible (~15 Mo DB) |
| **4** | **L2 + L3** — Fusion doublons & typage des liens | Agent custom *batch offline* | ✅ **Déployé sur les 100 liens majeurs (`L3`)** · Fusion `L2` à faire | Moyen | Nul |
| **5** | **N2** — Embeddings quantifiés `int8` & UMAP 3D WebGL | Sémantique *offline* | ✅ **Déployé (`256-D` entités + `36 812` versets `64-D` UMAP WebGL + `20 000` mots IDF)** | Moyen | ~6 Mo RAM cache |
| **6** | **L4 + L5** — Péricopes LLM & `/api/ask` RAG | LLM hybride | Thèmes implicites & questions Q&R | Élevé + clé API pour RAG | Faible (API distante) |

---

## 5. Curation déployée via les agents custom Antigravity (`bible-topic-curator` & `bible-philology-extractor`)

L'architecture recommandée (**L1 + L3** en mode *batch offline*) est déployée via :
- **[.agents/agents/bible-topic-curator.md](../.agents/agents/bible-topic-curator.md)** & **[.agents/skills/bible-topic-enrichment/SKILL.md](../.agents/skills/bible-topic-enrichment/SKILL.md)** :
  - Exclusion automatique des plages OpenBible démesurées (`> 28` versets sur une même plage, soit `1 611` plages filtrées) et fusion des références *Nave's Topical Dictionary* (`7 713` sujets et `261 925` liens versets) ;
  - **420 sujets prioritaires** (`agent_curated_topics.json`) et **100 arêtes majeures typées** (`agent_typed_edges.json` : `fulfillment`, `contrast`, `cause_effect`, `complement`, `attribute`, `illustration`).
- **[.agents/agents/bible-philology-extractor.md](../.agents/agents/bible-philology-extractor.md)** & `google/langextract` (`1.7.2` dans `.venv`) :
  - **Ancrage strict `CharInterval(start_pos, end_pos)` ([langextract_pipeline.py](../bible_analysis/langextract_pipeline.py))** : correspondance verbatim (`match_exact`) ou normalisée sans diacritiques/nikud (`match_fuzzy` avec `ς → σ` et conservation exacte des bornes dans le texte original `WLC`, `TR1550`, `FOB`, `RV1909`, `Vamvas`, `KJV`). Tout extrait absent du verset est strictement rejeté (`0` hallucination tolérée).
  - **Résultat indexé dans SQLite** : **`183` divergences** (`97` passages curés par 4 sous-agents parallèles + scanner lexicographique `divergence_scanner.py`) réparties en `lexical_flattening` (`83`), `semantic_shift` (`40`), `theological_tension` (`38`), `ot_nt_quote_shift` (`20`) et `idiom_literalism` (`2`), avec **`688` spans `CharInterval` ancrés** et **`0` span rejeté**.
  - **Export officiel LangExtract** : sérialisation via `lx.io.save_annotated_documents` (`langextract_divergences.jsonl`) et rendu interactif via `lx.visualize()` (`langextract_audit_viz.html`, servi sur `/api/langextract/visualize`).
- **Commandes CLI** :
  - `.venv/bin/python -m bible_analysis refresh-topics` : recalcule `topics`, `topics_fts`, `verse_topics` et `topic_edges_global` en RAM (`/tmp`) ;
  - `.venv/bin/python -m bible_analysis build-divergences` : génère les JSONL/HTML LangExtract et insère `translation_divergences` + `langextract_spans` ;
  - `.venv/bin/python -m bible_analysis langextract-run` : exécute `lx.extract()` en direct sur un texte avec clé API si configurée.

---

## 6. Refonte du graphe thématique & Moteur de Prismes de lecture

1. **Lisibilité du graphe ([graph_canvas.js](../bible_analysis/web/graph_canvas.js))** :
   - **Trois dispositions** : `domain_clusters` (défaut : 16 domaines positionnés sur une orbite avec halos translucides et attraction douce intra-domaine), `radial` (anneaux de centralité) et `force` (gravité et répulsion de Coulomb renforcées).
   - **Élagage topologique des arêtes** : mode `backbone` par défaut combinant l'arbre couvrant maximal (**MST** de Kruskal) et les 2 liens les plus forts par nœud (~100–130 courbes lisibles au lieu de >350 segments entrecroisés), mode `typed` et mode `all`.
   - **Rendu & lisibilité** : courbes de Bézier quadratiques avec détection de clic/survol sur courbe, étiquettes pillules (`roundRect`) filtrées par détection de collision d'englobant écran, isolement immédiat au survol, filtre de nœud en temps réel et ajustement automatique `fitToScreen()`.
2. **Prismes de lecture ([prisms.py](../bible_analysis/prisms.py) & [repository.py](../bible_analysis/repository.py))** :
   - **10 prismes prédéfinis** (`love_mercy`, `wrath_punishment`, `duality_love_punishment`, `covenant_law`, `grace_faith`, `messianic_promise`, `justice_oppressed`, `translation_critical`, `impeccable_speech_logos`, `inner_freedom_detachment`) et **prismes personnalisés dynamiques** (y compris duel `"A vs B"`).
   - **Indexation FTS5 native** : conversion `_regex_pattern_to_fts` vers `verses_fts` (`unicode61 remove_diacritics 2`) et cache de pages `_prism_page_cache` permettant le scan des **96 livres (`36 812` entrées)** et l'agrégation en `< 1,8 s` à froid sur Raspberry Pi 3B.

---

## 7. Extension Multi-Traditions, Canons Étendus & Optimisation `book_topics`

1. **Registre canonique et courants de pensée ([traditions.py](../bible_analysis/traditions.py))** :
   - **13 traditions filtrables** (+ `"all"`) mappées vers `books` via `traditions` et `book_traditions` (`book_id 1..66` du socle `MT-TR-66` intact, `101..112` Deutérocanoniques & LXX alignés via `BibleNLP/ebible` `vref.txt` soit `5 271` versets sur `fra-francl`, `fra-frasbl`, `spa-spablm`, `grc-grcbrent`, `eng-engwebu`, et `201..218` représentant 18 corpus mondiaux avec `439` passages curés dans `world_traditions_corpus.json`).
   - **Détail des canons chrétiens & du judaïsme** : `protestant` & `evangelical` (`66` livres), `catholic` (`73` livres = `66 + 101..107`), `orthodox` & `christianity` (`78` livres = `66 + 101..112`), `judaism` (`40` livres = `39` Tanakh `MT` + `201 AVOT` *Pirkei Avot*, zéro verset NT).
   - **Tradition Toltèque & Droits d'auteur** : `202 TOL4` (*Les Accords Toltèques*) est rédigé exclusivement comme une **synthèse analytique et comparative originale** (aucune copie verbatim d'ouvrages modernes sous copyright), complétée par les discours nahuas anciens du domaine public (`203 HUEH` *Huehuetlahtolli*).
   - **Curation & Ingestion ([tradition-corpus-curator.md](../.agents/agents/tradition-corpus-curator.md) & [build_traditions.py](../bible_analysis/etl/build_traditions.py))** : commande `.venv/bin/python -m bible_analysis build-traditions` ingérant de manière idempotente `18 869` liens topic-verset étendus (`280 794` au total sur `7 713` sujets), `26` divergences comparatives et `94` spans `CharInterval` (portant l'audit global à `209` divergences et `782` spans), et `810 014` arêtes globales.
2. **Table d'agrégation matérialisée `book_topics` & Comparateur `tradition:<id>`** :
   - Pour maintenir des latences à froid `< 2,1 s` sur Raspberry Pi 3B (stockage USB `vfat`), la table `WITHOUT ROWID` **`book_topics(book_id, topic_id, verse_count, weight_sum)`** (`63 299` lignes) pré-agrège les comptes par livre contigu (`start_verse_id .. end_verse_id`), accélérant `/api/network?tradition=catholic` (`~2,0 s` à froid) et `/api/compare?left=tradition:catholic&right=tradition:protestant` (`20 s` → `0,90 s` à froid, `~0,14 s` en cache chaud).

---

## 8. Embeddings Corpus Complet (`gemini-embedding-001`) & Espace Conceptuel 3D

1. **Architecture hybride 256-D ([build_embeddings.py](../bible_analysis/etl/build_embeddings.py)) & CLI `build-embeddings`** :
   - **Ancres Vertex AI directes (`2 384` cartes textuelles)** : génération via `gemini-embedding-001` (`output_dimensionality=256`, Matryoshka normalisée $L_2$) sur les **`1 431` chapitres**, les **`900` sujets prioritaires** (curés + couverture équilibrée des 16 macro-domaines et des livres deutérocanoniques) et les **`53` personnages / penseurs** ; un repli déterministe hors ligne (`tfidf-svd-256`) reste disponible via `--backend svd` pour les tests isolés et les builds sans réseau.
   - **Synthèse vectorielle sur tout le corpus (`9 293` entités)** : fusion pondérée entre l'embedding direct du concept (`65 %`) et le barycentre des chapitres où il apparaît (`35 %`), interpolation barycentrique des sujets restants (`7 713` sujets au total), agrégation pondérée des **`96` livres** et alignement des **`53` personnages**.
2. **Projection 3D, Clustering & Quantification SQLite** :
   - **Variété 3D (`x, y, z`)** : initialisation spectrale par laplacien du graphe k-NN cosinus, mélangée à l'ACP 3D (*PCA*) et raffinée par ressorts/répulsion (avec interpolation barycentrique des sujets secondaires), garantissant à la fois une séparation globale lisible et une proximité fidèle des ponts conceptuels inter-traditions.
   - **16 Constellations & Index SQLite compact** : partitionnement par **K-Means sphérique** en `16` clusters (`cluster_id`), quantification **`int8` (`vec_q8`, 256 octets/entité)** pour calcul cosinus instantané en Python stdlib (`_q8_cosine`), et pré-calcul des **`137 570` voisins sémantiques** dans `embedding_neighbors` (tables `embedding_meta`, `concept_embeddings`, `embedding_neighbors`).
3. **API Stdlib & Rendu 3D natif ([embeddings_3d.js](../bible_analysis/web/embeddings_3d.js))** :
   - **Endpoints zéro dépendance ([repository.py](../bible_analysis/repository.py) & [server.py](../bible_analysis/server.py))** : `GET /api/embeddings/space` (modes `topics`, `chapters`, `books_personas`, `mixed`, recherche cosinus `?q=...` contextualisée avec ses voisins, filtrage transversal par tradition/testament/domaine) et `GET /api/embeddings/neighbors` (sujets, chapitres, livres et penseurs les plus proches avec aperçu textuel).
   - **Moteur Canvas 3D (`ConceptSpace3DCanvas`)** : projection perspective HTML5 Canvas 2D et WebGL, orbite sphérique, zoom molette/pincement, déplacement panoramique, inertie, vol animé fluide (`flyToPoint`), sphères ombrées et losanges pour les penseurs, coloration par domaine, constellation K-Means, tradition ou testament, et inspecteur latéral des correspondances inter-traditions.

---

## 9. UMAP 3D par Verset en WebGL, Interlinéaire Strong/SBLGNT & Accessibilité

1. **Projection UMAP 3D individuelle des `36 812` versets ([build_embeddings.py](../bible_analysis/etl/build_embeddings.py)) & Rendu WebGL ([embeddings_3d.js](../bible_analysis/web/embeddings_3d.js))** :
   - **Embeddings `64-D` (`gemini-embedding-001`)** générés en parallèle par lots avec reprise sur disque sur les `36 812` versets du corpus multi-traditions, fusionnés avec l'ancre chapitre et le barycentre thématique puis quantifiés en `int8` (`vec_q8`, `64 o/verset`).
   - **UMAP 3D déterministe (NumPy)** : graphe symétrisé `12-NN` pondéré (`sigma`), initialisation spectrale par laplacien normalisé (accélérée par `np.bincount`), optimisation SGD attractive/répulsive par arêtes, puis regroupement en **`24` constellations K-Means sphériques** (`verse_umap`, `verse_umap_clusters`).
   - **Transfert binaire compact & WebGL 60 FPS** : `GET /api/embeddings/verses-umap` sérialise chaque verset sur `16 octets` (`<IhhhHBBBB` en Base64 gzippé) ; le shader WebGL natif (avec HUD 2D superposé et repli 2D Canvas) affiche l'ensemble des `36 812` versets et les éclaire instantanément lors des requêtes libres.
   - **Projection de requêtes libres en Python stdlib (`vocab_embeddings`)** : les **`20 000` mots les plus informatifs** (`fr`, `es`, `el`, `en`) portent le barycentre pondéré IDF de leurs vecteurs verset `64-D` quantifiés `int8`. Une requête libre arbitraire (`?q=aimer+ses+ennemis+pardon`) est vectorisée à la volée en stdlib sans appel Vertex AI ni LLM au runtime.
2. **Interlinéaire Hébreu/Grec (`MorphHB` + `MorphGNT SBLGNT`) & Apparat `TR ↔ SBLGNT` ([morphology.py](../bible_analysis/morphology.py), [build_morphology.py](../bible_analysis/etl/build_morphology.py))** :
   - Indexation complète de **`14 197` entrées Strong's** (`H1..H8674`, `G1..G5624`) et **`31 097` versets analysés** (`verse_morphology`) avec décodage grammatical français (`Qal`, `Hiphil`, `aoriste actif indicatif`, etc.) en 100 % stdlib.
   - Ajout de la 15e édition **`grc_sbl`** (*SBLGNT*, `7 925` versets NT) en parallèle de `grc` (*Textus Receptus*) et création automatique de **`40` divergences `textual_variant`** ancrées (`249` divergences et `801` spans `CharInterval` au total).
3. **Accessibilité Inclusive & Export d'Étude ([repository.py](../bible_analysis/repository.py), [app.js](../bible_analysis/web/app.js))** :
   - Menu `♿` (typographie adaptée dyslexie + thème contraste élevé **WCAG AAA**), lecteur audio multilingue **Web Speech API** (`🔊`), vues tabulaires **ARIA** pour le Graphe 2D et l'Espace 3D (`📋 Table accessible`), export direct en **Markdown** (`GET /api/export/markdown` classant les lemmes pleins clés, divergences et échos UMAP 3D) et feuille `@media print` optimisée pour PDF.

---

## 10. Contextualisation Historique, Décontextualisation Orthogonale & Actualisation 2026

1. **Référentiel chrono-géographique & Wikipédia FR ([historical_data.py](../bible_analysis/historical_data.py), [build_context.py](../bible_analysis/etl/build_context.py))** :
   - Les **96 livres** (`103` segments incluant les découpages internes tels Ésaïe `1–39`/`40–55`/`56–66`, Daniel `1–6`/`7–12`, `217`/`218`) sont rattachés à **12 époques** et **10 foyers géographiques** avec coordonnées, régime politique, auditoire, crise historique et résumés Wikipédia FR (`CC BY-SA 4.0`, instantané hors-ligne dans `historical_contexts.json`).
   - L'endpoint `/api/topic/<id>/storyline` décompose tout thème en **anatomie fonctionnelle** (*Fondations, Pratique, Accomplissement, Tensions*), **étapes chrono-géographiques** rendues par [context_map.js](../bible_analysis/web/context_map.js) et **séparation Noyau invariant vs Enseignement situé**.
2. **Soustraction mathématique du contexte & Procrustes SO(3)** :
   - Les `133` cartes (`103` contextes + `6` profils 2026 + `24` pôles des `12` axes axiomatiques) sont encodées en `256-D`/`64-D` (`gemini-embedding-001` ou SVD aligné). Sur chaque verset `64-D` et entité `256-D`, on soustrait `v_proj = 0.65 (v·c_k)c_k + 0.35 U_ctx(U_ctx^T v)` suivie d'une ré-orthogonalisation locale de Gram-Schmidt contre `c_k` (`verse_umap_pure`, `concept_embeddings_pure`), garantissant l'orthogonalité au contexte source (`|v_pure · c_k| < 1e-4`).
   - La projection UMAP pure 3D est alignée sur le nuage brut par **rotation propre Procrustes `SO(3)`** ($\det R = +1$), permettant un morphing GPU WebGL 60 FPS `mix(aPos, aPosPure, uAlpha)` via le curseur `α` et l'extraction de `28 371` liens de convergences trans-époques et d'oppositions sur `12` axes polaires.
3. **Actualisation contemporaine 2026 (`fr_2026`, `us_2026`, `cn_2026`, `es_latam_2026`, `el_med_2026`, `neutral_2026`, [context_transposer.py](../bible_analysis/context_transposer.py))** :
   - Détection déterministe des schémas culturels antiques (`18` schémas dont `agronomy_seed_vineyard` et `banquet_lamp_pearl`), mesure de la charge contextuelle (`ctx_load_pct`) et projection de résonance `64-D` (`resonance_2026_pct`), offrant une lecture transposée en 2026 sans jamais altérer les textes originaux `MT-TR-66`.

---

## 11. Atelier & Atlas des Paraboles (`39` récits, *Māšāl*, *Parabolē* & Horizon 2026)

1. **Catalogue herméneutique stdlib ([parables.py](../bible_analysis/parables.py), [ANALYSE_DES_PARABOLES.md](ANALYSE_DES_PARABOLES.md))** :
   - **39 paraboles & allégories** (`4` AT *māšāl*, `28` Synoptiques, `2` figures johanniques, `5` sagesses comparées *Pirkei Avot* / Platon / *Tao Te King* / *Dhammapada*) structurées en **6 familles**, avec décodage à 4 niveaux (*Image matérielle antique*, *Choc d'auditoire*, *Noyau invariant*, *Table des métaphores*) et lectures dédiées sur `6` profils 2026.
   - **11e prisme (`parables_mashal`)** dans [prisms.py](../bible_analysis/prisms.py) pour le surlignage multilingue des métaphores paraboliques.
2. **Requêtage vectoriel ciblé (`64-D` pur) & routes API ([repository.py](../bible_analysis/repository.py), [server.py](../bible_analysis/server.py))** :
   - `BibleRepository._get_parables_analytics_store` interroge uniquement les plages des 39 paraboles en une requête SQL légère (latence à froid `< 1s`), agrège leurs centroïdes `64-D` bruts (`verse_umap`) et purs (`verse_umap_pure`), projette les `12` axes polaires, calcule la matrice `39 × 39` des paraboles sœurs et extrait jusqu'à `6` échos doctrinaux non-paraboliques dans d'autres livres (`teaching_echoes`).
   - Exposition via `GET /api/parables`, `GET /api/parables/<parable_id>`, enrichissement `chapter_parables` sur `/api/passage`, section paraboles sur `/api/export/markdown`, et atelier responsive desktop/mobile `#parablesModal` relié au lecteur (`📖 Lire dans le chapitre`) et à l'espace WebGL (`🌌 Localiser en 3D`).
