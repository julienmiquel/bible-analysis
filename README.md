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

## 3. Visualisation de Graphe, Prismes de Lecture & Audit LangExtract

L'application combine un **socle déterministe et SQLite/FTS5** (zéro LLM en temps réel, zéro hallucination sur les textes `MT-TR-66`) avec deux couches d'analyse sémantique et philologique produites hors ligne :

1. **Ancrage canonique Sujet ↔ Verset** : les sujets d'OpenBible (après filtrage des plages démesurées `> 28` versets) et les références USFM explicites extraites de *Nave's Topical Dictionary* sont projetés sur la grille `verse_id` `1..31102` (`7 713` sujets, `261 925` liens versets), garantissant une correspondance exacte entre les 14 langues.
2. **Graphe thématique lisible (`TopicGraphCanvas`)** : disposition par **grappes de 16 domaines** (`domain_clusters`), orbite radiale (`radial`) ou ressorts libres (`force`), élagage topologique par **ossature MST + Top-2** (`backbone`), relations sémantiques curées (`typed`) ou complètes (`all`), courbes de Bézier quadratiques, étiquettes pillules anti-chevauchement, zoom et recherche instantanée.
3. **Prismes de lecture théologiques & lexicaux (`bible_analysis/prisms.py`)** : **8 prismes prédéfinis** (dont *Amour & Miséricorde*, *Dieu qui punit & Colère*, *Dualité Amour ↔ Châtiment*, *Traductions discutables*) et prismes libres simples ou duals (`"amour vs jugement"`), distribués sur les 66 livres via FTS5 et surlignés au caractère près (`CharInterval`).
4. **Détection des traductions inexactes & incohérences avec [`google/langextract`](https://github.com/google/langextract)** :
   - Agent philologique [.agents/agents/bible-philology-extractor.md](.agents/agents/bible-philology-extractor.md) (`97` passages curés) complété par le scanner corpus (`bible_analysis/divergence_scanner.py`) → **`183` divergences** et **`688` spans `CharInterval` validés** (`0` span rejeté) entre hébreu `WLC`, grec `TR1550`/`LXX`, `FOB`, `RV1909` et `KJV` ;
   - Export officiel `lx.io.save_annotated_documents` ([`langextract_divergences.jsonl`](bible_analysis/data_curated/langextract_divergences.jsonl)) et rapport interactif `lx.visualize()` ([`/api/langextract/visualize`](http://localhost:8085/api/langextract/visualize)).
5. **Curation multilingue (`bible-topic-curator`)** : **420 sujets prioritaires** et **100 arêtes de co-occurrence typées** (`fulfillment`, `contrast`, `cause_effect`, `complement`, `attribute`, `illustration`), calculées sur versets partagés (`807 593` arêtes globales).

> Voir la documentation complète dans **[docs/METHODOLOGIE_ET_EVOLUTIONS.md](docs/METHODOLOGIE_ET_EVOLUTIONS.md)** pour le détail des formules, le pipeline LangExtract et les pistes d'évolution.

---

## 4. Démarrage Rapide

Les dépendances de base sont en Python standard library ; l'audit interactif `langextract` s'appuie sur le virtualenv isolé `.venv` (`uv pip install langextract`, exclu de Git). Les données volumineuses sont stockées hors du dépôt dans `data/` (pointant vers `/mnt/usb_vfat/bible-analysis`).

```bash
# 1. Télécharger le corpus MT-TR-66 et construire la base SQLite
python3 -m bible_analysis ingest --tier full

# 2. Générer et ancrer les divergences LangExtract (JSONL, HTML & tables SQLite)
.venv/bin/python -m bible_analysis build-divergences

# 3. Auditer l'homogénéité MT-TR-66 et la couverture des personnages
.venv/bin/python -m bible_analysis validate

# 4. Lancer l'interface web interactive (port 8085 par défaut)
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
