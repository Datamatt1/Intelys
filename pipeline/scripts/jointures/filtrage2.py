import numpy as np
import pandas as pd
from pathlib import Path
import ast
import re

fichier = Path("data/final/livres_filtre.csv")

# Une ligne par oeuvre

df = pd.read_csv(fichier, dtype={"isbn13": "string", "isbn13_fr": "string"})
print(f"Lignes: {len(df)} | oeuvres: {df['work_id'].nunique()}")

livres = df.drop_duplicates("work_id").drop(columns="nom")
auteur_principal = df[df["ordre"] == 1][["work_id", "nom"]].drop_duplicates("work_id")

livres = livres.merge(auteur_principal, on="work_id", how="left")
print(f"Lignes: {len(livres)} | oeuvres: {livres['work_id'].nunique()}")
print(f"sujets uniques {livres['genre'].nunique()}\n {livres['genre'].value_counts()}")
print(livres.head())


# Découper chaque sujet
""" ast.literal_eval(node_or_string) : évalue en toute sécurité une chaîne 
    contenant uniquement des littéraux Python (listes, dicts, nombres, 
    chaînes, booléens, None), sans exécuter de code arbitraire. """

traduction = {
    "histoire": "history",
    "american science fiction": "science fiction",
    "thrillers": "thriller"
}


def lire_liste(valeur):
    """Convertit le texte de la colonne sujet en liste Python, sans normaliser."""
    
    if pd.isna(valeur):
        return []
    return ast.literal_eval(str(valeur))


def extraire_sujets(valeur):
    """Convertit, sépare, normalise et traduit les sujets d'une cellule."""
    
    sujets = []
    for element in lire_liste(valeur):
        for morceau in re.split(r"\s{2,}|--", str(element)):
            sujet = morceau.strip().lower()
            if sujet:
                sujets.append(traduction.get(sujet, sujet))
    
    # set supprime les doublons, sorted fixe l'ordre
    return sorted(set(sujets))


# Un tableau pour chaque étape

oeuvres = livres[[
    "work_id", "titre", "annee_premiere_publication", "resume", "cover_id",
    "nb_pages_median", "isbn13", "isbn13_fr", "nb_lecteurs", "nb_notes",
    "note_moyenne", "genre", "disponible_fr"
]].rename(columns={
    "annee_premiere_publication": "annee",
    "nb_pages_median": "pages"
}).reset_index()


min_notes = 5
annee_min = 1800
pages_min = 50
pages_max = 1000


def mesurer(etape, description, justification, oeuvres, sujets):
    avec_sujet = sujets["work_id"].unique()
    sans_sujet = ~oeuvres["work_id"].isin(avec_sujet)
    
    return {
        "etape": etape,
        "description": description,
        "oeuvres": len(oeuvres),
        "sujets_distincts": sujets["sujet"].nunique(),
        "oeuvres_sans_sujet": int(sans_sujet.sum()),
        "oeuvres_sans_resume": int(oeuvres["resume"].isna().sum()),
        "resumes_avec_html_ou_liens": int(
            oeuvres["resume"].fillna("").str.contains(
                r"<|https?://|www\.", regex=True
            ).sum()
        ),
        "oeuvres_moins_de_5_notes": int(
            (oeuvres["nb_notes"] < min_notes).sum()
        ),
        "oeuvres_sans_annee": int(oeuvres["annee"].isna().sum()),
        "annees_avant_1800": int(
            (oeuvres["annee"] < annee_min).sum()
        ),
        "pages_hors_plage": int(
            ((oeuvres["pages"] < pages_min) |
             (oeuvres["pages"] > pages_max)).sum()
        ),
        "justification": justification,
    }


etapes = []


# E0 - état brut
# apply : Applique une fonction à chaque cellule d'une colonne, une par une, 
# et renvoie une nouvelle colonne contenant les résultats.
# explode : prend une colonne contenant des listes et crée une ligne pour 
# chaque élément de ces listes. 

sujets_brut = df.drop_duplicates("work_id")[["work_id", "sujet"]].copy()
sujets_brut["sujet"] = sujets_brut["sujet"].apply(lire_liste)
sujets_brut = sujets_brut.explode("sujet").dropna(subset=["sujet"])

etapes.append(mesurer(
    "E0",
    "Brut: une ligne par oeuvre",
    "Point de départ lignes par auteur, sujets en texte de liste",
    oeuvres,
    sujets_brut
))


# E1 - sujets séparés, normalisés, traduits

sujets = df.drop_duplicates("work_id")[["work_id", "sujet"]].copy()
sujets["sujet"] = sujets["sujet"].apply(extraire_sujets)
sujets = sujets.explode("sujet").dropna(subset=["sujet"])

etapes.append(mesurer(
    "E1",
    "Sujets séparés, minuscules, traductions",
    "Une facette = un thème, équivalences de traductions",
    oeuvres,
    sujets
))


# E2 - filtre des genres choisis
# MODIFICATION : on conserve les quatre genres

domaines = ["policier", "histoire", "pratique", "science-fiction"]

oeuvres = oeuvres[oeuvres["genre"].isin(domaines)].copy()
sujets = sujets[sujets["work_id"].isin(oeuvres["work_id"])]

etapes.append(mesurer(
    "E2",
    f"Filtre genres : {', '.join(domaines)}",
    "Le recommandeur ne compare que les livres du même genre",
    oeuvres,
    sujets
))


# E3 - sujets génériques et rares
# MODIFICATION : on calcule la rareté des sujets par genre

generiques = {"fiction", "general"}
min_occurrences_sujet = 5

sujets = sujets[~sujets["sujet"].isin(generiques)]

# On ajoute temporairement le genre à la table des sujets

sujets = sujets.merge(
    oeuvres[["work_id", "genre"]],
    on="work_id",
    how="left"
)

# On compte le nombre d'oeuvres possédant chaque sujet dans chaque genre

compte = sujets.groupby(["genre", "sujet"])["work_id"].transform("nunique")

# On conserve les sujets présents dans au moins 5 oeuvres du même genre

sujets = sujets[compte >= min_occurrences_sujet].copy()

# On retire la colonne genre pour retrouver la structure initiale

sujets = sujets.drop(columns="genre")

etapes.append(mesurer(
    "E3",
    f"Sans sujets génériques ni rares (moins de {min_occurrences_sujet} oeuvres par genre)",
    "Un sujet trop général ou rare dans son genre ne sert pas à comparer deux livres",
    oeuvres,
    sujets
))


# E4 - résumés nettoyés

def nettoyer_resume(texte):
    if pd.isna(texte):
        return np.nan
    
    t = re.sub(r"<[^>]+>", " ", str(texte))       # balises HTML
    t = re.sub(r"https?://\S+|www\.\S+", " ", t)  # liens
    t = re.sub(r"\s+", " ", t).strip()           # espaces multiples
    
    if t:
        return t
    return np.nan


oeuvres["resume"] = oeuvres["resume"].apply(nettoyer_resume)

etapes.append(mesurer(
    "E4",
    "Résumés: balises HTML, liens et espaces retirés",
    "Texte propre avant la vectorisation",
    oeuvres,
    sujets
))


# E5 - notes peu fiables : moyenne bayésienne
# On ne supprime aucune oeuvre
# MODIFICATION : on calcule C séparément pour chaque genre

C = oeuvres.groupby("genre")["note_moyenne"].transform("mean")

oeuvres["note_ponderee"] = (
    (oeuvres["nb_notes"] * oeuvres["note_moyenne"] + min_notes * C)
    / (oeuvres["nb_notes"] + min_notes)
)

etapes.append(mesurer(
    "E5",
    f"Note pondérée (m={min_notes}, C calculé par genre)",
    "Une note sur 1 ou 2 avis tire vers les extrêmes, on la rapproche de la moyenne du genre",
    oeuvres,
    sujets
))


# E6 - années et pages aberrantes mises à vide
# On garde l'oeuvre

oeuvres.loc[oeuvres["annee"] < annee_min, "annee"] = np.nan

oeuvres.loc[
    (oeuvres["pages"] < pages_min) |
    (oeuvres["pages"] > pages_max),
    "pages"
] = np.nan

etapes.append(mesurer(
    "E6",
    "Années < 1800 et pages hors [50, 1000] mises à vide",
    "Valeurs hors échelle ou probablement erronées, l'oeuvre est conservée",
    oeuvres,
    sujets
))


# Tableau avant / après

tableau = pd.DataFrame(etapes)

print(tableau.drop(columns="justification").to_string(index=False))

print(oeuvres)
print(sujets)


# Nombre d'oeuvres par genre avant la jointure

print("\nNombre d'oeuvres par genre :")
print(oeuvres["genre"].value_counts())


# Nombre de sujets distincts par genre

print("\nNombre de sujets distincts par genre :")

sujets_par_genre = sujets.merge(
    oeuvres[["work_id", "genre"]],
    on="work_id",
    how="left"
)

print(sujets_par_genre.groupby("genre")["sujet"].nunique())


# Moyenne des notes par genre

print("\nMoyenne des notes par genre :")
print(oeuvres.groupby("genre")["note_moyenne"].mean())


# Jointure finale : une ligne par oeuvre et par sujet

oeuvres = oeuvres.merge(
    sujets[["work_id", "sujet"]],
    on="work_id",
    how="left"
)


# Export du fichier CSV

oeuvres.to_csv(
    "data/final/oeuvres.csv",
    index=False
)

print(oeuvres.columns)


# Vérification finale

print("\nNombre total de lignes :", len(oeuvres))
print("Nombre total d'oeuvres :", oeuvres["work_id"].nunique())

print("\nNombre d'oeuvres distinctes par genre :")
print(oeuvres.groupby("genre")["work_id"].nunique())

print("\nExport oeuvres.csv terminé.")