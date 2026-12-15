"""Recherche de livres et recommandations Intelys."""

import pandas as pd
import streamlit as st

import moteur as m


@st.cache_resource
def charger_catalogue():
    """Charger le catalogue et les vecteurs précalculés."""
    pret = m.initialiser_nlp()
    catalogue = (
        m.livres_1.drop_duplicates("work_id")
        .set_index("work_id")
        .dropna(subset=["titre"])
        .sort_values("titre", key=lambda titres: titres.str.lower())
    )
    return catalogue, pret


def formater_auteurs(livre):
    """Préparer les noms d'auteur pour l'affichage."""
    auteurs = livre.get("auteurs")
    if pd.isna(auteurs):
        return ""

    noms = [nom.strip() for nom in str(auteurs).split("|")]
    return ", ".join(nom for nom in noms if nom)


catalogue, catalogue_complet = charger_catalogue()

noms_genres = {
    "policier": "Policier",
    "histoire": "Histoire",
    "pratique": "Vie pratique",
    "science-fiction": "Science-fiction",
}

etiquettes = {}
for identifiant, livre in catalogue.iterrows():
    titre = str(livre["titre"])
    if pd.notna(livre["annee"]):
        titre += f' ({int(livre["annee"])})'

    auteurs = formater_auteurs(livre)
    if auteurs:
        titre += f" · {auteurs}"

    etiquettes[identifiant] = titre

# Distinguer les titres qui ont encore la même étiquette.
etiquettes_series = pd.Series(etiquettes)
doublons = etiquettes_series[etiquettes_series.duplicated(keep=False)]
for etiquette in doublons.unique():
    ids = doublons[doublons == etiquette].index
    for numero, identifiant in enumerate(ids, 1):
        genre = catalogue.loc[identifiant, "genre"]
        etiquettes[identifiant] = f"{etiquette} · {noms_genres.get(genre, genre)} · {numero}"

st.markdown("""
<header class="intelys-entete">
    <h1>Votre prochaine lecture</h1>
    <p>Choisissez un livre que vous avez aimé et découvrez jusqu’à cinq suggestions.</p>
</header>
""", unsafe_allow_html=True)

if not catalogue_complet:
    st.info(
        "Certaines suggestions ne sont pas encore disponibles. "
        "Vous pouvez déjà découvrir des livres proches de vos goûts."
    )

work_id_accueil = st.session_state.pop("recommandation_work_id", None)
if work_id_accueil is not None and work_id_accueil in catalogue.index:
    st.session_state["livre_choisi"] = work_id_accueil

id_reference = st.selectbox(
    "Quel livre avez-vous aimé ?",
    options=catalogue.index.tolist(),
    format_func=lambda identifiant: etiquettes[identifiant],
    index=None,
    placeholder="Commencez à taper un titre ou un nom d’auteur…",
    key="livre_choisi",
)


def choisir_livre(identifiant):
    st.session_state["livre_choisi"] = identifiant


def afficher_couverture(livre):
    cover_id = livre.get("cover_id")
    if pd.notna(cover_id) and cover_id > 0:
        st.image(
            f"https://covers.openlibrary.org/b/id/{int(cover_id)}-M.jpg",
            width=100,
        )


def afficher_note(livre):
    note = livre.get("note_moyenne")
    avis = livre.get("nb_notes")
    if pd.notna(note):
        texte = f"⭐ **{note:.2f} / 5**".replace(".", ",")
        if pd.notna(avis):
            texte += f" · {int(avis)} avis"
        st.markdown(texte)


def afficher_auteurs(livre):
    auteurs = formater_auteurs(livre)
    if auteurs:
        st.caption(auteurs)


if id_reference is None:
    st.caption(
        f"{len(catalogue):,} livres à découvrir dans notre bibliothèque."
        .replace(",", " ")
    )
    st.subheader("Besoin d'inspiration ?")

    exemples = ["1st to die", "Johnny got his gun", "Brave new world", "Atomic habits"]
    colonnes = st.columns(2)
    for i, titre in enumerate(exemples):
        correspondances = catalogue[catalogue["titre"].str.lower() == titre.lower()]
        if not correspondances.empty:
            identifiant = correspondances.index[0]
            with colonnes[i % 2]:
                st.button(
                    str(correspondances.iloc[0]["titre"]),
                    key=f"exemple_{identifiant}",
                    on_click=choisir_livre,
                    args=(identifiant,),
                    use_container_width=True,
                )
    st.stop()

reference = catalogue.loc[id_reference]

with st.container(border=True):
    image, texte = st.columns([1, 5])
    with image:
        afficher_couverture(reference)
    with texte:
        st.caption("VOTRE LIVRE DE DÉPART")
        st.subheader(str(reference["titre"]))
        afficher_auteurs(reference)
        st.caption(noms_genres.get(reference["genre"], str(reference["genre"])))
        afficher_note(reference)
        if pd.notna(reference["resume"]):
            with st.expander("Lire le résumé"):
                st.write(reference["resume"])

# Les voisins sont recalculés uniquement quand le livre de départ change.
if st.session_state.get("recherche") != id_reference:
    st.session_state["recherche"] = id_reference
    st.session_state["voisins_sujets"] = m.chercher_voisins_sujets(
        id_reference, nombre_voisins=15
    )
    st.session_state["voisins_hybrides"] = m.chercher_voisins_hybrides(
        id_reference, nombre_voisins=15
    )
    st.session_state["resultats"] = m.recommander_livres_final(
        id_reference,
        st.session_state["voisins_sujets"],
        st.session_state["voisins_hybrides"],
    )


def renouveler_decouvertes():
    st.session_state["resultats"] = m.recommander_livres_final(
        id_reference,
        st.session_state["voisins_sujets"],
        st.session_state["voisins_hybrides"],
    )


def carte(identifiant, livre):
    with st.container(border=True):
        afficher_couverture(livre)
        st.subheader(str(livre["titre"]))
        afficher_auteurs(livre)

        infos = [noms_genres.get(livre["genre"], str(livre["genre"]))]
        if pd.notna(livre.get("annee")):
            infos.append(str(int(livre["annee"])))
        if pd.notna(livre.get("pages")):
            infos.append(f'{int(livre["pages"])} pages')
        st.caption(" · ".join(infos))
        afficher_note(livre)

        resume = livre.get("resume")
        if pd.notna(resume) and str(resume).strip():
            extrait = str(resume).strip()
            if len(extrait) > 180:
                extrait = extrait[:180].rsplit(" ", 1)[0] + "…"
            st.write(extrait)
            if len(str(resume)) > 180:
                with st.expander("Lire le résumé complet"):
                    st.write(resume)
        else:
            st.caption("Résumé indisponible.")

        st.button(
            "Trouver des livres similaires",
            key=f"similaire_{identifiant}",
            on_click=choisir_livre,
            args=(identifiant,),
            use_container_width=True,
        )


resultats = st.session_state["resultats"]

st.header("Des livres qui pourraient vous plaire")
if resultats.empty:
    st.info(
        "Nous n'avons pas encore trouvé de livre à vous proposer pour ce titre. "
        "Essayez un autre livre."
    )
else:
    favoris = resultats[resultats["selection"].str.startswith("Fixe")]
    decouvertes = resultats[resultats["selection"].str.startswith("Découverte")]

    if not favoris.empty:
        st.subheader("Nos incontournables")
        st.caption("Des lectures proches de votre choix et appréciées des lecteurs.")
        colonnes = st.columns(len(favoris))
        for colonne, (identifiant, livre) in zip(colonnes, favoris.iterrows()):
            with colonne:
                carte(identifiant, livre)

    if not decouvertes.empty:
        st.subheader("Et pourquoi pas…")
        st.caption("Deux idées pour élargir vos horizons, à renouveler selon vos envies.")
        colonnes = st.columns(len(decouvertes))
        for colonne, (identifiant, livre) in zip(colonnes, decouvertes.iterrows()):
            with colonne:
                carte(identifiant, livre)
        st.button(
            "Découvrir d'autres livres",
            type="primary",
            on_click=renouveler_decouvertes,
        )

    if len(resultats) < 5:
        st.caption(
            "Nous n'avons pas trouvé cinq suggestions pour ce titre. "
            "Essayez un autre titre pour voir davantage de suggestions."
        )
