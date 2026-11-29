# Bible Analysis — Atlas Thématique Multilingue (MT-TR-66)

**Bible Analysis** est un projet local d'exploration thématique, linguistique et canonique de la Bible dans **14 langues alignées**, avec une priorité complète sur le **Français (`fr`)**, l'**Espagnol (`es`)** et le **Grec (`el` moderne complet + `grc` Koïné original)**.

Il permet de visualiser les **liens entre tous les sujets topiques**, d'observer précisément **à quel endroit de la Bible chaque thème s'applique et se croise avec d'autres**, et de filtrer l'ensemble des analyses par :
- **Testament** (`Ancien Testament`, `Nouveau Testament`, ou Bible complète) ;
- **Livre individuel** (les 66 livres canoniques de la Genèse à l'Apocalypse) ;
- **Personnage biblique** et ses propos / écrits (ex. **Moïse**, **Jésus**, **Jean**, **Luc**, **Pierre**, **Paul**, **David**, **Dieu**, etc.).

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

## 3. Méthodologie d'Analyse, Curation par Agent & Pistes d'Évolution

L'application combine un **socle déterministe et statistique** (zéro LLM en temps réel, zéro hallucination sur les textes `MT-TR-66`) avec une **couche d'enrichissement sémantique produite hors ligne par un agent custom Antigravity** :

1. **Ancrage canonique Sujet ↔ Verset** : les sujets d'OpenBible (après filtrage des plages démesurées `> 28` versets) et les références USFM explicites extraites de *Nave's Topical Dictionary* sont projetés sur la grille `verse_id` `1..31102` (`7 713` sujets, `261 925` liens versets), garantissant une correspondance exacte entre les 14 langues.
2. **Signatures lexicales multilingues (`PMI × √TF`)** : extraction des 5 mots-clés les plus discriminants par sujet en `fr`, `es`, `el`, `grc` et `en` après retrait des diacritiques et des mots-outils bibliques.
3. **Curation multilingue via l'agent custom Antigravity (`bible-topic-curator`)** :
   - Définition persistante de l'agent dans [.agents/agents/bible-topic-curator.md](.agents/agents/bible-topic-curator.md) et procédure dans [.agents/skills/bible-topic-enrichment/SKILL.md](.agents/skills/bible-topic-enrichment/SKILL.md) ;
   - Traitement parallèle de **420 sujets prioritaires** (`16` requêtes anachroniques exclues, titres idiomatiques `FR / ES / EL` conformes à `Ostervald / RV1909 / Vamvas`, reclassement dans les `16` macro-domaines et résumés `summary_fr` stockés dans `bible_analysis/data_curated/agent_curated_topics.json`) ;
   - Typage sémantique des **100 principales relations de co-occurrence** (`fulfillment`, `contrast`, `cause_effect`, `complement`, `attribute`, `illustration` + `rationale_fr` stockés dans `bible_analysis/data_curated/agent_typed_edges.json`).
4. **Co-occurrences, carte canonique & comparateur** : liens calculés sur versets partagés (Jaccard, PMI) — soit `807 593` arêtes globales ou intersection dynamique sous filtre — plus log-odds lissé pour la comparaison entre personnages ou testaments.

> Voir la documentation complète dans **[docs/METHODOLOGIE_ET_EVOLUTIONS.md](docs/METHODOLOGIE_ET_EVOLUTIONS.md)** pour le détail des formules, l'architecture de curation et les pistes d'évolution (lemmatisation Grec TR / Hébreu WLC, embeddings quantifiés `int8`, renvois croisés TSK, GraphRAG `/api/ask`).

---

## 4. Démarrage Rapide

Zéro dépendance externe requise (Python 3.11+ standard library uniquement). Les données volumineuses sont stockées hors du dépôt Git dans `data/` (pointant vers `/mnt/usb_vfat/bible-analysis` lorsqu'une clé USB est montée).

```bash
# 1. Télécharger le corpus MT-TR-66 et construire la base SQLite
python3 -m bible_analysis ingest --tier full

# 2. Auditer l'homogénéité MT-TR-66 et la couverture des personnages
python3 -m bible_analysis validate

# 3. Lancer l'interface web interactive (port 8085 par défaut)
python3 -m bible_analysis serve --port 8085
```

Ouvrir ensuite **<http://localhost:8085>** (ou **<http://dietpi.lan:8085>** sur le réseau local).

### Commandes CLI complémentaires

```bash
# Statistiques du corpus
python3 -m bible_analysis stats

# Re-calculer rapidement les sujets et co-occurrences curées sans re-parser les 14 Bibles
python3 -m bible_analysis refresh-topics

# Interroger les thèmes abordés par un personnage depuis le terminal
python3 -m bible_analysis query --persona jesus --q amour --limit 10

# Exécuter les tests unitaires et d'intégration
python3 -m unittest discover -s tests -p "test_*.py" -v
```
