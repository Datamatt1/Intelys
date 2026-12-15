# Pipeline de données et expérimentations

Ce dossier conserve le travail du sprint intermédiaire. Les chemins ci-dessous sont relatifs à `pipeline/`. L’application utilise les fichiers de la [version finale](../data/final/) à la racine du dépôt.

## Parcours des données

| Étape | Fichiers |
| --- | --- |
| Nettoyer les fiches livres et auteurs, les liens livres-auteurs et les sujets | [Scripts de nettoyage](scripts/nettoyage/) · [CSV nettoyés](data/nettoyees/) |
| Joindre les données sur `work_id` et `author_id`, regrouper les sujets et filtrer le corpus | [jointure.py](scripts/jointures/jointure.py) · [livres_complet.csv](data/final/livres_complet.csv) · [livres_filtre.csv](data/final/livres_filtre.csv) |
| Préparer le premier corpus de recommandation | [filtrage2.py](scripts/jointures/filtrage2.py) · [oeuvres.csv du sprint](data/final/oeuvres.csv) |
| Explorer les notes et interroger le corpus avec DuckDB | [Analyse des notes](scripts/analyses/analyse_notes.py) · [Requêtes DuckDB](data/SQL/requetes.py) |
| Comparer les recommandations par sujets, par résumés et avec les deux critères | [Script d’évaluation](evaluation_recommandations.py) · [Grille de pertinence](data/final/evaluation_votes_a_noter.csv) · [Clé de la grille](data/final/evaluation_votes_cle.csv) · [Tests par triplets](data/final/evaluation_triplets.csv) |

Les fichiers `*_a_noter.csv` sont des grilles destinées à l’évaluation de la pertinence. Les fichiers `*_cle.csv` permettent de retrouver le modèle et le rang associés aux paires. [Les exports du sprint](data/final/) contiennent aussi les grilles des premières variantes.

## Rejouer les étapes

Les scripts historiques lisent et écrivent des chemins relatifs à `pipeline/`. Pour régénérer les exports à partir des quatre CSV nettoyés fournis, partir d’une copie du dossier de travail. Les commandes écrivent dans `pipeline/data/final/`.

```sh
cd pipeline
python scripts/jointures/jointure.py
python scripts/jointures/filtrage2.py
```

Pour repartir du nettoyage, il faut disposer de l’extrait source de la formation. Voir [les cinq fichiers attendus](data/sources/README.md). Les scripts d’analyse et d’évaluation utilisent selon le cas Matplotlib, DuckDB ou Sentence Transformers. L’évaluation historique peut télécharger un modèle et réécrire des grilles. Ces dépendances et cette génération sont indépendantes du démarrage de Streamlit.

L’archive de travail originale `projet(2).zip` conserve aussi les données sources et la base locale `livres_complet.db`. Le dépôt contient les CSV nettoyés et les exports intermédiaires utiles pour lire la démarche.
