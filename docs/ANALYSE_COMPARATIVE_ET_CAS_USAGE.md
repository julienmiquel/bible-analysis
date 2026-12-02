# Analyse comparative, Bilan Critique & Cas d'Usage Théologiques et Pastoraux

> Évaluation positionnelle de **`bible-analysis`** face aux plateformes et projets open-source / commerciaux d'étude biblique, accompagnée de parcours concrets pour l'**étude théologique critique** et l'**accessibilité universelle de la Parole et des Commandements**.

---

## 1. Analyse comparative des projets similaires

L'écosystème numérique d'étude des Écritures se répartit aujourd'hui entre quatre grandes familles : les **logiciels d'exégèse interlinéaire**, les **environnements de linguistique computationnelle**, les **bibliothèques intertextuelles communautaires**, et une nouvelle vague d'**outils fondés sur les embeddings et les LLM (RAG)**.

### 1.1 Matrice comparative multi-critères

| Projet / Écosystème | Architecture & Runtime | Langues alignées | Canons & Traditions | Morphologie mot-à-mot | Graphe 2D | Espace 3D sémantique | Audit traductions (`CharInterval`) | Prismes dialectiques | Sobriété / Hors-ligne | Licence & Coût |
|---|---|---|---|---|---|---|---|---|---|---|
| **`bible-analysis` (ce projet)** | **Python stdlib + SQLite/FTS5 + WebGL / Canvas 2D/3D** | **15 éditions** (`fr`, `es`, `el`, `grc`, `grc_sbl` SBLGNT, `he`, `en`, `ar`, `zh`, etc.) | **13 traditions** (`66` / `73` / `78` / `40` livres + 18 œuvres mondiales = **96 livres**) | **Complète** (**14 197** Strong HE/GRC + morphologie sur **31 097** versets) | Oui (**MST + Top-2**, 7 713 sujets + table ARIA) | Oui (**UMAP WebGL 36 812 versets 64-D** + **9 293 entités 256-D** + requête libre **20 000 mots**) | Oui (**249** divergences, **801** spans LangExtract + apparat **TR ↔ SBLGNT**) | Oui (**10** prismes + duaux libres `"A vs B"`) | **Totale** (Pi 3B `< 1,6 s`, Cloud Run Free Tier `~204 Mio`, export `.md`/PDF, TTS + `♿` AAA) | **MIT** (Gratuit) |
| **STEP Bible** (`TyndaleHouse/step`) | Java + Lucene + Web | Multi-traductions + lexiques | Canon biblique + LXX / apocryphes | **Complète** (Strong, morphologie HE/GRC) | Non | Non | Notes lexicales ponctuelles | Non | Oui (Desktop) / Serveur Java lourd | BSD / CC (Gratuit) |
| **The SWORD Project / CrossWire** (*BibleTime*, *Xiphos*, *Ezra*) | C++ + modules OSIS/USFM | Centaines de modules séparés | Modules canoniques & deutérocanoniques | Via modules Strong optionnels | Non | Non | Commentaires classiques | Non | **Totale** (Desktop/Mobile) | GPL (Gratuit) |
| **Text-Fabric + BHSA / MACULA** (`ETCBC` / `Clear-Bible`) | Python scientifique + graphes de traits | Hébreu (`WLC`), Grec (`NT`) | Canon hébraïque / grec | **Référence académique** (syntaxe & référents) | Scripts / Notebooks | Non | Bas niveau (arbres syntaxiques) | Scripts Python | Oui (Machine chercheur) | MIT / CC BY (Gratuit) |
| **Sefaria** (`Sefaria-Project`) | Django + MongoDB + React | Hébreu / Araméen / Anglais (+ traductions partielles) | **Tanakh + Talmud + Midrash + Halakha** | Partielle (dictionnaires Jastrow/BDB) | Cartes de liens | Non | Commentaires rabbiniques | Feuilles thématiques | Lourde (MongoDB + Elastic/Node) | Affero GPL (Gratuit) |
| **`NathanGuilhot/bibleembedded`** & **`The-Holy-Bible`** | Node/TS + WebGL/UMAP ou PyQt5 + Plotly | Anglais (`KJV` principalement) | Canon 66 livres (`KJV`) | Non | Plotly / D3 | Oui (`31 102` versets `KJV` en WebGL) | Non | Non | Dépend d'API OpenRouter pour générer | Open-source |
| **Compagnons RAG (`berea`, `biblos`, `open-scripture-intelligence`)** | FastAPI/Streamlit + `pgvector`/Chroma + Claude/GPT | Principalement Anglais (+ grec lexique pour `biblos`) | Canon 66 livres (+ Pères dans `biblos`) | Limitée (`biblos`) | Graphe radial local (`berea`) | Non | Non (risque de reformulation LLM) | Via prompts RAG | Dépendance API LLM payante | Open-source + Coûts API |
| **Suites commerciales** (*Logos*, *Accordance*) | Applications natives lourdes + Cloud propriétaire | Des dizaines de langues | Exhaustif + patristique & Qumrân | **Complète** | Réseaux curés | Non | Apparats critiques multi-éditions | Recherches booléennes avancées | Lourde (Go de stockage) | Propriétaire (**300 € à > 2 000 €**) |

### 1.2 Positionnement distinctif par rapport à chaque famille

1. **Par rapport à STEP Bible et CrossWire/SWORD** : STEP Bible et les clients SWORD (*Ezra Bible App*, *Xiphos*) excellent dans la **lecture linéaire assistée par dictionnaire Strong** mot à mot. En revanche, ils n'offrent ni cartographie macroscopique des thèmes (`backbone` MST sur 7 713 concepts), ni lecture dialectique par prismes FTS5, ni mise en perspective sémantique 3D entre canons et traditions philosophiques.
2. **Par rapport à Text-Fabric (`BHSA`) et `Clear-Bible / MACULA`** : ce sont les références absolues pour la **linguistique formelle et syntaxique** (arbres de constituants, clauses hébraïques, participant tracking). Leur public est principalement celui des chercheurs sachant coder en Python. `bible-analysis` réutilise d'ailleurs les données de locuteurs `Clear-Bible/speaker-quotations` tout en les exposant dans une interface web interactive accessible sans écrire de code.
3. **Par rapport à Sefaria** : Sefaria est inégalé pour relier le Tanakh à la littérature rabbinique (Talmud, Rachi, Rambam), mais requiert une infrastructure serveur conséquente (MongoDB, Python/Django, Node) et reste centré sur le corpus juif. `bible-analysis` propose un périmètre comparatif œcuménique et inter-traditions (jusqu'à la philosophie grecque et aux traditions sapientielles mondiales) tenant dans une **base SQLite unique immuable**.
4. **Par rapport aux visualiseurs vectoriels récents (`bibleembedded`, `The-Holy-Bible`)** : `bibleembedded` projette individuellement les 31 102 versets de la *King James Version* via UMAP en WebGL, ce qui est remarquable pour explorer la proximité phrase à phrase en anglais. Mais ces projets restent **monolingues (`KJV`)**, dépourvus d'alignement hébreu/grec, sans filtrage multi-canons (`66/73/78/40`) ni détection des biais de traduction.
5. **Par rapport aux assistants RAG (`berea`, `biblos`)** : les architectures RAG interrogent un LLM en temps réel pour synthétiser des réponses. Elles apportent souplesse conversationnelle mais souffrent de deux risques majeurs en théologie : les **hallucinations de citations** et le **coût/latence par requête**. `bible-analysis` adopte le paradigme inverse : **intelligence calculée hors ligne et ancrée (`LangExtract` + `gemini-embedding-001`), exécution 100 % déterministe au runtime**.

```mermaid
flowchart LR
    A["Linguistique formelle\n(Text-Fabric, BHSA, MACULA)"] --- M["Position de bible-analysis\nAtlas multilingue, audit LangExtract,\nprismes dialectiques & 3D frugale"]
    B["Lecteurs exégétiques\n(STEP Bible, SWORD, Logos)"] --- M
    C["Bibliothèques d'intertextualité\n(Sefaria, OpenBible.info)"] --- M
    D["IA & Vecteurs\n(bibleembedded, RAG berea/biblos)"] --- M
```

---

## 2. Points forts et points faibles du projet

### 2.1 Points forts

1. **Socle canonique rigoureux et apparat critique transparent (`MT-TR-66` + `SBLGNT`)** : alliant 39 livres de l'Ancien Testament (Texte Massorétique `WLC` à `23 011` versets) et 27 livres du Nouveau Testament (*Textus Receptus* contrôlé sur `16/16` versets diagnostiques) complétés en parallèle par l'édition critique alexandrine **`grc_sbl` (`SBLGNT`, `7 925` versets)**, l'indexation canonique `verse_id 1..31102` ([canon.py](../bible_analysis/canon.py)) aligne **15 éditions simultanément sans dérive ni mélange silencieux**.
2. **Séparation stricte entre canons religieux et traditions mondiales** : `96` livres (`36 812` entrées) structurés en **13 traditions filtrables** (`protestant`/`evangelical` 66, `catholic` 73, `orthodox` 78, `judaism` 40 sans aucun verset du NT, plus `toltec`, `greek_philosophy`, `stoicism`, `taoism`, `buddhism`, `hinduism`, `islam_sufism`, `confucianism`). Les œuvres modernes sous copyright (comme `202 TOL4`) sont traitées exclusivement par **synthèses analytiques originales** et alignées éthiquement dans [LICENSE](../LICENSE).
3. **Architecture « zéro hallucination » et frugalité extrême au runtime** : le serveur HTTP ([server.py](../bible_analysis/server.py)) et le dépôt SQLite ([repository.py](../bible_analysis/repository.py)) reposent sur la **bibliothèque standard Python uniquement** (aucun appel LLM, aucune dépendance PyTorch/NumPy au runtime), exploitant FTS5 (`unicode61 remove_diacritics 2`), la table matérialisée `book_topics` et des vecteurs quantifiés `int8` (`vec_q8`). Résultat : **< 1,8 s** en requête UMAP 3D ou Markdown sur Google Cloud Run Free Tier (`~204 Mio` d'image, `512 MiB` RAM, compression `gzip`, `min-instances=0`) avec démo publique ouverte : https://bible-analysis-lj6pnv7fna-uc.a.run.app.
4. **Audit philologique ancré (`google/langextract`) & Interlinéaire MorphHB/SBLGNT** : [langextract_pipeline.py](../bible_analysis/langextract_pipeline.py), [divergence_scanner.py](../bible_analysis/divergence_scanner.py) et [build_morphology.py](../bible_analysis/etl/build_morphology.py) exposent **249 divergences** (dont `40` variantes manuscrites `TR ↔ SBLGNT`), **801 spans `CharInterval` vérifiés**, **`14 197` entrées Strong's** et l'analyse mot à mot de **`31 097` versets** en hébreu et grec.
5. **Représentations complémentaires des idées (Graphe 2D + Carte + WebGL UMAP 3D)** :
   - **Graphe 2D lisible** ([graph_canvas.js](../bible_analysis/web/graph_canvas.js)) : élagage topologique **MST de Kruskal** + 2 arêtes fortes par nœud (`backbone`) sur `7 713` sujets, `16` macro-domaines et `810 014` arêtes globales ;
   - **Carte canonique** ([bible_map.js](../bible_analysis/web/bible_map.js)) : matrice thermique thèmes × livres et arcs inter-testamentaires ;
   - **Espace Sémantique 3D WebGL (`🌌 Espace 3D`)** ([embeddings_3d.js](../bible_analysis/web/embeddings_3d.js), [build_embeddings.py](../bible_analysis/etl/build_embeddings.py)) : projection UMAP 3D WebGL individuelle des **`36 812` versets** (`64-D` `gemini-embedding-001`, `24` constellations, requête libre `20 000` mots `vocab_embeddings`) complétant la vue des **`9 293` entités `256-D`**.
6. **Prismes de lecture dialectiques simples et duaux** ([prisms.py](../bible_analysis/prisms.py)) : **10 prismes préconfigurés** (dont le prisme bi-polaire `duality_love_punishment` confrontant sur les mêmes versets *Amour/Miséricorde* et *Colère/Jugement*) ainsi que des requêtes duales libres `"A vs B"` pour éviter les lectures univoques ou hors contexte.
7. **Attribution énonciative des locuteurs (`53` figures)** : séparation nette entre paroles directes (`spoken`, issues de `Clear-Bible` avec désambiguïsation Saül/Paul et Jean l'Apôtre/Jean-Baptiste), livres attribués (`authored`), union des deux (`propos`) et mentions narratives (`mentioned`), couplée au comparateur log-odds `/api/compare`.
8. **Accessibilité universelle (`♿` WCAG AAA, audio TTS `🔊`, tables ARIA `📋`) & Export d'étude (`.md` / PDF)** : navigation adaptative mobile (`FR / ES / EL / EN`), police dyslexie, contraste élevé, synthèse vocale multilingue, tableaux accessibles clavier pour les graphes 2D/3D et export direct en fiches Markdown et PDF imprimables.

### 2.2 Points faibles et limites actuelles

1. **Analyse morphologique centrée sur le canon biblique hébreu/grec (`1..66`)** : si les `31 097` versets du Tanakh hébreu (`MorphHB`) et du Nouveau Testament grec (`MorphGNT SBLGNT`) disposent désormais du lemme, du code Strong (`14 197` entrées) et de la morphologie mot à mot, les deutérocanoniques/LXX (`101..112`) et les textes de traditions mondiales (`201..218`) restent sans glose morphologique mot à mot (bien qu'alignés dans l'UMAP 3D).
2. **Recherche sémantique libre par dictionnaire pondéré `vocab_embeddings` (`20 000` tokens)** : l'indexation hors-ligne des `20 000` racines lexicales projette en `64-D` toute requête libre sans coût d'API au runtime, mais ne capture pas encore les négations syntaxiques complexes comme le ferait un ré-encodeur neuronal *cross-encoder* en direct.
3. **Traductions vernaculaires limitées aux licences libres/ouvertes** : les traductions modernes très répandues en liturgie francophone ou anglophone sous copyright (*TOB*, *Bible de Jérusalem*, *Nouvelle Français Courant*, *NRSVue*) ne peuvent pas être redistribuées ; le corpus s'appuie sur *Ostervald / Darbys / eBible libres* (`fr`), *KJV / WEB* (`en`), *RV1909* (`es`), *Vamvas* (`el`), etc.
4. **Couverture curée des divergences philologiques (`249` entrées dont `40` variantes `TR ↔ SBLGNT`)** : bien que méthodologiquement rigoureux (`801` spans `CharInterval` vérifiés à 100 %), l'audit constitue un socle curé et extensible plutôt qu'un apparat exhaustif de chaque variante mineure de *Nestle-Aland 28* ou de *Qumrân*.
5. **Échantillonnage ciblé des traditions philosophiques et religieuses externes** : les `18` corpus complémentaires (`book_id 201..218`) comptent `439` passages clés représentatifs pour le dialogue comparatif, et non le texte intégral des dialogues de Platon, du Talmud ou du Coran.
6. **Statut stateless sans comptes utilisateurs** : par choix d'hébergement sobre en lecture seule (`BIBLE_DB_IMMUTABLE=1`), les fiches sont exportables en Markdown (`📥 Fiche .md`) ou PDF (`🖨️ PDF`) en local, mais aucune annotation personnelle n'est stockée côté serveur.

---

## 3. Cas d'utilisation pour l'étude théologique

### T1. Exégèse lexicale et critique des traductions
- **Outils mobilisés** : prisme `translation_critical`, onglet **Divergences**, rapport `/api/langextract/visualize`, comparateur parallèle `fr` + `grc` + `he` + `en`.
- **Mise en pratique** :
  - Examiner l'aplatissement de *ἀγαπάω* (*agapaō*, amour don de soi/alliance) et *φιλῶ* (*philō*, amitié/affection) en « aimer » dans **Jean 21:15-17** ;
  - Contrôler le passage hébreu *נָחַם* (*nacham*, se repentir / s'émouvoir) dans **1 Samuel 15:29**, ou l'écart sémantique entre Texte Massorétique hébreu et Septante grecque (`grc-grcbrent`) sur les prophéties d'**Ésaïe 7:14** (*almah* / *parthenos*) ou les **Psaumes** ;
  - Vérifier visuellement chaque terme incriminé grâce aux intervalles exacts `CharInterval` sans jamais perdre le fil contextuel du chapitre.

### T2. Théologie biblique dialectique (prévenir le *proof-texting*)
- **Outils mobilisés** : prisme bi-polaire `duality_love_punishment` et prismes libres `"A vs B"` (`"grâce vs loi"`, `"foi vs œuvres"`, `"crainte vs espérance"`).
- **Mise en pratique** :
  - Ouvrir **Exode 34**, **Osée 11**, **Jonas 4** ou **Romains 11** sous le prisme duel *Amour (vert) ↔ Châtiment (rouge)* : le lecteur constate empiriquement dans un même chapitre — parfois dans un même verset comme Exode 34:6-7 — la coexistence de la *ḥesed* (bonté fidèle) et de la justice rétributive, empêchant toute caricature marcionite (« Dieu colérique de l'AT » vs « Dieu d'amour du NT ») ;
  - Croiser **Romains 3**, **Éphésiens 2** et **Jacques 2** avec `grace_faith` et `"foi vs oeuvres"` pour replacer le débat paulinien et jacobite dans leurs contextes lexicaux distincts.

### T3. Théologie œcuménique et dialogue inter-confessionnel / judéo-chrétien
- **Outils mobilisés** : sélecteur de traditions (`protestant`, `evangelical`, `catholic`, `orthodox`, `judaism`, `christianity`) + comparateur statistique `/api/compare` (`tradition:catholic` vs `tradition:protestant`, `tradition:judaism` vs `tradition:christianity`).
- **Mise en pratique** :
  - Mesurer par **log-odds lissé** quels thèmes émergent spécifiquement des **7 livres deutérocanoniques** (*Sagesse*, *Siracide*, *Tobie*, *Judith*, *1-2 Maccabées*, *Baruch* = canon catholique à 73 livres) ou des **12 livres LXX** (canon orthodoxe à 78 livres) par rapport au canon de 66 livres ;
  - Explorer le canon juif (`judaism`, 39 livres `MT` + *Pirkei Avot*, 0 verset NT) en parallèle avec les Évangiles pour situer les enseignements rabbiniques du Ier siècle face au Sermon sur la montagne.

### T4. Théologie énonciative (analyse par locuteurs et auteurs)
- **Outils mobilisés** : filtre Personnages (`spoken` vs `authored` vs `propos` vs `mentioned`) et comparateur `persona:moses` vs `persona:jesus`, `persona:paul` vs `persona:peter` ou `persona:john_apostle`.
- **Mise en pratique** :
  - Distinguer rigoureusement ce que Jésus **dit directement** (`spoken`, `1 949` versets) de la théologie épistolaire paulinienne (`2 196` versets) ou de la tradition johannique ;
  - Suivre la continuité structurante entre les discours attribués à Moïse (`5 866` versets) et les citations ou réinterprétations qu'en font les apôtres et Jésus.

### T5. Cartographie sémantique inter-traditions en 3D (`🌌 Espace 3D`)
- **Outils mobilisés** : modes `topics`, `chapters`, `books_personas` et `mixed`, recherche `?q=logos`, inspecteur des voisins cosinus (`/api/embeddings/neighbors`).
- **Mise en pratique** :
  - Interroger `?q=logos` et visualiser dans l'espace 256-D la façon dont **Jean 1**, **Proverbes 8**, **Sagesse**, l'**Apologie de Socrate** (`Platon`), **Épictète**, **Pirkei Avot** et la synthèse du **1er Accord Toltèque** convergent autour de la souveraineté de la parole vraie, tout en mesurant leur distance avec les constellations purement cultuelles ou apocalyptiques.

### T6. Recherche reproductible en séminaire (CLI & API REST)
- **Outils mobilisés** : CLI (`python3 -m bible_analysis query`, `langextract-run`) et endpoints JSON (`/api/network`, `/api/compare`, `/api/embeddings/neighbors`).
- **Mise en pratique** : extraire en quelques secondes des corpus de versets multilingues reproductibles pour un mémoire, une prédication exégétique ou une grille d'étude biblique de groupe.

---

## 4. Cas d'utilisation pour l'accessibilité de la Parole et des Commandements

Rendre la Parole et les Commandements accessibles ne signifie pas en appauvrir le sens, mais **lever quatre barrières concrètes** : la barrière théologique (commandements perçus comme arbitraires ou isolés), la barrière linguistique, la barrière cognitive/mobile et la barrière matérielle.

### A1. Comprendre le sens, le cœur et la cohérence des Commandements
Souvent lus comme une liste sèche d'interdits détachés de l'histoire du salut, les commandements retrouvent ici leur ossature relationnelle en combinant trois outils :
1. **Prisme `law_covenant` (*Loi, Alliance & Sainteté*)** : relie immédiatement **Exode 20** (le Décalogue donné *après* le préambule de délivrance « Je suis l'Éternel ton Dieu qui t'ai fait sortir du pays d'Égypte, de la maison de servitude ») à l'Alliance du Sinaï (**Exode 24**), à la promesse d'une loi écrite sur le cœur (**Jérémie 31:31-34**) et à son accomplissement dans **Hébreux 8** et **Galates 3**.
2. **Prisme `love_mercy` & Graphe `backbone` MST** : permet de visualiser autour des nœuds centraux que le double commandement résumé par Jésus (**Matthieu 22:36-40**, citant **Deutéronome 6:4-5** et **Lévitique 19:18**) irrigue l'ensemble du réseau thématique (`love-god`, `love-your-neighbor`, `10-commandments`, `obedience`).
3. **Prisme `justice_oppressed` (*Justice, Pauvres & Opprimés*)** : met au premier plan la finalité sociale des commandements bibliques (protection de la veuve, de l'orphelin, du journalier et de l'étranger dans le Code de l'Alliance, **Amos 5**, **Michée 6:8**, **Ésaïe 58** et **Jacques 5**), rendant immédiatement perceptible que l'éthique biblique unit culte et justice concrète.

### A2. Relier Décalogue, Sermon sur la montagne et éthique quotidienne de la parole
- En croisant le filtre `persona:moses` et `persona:jesus` puis le prisme `impeccable_speech_logos`, un animateur ou lecteur découvre comment le commandement « Tu ne porteras point de faux témoignage contre ton prochain » s'approfondit dans **Matthieu 5**, **Proverbes 18** (« La mort et la vie sont au pouvoir de la langue ») et **Jacques 3**, et trouve un écho pédagogique universel jusque dans le dialogue socratique ou la sagesse toltèque (*parole impeccable*).
- Le prisme duel `duality_love_punishment` aide également à désamorcer les blocages fréquents devant les textes difficiles de jugement en montrant comment l'avertissement prophétique appelle toujours au retour et à la vie (**Osée 11**, **Jonas 4**).

### A3. Accessibilité linguistique et pastorale interculturelle (14 langues alignées)
- Dans des paroisses cosmopolites, des familles bilingues, des groupes d'accueil de migrants ou des communautés d'étude internationales, chacun lit le **même verset canonique** simultanément en français, arabe, chinois, espagnol, portugais, russe, coréen, anglais, allemand, italien, polonais, grec ou hébreu — garantissant une compréhension directe dans sa langue maternelle sans perdre la référence commune de la discussion.

### A4. Accessibilité cognitive et découverte progressive sur mobile
- Beaucoup de lecteurs novices abandonnent devant un texte de plus de 31 000 versets sans repères. Sur téléphone (barre tactile dédiée en bas d'écran à 6 onglets), l'interface inverse la courbe d'apprentissage :
  1. Partir d'une **question de vie ou d'un thème familier** dans le Graphe ou l'Espace 3D (*pardon*, *justice*, *angoisse*, *sagesse*) ;
  2. Cliquer sur un chapitre phare (`peak_chapters`) proposé par le prisme ;
  3. Lire directement les versets concernés avec **mots-clés surlignés en contexte**, puis élargir aux chapitres voisins.

### A5. Accessibilité économique et géographique hors-ligne (« Serveur Biblique de Poche »)
- Parce que l'application tient sur une carte SD et un disque USB sur **Raspberry Pi (`:8085`)** sans connexion Internet permanente ni licence logicielle coûteuse, une église locale, un foyer étudiant, une école biblique rurale ou une aumônerie (hôpital, prison, zone isolée) peut partager un point d'accès Wi-Fi local donnant accès à des dizaines de participants simultanés depuis leur simple navigateur mobile.

### A6. Parcours clés en main pour groupes d'étude, catéchèse et médiation

| Parcours thématique | Tradition | Prisme recommandé | Vue principale | Chapitres phares d'entrée |
|---|---|---|---|---|
| **Cœur du Décalogue & Alliance** | `christianity` ou `judaism` | `law_covenant` | Lecteur + Graphe | Exode 20, Exode 24, Deut. 6, Jérémie 31, Hébreux 8 |
| **Le plus grand Commandement** | `all` ou `christianity` | `love_mercy` | Espace 3D + Lecteur | Deut. 6, Lév. 19, Matthieu 22, 1 Cor. 13, 1 Jean 4 |
| **Foi vivante & Justice sociale** | `christianity` | `justice_oppressed` | Carte canonique + Lecteur | Exode 22, Amos 5, Michée 6, Ésaïe 58, Luc 6, Jacques 2 & 5 |
| **Éthique de la parole & Vérité** | `all` (comparatif) | `impeccable_speech_logos` | Espace 3D (`?q=logos`) | Exode 20:16, Proverbes 18, Jean 1, Jacques 3, Pirkei Avot 1, Accords Toltèques 1 |
| **Miséricorde vs Jugement divin** | `christianity` | `duality_love_punishment` | Graphe + Lecteur duel | Exode 34, Osée 11, Jonas 4, Romains 11, Hébreux 12 |
| **Grâce gratuite et obéissance** | `protestant` / `catholic` | `grace_faith` + `law_covenant` | Comparateur (`tradition:catholic` vs `protestant`) | Romains 3, Galates 3, Éphésiens 2, Jacques 2 |
| **Liberté intérieure & Détachement** | `all` | `inner_freedom_detachment` | Espace 3D (`books_personas`) | Philippiens 4, Matthieu 6, Épictète 1, Marc Aurèle 1, Accords Toltèques 2 |
| **Comprendre pourquoi les Bibles traduisent différemment** | `christianity` | `translation_critical` | Divergences (`CharInterval`) | Jean 21, Matthieu 16, 1 Samuel 15, Ésaïe 7, Actes 15 |

```mermaid
flowchart TD
    U["Lecteur, catéchumène ou chercheur"] --> Q{"Point d'entrée"}
    Q -->|"Par un thème de vie"| G["Graphe 2D MST ou Espace 3D\n(16 domaines / 16 constellations)"]
    Q -->|"Par les Commandements"| P["Prismes fts5\n(law_covenant / love_mercy / justice_oppressed)"]
    Q -->|"Par un dialogue inter-traditions"| T["Filtre 13 traditions +\nComparateur log-odds"]
    Q -->|"Par un doute de traduction"| D["Audit LangExtract CharInterval\n(209 divergences, HE/GRC/FR/EN)"]
    G --> L["Lecteur multilingue aligné\n(14 langues, mobile & hors-ligne)"]
    P --> L
    T --> L
    D --> L
```

---

## 5. État d'avancement des 5 chantiers majeurs (Théologie & Accessibilité)

Les cinq chantiers identifiés lors de l'audit initial sont désormais **intégrés et déployés** (en local et sur Cloud Run) avec projection individuelle des versets via UMAP en WebGL :

1. ✅ **Intégré — Interlinéaire morphologique hébreu/grec (`MorphHB` + `MorphGNT` + Strong's)** : `14 197` entrées Strong's (`H1..H8674`, `G1..G5624`) et `31 097` versets analysés mot à mot avec modale lexicale et décodage grammatical français dans le lecteur parallèle et fluide.
2. ✅ **Intégré — Accessibilité inclusive WCAG AAA, audio TTS & lecture dyslexie** : vues tabulaires navigables au clavier (`📋 Table accessible`) pour le Graphe 2D et l'Espace 3D, menu `♿` (espacement Dyslexie + contraste élevé WCAG AAA) et synthèse vocale multilingue Web Speech API (`🔊 Écouter`).
3. ✅ **Intégré — Carnets d'étude & export de fiches paroissiales (Markdown / PDF)** : bouton `📥 Fiche .md` (`GET /api/export/markdown` incluant textes parallèles, lexique Strong's classé par fréquence sémantique, audit `CharInterval`, apparat `TR ↔ SBLGNT` et échos UMAP 3D) et feuille d'impression `🖨️ PDF` (`@media print`).
4. ✅ **Intégré — Apparat critique grec Alexandrin ↔ Textus Receptus (`grc_sbl`)** : intégration complète des `7 925` versets du Nouveau Testament `SBLGNT` (`grc_sbl`) en parallèle de `grc` (`TR`) avec `40` variantes textuelles `textual_variant` signalées dans le lecteur interlinéaire et l'onglet Divergences (`249` divergences, `801` spans `CharInterval`).
5. ✅ **Intégré — UMAP 3D WebGL sur `36 812` versets & Index de recherche sémantique libre (`vocab_embeddings`)** : projection UMAP 3D individuelle en WebGL 60 FPS des `36 812` versets (`64-D` `gemini-embedding-001`, `24` constellations) couplée à la vectorisation libre `int8` sur `20 000` mots pondérés IDF sans aucun appel API ni LLM au runtime.
6. ✅ **Intégré — Contextualisation Historique Wikipédia, Décontextualisation Orthogonale & Mode Actualisé 2026** : `103` fiches chrono-géographiques (`12` époques, `10` foyers, carte SVG interactive), modale **Récit & Appropriation du concept** (`fondations / pratique / accomplissement / tensions` + noyau invariant vs situé), morphing WebGL `α ∈ [0, 1]` après soustraction SVD + Gram-Schmidt et alignement Procrustes `SO(3)`, comparateur polaire sur `12` axes (`28 371` liens) et lecture actualisée 2026 (`fr_2026`, `us_2026`, `cn_2026`, `es_latam_2026`, `el_med_2026`, `neutral_2026`).
