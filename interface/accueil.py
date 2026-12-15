"""Page d'accueil d'Intelys : recherche, Top 5 et accès aux recommandations."""
import pandas as pd
import streamlit as st

import moteur


NB_AVIS_MIN_TOP = moteur.NB_NOTES_MIN

# Palette intermédiaire
BLEU = "#1D4E9A"
BLEU_FONCE = "#13365F"
TEXTE_SECONDAIRE = "#55627A"
ROUGE = "#B83A4B"
AMBRE = "#B7791F"


def mise_en_forme_page():
    """Ajoute le CSS de la page : bordures des cartes, alertes et étiquettes."""
    st.markdown(f"""
    <style>
    div[data-testid="stVerticalBlockBorderWrapper"] {{
        border-top: 3px solid {BLEU} !important;
    }}
    .etiquette-rouge {{
        display: inline-block; font-size: 11px; font-weight: 600;
        color: {ROUGE}; background: #FBEFF1;
        border-radius: 999px; padding: 2px 8px;
    }}
    .alerte-rouge {{
        border: 1px solid #DDE3EE; border-left: 4px solid {ROUGE};
        padding: 10px 14px; background: #FFFFFF;
        border-radius: 8px; color: {TEXTE_SECONDAIRE};
    }}
    .etoile {{ color: {AMBRE}; }}
    .auteur {{ color: {TEXTE_SECONDAIRE}; font-size: 13px; }}
    </style>
    """, unsafe_allow_html=True)


def url_couverture(cover_id):
    """Adresse de la couverture (Open Library), ou None si elle manque."""
    if pd.isna(cover_id):
        return None
    return f"https://covers.openlibrary.org/b/id/{int(cover_id)}-M.jpg"


def texte_annee_pages(livre):
    """Construit la ligne « genre · année · pages », sans les valeurs vides."""
    annee = "" if pd.isna(livre["annee"]) else str(int(livre["annee"]))
    pages = "" if pd.isna(livre["pages"]) else f"{int(livre['pages'])} pages"
    return " · ".join(x for x in [livre["genre"], annee, pages] if x)


def carte_livre(livre, cle):
    """Affiche le livre et les boutons vers le catalogue et les recommandations."""
    with st.container(border=True):
        url = url_couverture(livre["cover_id"])
        if url:
            st.image(url, width=110)
        st.markdown(f"**{livre['titre']}**")
        if pd.notna(livre["auteurs"]):
            st.markdown(f"<span class='auteur'>{livre['auteurs']}</span>", unsafe_allow_html=True)
        st.caption(texte_annee_pages(livre))
        st.markdown(
            f"<span class='etoile'>★</span> <strong>{livre['note_moyenne']:.2f} / 5</strong> "
            f"· {int(livre['nb_notes'])} avis",
            unsafe_allow_html=True,
        )
        if st.button("Voir le résumé", key=f"{cle}_resume", use_container_width=True):
            st.session_state["catalogue_work_id"] = str(livre["work_id"])
            st.switch_page("livres.py")
        if st.button("Recommandations", key=f"{cle}_recommandations", use_container_width=True):
            st.session_state["recommandation_work_id"] = livre["work_id"]
            st.switch_page("recommandation.py")


def top_cinq():
    """Les 5 livres les mieux notés (note pondérée), avec un minimum d'avis."""
    livres = moteur.livres_1.drop_duplicates("work_id")
    livres = livres[livres["nb_notes"] >= NB_AVIS_MIN_TOP]
    return livres.sort_values("note_ponderee", ascending=False).head(5)


def afficher_top_cinq():
    st.subheader("Top 5")
    st.caption("Classement par note pondérée, pour les livres ayant assez d'avis.")
    colonnes = st.columns(5)
    for i, (_, livre) in enumerate(top_cinq().iterrows()):
        with colonnes[i]:
            carte_livre(livre, cle=f"top_{livre['work_id']}")


def afficher_resultats(texte):
    """Affiche les titres qui contiennent le texte saisi, par groupes de trois."""
    livres = moteur.livres_1.drop_duplicates("work_id")
    masque_titre = livres["titre"].fillna("").str.contains(texte, case=False, regex=False)
    masque_auteur = livres["auteurs"].fillna("").str.contains(texte, case=False, regex=False)
    trouves = livres[masque_titre | masque_auteur]
    st.subheader(f"{len(trouves)} résultat(s) pour « {texte} »")
    if trouves.empty:
        st.markdown(
            f"<div class='alerte-rouge'><strong style='color:{ROUGE}'>Aucun titre ne correspond.</strong> "
            "Essayez un autre mot ou vérifiez l'orthographe.</div>",
            unsafe_allow_html=True,
        )
        return
    trouves = trouves.sort_values("note_ponderee", ascending=False).head(12)
    for debut in range(0, len(trouves), 3):
        lignes = trouves.iloc[debut:debut + 3]
        colonnes = st.columns(3)
        for col, (_, livre) in zip(colonnes, lignes.iterrows()):
            with col:
                carte_livre(livre, cle=f"res_{livre['work_id']}")


def accueil():
    mise_en_forme_page()
    st.markdown(
        f"<h1 style='text-align:center;color:{BLEU_FONCE}'>BIENVENUE - MÉDIATHÈQUE LA CREUSE</h1>"
        f"<p style='text-align:center;font-size:19px;color:{TEXTE_SECONDAIRE}'>"
        "Votre prochain livre commence par un livre que vous aimez</p>",
        unsafe_allow_html=True,
    )
    recherche = st.text_input(
        "Recherche", placeholder="Rechercher un titre ou un auteur", label_visibility="collapsed"
    )
    if recherche.strip():
        afficher_resultats(recherche.strip())
    else:
        afficher_top_cinq()


accueil()
