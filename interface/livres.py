"""Page Livres d'Intelys, ouverte depuis la navigation de Streamlit."""
import base64
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd
import streamlit as st

DOSSIER_PAGE = Path(__file__).resolve().parent
DOSSIER_DONNEES = DOSSIER_PAGE.parent / "data" / "final"
DONNEES = DOSSIER_DONNEES / "oeuvres.csv"
FICHES_AUTEURS = DOSSIER_DONNEES / "auteurs_catalogue.csv"
PAR_PAGE = 9


@st.cache_data
def charger_livres(version_catalogue, version_fiches):
    """Regrouper les lignes du catalogue par livre et préparer ses auteurs."""
    df = pd.read_csv(DONNEES, dtype={"work_id": "string"})
    livres = df.drop_duplicates("work_id").dropna(subset=["titre"]).copy()
    noms_auteurs = livres["auteurs"].fillna("") if "auteurs" in livres else pd.Series("", index=livres.index)

    fiches = {}
    if FICHES_AUTEURS.is_file():
        auteurs = pd.read_csv(FICHES_AUTEURS, dtype={"work_id": "string", "author_id": "string"})
        auteurs = auteurs.dropna(subset=["author_id"]).drop_duplicates(["work_id", "nom"])
        auteurs[["annee_naissance", "annee_deces"]] = auteurs[["annee_naissance", "annee_deces"]].fillna(-1)
        fiches = auteurs.set_index(["work_id", "nom"])[["author_id", "annee_naissance", "annee_deces"]].to_dict("index")

    def auteurs_du_livre(work_id, noms):
        noms = [nom.strip() for nom in noms.split("|") if nom.strip()]
        return [
            {"nom": nom, "author_id": None, **fiches.get((work_id, nom), {})}
            for nom in noms
        ]

    livres["noms_auteurs"] = noms_auteurs
    livres["auteurs"] = [
        auteurs_du_livre(work_id, noms)
        for work_id, noms in zip(livres["work_id"], noms_auteurs)
    ]
    return livres.reset_index(drop=True)


@st.cache_data(ttl=86400, show_spinner="Recherche de la biographie…")
def fiche_open_library(author_id):
    """Fiche de l'auteur sur Open Library (les erreurs réseau ne sont pas mises en cache)."""
    requete = urllib.request.Request(
        f"https://openlibrary.org/authors/{author_id}.json",
        headers={"User-Agent": "projet-etudiant-livres"},
    )
    with urllib.request.urlopen(requete, timeout=10) as reponse:
        return json.load(reponse)


def lire_json(url, donnees=None):
    requete = urllib.request.Request(url, data=donnees, headers={"User-Agent": "projet-etudiant-livres"})
    with urllib.request.urlopen(requete, timeout=10) as reponse:
        return json.load(reponse)


@st.cache_data(persist="disk", show_spinner=False)
def traduire(texte):
    """Traduit en français avec Google Traduction (accès gratuit non officiel)."""
    donnees = urllib.parse.urlencode({"client": "gtx", "sl": "auto", "tl": "fr", "dt": "t", "q": texte})
    reponse = lire_json("https://translate.googleapis.com/translate_a/single", donnees.encode())
    return "".join(morceau[0] for morceau in reponse[0] if morceau[0])


def en_francais(texte):
    """Renvoie (texte, traduit). Si la traduction échoue, on garde le texte d'origine."""
    try:
        return traduire(texte), True
    except (urllib.error.URLError, TimeoutError, ValueError, TypeError, IndexError):
        return texte, False


@st.cache_data(ttl=86400, show_spinner=False)
def bio_wikipedia(wikidata_id):
    """Résumé du Wikipédia français. L'identifiant Wikidata évite de confondre deux homonymes."""
    entites = lire_json(
        "https://www.wikidata.org/w/api.php?action=wbgetentities&props=sitelinks&sitefilter=frwiki"
        f"&format=json&ids={urllib.parse.quote(wikidata_id)}"
    )
    page = entites.get("entities", {}).get(wikidata_id, {}).get("sitelinks", {}).get("frwiki")
    if not page:
        return None
    titre = urllib.parse.quote(page["title"].replace(" ", "_"), safe="")
    resume = lire_json(f"https://fr.wikipedia.org/api/rest_v1/page/summary/{titre}")
    return {"texte": resume.get("extract", ""), "lien": f"https://fr.wikipedia.org/wiki/{titre}"}


def nettoyer_bio(bio):
    """Retire les images, le HTML et les renvois de source du texte d'Open Library."""
    if isinstance(bio, dict):
        bio = bio.get("value", "")
    bio = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", bio or "")
    bio = re.sub(r"<[^>]+>", "", bio)
    bio = re.split(r"\n\s*(?:\*\*Source|\(\[Source|\[Source|-{3,}|\[1\]:)", bio)[0]
    return bio.strip()


def proteger(texte):
    """Empêche un titre ou un nom d'être lu comme du Markdown."""
    return re.sub(r"([\\`*_\[\]<>#$~|:])", r"\\\1", str(texte))


@st.dialog("Biographie", width="large")
def afficher_auteur(auteur, livres):
    st.subheader(proteger(auteur["nom"]))

    # Dans les données, -1 veut dire « année inconnue »
    naissance, deces = auteur["annee_naissance"], auteur["annee_deces"]
    if naissance > 0:
        st.caption(f"{naissance:.0f} – {deces:.0f}" if deces > 0 else f"Année de naissance : {naissance:.0f}")

    try:
        fiche = fiche_open_library(auteur["author_id"])
    except (urllib.error.URLError, TimeoutError, ValueError):
        fiche = None

    photos = [p for p in ((fiche or {}).get("photos") or []) if p > 0]

    # 1. Wikipédia en français, 2. sinon la biographie d'Open Library traduite
    wiki = None
    wikidata_id = ((fiche or {}).get("remote_ids") or {}).get("wikidata")
    if wikidata_id:
        try:
            wiki = bio_wikipedia(wikidata_id)
        except (urllib.error.URLError, TimeoutError, ValueError):
            pass

    if wiki and wiki["texte"]:
        bio, source = wiki["texte"], f"[Wikipédia]({wiki['lien']})"
    else:
        bio, source = nettoyer_bio((fiche or {}).get("bio")), ""
        if bio:
            bio, traduit = en_francais(bio)
            mention = "traduction automatique" if traduit else "traduction indisponible"
            source = f"[Open Library](https://openlibrary.org/authors/{auteur['author_id']}), {mention}"

    colonne_photo, colonne_texte = st.columns([1, 3])
    if photos:
        colonne_photo.image(f"https://covers.openlibrary.org/a/id/{photos[0]}-M.jpg")
    else:
        colonne_photo.markdown("## 👤")

    with colonne_texte:
        if bio:
            st.markdown(bio)
            st.caption(f"Source : {source}")
        elif fiche is None:
            st.warning("Impossible de joindre Open Library. Vérifie ta connexion et réessaie.")
        else:
            st.info("Pas encore de biographie disponible pour cet auteur.")

    siens = livres[livres["auteurs"].apply(lambda a: any(x["author_id"] == auteur["author_id"] for x in a))]
    st.markdown("**Ses livres dans notre catalogue**")
    for titre in siens.sort_values("nb_lecteurs", ascending=False)["titre"].head(8):
        st.markdown(f"- {proteger(titre)}")


def afficher_couverture(colonne, livre):
    cover_id = livre["cover_id"]
    if pd.notna(cover_id) and cover_id > 0:
        colonne.image(f"https://covers.openlibrary.org/b/id/{int(cover_id)}-M.jpg")
    else:
        colonne.markdown("## 📕")


def afficher_auteurs_livre(livre, livres):
    for index, auteur in enumerate(livre["auteurs"]):
        if auteur["author_id"] is None:
            st.caption(proteger(auteur["nom"]))
        elif st.button(
            proteger(auteur["nom"]),
            key=f"auteur_{livre['work_id']}_{index}",
        ):
            afficher_auteur(auteur, livres)


def afficher_resume(livre, complet=False):
    resume = livre["resume"]
    if pd.isna(resume) or not str(resume).strip() or resume == "Absent":
        st.caption("Résumé non disponible.")
        return

    resume, traduit = en_francais(resume)
    if complet or len(resume) <= 220:
        st.markdown(proteger(resume))
    else:
        st.markdown(proteger(resume[:220].rsplit(" ", 1)[0]) + "…")
        with st.expander("Lire le résumé complet"):
            st.markdown(proteger(resume))
    if not traduit:
        st.caption("Traduction indisponible : résumé d'origine.")


def ouvrir_fiche(work_id):
    st.session_state["catalogue_work_id"] = str(work_id)


def afficher_livre(livre, livres):
    with st.container(border=True, key=f"carte_{livre['work_id']}"):
        couverture, infos = st.columns([1, 2])
        afficher_couverture(couverture, livre)

        with infos:
            st.button(
                proteger(livre["titre"]),
                key=f"fiche_livre_{livre['work_id']}",
                help="Ouvrir la fiche détaillée",
                on_click=ouvrir_fiche,
                args=(livre["work_id"],),
            )
            if pd.notna(livre["note_moyenne"]):
                st.caption(f"⭐ {livre['note_moyenne']:.1f} / 5 · {livre['nb_notes']} notes")

        afficher_auteurs_livre(livre, livres)
        afficher_resume(livre)


def afficher_fiche_livre(livre, livres):
    with st.container(border=True, key=f"fiche_detail_{livre['work_id']}"):
        couverture, infos = st.columns([1, 3])
        afficher_couverture(couverture, livre)

        with infos:
            st.subheader(proteger(livre["titre"]))
            annee = livre["annee"]
            if pd.notna(annee) and annee > 0:
                st.markdown(f"**Première publication** · {int(annee)}")
            else:
                st.markdown("**Première publication** · Année inconnue")

            genre = livre["genre"]
            if pd.notna(genre):
                libelle_genre = "Vie pratique" if genre == "pratique" else genre.capitalize()
                st.markdown(f"**Genre** · {proteger(libelle_genre)}")

            if pd.notna(livre["pages"]) and livre["pages"] > 0:
                st.markdown(f"**Pages** · {int(livre['pages'])}")

            note = livre["note_moyenne"]
            if pd.notna(note):
                note_affichee = f"{note:.2f}".replace(".", ",")
                st.markdown(f"**Note moyenne** · {note_affichee} / 5")
            else:
                st.markdown("**Note moyenne** · Indisponible")
            if pd.notna(livre["nb_notes"]):
                st.caption(f"{int(livre['nb_notes'])} avis")

            st.markdown("**Auteur(s)**")
            if livre["auteurs"]:
                afficher_auteurs_livre(livre, livres)
            else:
                st.caption("Auteur inconnu")

        st.markdown("### Résumé")
        afficher_resume(livre, complet=True)


def image_svg(chemin):
    contenu = base64.b64encode(chemin.read_bytes()).decode()
    return f"data:image/svg+xml;base64,{contenu}"


fichier_style = DOSSIER_PAGE / "style.css"
fond = DOSSIER_PAGE / "fond.svg"
bandeau = DOSSIER_PAGE / "bandeau.svg"
style_illustre = all(chemin.is_file() for chemin in (fichier_style, fond, bandeau))

if style_illustre:
    style = fichier_style.read_text(encoding="utf-8")
    style = style.replace("FOND", image_svg(fond)).replace("BANDEAU", image_svg(bandeau))
    st.markdown(f"<style>{style}</style>", unsafe_allow_html=True)

classe_entete = "entete" if style_illustre else "intelys-entete"
st.markdown(
    f"""<header class="{classe_entete}">
    <h1>Livres</h1>
    <p>Clique sur le titre d’un livre pour ouvrir sa fiche.</p>
    </header>""",
    unsafe_allow_html=True,
)

if not DONNEES.is_file():
    st.error("Le fichier data/final/oeuvres.csv est introuvable.")
    st.stop()

version_fiches = FICHES_AUTEURS.stat().st_mtime_ns if FICHES_AUTEURS.is_file() else None
livres = charger_livres(DONNEES.stat().st_mtime_ns, version_fiches)

work_id_choisi = st.session_state.get("catalogue_work_id")
if work_id_choisi is not None:
    # Conserver les widgets du catalogue pendant que la fiche est affichée.
    for cle in list(st.session_state):
        if cle.startswith(("catalogue_filtre_", "catalogue_page_")):
            st.session_state[cle] = st.session_state[cle]

    if st.button("Retour au catalogue", key="voir_tout_le_catalogue"):
        st.session_state.pop("catalogue_work_id")
        st.rerun()

    livre_choisi = livres[livres["work_id"] == work_id_choisi]
    if not livre_choisi.empty:
        afficher_fiche_livre(livre_choisi.iloc[0], livres)
        st.stop()

    st.session_state.pop("catalogue_work_id")
    st.info("Ce livre est introuvable dans le catalogue.")

with st.container(border=True, key="filtres"):
    colonne_recherche, colonne_tri, colonne_resume = st.columns([3, 2, 2], vertical_alignment="bottom")
    recherche = colonne_recherche.text_input(
        "Titre ou auteur", placeholder="Ex. : Colleen Hoover", key="catalogue_filtre_recherche"
    ).strip()
    tri = colonne_tri.selectbox(
        "Trier par",
        ["Les plus lus", "Les mieux notés", "Titre (A à Z)", "Genre (A à Z)", "Auteur (A à Z)"],
        key="catalogue_filtre_tri",
    )
    avec_resume = colonne_resume.toggle(
        "Seulement avec un résumé", value=True, key="catalogue_filtre_resume"
    )

resultat = livres
if recherche:
    dans_titre = resultat["titre"].str.contains(recherche, case=False, regex=False, na=False)
    dans_auteur = resultat["noms_auteurs"].str.contains(recherche, case=False, regex=False, na=False)
    resultat = resultat[dans_titre | dans_auteur]
if avec_resume:
    resultat = resultat[resultat["resume"].notna() & (resultat["resume"] != "Absent")]

def cle_alphabetique(colonne):
    """Ignorer les accents et la casse pour le tri."""
    return (
        colonne.astype("string[python]").str.normalize("NFKD")
        .str.replace(r"[\u0300-\u036f]", "", regex=True)
        .str.casefold()
    )


if tri == "Les plus lus":
    resultat = resultat.sort_values("nb_lecteurs", ascending=False)
elif tri == "Les mieux notés":
    # On écarte les livres avec trop peu de notes pour que le classement ait un sens
    resultat = resultat[resultat["nb_notes"] >= 20].sort_values(["note_moyenne", "nb_notes"], ascending=False)
elif tri == "Genre (A à Z)":
    resultat = resultat.sort_values(
        ["genre", "titre"],
        key=cle_alphabetique,
    )
elif tri == "Auteur (A à Z)":
    premier_auteur = resultat["noms_auteurs"].str.partition("|")[0].str.strip().replace("", pd.NA)
    resultat = (
        resultat.assign(premier_auteur=premier_auteur)
        .sort_values(
            ["premier_auteur", "titre"],
            key=cle_alphabetique,
            na_position="last",
        )
        .drop(columns="premier_auteur")
    )
else:
    resultat = resultat.sort_values("titre", key=lambda s: s.str.lower())

if resultat.empty:
    st.info("Aucun livre ne correspond à ta recherche.")
    st.stop()

nb_pages = (len(resultat) - 1) // PAR_PAGE + 1
colonne_total, colonne_page = st.columns([3, 1], vertical_alignment="bottom")
colonne_total.write(f"**{len(resultat)}** livres")
# La clé change avec les filtres : on revient à la page 1 après une nouvelle recherche
page = colonne_page.number_input(
    f"Page (sur {nb_pages})", 1, nb_pages, 1, key=f"catalogue_page_{recherche}_{tri}_{avec_resume}"
)

a_afficher = resultat.iloc[(page - 1) * PAR_PAGE : page * PAR_PAGE].to_dict("records")
for debut in range(0, len(a_afficher), 3):
    for colonne, livre in zip(st.columns(3), a_afficher[debut : debut + 3]):
        with colonne:
            afficher_livre(livre, livres)
