---
name: bible-topic-enrichment
description: Procédure d'extraction, de curation parallèle par l'agent custom bible-topic-curator et d'injection atomique des sujets multilingues (FR/ES/EL) et relations sémantiques dans bible_analysis.db.
---

# Enrichissement Thématique via `bible-topic-curator`

Ce skill décrit le workflow de traitement des données topiques du corpus `MT-TR-66` par l'agent custom Antigravity `bible-topic-curator`.

## Étapes du pipeline

1. **Audit & filtrage des sources** (`bible_analysis/etl/parse_topics.py`) :
   - Exclusion des plages OpenBible démesurées (`> 28` versets sur une seule plage) et du bruit anachronique manifeste.
   - Extraction des références canoniques USFM depuis `NavesTopicalDictionary.csv` pour enrichir les thèmes classiques (*Alliance / Covenant*, *Foi*, *Grâce*, *Amour*, etc.).
2. **Génération des lots d'entrée** :
   - Extraire les sujets non encore curés prioritaires (top global, top par macro-domaine et top par personnage) avec leurs mots-clés PMI (`fr/es/el/grc`) et 2 extraits `FOB`.
   - Extraire les paires de co-occurrence majeures avec leurs versets partagés.
3. **Curation parallèle par sous-agents `bible-topic-curator`** :
   - Lancer en parallèle les lots de curation de sujets et de typage d'arêtes avec l'agent `.agents/agents/bible-topic-curator.md`.
4. **Validation & fusion** :
   - Valider chaque JSON produit (schéma, `domain_id` parmi les 16 autorisés, `relation_type` parmi les 6 types autorisés, absence de valeurs vides).
   - Fusionner dans `bible_analysis/data_curated/agent_curated_topics.json` et `bible_analysis/data_curated/agent_typed_edges.json`.
5. **Rechargement rapide de la base & validation** :
   - Exécuter `python3 -m bible_analysis refresh-topics` puis `python3 -m bible_analysis validate`.
   - Exécuter `BIBLE_RUN_CORPUS_TESTS=1 python3 -m unittest discover -s tests -p "test_*.py" -v`.
