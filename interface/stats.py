"""Page Streamlit des cinq KPI du Sprint 3 du projet INTELYS."""

from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st


# Intelys/interface/stats.py -> Intelys/data/final/oeuvres.csv
RACINE_PROJET = Path(__file__).resolve().parent.parent
CHEMIN_PAR_DEFAUT = str(RACINE_PROJET / "data" / "final" / "oeuvres.csv")

TOP_AUTEURS = 10
SEUIL_NOTE = 4.5
SEUIL_NB_NOTES = 2

@st.cache_data(show_spinner="Chargement des données...")
def charger_donnees(chemin: str = CHEMIN_PAR_DEFAUT) -> pd.DataFrame:
    """Charge le CSV, qui contient une ligne par couple livre-sujet."""
    df = pd.read_csv(chemin)
    df["genre"] = df["genre"].str.strip().str.capitalize()
    return df


def livres_uniques(df: pd.DataFrame) -> pd.DataFrame:
    """Conserve une seule ligne par livre."""
    return df.drop_duplicates(subset="work_id").copy()


def livres_par_auteur(df: pd.DataFrame) -> pd.DataFrame:
    """Crée une ligne par couple livre-auteur."""
    livres = livres_uniques(df)
    livres["auteur"] = livres["auteurs"].str.split(",")
    livres = livres.explode("auteur")
    livres["auteur"] = livres["auteur"].str.strip()
    return livres


def _barres_horizontales(
    data: pd.DataFrame,
    cat: str,
    val: str,
    titre_val: str,
    format_val: str = "d",
    domaine=None,
) -> alt.LayerChart:
    base = alt.Chart(data).encode(
        y=alt.Y(f"{cat}:N", sort="-x", title=None),
        x=alt.X(
            f"{val}:Q",
            title=titre_val,
            scale=alt.Scale(domain=domaine) if domaine is not None else alt.Undefined,
        ),
        tooltip=[
            alt.Tooltip(f"{cat}:N"),
            alt.Tooltip(f"{val}:Q", format=",d" if format_val == "d" else format_val),
        ],
    )

    barres = base.mark_bar()
    textes = base.mark_text(align="left", dx=4).encode(
        text=alt.Text(f"{val}:Q", format=format_val)
    )

    return (barres + textes).properties(height=alt.Step(28))


def kpi_livres_par_auteur(df: pd.DataFrame) -> pd.Index:
    """Affiche les dix auteurs les plus représentés et renvoie leurs noms."""
    st.subheader("1 · Nombre de livres par auteur")
    st.caption(
        "Les dix auteurs les plus représentés, classés par nombre de livres décroissant."
    )

    par_auteur = (
        livres_par_auteur(df)
        .groupby("auteur")["work_id"]
        .nunique()
        .sort_values(ascending=False)
        .head(TOP_AUTEURS)
        .rename("nb_livres")
        .reset_index()
    )

    st.altair_chart(
        _barres_horizontales(par_auteur, "auteur", "nb_livres", "Nombre de livres"),
        use_container_width=True,
    )

    return pd.Index(par_auteur["auteur"])


def kpi_note_moyenne_par_auteur(df: pd.DataFrame, auteurs_top: pd.Index) -> None:
    st.subheader("2 · Note moyenne par auteur")
    st.caption("Notes sur 5, classées par ordre décroissant pour les dix auteurs précédents.")

    livres = livres_par_auteur(df)
    notes = (
        livres[livres["auteur"].isin(auteurs_top)]
        .groupby("auteur")["note_moyenne"]
        .mean()
        .round(2)
        .sort_values(ascending=False)
        .rename("note_moyenne")
        .reset_index()
    )

    st.altair_chart(
        _barres_horizontales(
            notes,
            "auteur",
            "note_moyenne",
            "Note moyenne (/5)",
            format_val=".2f",
            domaine=[0, 5],
        ),
        use_container_width=True,
    )


def kpi_genres_mieux_notes(df: pd.DataFrame) -> None:
    st.subheader("3 · Quels genres parmi les livres les mieux notés ?")
    st.caption(f"Note moyenne > {SEUIL_NOTE} et nombre de notes > {SEUIL_NB_NOTES}.")

    livres = livres_uniques(df)
    mieux_notes = livres[
        (livres["note_moyenne"] > SEUIL_NOTE)
        & (livres["nb_notes"] > SEUIL_NB_NOTES)
    ]

    repartition = mieux_notes["genre"].value_counts().rename("nb_livres").reset_index()
    repartition.columns = ["genre", "nb_livres"]

    total = repartition["nb_livres"].sum()
    repartition["part (%)"] = (repartition["nb_livres"] / total * 100).round(1)

    col_graph, col_table = st.columns([3, 2])

    with col_graph:
        donut = (
            alt.Chart(repartition)
            .mark_arc(innerRadius=60)
            .encode(
                theta="nb_livres:Q",
                color=alt.Color("genre:N", title="Genre"),
                tooltip=["genre:N", "nb_livres:Q", "part (%):Q"],
            )
        )
        st.altair_chart(donut, use_container_width=True)

    with col_table:
        st.dataframe(repartition, hide_index=True, use_container_width=True)

    st.caption(f"{total} occurrences de genre au total")


def kpi_livres_par_genre(df: pd.DataFrame) -> None:
    st.subheader("4 · Nombre de livres par genre")
    st.caption("Classement décroissant du nombre de livres par genre.")

    par_genre = (
        livres_uniques(df)
        .groupby("genre")["work_id"]
        .nunique()
        .sort_values(ascending=False)
        .rename("nb_livres")
        .reset_index()
    )

    st.altair_chart(
        _barres_horizontales(par_genre, "genre", "nb_livres", "Nombre de livres"),
        use_container_width=True,
    )


def kpi_livres_les_plus_lus(df: pd.DataFrame) -> None:
    st.subheader("5 · Les 10 livres les plus lus")
    st.caption("Classement par nombre de lecteurs décroissant.")

    top = (
        livres_uniques(df)
        .sort_values("nb_lecteurs", ascending=False)
        .head(10)[["titre", "auteurs", "genre", "nb_lecteurs"]]
        .reset_index(drop=True)
    )
    top.index = top.index + 1
    top.columns = ["Titre", "Auteur", "Genre", "Lecteurs"]

    st.dataframe(
        top,
        column_config={"Lecteurs": st.column_config.NumberColumn(format="%d")},
        use_container_width=True,
    )


def afficher_stats(chemin_csv: str = CHEMIN_PAR_DEFAUT) -> None:
    """Charge les données et affiche les cinq KPI."""
    if not Path(chemin_csv).is_file():
        st.error(f"Fichier introuvable : {chemin_csv}")
        return

    df = charger_donnees(chemin_csv)
    st.header("Premiers indicateurs (KPI)")

    nb_livres = df["work_id"].nunique()
    nb_auteurs = livres_par_auteur(df)["auteur"].nunique()
    nb_genres = df["genre"].nunique()

    c1, c2, c3 = st.columns(3)
    c1.metric("Livres", f"{nb_livres:,}".replace(",", " "))
    c2.metric("Auteurs distincts", f"{nb_auteurs:,}".replace(",", " "))
    c3.metric("Genres", nb_genres)

    auteurs_top = kpi_livres_par_auteur(df)
    kpi_note_moyenne_par_auteur(df, auteurs_top)
    kpi_genres_mieux_notes(df)
    kpi_livres_par_genre(df)
    kpi_livres_les_plus_lus(df)


# Streamlit exécute ce fichier quand la page Stats est sélectionnée.
afficher_stats()
