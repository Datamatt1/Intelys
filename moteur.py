"""Moteur de recommandation : mêmes règles que le script adaptatif.
Les tests de formation restent dans Intelys_KNN_CPU.py.
"""
from math import ceil
import pandas as pd
from sklearn.neighbors import NearestNeighbors
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.preprocessing import normalize
from embeddings_cpu import FICHIER_CSV, livres_avec_resume, lire_cache

livres_1 = pd.read_csv(FICHIER_CSV, dtype={"isbn13": "string", "isbn13_fr": "string"})
note_min = 3
NB_NOTES_MIN = 4
nombre_recommandations = 5
livres_nlp = livres_avec_resume(livres_1)
X_nlp = pd.DataFrame()
X_sujets = pd.DataFrame()
X_hybride_50 = pd.DataFrame()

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

    filtre_note = (livres_uniques["note_moyenne"] > note_min)
    filtre_reference = (livres_uniques.index != id_reference)
    filtre_nb_notes = livres_uniques["nb_notes"] >= max(NB_NOTES_MIN, minimum_notes)
    candidats = livres_uniques[filtre_note & filtre_reference & filtre_nb_notes]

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

def recommander_livres_nlp(id_reference):

    if id_reference not in X_nlp.index:
        print("Livre introuvable ou sans résumé.")
        return pd.DataFrame()

    genre_reference = livres_nlp.loc[id_reference, "genre"]

    nombre_voisins = 15
    if genre_reference == "pratique":
        nombre_voisins = 10

    # Sélectionner les livres du même genre, notés plus de 3,
    # en excluant le livre de référence.
    filtre_genre = (livres_nlp["genre"] == genre_reference)
    filtre_note = (livres_nlp["note_moyenne"] > note_min)
    filtre_reference = (livres_nlp.index != id_reference)

    filtre_nb_notes = livres_nlp["nb_notes"] >= NB_NOTES_MIN
    candidats = livres_nlp[filtre_genre & filtre_note & filtre_reference & filtre_nb_notes]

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


def filtrer_sujets_adaptatif(candidats, id_reference):
    nombre_sujets_reference = int(X_sujets.loc[id_reference].sum())
    seuil_initial = ceil(nombre_sujets_reference * 0.60)

    communs = (X_sujets.loc[candidats.index] * X_sujets.loc[id_reference]).sum(axis=1)
    seuil = seuil_initial
    while seuil > 0 and (communs >= seuil).sum() < nombre_recommandations:
        seuil -= 1

    return candidats[communs >= seuil], seuil_initial, seuil


# Le KNN hybride reste à 50 % sujets / 50 % résumés par défaut.
# Le filtre adaptatif et les seuils de note et de nombre d'avis s'appliquent avant le KNN.
def chercher_voisins_hybrides(id_reference, X_hybride=None, nombre_voisins=None):

    if X_hybride is None:
        X_hybride = X_hybride_50
    if id_reference not in X_hybride.index:
        print("Le livre est introuvable ou ne possède pas de sujet et de résumé.")
        return pd.DataFrame()

    genre_reference = livres_nlp.loc[id_reference, "genre"]
    if nombre_voisins is None:
        nombre_voisins = 10 if genre_reference == "pratique" else 15

    livres_uniques = livres_nlp.loc[X_hybride.index]
    filtre_genre = (livres_uniques["genre"] == genre_reference)
    filtre_note = (livres_uniques["note_moyenne"] > note_min)
    filtre_reference = (livres_uniques.index != id_reference)
    filtre_nb_notes = livres_uniques["nb_notes"] >= NB_NOTES_MIN
    candidats = livres_uniques[filtre_genre & filtre_note & filtre_reference & filtre_nb_notes]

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
def recommander_livres_hybride(id_reference, X_hybride=None):
    voisins = chercher_voisins_hybrides(id_reference, X_hybride)
    return voisins.sample(n=min(nombre_recommandations, len(voisins)))


def recommander_livres_final(id_reference, voisins_sujets=None, voisins_hybrides=None):
    reference = livres_1[livres_1["work_id"] == id_reference]
    if reference.empty:
        return pd.DataFrame()
    k = 10 if reference["genre"].iloc[0] == "pratique" else 15
    if voisins_sujets is None:
        voisins_sujets = chercher_voisins_sujets(id_reference, nombre_voisins=15)
    if voisins_hybrides is None:
        voisins_hybrides = chercher_voisins_hybrides(id_reference, nombre_voisins=15)
    # Appliquer aussi le seuil aux listes de voisins fournies par l'appelant.
    if not voisins_sujets.empty:
        voisins_sujets = voisins_sujets[voisins_sujets["nb_notes"] >= NB_NOTES_MIN].head(k)
    if not voisins_hybrides.empty:
        voisins_hybrides = voisins_hybrides[voisins_hybrides["nb_notes"] >= NB_NOTES_MIN].head(k)

    # 1 - Trier les voisins hybrides par note moyenne puis par similarité.
    if not voisins_hybrides.empty:
        meilleurs = voisins_hybrides.sort_values(
            ["note_moyenne", "similarite"], ascending=False
        ).head(3).copy()
        meilleurs["selection"] = "Fixe - hybride 50/50"
    else:
        meilleurs = pd.DataFrame()

    # 2 - Si moins de 3 hybrides sont admissibles, compléter dans les K
    # voisins du modèle sujets.
    # Ces éventuels livres de secours sont explicitement signalés.
    if len(meilleurs) < 3 and not voisins_sujets.empty:
        complement = voisins_sujets[~voisins_sujets.index.isin(meilleurs.index)]
        complement = complement.sort_values(
            ["note_moyenne", "similarite"], ascending=False
        ).head(3 - len(meilleurs)).copy()
        complement["selection"] = "Fixe - secours sujets"
        meilleurs = pd.concat([meilleurs, complement])

    # 3 - Un tirage dans chaque vivier, sans reprendre les livres déjà choisis.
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



def initialiser_nlp():
    """Charge seulement les embeddings sauvegardés, sans charger PyTorch."""
    global X_nlp, X_sujets, X_hybride_50
    embeddings = lire_cache(livres_nlp)
    if embeddings is None:
        X_nlp = pd.DataFrame()
        X_sujets = pd.DataFrame()
        X_hybride_50 = pd.DataFrame()
        return False
    X_nlp = pd.DataFrame(embeddings, index=livres_nlp.index)
    livres_hybrides = livres_1.dropna(subset=["sujet"])
    livres_hybrides = livres_hybrides[livres_hybrides["work_id"].isin(X_nlp.index)]
    X_sujets = pd.crosstab(livres_hybrides["work_id"], livres_hybrides["sujet"]).clip(upper=1)
    X_hybride_50 = creer_X_hybride(X_sujets, 0.50) if not X_sujets.empty else pd.DataFrame()
    return True
