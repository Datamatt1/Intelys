# Intelys

Intelys est une application de découverte de livres conçue par Luisa, Sara, Zoubert et Matthieu dans le cadre d’un projet de formation Data Analyst. L’équipe a imaginé un service pour un réseau de médiathèques rurales de la Creuse. À partir d’un livre qu’un lecteur a aimé, l’application l’aide à trouver sa prochaine lecture.

## Ce que propose l’application

- **Accueil** · Chercher un titre ou un auteur et découvrir une sélection de livres.
- **Recommandation** · Choisir un livre et découvrir des ouvrages proches par leurs sujets, leurs résumés ou les deux. Les ouvrages recommandés ont reçu au moins quatre notes.
- **Catalogue** · Explorer les livres, les trier et consulter leurs fiches et celles de leurs auteurs.
- **Stats** · Explorer les livres les plus lus, les mieux notés et la répartition des ouvrages par auteur et par genre.
- **À propos** · Retrouver la démarche du projet, les sources et l’équipe.

## Démarrer en local

Depuis la racine du dépôt, avec Python 3.13 :

```sh
python -m pip install -r requirements.txt
python -m streamlit run interface/streamlit.py
```

Le fichier [Lancer_Intelys.bat](Lancer_Intelys.bat) permet aussi de démarrer l’application sous Windows.

## Déployer sur Streamlit Community Cloud

Créer une application sur [share.streamlit.io](https://share.streamlit.io/) avec les réglages ci-dessous.

| Réglage | Valeur |
| --- | --- |
| Dépôt | `Datamatt1/Intelys` |
| Branche | `main` |
| Fichier principal | `interface/streamlit.py` |
| Version de Python | `3.13`, dans les paramètres avancés |

Le catalogue, les fiches auteurs et les vecteurs de résumés sont fournis dans [data/final/](data/final/). Streamlit charge ces fichiers au lancement ou à l’ouverture des pages concernées. Les vecteurs sont calculés à l’avance, ce qui évite de télécharger et d’exécuter le modèle de langage au démarrage. Toute modification des identifiants ou des résumés du catalogue doit être accompagnée des vecteurs correspondants.

## Travail de l’équipe et archives

| Je veux voir… | Où chercher |
| --- | --- |
| Le parcours des données, du nettoyage à l’évaluation | [Documentation du pipeline](pipeline/README.md) |
| Les scripts et les fichiers issus du nettoyage | [Scripts de nettoyage](pipeline/scripts/nettoyage/) · [Fichiers nettoyés](pipeline/data/nettoyees/) |
| La jointure, le filtrage et les requêtes exploratoires | [Jointures et filtres](pipeline/scripts/jointures/) · [Requêtes DuckDB](pipeline/data/SQL/requetes.py) |
| Les exports du sprint et les grilles d’évaluation | [Données intermédiaires et évaluations](pipeline/data/final/) · [Script d’évaluation](pipeline/evaluation_recommandations.py) |
| Le code utilisé par l’application finale | [Moteur de recommandation](moteur.py) · [Interface Streamlit](interface/) |
| L’état de `main` avant l’intégration de l’application | [Consulter le commit historique](https://github.com/Datamatt1/Intelys/tree/b3e44468b4c8771867a70850464ad7a3d284f5b6) |

Le jeu de données provient d’un extrait d’[Open Library](https://openlibrary.org/developers/dumps) fourni pour la formation. Les couvertures sont affichées via [Open Library Covers](https://openlibrary.org/dev/docs/api/covers).
