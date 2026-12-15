import pandas as pd


# Chargement des CSV nettoyés
auteurs_nettoye = pd.read_csv("data/nettoyees/auteurs_nettoye.csv")
livres_auteurs_nettoye = pd.read_csv("data/nettoyees/livres_auteurs_nettoye.csv")
livre_sujet_propre = pd.read_csv("data/nettoyees/livre_sujet_propre.csv")
livres_propre = pd.read_csv("data/nettoyees/livres_propre.csv")

# Regrouper uniquement les sujets par livre
sujets_groupes = livre_sujet_propre.groupby("work_id").agg(sujet=("sujet", list)).reset_index()

# Jointures classiques
livres_complet = livres_propre.merge(livres_auteurs_nettoye, on="work_id", how="left")
livres_complet = livres_complet.merge(auteurs_nettoye, on="author_id", how="left")
livres_complet = livres_complet.merge(sujets_groupes, on="work_id", how="left")
print(f"NOMBRE DE LIVRES AVANT FILTRE AUTEURS{livres_complet.work_id.nunique()}")
livres_complet= livres_complet[livres_complet["ordre"]<4]
livres_complet=livres_complet.dropna(subset=["sujet"])

# Vérifications
print(livres_complet.columns)
print(livres_complet.head())
print("Nombre de lignes :", len(livres_complet))
print("Nombre de livres uniques :", livres_complet["work_id"].nunique())

# Export
livres_complet.to_csv("data/final/livres_complet.csv", index=False)

print(livres_complet.shape)
print(livres_complet["sujet"])

sujets_recherches=["pratique", "histoire", "romans", "science fiction", "cuisine", "history", "historical"]
sujets = []

#for i in range(len(livres_complet)):
#     for sujet in sujets_recherches:
#       if sujet in livres_complet["sujet"].iloc[i]:
#             sujets.append(i)
# 
# 
# livres_filtres = livres_complet.iloc[sujets]
# print(livres_filtres)
# print(livres_filtres.shape)



# ==========================================
# FILTRAGE DES LIVRES PAR GENRE
# ==========================================

GENRES = {

    "science-fiction": (
        r"\bscience fiction\b|\bspace opera\b|"
        r"\bdystop\w*\b|\bcyberpunk\b|\bsteampunk\b|"
        r"\bfiction scientifique\b|\bromans? d anticipation\b|"
        r"\bscience fictional\b"
    ),

    "policier": (
        r"\bmystery\b|\bdetective fiction\b|"
        r"\bdetective stories\b|\bcrime fiction\b|"
        r"\bcrime novels?\b|\bthrillers?\b|"
        r"\bsuspense\b|\bespionage\b|\bespionnage\b|"
        r"\bpoliciers?\b|\bromans? noirs?\b|\bpolars?\b"
    ),

    "cuisine": (
        r"\bcooking\b|\bcuisine\b|\brecipes?\b|"
        r"\brecettes?\b|\bcookbooks?\b|"
        r"\bgastronom\w*\b|\bbaking\b|"
        r"\bpatisserie\b|\bculinary arts\b"
    ),

    "pratique": (
        r"\bgardening\b|\bjardinage\b|\bhandicrafts?\b|"
        r"\bself help\b|\bpersonal growth\b|"
        r"\bdeveloppement personnel\b|\bhome improvement\b|"
        r"\bdo it yourself\b|\bbricolage\b|\bguides? pratiques?\b|"
        r"\bcouture\b|\bsewing\b|\bknitting\b|\btricot\b|"
        r"\bloisirs creatifs\b|\bgestion du temps\b|"
        r"\btime management\b|\bself improvement\b"
    ),

    "histoire": (
        r"\bhistory\b|\bhistoire\b|\bworld wars?\b|"
        r"\bguerres? mondiales?\b|\bmiddle ages\b|"
        r"\bmoyen age\b|\bancient civilizations?\b|"
        r"\bcivilisations? anciennes?\b|\bprehistoire\b|"
        r"\bprehistory\b|\bantiquite\b|\barchaeology\b|"
        r"\barcheologie\b"
    )
}


# ==========================================
# EXCLUSIONS
# ==========================================

# Sujets génériques à ignorer
# Ils ne permettent pas de déterminer le genre d'un livre

SUJETS_IGNORES = (
    r"\bnew york times\b|"
    r"\bbest\s?sellers?\b|"
    r"\blarge type\b|"
    r"\blarge print\b|"
    r"\baudiobooks?\b|"
    r"\benglish literature\b|"
    r"\bfrench literature\b|"
    r"\blong now manual for civilization\b|"
    r"^fiction$|"
    r"^nonfiction$|"
    r"^fiction general$|"
    r"^romans?$|"
    r"^romans nouvelles$|"
    r"^nouvelles$|"
    r"^general$"
)


# Exclusion complète des livres destinés à la jeunesse

LIVRES_EXCLUS = (
    r"\bjuvenile\b|"
    r"\bchildren s fiction\b|"
    r"\bchildren s literature\b|"
    r"\bchildren s books\b|"
    r"\bchildren s stories\b|"
    r"\bchildren s nonfiction\b|"
    r"\byoung adult\b|"
    r"\blitterature jeunesse\b|"
    r"\blivres? pour enfants\b|"
    r"\bromans? jeunesse\b|"
    r"\bhistoires? pour enfants\b|"
    r"\bhistoires? pour dormir\b|"
    r"\bbedtime stories\b|"
    r"\bcontes? pour enfants\b"
)


# Exclusions spécifiques à chaque genre

EXCLUSIONS = {

    "histoire": (
        r"\bfiction\b|"
        r"\bromans?\b|"
        r"\bnovels?\b|"
        r"\bhistoires? d amour\b|"
        r"\bhistoires? courtes?\b|"
        r"\bhistoires? du soir\b|"
        r"\bshort stories\b|"
        r"\bhistory and criticism\b|"
        r"\bhistoire et critique\b|"
        r"\bhistory theory\b|"
        r"\bhistoire de l art\b|"
        r"\bart history\b|"
        r"\bnatural history\b|"
        r"\bhistoire naturelle\b|"
        r"\bmedical history\b|"
        r"\bfamily history\b|"
        r"\boral history\b|"
        r"\bliterary history\b"
    ),

    "cuisine": (
        r"\bkitchen furniture\b|"
        r"\bmeubles de cuisine\b|"
        r"\bkitchen design\b|"
        r"\bkitchen equipment\b|"
        r"\bfiction\b|"
        r"\bromans?\b"
    ),

    "policier": (
        r"\btrue crime\b|"
        r"\bcriminal law\b|"
        r"\bpolice administration\b|"
        r"\bcriminal justice\b|"
        r"\breligious mysteries\b|"
        r"\bnonfiction\b"
    ),

    "science-fiction": (
        r"\bhistory and criticism\b|"
        r"\bhistoire et critique\b|"
        r"\bliterary criticism\b|"
        r"\bnonfiction\b"
    ),

    "pratique": (
        r"\bfiction\b|"
        r"\bromans?\b|"
        r"\bhistory and criticism\b"
    )
}


# ==========================================
# PREPARATION DES SUJETS
# ==========================================

sujets = livre_sujet_propre.copy()


# Normalisation

sujets["sujet_normalise"] = (
    sujets["sujet"]
    .fillna("")
    .str.lower()
    .str.normalize("NFKD")
    .str.encode("ascii", errors="ignore")
    .str.decode("utf-8")
    .str.replace(r"[^a-z0-9]+", " ", regex=True)
    .str.strip()
)


# Supprimer les doublons de sujets pour un même livre

sujets = sujets.drop_duplicates(
    subset=["work_id", "sujet_normalise"]
)


# Identifier les livres destinés à la jeunesse

livres_exclus = sujets.loc[
    sujets["sujet_normalise"].str.contains(
        LIVRES_EXCLUS, regex=True, na=False
    ),
    "work_id"
].unique()


# Retirer complètement ces livres

sujets = sujets[
    ~sujets["work_id"].isin(livres_exclus)
].copy()


# Retirer les sujets génériques

sujets = sujets[
    ~sujets["sujet_normalise"].str.contains(
        SUJETS_IGNORES, regex=True, na=False
    )
].copy()


# ==========================================
# IDENTIFICATION DES GENRES
# ==========================================

resultats = []

for genre, motif in GENRES.items():

    # Identifier les sujets correspondant au genre
    masque = sujets["sujet_normalise"].str.contains(
        motif, regex=True, na=False
    )

    # Appliquer les exclusions spécifiques
    if genre in EXCLUSIONS:

        masque = masque & ~sujets["sujet_normalise"].str.contains(
            EXCLUSIONS[genre], regex=True, na=False
        )

    selection = sujets.loc[
        masque,
        ["work_id", "sujet", "sujet_normalise"]
    ].copy()

    selection["genre"] = genre

    resultats.append(selection)


# Regrouper les résultats des cinq genres

sujets_genres = pd.concat(resultats, ignore_index=True)


# ==========================================
# CALCUL DU GENRE DOMINANT
# ==========================================

# Compter le nombre de sujets correspondant
# à chaque genre pour chaque livre

scores_genres = (
    sujets_genres
    .groupby(["work_id", "genre"])
    .size()
    .reset_index(name="score")
)


# Priorité utilisée uniquement en cas d'égalité

PRIORITE = {
    "science-fiction": 1,
    "policier": 2,
    "cuisine": 3,
    "pratique": 4,
    "histoire": 5
}

scores_genres["priorite"] = scores_genres["genre"].map(PRIORITE)


# Trier du meilleur score au moins bon
# En cas d'égalité, utiliser la priorité

scores_genres = scores_genres.sort_values(
    ["score", "priorite"],
    ascending=[False, True]
)


# Garder uniquement le meilleur genre pour chaque livre

genre_dominant = scores_genres.drop_duplicates(
    subset=["work_id"],
    keep="first"
)


# Associer chaque livre à son genre unique

genres_par_livre = genre_dominant.set_index("work_id")["genre"]


# ==========================================
# CREATION DU DATAFRAME FILTRE
# ==========================================

livres_filtre = livres_complet[
    livres_complet["work_id"].isin(genres_par_livre.index)
].copy()


# Ajouter le genre dominant

livres_filtre["genre"] = livres_filtre["work_id"].map(
    genres_par_livre
)


# ==========================================
# NETTOYAGE DE LA COLONNE SUJET
# ==========================================

# Garder uniquement les sujets correspondant
# au genre dominant du livre

sujets_retenus = sujets_genres.merge(
    genre_dominant[["work_id", "genre"]],
    on=["work_id", "genre"],
    how="inner"
)


# Regrouper les sujets pertinents par livre

sujets_par_livre = sujets_retenus.groupby("work_id")["sujet"].agg(list)


# Remplacer les anciens sujets par les sujets pertinents

livres_filtre["sujet"] = livres_filtre["work_id"].map(
    sujets_par_livre
)


# ==========================================
# VERIFICATIONS
# ==========================================

print("Nombre de livres uniques avant filtrage :",
      livres_complet["work_id"].nunique())

print("Nombre de livres identifiés jeunesse :",
      len(livres_exclus))

print("Nombre de livres uniques après filtrage :",
      livres_filtre["work_id"].nunique())

print("Dimensions du DataFrame :", livres_filtre.shape)

print("\nRépartition des livres par genre :")

print(
    livres_filtre
    .drop_duplicates(subset=["work_id"])
    ["genre"]
    .value_counts()
)

print(livres_filtre[["titre", "genre", "sujet"]].head(20))
print(livres_filtre)


livres_filtre=livres_filtre.drop(columns=["annee_deces", "annee_naissance", "sous_titre"])
print (livres_filtre.columns)
print((livres_filtre["genre"].value_counts()))

livres_filtre.to_csv(
    "data/final/livres_filtre.csv",
    index=False
)

print(livres_filtre.author_id.nunique())