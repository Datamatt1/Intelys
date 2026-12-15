from pathlib import Path
from math import ceil
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.neighbors import NearestNeighbors
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.preprocessing import normalize
from sentence_transformers import SentenceTransformer

pd.set_option("display.max_columns", None)

# Nombre de notes strictement supérieur à 3 (4 notes ou plus).
nb_votes_min = 3
livres_1 = pd.read_csv("data/final/oeuvres.csv", dtype={"isbn13": "string", "isbn13_fr": "string"})

# print(livres_1.shape)
# print(livres_1[livres_1["titre"] == "Johnny got his gun"])


# ============================================================
# 1 - ANCIENNE METHODE : FILTRES PANDAS
# ============================================================
# On conserve les filtres d'origine pour comparer cette méthode au KNN.

filtre1 = (livres_1["genre"] == "histoire")
filtre2 = (livres_1["note_moyenne"] > 4)

# Récupérer les sujets du livre de référence et compter les sujets communs.
sujets_reference = livres_1.loc[livres_1["titre"] == "Johnny got his gun", "sujet"].unique()
sujets_communs = livres_1[livres_1["sujet"].isin(sujets_reference)]
nb_sujets_communs = sujets_communs.groupby("work_id")["sujet"].nunique()
livres_compatibles = nb_sujets_communs[nb_sujets_communs >= 2].index

filtre3 = (livres_1["work_id"].isin(livres_compatibles))
filtre4 = (livres_1["work_id"] != "OL2269514W")
filtre5 = (livres_1["nb_notes"] > nb_votes_min)

recommandation1 = livres_1[filtre1 & filtre2 & filtre3 & filtre4 & filtre5].sort_values("note_moyenne", ascending=False)
recommandation1 = recommandation1.drop_duplicates(subset="work_id")
# print(recommandation1.head())


# ============================================================
# 2 - PREPARATION DES DONNEES POUR LE KNN
# ============================================================

id_reference = "OL2269514W"  # Johnny got his gun
note_min = 3
nombre_voisins = 15
nombre_recommandations = 5

livre_reference = livres_1[livres_1["work_id"] == id_reference]
genre_reference = livre_reference["genre"].iloc[0]

print("Livre de référence :", livre_reference["titre"].iloc[0])
print("Genre :", genre_reference)
print("Sujets :", livre_reference["sujet"].unique())

# On ne compare que les livres du même genre ayant des sujets.
livres_genre = livres_1[livres_1["genre"] == genre_reference]
livres_genre = livres_genre.dropna(subset=["sujet"])

# Crosstab : une ligne par livre, une colonne par sujet.
# 0 = sujet absent, 1 = sujet présent (clip évite de compter les doublons).
X = pd.crosstab(livres_genre["work_id"], livres_genre["sujet"]).clip(upper=1)
# print(X.head())
print("Dimensions de X :", X.shape)

# Tableau des informations des livres, dans le même ordre que X.
# On retire la colonne sujet car elle ne contiendrait qu'un sujet par livre.
livres_uniques = livres_genre.drop_duplicates(subset="work_id").set_index("work_id")
livres_uniques = livres_uniques.loc[X.index].drop(columns="sujet")

# Les notes ne font pas partie de X : elles servent uniquement de filtre.
filtre_note = (
    (livres_uniques["note_moyenne"] > note_min)
    & (livres_uniques["nb_notes"] > nb_votes_min)
)
filtre_reference = (livres_uniques.index != id_reference)
candidats = livres_uniques[filtre_note & filtre_reference]

X_candidats = X.loc[candidats.index]
X_reference = X.loc[[id_reference]]  # Doubles crochets : tableau à 2 dimensions.


# ============================================================
# 3 - PREMIER KNN : 15 VOISINS, 5 RECOMMANDATIONS
# ============================================================

# Pas de y : on ne prédit rien, on cherche les vecteurs les plus proches.
knn = NearestNeighbors(n_neighbors=min(nombre_voisins, len(candidats)), metric="cosine")
knn.fit(X_candidats)

# kneighbors renvoie les distances et les positions dans X_candidats.
distances, indices = knn.kneighbors(X_reference)
voisins = candidats.iloc[indices[0]].copy()
voisins["distance"] = distances[0]
voisins["similarite"] = (1 - voisins["distance"]).clip(0, 1)

# Multiplier les vecteurs binaires : 1 * 1 = un sujet commun.
voisins["nb_sujets_communs"] = (X.loc[voisins.index] * X_reference.iloc[0]).sum(axis=1)
voisins = voisins[voisins["nb_sujets_communs"] > 0]

# Tirer 5 livres différents au hasard (ou moins si nécessaire).
recommandations_knn = voisins.sample(n=min(nombre_recommandations, len(voisins)))

print("\n15 PLUS PROCHES VOISINS (jusqu'à 15)")
print(voisins[["titre", "note_moyenne", "similarite", "nb_sujets_communs"]].round(3).to_string(index=False))
print("\nRECOMMANDATIONS ALEATOIRES")
print(recommandations_knn[["titre", "note_moyenne", "similarite"]].round(3).to_string(index=False))


# ============================================================
# 4 - COMPARAISON DES DISTANCES EUCLIDIENNE ET COSINUS
# ============================================================
# On compare le nombre de sujets communs, pas les distances brutes,
# car les deux métriques n'ont pas la même échelle.

for metrique in ["euclidean", "cosine"]:
    knn = NearestNeighbors(n_neighbors=min(nombre_voisins, len(candidats)), metric=metrique)
    knn.fit(X_candidats)
    distances, indices = knn.kneighbors(X_reference)

    resultat = candidats.iloc[indices[0]].copy()
    resultat["distance"] = distances[0]
    resultat["sujets_communs"] = (X.loc[resultat.index] * X_reference.iloc[0]).sum(axis=1)

    print("\nMETRIQUE :", metrique)
    print(resultat[["titre", "note_moyenne", "distance", "sujets_communs"]].round(3).to_string(index=False))
    print("Moyenne des sujets communs :", resultat["sujets_communs"].mean())


# ============================================================
# 5 - COMPARAISON DE K SUR UN LIVRE
# ============================================================
# Comme en cours, on teste plusieurs paramètres dans une boucle.

lignes = []
for k in [5, 10, 15, 20, 25, 30, 40, 50]:
    if len(candidats) < k:
        continue

    knn = NearestNeighbors(n_neighbors=k, metric="cosine")
    knn.fit(X_candidats)
    distances, indices = knn.kneighbors(X_reference)

    resultat = candidats.iloc[indices[0]].copy()
    resultat["similarite"] = (1 - distances[0]).clip(0, 1)
    resultat["sujets_communs"] = (X.loc[resultat.index] * X_reference.iloc[0]).sum(axis=1)

    # Une ligne de résultats pour chaque valeur de K.
    lignes.append({
        "K": k,
        "similarite_moyenne": resultat["similarite"].mean(),
        "similarite_min": resultat["similarite"].min(),
        "sujets_communs_moyenne": resultat["sujets_communs"].mean(),
        "note_moyenne": resultat["note_moyenne"].mean()
    })

comparaison_knn = pd.DataFrame(lignes).round(3)
print("\nCOMPARAISON DE K SUR LE LIVRE DE REFERENCE")
print(comparaison_knn)

plt.figure(figsize=(10, 5))
plt.plot(comparaison_knn["K"], comparaison_knn["similarite_moyenne"], marker="o", label="Similarité moyenne")
plt.plot(comparaison_knn["K"], comparaison_knn["similarite_min"], marker="o", label="Similarité minimale")
plt.title("Influence du nombre de voisins sur la similarité")
plt.xlabel("Nombre de voisins (K)")
plt.ylabel("Similarité")
plt.legend()
plt.grid(alpha=0.3)


# ============================================================
# 6 - TESTS SUR 20 LIVRES PAR GENRE
# ============================================================
# On teste jusqu'à 80 livres pour ne pas choisir K à partir d'un seul.
# random_state=42 permet de retrouver les mêmes livres à chaque test.

resultats_tests = []
genres = ["policier", "histoire", "pratique", "science-fiction"]
valeurs_k = [5, 10, 15, 20, 25, 30]

for genre in genres:
    livres_genre = livres_1[livres_1["genre"] == genre].dropna(subset=["sujet"])
    X_genre = pd.crosstab(livres_genre["work_id"], livres_genre["sujet"]).clip(upper=1)
    livres_uniques = livres_genre.drop_duplicates(subset="work_id").set_index("work_id")
    livres_uniques = livres_uniques.loc[X_genre.index]

    livres_test = livres_uniques.sample(n=min(20, len(livres_uniques)), random_state=42)

    for id_livre in livres_test.index:
        X_reference_test = X_genre.loc[[id_livre]]
        filtre_note = (
            (livres_uniques["note_moyenne"] > note_min)
            & (livres_uniques["nb_notes"] > nb_votes_min)
        )
        filtre_reference = (livres_uniques.index != id_livre)
        candidats_test = livres_uniques[filtre_note & filtre_reference]
        X_candidats_test = X_genre.loc[candidats_test.index]

        for k in valeurs_k:
            if len(candidats_test) < k:
                continue

            knn = NearestNeighbors(n_neighbors=k, metric="cosine")
            knn.fit(X_candidats_test)
            distances, indices = knn.kneighbors(X_reference_test)

            voisins_test = candidats_test.iloc[indices[0]].copy()
            voisins_test["similarite"] = (1 - distances[0]).clip(0, 1)
            voisins_test["sujets_communs"] = (X_genre.loc[voisins_test.index] * X_reference_test.iloc[0]).sum(axis=1)

            resultats_tests.append({
                "genre": genre,
                "titre": livres_uniques.loc[id_livre, "titre"],
                "K": k,
                "similarite_moyenne": voisins_test["similarite"].mean(),
                "similarite_min": voisins_test["similarite"].min(),
                "sujets_communs": voisins_test["sujets_communs"].mean(),
                "note_moyenne": voisins_test["note_moyenne"].mean(),
                "nb_voisins_pertinents": (voisins_test["sujets_communs"] > 0).sum()
            })

comparaison_complete = pd.DataFrame(resultats_tests)
# print(comparaison_complete.round(3))

# Moyennes pour chaque K, tous genres confondus, puis par genre.
comparaison_globale = comparaison_complete.groupby("K").agg({
    "similarite_moyenne": "mean",
    "similarite_min": "mean",
    "sujets_communs": "mean",
    "note_moyenne": "mean",
    "nb_voisins_pertinents": "mean"
}).round(3)
print("\nCOMPARAISON GLOBALE")
print(comparaison_globale)

comparaison_genres = comparaison_complete.groupby(["genre", "K"]).agg({
    "similarite_moyenne": "mean",
    "similarite_min": "mean",
    "sujets_communs": "mean",
    "note_moyenne": "mean",
    "nb_voisins_pertinents": "mean"
}).round(3)
# print(comparaison_genres)

# Un livre est considéré recommandable si au moins 5 voisins ont un sujet commun.
# Ce taux n'est pas une accuracy et exclut les livres sans sujet et les K ignorés.
comparaison_complete["recommandation_possible"] = (comparaison_complete["nb_voisins_pertinents"] >= 5)
taux_reussite = comparaison_complete.groupby(["genre", "K"])["recommandation_possible"].mean() * 100
print("\nCAPACITE A FOURNIR 5 RECOMMANDATIONS (%)")
print(taux_reussite.round(2))

# Graphique : une courbe par genre.
plt.figure(figsize=(12, 6))
for genre in genres:
    donnees = comparaison_complete[comparaison_complete["genre"] == genre]
    moyennes = donnees.groupby("K")["similarite_moyenne"].mean()
    plt.plot(moyennes.index, moyennes.values, marker="o", label=genre)

plt.title("Influence de K sur la similarité selon le genre")
plt.xlabel("Nombre de voisins (K)")
plt.ylabel("Similarité moyenne")
plt.xticks(valeurs_k)
plt.legend()
plt.grid(alpha=0.3)


# ============================================================
# 7 - FONCTION FINALE DE RECOMMANDATION
# ============================================================
# Même méthode que les parties 2 et 3, mais pour n'importe quel work_id.
# Cette fonction pourra être appelée plus tard depuis Streamlit.

def chercher_voisins_sujets(id_reference, minimum_notes=0, nombre_voisins=None):
    livre_reference = livres_1[livres_1["work_id"] == id_reference]
    if livre_reference.empty:
        print("Livre introuvable.")
        return pd.DataFrame()

    genre_reference = livre_reference["genre"].iloc[0]

    # Les tests montrent que la catégorie pratique nécessite un K plus petit.
    if nombre_voisins is None:
        nombre_voisins = 10 if genre_reference == "pratique" else 15

    livres_genre = livres_1[livres_1["genre"] == genre_reference].dropna(subset=["sujet"])
    X = pd.crosstab(livres_genre["work_id"], livres_genre["sujet"]).clip(upper=1)

    if id_reference not in X.index:
        print("Le livre ne possède aucun sujet.")
        return pd.DataFrame()

    livres_uniques = livres_genre.drop_duplicates(subset="work_id").set_index("work_id")
    livres_uniques = livres_uniques.loc[X.index].drop(columns="sujet")

    filtre_note = (

        (livres_uniques["note_moyenne"] > note_min)

        & (livres_uniques["nb_notes"] > nb_votes_min)

    )
    filtre_reference = (livres_uniques.index != id_reference)
    candidats = livres_uniques[filtre_note & filtre_reference]

    # Facultatif : appliquer un minimum de notes encore plus restrictif.
    if minimum_notes > 0:
        candidats = candidats[candidats["nb_notes"] >= minimum_notes]

    if candidats.empty:
        print("Aucun candidat disponible.")
        return pd.DataFrame()

    X_candidats = X.loc[candidats.index]
    X_reference = X.loc[[id_reference]]

    knn = NearestNeighbors(n_neighbors=min(nombre_voisins, len(candidats)), metric="cosine")
    knn.fit(X_candidats)
    distances, indices = knn.kneighbors(X_reference)

    voisins = candidats.iloc[indices[0]].copy()
    voisins["similarite"] = (1 - distances[0]).clip(0, 1)
    voisins["nb_sujets_communs"] = (X.loc[voisins.index] * X_reference.iloc[0]).sum(axis=1)
    voisins = voisins[voisins["nb_sujets_communs"] > 0]

    return voisins.sort_values("similarite", ascending=False, kind="stable")


# On conserve la fonction initiale pour comparer les modèles.
def recommander_livres(id_reference):
    voisins = chercher_voisins_sujets(id_reference)
    return voisins.sample(n=min(nombre_recommandations, len(voisins)))

# ============================================================
# 8 - NLP : VECTORISATION SEMANTIQUE DES RESUMES
# ============================================================

# Suppression des livres sans résumé et des doublons

livres_nlp = livres_1.dropna(subset=["resume"]).copy()
livres_nlp = livres_nlp[livres_nlp["resume"].str.strip() != ""]

livres_nlp = livres_nlp.drop_duplicates(subset="work_id")

livres_nlp = livres_nlp.set_index("work_id").drop(columns="sujet")


# Chargement du modèle NLP préentraîné (pas de nouvel entraînement).
# Le premier lancement télécharge le modèle ; les résumés sont encodés
# une seule fois par lancement, avant la boucle de recherche.

modele_nlp = SentenceTransformer("intfloat/multilingual-e5-small")


# Préparation des résumés
# Le préfixe "query: " est recommandé pour ce modèle
# lorsqu'on compare des textes entre eux.

resumes = ("query: " + livres_nlp["resume"]).tolist()


# Transformation des résumés en vecteurs numériques

embeddings = modele_nlp.encode(
    resumes,
    show_progress_bar=True,
    normalize_embeddings=True
)


# Construction de notre X

X_nlp = pd.DataFrame(
    embeddings,
    index=livres_nlp.index
)

print("\nDimensions de X_nlp :", X_nlp.shape)

# print(X_nlp.head())


# ============================================================
# 9 - FONCTION DE RECOMMANDATION SUR LES RESUMES
# ============================================================
# Même KNN que pour les sujets, mais X contient les embeddings.
# Le genre et la note restent des filtres, pas des variables du KNN.

def recommander_livres_nlp(id_reference):

    if id_reference not in livres_nlp.index:
        print("Livre introuvable ou sans résumé.")
        return pd.DataFrame()

    genre_reference = livres_nlp.loc[id_reference, "genre"]

    nombre_voisins = 15
    if genre_reference == "pratique":
        nombre_voisins = 10

    # Sélectionner les livres du même genre, avec une note moyenne > 3
    # et plus de 3 notes, en excluant le livre de référence.
    filtre_genre = (livres_nlp["genre"] == genre_reference)
    filtre_note = (
        (livres_nlp["note_moyenne"] > note_min)
        & (livres_nlp["nb_notes"] > nb_votes_min)
    )
    filtre_reference = (livres_nlp.index != id_reference)

    candidats = livres_nlp[filtre_genre & filtre_note & filtre_reference]

    if candidats.empty:
        print("Aucun candidat avec résumé disponible.")
        return pd.DataFrame()

    # Récupérer les embeddings correspondant aux livres sélectionnés.
    X_candidats = X_nlp.loc[candidats.index]
    X_reference = X_nlp.loc[[id_reference]]

    # Rechercher les voisins à partir du sens des résumés.
    knn = NearestNeighbors(
        n_neighbors=min(nombre_voisins, len(candidats)),
        metric="cosine"
    )

    knn.fit(X_candidats)
    distances, indices = knn.kneighbors(X_reference)

    voisins = candidats.iloc[indices[0]].copy()

    # La similarité cosinus des embeddings peut aller de -1 à 1.
    # Ce score n'est pas une probabilité ni une mesure de qualité.
    voisins["similarite"] = (1 - distances[0]).clip(-1, 1)

    # Tirer jusqu'à 5 livres différents parmi les plus proches.
    recommandations = voisins.sample(
        n=min(nombre_recommandations, len(voisins))
    )

    return recommandations


# ============================================================
# 10 - KNN HYBRIDE : SUJETS + RESUMES
# ============================================================

# On ne garde ici que les livres qui possèdent les deux informations.
# Les deux modèles précédents restent disponibles si une information manque.
livres_hybrides = livres_1.dropna(subset=["sujet"])
livres_hybrides = livres_hybrides[livres_hybrides["work_id"].isin(X_nlp.index)]

# Comme pour le premier KNN : une ligne par livre, une colonne par sujet.
X_sujets = pd.crosstab(livres_hybrides["work_id"], livres_hybrides["sujet"]).clip(upper=1)


# Construire un X qui combine les deux types de variables.
def creer_X_hybride(X_sujets, poids_sujets=0.5):

    poids_resume = 1 - poids_sujets

    # Aligner les embeddings sur les mêmes livres et dans le même ordre.
    X_resumes = X_nlp.loc[X_sujets.index]

    # Normalisation L2 : chaque vecteur a une longueur de 1.
    # Ainsi, ni les 384 variables du résumé ni le nombre de sujets
    # ne donnent automatiquement plus d'importance à un bloc.
    sujets_norm = pd.DataFrame(
        normalize(X_sujets), index=X_sujets.index, columns=X_sujets.columns
    )
    resumes_norm = pd.DataFrame(
        normalize(X_resumes), index=X_resumes.index, columns=X_resumes.columns
    )

    # La racine carrée des poids est nécessaire car le cosinus
    # utilise un produit scalaire : sqrt(p) * sqrt(p) = p.
    # Exemple : 50 % sujets + 50 % résumé.
    sujets_norm = sujets_norm * (poids_sujets ** 0.5)
    resumes_norm = resumes_norm * (poids_resume ** 0.5)

    # Préfixes pour distinguer les colonnes des deux blocs.
    # concat(axis=1) assemble les colonnes en un seul X.
    X_hybride = pd.concat([
        sujets_norm.add_prefix("sujet_"),
        resumes_norm.add_prefix("resume_")
    ], axis=1)

    return X_hybride


# Trois pondérations à comparer, sans décider à l'avance laquelle est meilleure.
# Les vecteurs sont calculés une seule fois avant la recherche interactive.
X_hybride_75 = creer_X_hybride(X_sujets, 0.75)
X_hybride_50 = creer_X_hybride(X_sujets, 0.50)
X_hybride_25 = creer_X_hybride(X_sujets, 0.25)

print("\nDimensions de X_hybride :", X_hybride_50.shape)


# On adapte le minimum de sujets communs au nombre de sujets du livre.
# Exemple : 1 sujet -> 1 commun ; 2 -> 2 ; 3 -> 2 ; 5 -> 3.
# 60 % est une hypothèse de départ, à évaluer avec la grille humaine.
# Si moins de 5 candidats passent, on réduit le seuil d'un sujet à la fois.
# Le seuil peut atteindre 0 : le résumé peut alors suffire.
def filtrer_sujets_adaptatif(candidats, id_reference):
    nombre_sujets_reference = int(X_sujets.loc[id_reference].sum())
    seuil_initial = ceil(nombre_sujets_reference * 0.60)

    communs = (X_sujets.loc[candidats.index] * X_sujets.loc[id_reference]).sum(axis=1)
    seuil = seuil_initial
    while seuil > 0 and (communs >= seuil).sum() < nombre_recommandations:
        seuil -= 1

    return candidats[communs >= seuil], seuil_initial, seuil


# Le KNN hybride reste à 50 % sujets / 50 % résumés par défaut.
# Le filtre adaptatif s'applique AVANT le KNN ; la note > 3 aussi.
# Le nombre de notes > nb_votes_min est également vérifié AVANT le KNN.
def chercher_voisins_hybrides(id_reference, X_hybride=X_hybride_50, nombre_voisins=None):

    if id_reference not in X_hybride.index:
        print("Le livre est introuvable ou ne possède pas de sujet et de résumé.")
        return pd.DataFrame()

    genre_reference = livres_nlp.loc[id_reference, "genre"]
    if nombre_voisins is None:
        nombre_voisins = 10 if genre_reference == "pratique" else 15

    livres_uniques = livres_nlp.loc[X_hybride.index]
    filtre_genre = (livres_uniques["genre"] == genre_reference)
    filtre_note = (
        (livres_uniques["note_moyenne"] > note_min)
        & (livres_uniques["nb_notes"] > nb_votes_min)
    )
    filtre_reference = (livres_uniques.index != id_reference)
    candidats = livres_uniques[filtre_genre & filtre_note & filtre_reference]

    if candidats.empty:
        print("Aucun candidat possédant les deux informations.")
        return pd.DataFrame()

    candidats, seuil_initial, seuil = filtrer_sujets_adaptatif(candidats, id_reference)

    X_candidats = X_hybride.loc[candidats.index]
    X_reference = X_hybride.loc[[id_reference]]

    knn = NearestNeighbors(
        n_neighbors=min(nombre_voisins, len(candidats)), metric="cosine"
    )
    knn.fit(X_candidats)
    distances, indices = knn.kneighbors(X_reference)

    voisins = candidats.iloc[indices[0]].copy()
    voisins["similarite"] = (1 - distances[0]).clip(-1, 1)
    voisins["similarite_sujets"] = cosine_similarity(
        X_sujets.loc[voisins.index], X_sujets.loc[[id_reference]]
    )[:, 0]
    voisins["similarite_resume"] = cosine_similarity(
        X_nlp.loc[voisins.index], X_nlp.loc[[id_reference]]
    )[:, 0]
    voisins["nb_sujets_communs"] = (
        X_sujets.loc[voisins.index] * X_sujets.loc[id_reference]
    ).sum(axis=1)
    voisins["seuil_initial"] = seuil_initial
    voisins["seuil_applique"] = seuil
    return voisins.sort_values("similarite", ascending=False, kind="stable")


# Le mode découverte du modèle hybride reste disponible séparément.
def recommander_livres_hybride(id_reference, X_hybride=X_hybride_50):
    voisins = chercher_voisins_hybrides(id_reference, X_hybride)
    return voisins.sample(n=min(nombre_recommandations, len(voisins)))


# ============================================================
# 11 - EVALUATION DU NLP : TRIPLETS DE PHRASES
# ============================================================
# Chaque triplet comporte une phrase de référence, un texte proche
# (positif) et un texte moins proche (négatif).
# Un test est réussi si la similarité positive dépasse la négative.
# Les exemples sont construits manuellement : ce n'est pas un benchmark
# indépendant. Ils testent notamment les synonymes, ambiguïtés et négations.

triplets = [
    (
        'policier',
        'synonymes',
        "Un détective enquête sur le meurtre d'une jeune femme.",
        "Un inspecteur cherche à élucider l'homicide d'une jeune femme.",
        'Un détective quitte la police pour ouvrir une boulangerie.',
    ),
    (
        'policier',
        'mêmes mots',
        'Un avocat défend un innocent accusé de meurtre.',
        "Un juriste tente de faire acquitter un homme injustement soupçonné d'assassinat.",
        'Un avocat écrit un manuel sur les démarches administratives.',
    ),
    (
        'policier',
        'intrigue',
        'A retired policeman investigates a string of disappearances in a village.',
        'A former detective tries to find several missing residents of a small town.',
        'A retired policeman writes a travel guide to picturesque villages.',
    ),
    (
        'policier',
        'ambiguïté',
        'A bank robber escapes after a failed heist.',
        'A thief flees when an attempted bank robbery goes wrong.',
        'A fisherman sits on the bank of a river and watches the water.',
    ),
    (
        'policier',
        'multilingue',
        'Une journaliste découvre un réseau de corruption en enquêtant sur un élu.',
        'A reporter uncovers a bribery scheme while investigating a politician.',
        'A journalist writes about the history of election campaigns.',
    ),
    (
        'policier',
        'rôles',
        'A woman searches for the killer of her missing sister.',
        "A young woman tries to identify the person responsible for her sister's death.",
        'A woman helps her sister write a cookbook.',
    ),
    (
        'histoire',
        'synonymes',
        'Un soldat traumatisé revient de la guerre.',
        'Un ancien combattant souffre de séquelles psychologiques après le conflit.',
        'Un manuel présente les armes utilisées pendant la guerre.',
    ),
    (
        'histoire',
        'événement',
        'Le récit décrit la chute de la monarchie pendant la Révolution française.',
        'Le livre retrace la fin de la royauté lors du soulèvement révolutionnaire en France.',
        'Le livre décrit les techniques de cuisine à la cour des rois de France.',
    ),
    (
        'histoire',
        'époque',
        'A family struggles to survive famine during the Great Depression.',
        'A household faces hunger and poverty during the economic crisis of the 1930s.',
        'A family enjoys a holiday in the countryside during the 1930s.',
    ),
    (
        'histoire',
        'multilingue',
        "Des civils fuient leur pays après le déclenchement d'une guerre.",
        'Civilians are forced to leave their homeland when an armed conflict begins.',
        'A guide explains how to plan a holiday abroad.',
    ),
    (
        'histoire',
        'négation',
        'The biography argues that the king never ordered the massacre.',
        'The author maintains that the monarch did not command the killings.',
        'The biography argues that the king personally ordered the massacre.',
    ),
    (
        'histoire',
        'rôles',
        'Une étude décrit la révolte des esclaves contre leurs propriétaires.',
        'Un ouvrage analyse le soulèvement des personnes asservies face aux maîtres.',
        'Une étude décrit comment des propriétaires exploitent un domaine agricole moderne.',
    ),
    (
        'science-fiction',
        'synonymes',
        'Un équipage découvre une civilisation extraterrestre sur une planète lointaine.',
        'Des explorateurs spatiaux rencontrent une société non humaine dans un monde éloigné.',
        'Un équipage réalise un documentaire sur les volcans terrestres.',
    ),
    (
        'science-fiction',
        'intrigue',
        'A time traveller changes the past and creates an alternate present.',
        'A person travels backwards in time, altering history and the current timeline.',
        'A historian studies records of past events without changing them.',
    ),
    (
        'science-fiction',
        'ambiguïté',
        'An android develops consciousness and questions its creators.',
        'A synthetic humanoid becomes self-aware and challenges the humans who built it.',
        'A user learns to install applications on an Android phone.',
    ),
    (
        'science-fiction',
        'multilingue',
        'Une société dystopique surveille en permanence ses citoyens.',
        "An oppressive future regime monitors every aspect of its citizens' lives.",
        'A city publishes a guide to public transportation.',
    ),
    (
        'science-fiction',
        'négation',
        'The spaceship crew discovers that the planet is not inhabited.',
        'The explorers find no signs of living inhabitants on the world.',
        'The spaceship crew discovers that the planet is inhabited.',
    ),
    (
        'science-fiction',
        'rôles',
        "Une intelligence artificielle prend le contrôle d'une station spatiale.",
        "Un système autonome s'empare du commandement d'un habitat orbital.",
        "Un ingénieur répare les panneaux solaires d'une station spatiale.",
    ),
    (
        'pratique',
        'synonymes',
        'Un guide apprend à maîtriser ses dépenses et à épargner.',
        "Un manuel explique comment gérer son budget et mettre de l'argent de côté.",
        "Un guide raconte l'histoire des pièces de monnaie.",
    ),
    (
        'pratique',
        'objectif',
        'A handbook teaches readers how to overcome social anxiety.',
        'A self-help guide offers techniques for managing fear of social interactions.',
        'A medical history recounts the origins of the term social anxiety.',
    ),
    (
        'pratique',
        'ambiguïté',
        'A guide teaches beginners to build healthy daily habits.',
        'A practical book explains how to establish beneficial everyday routines.',
        'A guide describes how to build a wooden shed.',
    ),
    (
        'pratique',
        'multilingue',
        'Un ouvrage propose des exercices pour améliorer la communication dans le couple.',
        'A workbook offers activities to help romantic partners communicate more effectively.',
        'A technical manual explains wireless communication protocols.',
    ),
    (
        'pratique',
        'négation',
        'This guide advises readers not to invest their emergency savings in risky assets.',
        'The author recommends keeping emergency funds away from high-risk investments.',
        'This guide advises readers to invest their emergency savings in risky assets.',
    ),
    (
        'pratique',
        'objectif',
        'Un livre propose des techniques de respiration pour réduire le stress.',
        "Un manuel enseigne des exercices respiratoires pour diminuer la tension et l'anxiété.",
        'Un livre explique le fonctionnement biologique des poumons.',
    ),
]

resultats_nlp = []

# On encode toutes les phrases en une seule fois.
phrases_tests = []
for genre, type_test, ancre, positif, negatif in triplets:
    phrases_tests.extend([ancre, positif, negatif])

X_tests = modele_nlp.encode(
    ["query: " + phrase for phrase in phrases_tests],
    normalize_embeddings=True
)

# Chaque groupe de trois lignes correspond à un triplet.
for i, (genre, type_test, ancre, positif, negatif) in enumerate(triplets):
    vecteurs = X_tests[i * 3 : i * 3 + 3]

    # Double crochet : conserver un tableau à deux dimensions.
    score_positif = cosine_similarity(vecteurs[[0]], vecteurs[[1]])[0, 0]
    score_negatif = cosine_similarity(vecteurs[[0]], vecteurs[[2]])[0, 0]

    resultats_nlp.append({
        "genre": genre,
        "type_test": type_test,
        "ancre": ancre,
        "positif": positif,
        "negatif": negatif,
        "similarite_positif": score_positif,
        "similarite_negatif": score_negatif,
        "marge": score_positif - score_negatif,
        "reussi": score_positif > score_negatif
    })

evaluation_nlp = pd.DataFrame(resultats_nlp)

print("\nEVALUATION SEMANTIQUE : TRIPLETS")
print(evaluation_nlp[[
    "genre", "type_test", "similarite_positif", "similarite_negatif",
    "marge", "reussi"
]].round(3).to_string(index=False))

# La moyenne des booléens True/False donne la proportion de réussites.
print("\nTriplet Accuracy :", round(evaluation_nlp["reussi"].mean() * 100, 2), "%")
print("Réussites :", evaluation_nlp["reussi"].sum(), "/", len(evaluation_nlp))
print("\nTaux de réussite par type de test (%) :")
print((evaluation_nlp.groupby("type_test")["reussi"].mean() * 100).round(2))

print("\nTests échoués :")
print(evaluation_nlp.loc[~evaluation_nlp["reussi"], [
    "ancre", "positif", "negatif", "marge"
]].round(3).to_string(index=False))

evaluation_nlp.to_csv(
    "data/final/evaluation_triplets.csv", sep=";", encoding="utf-8-sig", index=False
)

# Graphique : les barres positives devraient dépasser les négatives.
evaluation_nlp[["similarite_positif", "similarite_negatif"]].plot(
    kind="bar", figsize=(13, 5)
)
plt.title("NLP : proximité des phrases positives et négatives")
plt.xlabel("Numéro du triplet (index du tableau)")
plt.ylabel("Similarité cosinus")
plt.xticks(rotation=0)
plt.tight_layout()


# ============================================================
# 12 - EVALUATION HUMAINE DES RECOMMANDATIONS
# ============================================================
# On teste 5 livres par genre, soit jusqu'à 20 livres de référence.
# Pour comparer les représentations, les six configurations
# partent des mêmes candidats : sujets ET résumé présents,
# même genre, note moyenne > 3, nombre de notes > nb_votes_min,
# livre de référence exclu.
# Le modèle adaptatif filtre en plus sur les sujets communs.
# On prend les 5 meilleurs voisins, sans tirage aléatoire.
# Cette évaluation concerne le classement, pas le mode découverte.
#
# Un fichier contient les paires de résumés à noter (sans nom du modèle).
# Un autre contient la correspondance avec les modèles : ne pas le
# consulter avant la notation. Les paires communes ne sont notées qu'une fois.

# Nouveaux fichiers : on ne touche pas à la grille des deux premiers modèles.
fichier_notes = Path("data/final/evaluation_votes_a_noter.csv")
fichier_cle = Path("data/final/evaluation_votes_cle.csv")

# On ne recrée pas les fichiers s'ils existent : cela préserve les notes.
if not fichier_notes.exists() and not fichier_cle.exists():

    livres_eval = livres_1.dropna(subset=["sujet"])
    livres_eval = livres_eval[livres_eval["work_id"].isin(livres_nlp.index)]

    paires_a_noter = []
    cle_evaluation = []

    for genre in genres:

        donnees = livres_eval[livres_eval["genre"] == genre]
        X_sujets_eval = pd.crosstab(donnees["work_id"], donnees["sujet"]).clip(upper=1)

        # Les informations de référence et les résumés proviennent
        # de livres_nlp, qui contient une ligne par oeuvre.
        livres_genre_eval = livres_nlp.loc[X_sujets_eval.index]
        livres_test = livres_genre_eval.sample(
            n=min(5, len(livres_genre_eval)), random_state=42
        )

        for id_livre in livres_test.index:

            candidats_eval = livres_genre_eval[
                (livres_genre_eval["note_moyenne"] > note_min) &
                (livres_genre_eval["nb_notes"] > nb_votes_min) &
                (livres_genre_eval.index != id_livre)
            ]

            # Même KNN et mêmes candidats pour les six configurations.
            # Le nombre de voisins est fixé à 5 pour évaluer le classement.
            for nom_modele, matrice in [
                ("KNN sujets", X_sujets_eval),
                ("KNN NLP", X_nlp),
                ("Hybride 75% sujets", X_hybride_75),
                ("Hybride 50% sujets", X_hybride_50),
                ("Hybride 25% sujets", X_hybride_25),
                ("Hybride 50% adaptatif", X_hybride_50)
            ]:

                candidats_modele = candidats_eval
                if nom_modele == "Hybride 50% adaptatif":
                    candidats_modele, _, _ = filtrer_sujets_adaptatif(candidats_eval, id_livre)

                voisins_eval = candidats_modele.head(0)

                if not candidats_modele.empty:
                    knn_eval = NearestNeighbors(
                        n_neighbors=min(5, len(candidats_modele)), metric="cosine"
                    )
                    knn_eval.fit(matrice.loc[candidats_modele.index])
                    distances, indices = knn_eval.kneighbors(matrice.loc[[id_livre]])
                    voisins_eval = candidats_modele.iloc[indices[0]].copy()

                    # Comme dans le recommandeur, le modèle sujets
                    # ne recommande pas un livre sans sujet commun.
                    if nom_modele == "KNN sujets":
                        communs = (
                            X_sujets_eval.loc[voisins_eval.index] *
                            X_sujets_eval.loc[id_livre]
                        ).sum(axis=1)
                        voisins_eval = voisins_eval[communs > 0]

                # Conserver cinq positions, y compris les places vides.
                # Une place vide vaut zéro dans Precision@5.
                for rang in range(5):

                    id_paire = ""

                    if rang < len(voisins_eval):
                        id_voisin = voisins_eval.index[rang]
                        id_paire = id_livre + "|" + id_voisin

                        paires_a_noter.append({
                            "id_paire": id_paire,
                            "genre": genre,
                            "titre_reference": livres_nlp.loc[id_livre, "titre"],
                            "resume_reference": livres_nlp.loc[id_livre, "resume"],
                            "titre_recommande": livres_nlp.loc[id_voisin, "titre"],
                            "resume_recommande": livres_nlp.loc[id_voisin, "resume"],
                            "pertinence": ""
                        })

                    cle_evaluation.append({
                        "work_id_reference": id_livre,
                        "genre": genre,
                        "modele": nom_modele,
                        "rang": rang + 1,
                        "id_paire": id_paire
                    })

    # Mélanger les recommandations et retirer les doublons :
    # un même couple de livres peut être recommandé par plusieurs modèles.
    tableau_notes = pd.DataFrame(paires_a_noter).drop_duplicates("id_paire")
    tableau_notes = tableau_notes.sample(frac=1, random_state=42)
    tableau_notes = tableau_notes.sort_values(
        ["genre", "titre_reference"], kind="stable"
    )

    # Réutiliser les anciennes notes si la paire ET les textes sont identiques.
    # Les anciennes grilles restent intactes, même si elles sont incomplètes.
    for ancienne_grille in [Path("data/final/evaluation_livres_a_noter.csv"),
                            Path("data/final/evaluation_hybride_a_noter.csv"),
                            Path("data/final/evaluation_adaptative_a_noter.csv")]:
        if not ancienne_grille.exists():
            continue
        anciennes_notes = pd.read_csv(ancienne_grille, sep=";")
        anciennes_notes["pertinence"] = pd.to_numeric(
            anciennes_notes["pertinence"], errors="coerce"
        )
        anciennes_notes = anciennes_notes[anciennes_notes["pertinence"].isin([0, 1, 2, 3])]
        colonnes_paire = ["id_paire", "resume_reference", "resume_recommande"]
        anciennes_notes = anciennes_notes.drop_duplicates(subset=colonnes_paire)
        tableau_notes = tableau_notes.merge(
            anciennes_notes[colonnes_paire + ["pertinence"]].rename(columns={"pertinence": "ancienne_note"}),
            on=colonnes_paire, how="left"
        )
        # Conserver une note déjà récupérée si elle est valide.
        tableau_notes["pertinence"] = pd.to_numeric(tableau_notes["pertinence"], errors="coerce")
        tableau_notes["pertinence"] = tableau_notes["pertinence"].fillna(tableau_notes["ancienne_note"])
        tableau_notes = tableau_notes.drop(columns="ancienne_note")
        print("Anciennes notes récupérées (cumul) :", tableau_notes["pertinence"].notna().sum())

    tableau_notes.to_csv(fichier_notes, sep=";", encoding="utf-8-sig", index=False)
    pd.DataFrame(cle_evaluation).to_csv(
        fichier_cle, sep=";", encoding="utf-8-sig", index=False
    )

    print("\nGrille de notation créée :", fichier_notes)
    print("Nombre de paires à noter :", len(tableau_notes))

elif fichier_notes.exists() and fichier_cle.exists():
    print("\nGrille d'évaluation existante conservée :", fichier_notes)

else:
    print("\nUn des deux fichiers d'évaluation est manquant.")
    print("Récupérer le fichier manquant ou sauvegarder les notes et retirer les deux fichiers pour recommencer.")


# ============================================================
# 13 - CALCUL DES INDICATEURS APRES NOTATION
# ============================================================
# Ouvrir evaluation_votes_a_noter.csv dans Excel.
# Remplir uniquement la colonne pertinence avec un entier :
# 0 = aucun rapport ; 1 = lien vague ; 2 = pertinent ; 3 = très pertinent.
# Enregistrer en CSV séparé par des points-virgules.
# Dans le terminal, saisir bilan pour afficher les résultats.
# On attend que toutes les paires soient notées avant de comparer.

def bilan_evaluation():

    if not fichier_notes.exists() or not fichier_cle.exists():
        print("Fichiers d'évaluation manquants.")
        return

    notes = pd.read_csv(fichier_notes, sep=";", dtype={"id_paire": "string"})
    cle = pd.read_csv(fichier_cle, sep=";", dtype={"id_paire": "string"})

    # Convertir la notation en nombres ; texte non numérique -> NaN.
    notes["pertinence"] = pd.to_numeric(notes["pertinence"], errors="coerce")

    if notes["id_paire"].duplicated().any():
        print("Identifiants de paires en double : vérifier la grille.")
        return

    # Associer la note humaine à chaque recommandation de chaque modèle.
    evaluation = cle.merge(
        notes[["id_paire", "pertinence"]], on="id_paire", how="left"
    )

    # Une recommandation absente ne compte pas comme un résultat pertinent.
    place_vide = evaluation["id_paire"].isna()
    evaluation.loc[place_vide, "pertinence"] = 0

    # Les notes non saisies ou invalides ne doivent pas être prises pour zéro.
    invalides = ~evaluation["pertinence"].isin([0, 1, 2, 3])
    if invalides.any():
        print("Paires restantes à noter ou à corriger :",
              evaluation.loc[invalides, "id_paire"].nunique())
        print("Utiliser uniquement 0, 1, 2 ou 3.")
        return

    evaluation["pertinent"] = evaluation["pertinence"] >= 2
    evaluation["livre_fourni"] = ~place_vide

    # Une ligne par livre de référence et par modèle.
    # On a exactement 5 positions par groupe (même s'il manque des livres).
    scores = evaluation.groupby(["genre", "work_id_reference", "modele"]).agg(
        livres_pertinents=("pertinent", "sum"),
        pertinence_totale=("pertinence", "sum"),
        livres_fournis=("livre_fourni", "sum")
    ).reset_index()

    scores["Precision@5"] = scores["livres_pertinents"] / 5
    scores["pertinence_moyenne_sur_3"] = scores["pertinence_totale"] / 5
    scores["cinq_livres_fournis"] = scores["livres_fournis"] == 5

    colonnes = [
        "Precision@5", "pertinence_moyenne_sur_3", "cinq_livres_fournis"
    ]

    bilan = scores.groupby("modele")[colonnes].mean()
    bilan_genres = scores.groupby(["genre", "modele"])[colonnes].mean()

    # Afficher les proportions sous forme de pourcentages.
    for tableau in [bilan, bilan_genres]:
        tableau["Precision@5"] *= 100
        tableau["cinq_livres_fournis"] *= 100

    print("\nCOMPARAISON DES MODELES")
    print(bilan.round(2))
    print("\nCOMPARAISON PAR GENRE")
    print(bilan_genres.round(2))
    print("\nPrecision@5 et cinq_livres_fournis en %, pertinence sur 3.")

    scores.to_csv("data/final/evaluation_votes_scores_par_livre.csv",
                  sep=";", encoding="utf-8-sig", index=False)
    bilan.round(3).to_csv("data/final/evaluation_votes_bilan.csv",
                         sep=";", encoding="utf-8-sig")


# ============================================================
# 14 - RECOMMANDATIONS FINALES : 3 CHOIX + 2 DECOUVERTES
# ============================================================
# IMPORTANT : on utilise le même vivier hybride pour le classement
# et pour la sélection finale. On ne relance pas le KNN avec un filtre
# différent sur le nombre d'avis.


def recommander_livres_final(id_reference, voisins_sujets=None, voisins_hybrides=None):
    reference = livres_1[livres_1["work_id"] == id_reference]
    if reference.empty:
        return pd.DataFrame()
    k = 10 if reference["genre"].iloc[0] == "pratique" else 15
    if voisins_sujets is None:
        voisins_sujets = chercher_voisins_sujets(id_reference, nombre_voisins=15)
    if voisins_hybrides is None:
        voisins_hybrides = chercher_voisins_hybrides(id_reference, nombre_voisins=15)
    # Même classement et même K dans le terminal et dans la future application.
    if not voisins_sujets.empty:
        voisins_sujets = voisins_sujets[
            voisins_sujets["nb_notes"] > nb_votes_min
        ]
    if not voisins_hybrides.empty:
        voisins_hybrides = voisins_hybrides[
            voisins_hybrides["nb_notes"] > nb_votes_min
        ]
    voisins_sujets = voisins_sujets.head(k)
    voisins_hybrides = voisins_hybrides.head(k)

    # 1 - Parmi les K voisins hybrides, conserver ceux qui respectent le seuil de notes.
    # Puis trier par note moyenne décroissante, et par similarité en cas d'égalité.
    if not voisins_hybrides.empty:
        meilleurs = voisins_hybrides[voisins_hybrides["nb_notes"] > nb_votes_min]
        meilleurs = meilleurs.sort_values(
            ["note_moyenne", "similarite"], ascending=False
        ).head(3).copy()
        meilleurs["selection"] = "Fixe - hybride 50/50"
    else:
        meilleurs = pd.DataFrame()

    # 2 - Si moins de 3 hybrides sont admissibles, compléter dans les K
    # voisins du modèle sujets, avec le même seuil de nombre de notes.
    # Ces éventuels livres de secours sont explicitement signalés.
    if len(meilleurs) < 3 and not voisins_sujets.empty:
        complement = voisins_sujets[
            (voisins_sujets["nb_notes"] > nb_votes_min) &
            (~voisins_sujets.index.isin(meilleurs.index))
        ]
        complement = complement.sort_values(
            ["note_moyenne", "similarite"], ascending=False
        ).head(3 - len(meilleurs)).copy()
        complement["selection"] = "Fixe - secours sujets"
        meilleurs = pd.concat([meilleurs, complement])

    # 3 - Un tirage dans chaque vivier, sans reprendre les livres déjà choisis.
    # Les deux découvertes respectent aussi le seuil de nombre de notes
    # et la note moyenne > 3, grâce aux filtres appliqués en amont.
    recommandations = meilleurs.copy()
    for nom, voisins in [("sujets", voisins_sujets), ("hybride", voisins_hybrides)]:
        disponibles = voisins[~voisins.index.isin(recommandations.index)]
        if disponibles.empty:
            if nom == "sujets":
                nom, voisins = "hybride", voisins_hybrides
            else:
                nom, voisins = "sujets", voisins_sujets
            disponibles = voisins[~voisins.index.isin(recommandations.index)]
        if not disponibles.empty:
            decouverte = disponibles.sample(n=1).copy()
            decouverte["selection"] = "Découverte - " + nom
            recommandations = pd.concat([recommandations, decouverte])

    return recommandations


# ============================================================
# 15 - AFFICHAGE DETAILLE DES SUJETS ET DES VOISINS
# ============================================================
# La couverture indique quelle part des sujets du livre de référence est
# retrouvée. Elle ne remplace pas le cosinus, qui pénalise aussi les sujets en plus.
sujets_par_livre = livres_1.dropna(subset=["sujet"]).groupby("work_id")["sujet"].agg(set)


def ajouter_details_sujets(tableau, id_reference):
    tableau = tableau.copy()
    # Initialiser les colonnes textuelles pour éviter les conversions de type.
    tableau["sujets_communs"] = ""
    tableau["tous_les_sujets"] = ""
    sujets_ref = sujets_par_livre.get(id_reference, set())
    nombre_ref = len(sujets_ref)
    for id_livre in tableau.index:
        sujets_livre = sujets_par_livre.get(id_livre, set())
        communs = sujets_ref & sujets_livre
        tableau.loc[id_livre, "nb_sujets_livre"] = len(sujets_livre)
        tableau.loc[id_livre, "nb_sujets_communs"] = len(communs)
        tableau.loc[id_livre, "couverture_sujets_pct"] = 100 * len(communs) / nombre_ref if nombre_ref else 0
        tableau.loc[id_livre, "sujets_communs"] = ", ".join(sorted(communs)) or "Aucun"
        tableau.loc[id_livre, "tous_les_sujets"] = ", ".join(sorted(sujets_livre)) or "Aucun"
    return tableau


def afficher_voisins(voisins, id_reference, k, resultat_final, nom_modele):
    print("\n===== JUSQU'A 15 VOISINS - " + nom_modele + " =====")
    if voisins.empty:
        print("Aucun voisin disponible.")
        return

    tableau = ajouter_details_sujets(voisins, id_reference)
    tableau["rang"] = range(1, len(tableau) + 1)
    tableau["statut"] = "Dans le vivier K"
    tableau.loc[tableau["rang"] > k, "statut"] = "Hors K : non sélectionnable ici"
    tableau.loc[
        (tableau["rang"] <= k) & (tableau["nb_notes"] <= nb_votes_min),
        "statut",
    ] = "Non sélectionnable (nombre de notes insuffisant)"
    tableau.loc[
        (tableau["rang"] <= k) & tableau["nb_notes"].isna(), "statut"
    ] = "Non sélectionnable (nombre de notes inconnu)"
    if not resultat_final.empty:
        for id_livre in tableau.index.intersection(resultat_final.index):
            choix = resultat_final.loc[id_livre, "selection"]
            tableau.loc[id_livre, "statut"] += " | RETENU : " + choix

    colonnes = ["rang", "titre", "note_moyenne", "nb_notes", "similarite"]
    if "similarite_sujets" in tableau.columns:
        colonnes += ["similarite_sujets", "similarite_resume"]
    colonnes += ["nb_sujets_livre", "nb_sujets_communs", "couverture_sujets_pct", "statut", "sujets_communs", "tous_les_sujets"]
    print(tableau[colonnes].round(3).to_string(index=False))
    print("Vivier effectivement utilisable :", min(k, len(tableau)), "livres.")


# ============================================================
# 16 - RECHERCHE INTERACTIVE ET COMPARAISON DES MODELES
# ============================================================
plt.show()

# Le CSV, les tests et les embeddings ne sont pas recalculés dans cette boucle.
while True:
    titre = input("\nTitre du livre (ou 'bilan' / 'quitter') : ").strip()
    if titre.lower() == "quitter":
        break
    if titre.lower() == "bilan":
        bilan_evaluation()
        continue

    livre = livres_1[livres_1["titre"].str.lower() == titre.lower()]
    if livre.empty:
        print("Livre introuvable.")
        continue

    id_reference = livre["work_id"].iloc[0]
    livre = livre[livre["work_id"] == id_reference]
    genre_reference = livre["genre"].iloc[0]
    sujets_ref = sujets_par_livre.get(id_reference, set())
    k = 10 if genre_reference == "pratique" else 15

    print("\nLivre sélectionné :", livre["titre"].iloc[0])
    print("Genre :", genre_reference)
    print("Sujets (", len(sujets_ref), ") :", ", ".join(sorted(sujets_ref)))
    print("Résumé :", livre["resume"].iloc[0])
    print("K utilisé pour la sélection :", k)

    # On calcule les deux classements UNE fois, jusqu'à 15 pour l'affichage.
    # Pour pratique, seules les 10 premières lignes servent à la sélection.
    liste_sujets = chercher_voisins_sujets(id_reference, nombre_voisins=15)
    liste_hybride = chercher_voisins_hybrides(id_reference, nombre_voisins=15)
    voisins_sujets = liste_sujets.head(k)
    voisins_hybrides = liste_hybride.head(k)

    if not voisins_hybrides.empty:
        print("Seuil hybride de sujets communs :", int(voisins_hybrides["seuil_initial"].iloc[0]), "initialement ;", int(voisins_hybrides["seuil_applique"].iloc[0]), "après adaptation.")

    print("\n===== KNN SUR LES SUJETS - 5 AU HASARD =====")
    resultat1 = voisins_sujets.sample(n=min(5, len(voisins_sujets)))
    if not resultat1.empty:
        print(resultat1[["titre", "note_moyenne", "similarite", "nb_sujets_communs"]].round(3).to_string(index=False))
    else:
        print("Aucune recommandation disponible.")

    print("\n===== KNN SUR LES RESUMES - 5 AU HASARD =====")
    resultat2 = recommander_livres_nlp(id_reference)
    if not resultat2.empty:
        print(resultat2[["titre", "note_moyenne", "similarite"]].round(3).to_string(index=False))
    else:
        print("Aucune recommandation disponible.")

    # La sélection finale utilise exactement les voisins que l'on affiche.
    resultat_final = recommander_livres_final(id_reference, voisins_sujets, voisins_hybrides)

    # Montrer le tri par note de tous les hybrides admissibles parmi les K.
    print("\n===== HYBRIDE 50/50 - CANDIDATS AU TOP 3 TRIES PAR NOTE =====")
    if not voisins_hybrides.empty:
        classement_notes = voisins_hybrides[voisins_hybrides["nb_notes"] > nb_votes_min].sort_values(
            ["note_moyenne", "similarite"], ascending=False
        ).copy()
        classement_notes["choisi_top3"] = classement_notes.index.isin(
            resultat_final[resultat_final["selection"] == "Fixe - hybride 50/50"].index
        ) if not resultat_final.empty else False
        print(classement_notes[["titre", "note_moyenne", "nb_notes", "similarite", "nb_sujets_communs", "choisi_top3"]].round(3).to_string(index=False))
    else:
        print("Aucun voisin hybride disponible.")

    afficher_voisins(liste_sujets, id_reference, k, resultat_final, "KNN SUJETS")
    afficher_voisins(liste_hybride, id_reference, k, resultat_final, "HYBRIDE 50/50 ADAPTATIF")

    print("\n===== SELECTION FINALE : 3 FIXES + 2 DECOUVERTES =====")
    if not resultat_final.empty:
        resultat_final = ajouter_details_sujets(resultat_final, id_reference)
        resultat_final["ordre"] = range(1, len(resultat_final) + 1)
        # Rang dans chaque vivier, vide si le livre ne fait pas partie du K.
        resultat_final["rang_hybride"] = pd.Series(range(1, len(voisins_hybrides) + 1), index=voisins_hybrides.index)
        resultat_final["rang_sujets"] = pd.Series(range(1, len(voisins_sujets) + 1), index=voisins_sujets.index)
        print(resultat_final[["ordre", "titre", "note_moyenne", "nb_notes", "selection", "rang_hybride", "rang_sujets", "similarite", "nb_sujets_communs", "couverture_sujets_pct", "sujets_communs"]].round(3).to_string(index=False))
        if (resultat_final["selection"] == "Fixe - hybride 50/50").sum() < 3:
            print(
                f"Moins de 3 hybrides dans le vivier ont plus de {nb_votes_min} notes : "
                "les éventuels secours sont indiqués."
            )
        if len(resultat_final) < 5:
            print("Moins de cinq livres respectent les critères de sélection.")
    else:
        print("Aucune recommandation finale disponible.")
