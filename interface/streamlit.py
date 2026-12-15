"""Point d'entrée de l'interface Streamlit d'Intelys."""
import subprocess
import sys
from pathlib import Path

# Exécution directe depuis VS Code. Le module Streamlit est déjà chargé
# lorsque son propre serveur exécute ce fichier.
if __name__ == "__main__" and "streamlit" not in sys.modules:
    fichier = Path(__file__).resolve()
    raise SystemExit(
        subprocess.call(
            [sys.executable, "-m", "streamlit", "run", str(fichier)],
            cwd=fichier.parents[1],
        )
    )

import pandas as pd
import streamlit as st

# Streamlit Cloud lance ce fichier depuis un sous-dossier du dépôt.
racine_projet = str(Path(__file__).resolve().parents[1])
if racine_projet not in sys.path:
    sys.path.insert(0, racine_projet)

import moteur


st.set_page_config(page_title="Intelys", layout="wide")


@st.cache_resource
def initialiser_recommandations():
    """Charger les vecteurs précalculés avant d'utiliser le moteur."""
    return moteur.initialiser_nlp()






navigation = st.navigation([
    st.Page("accueil.py", title="Accueil", default=True),
    st.Page("recommandation.py", title="Recommandation", url_path="recommandation"),
    st.Page("livres.py", title="Catalogue", url_path="livres"),
    st.Page("stats.py", title="Stats", url_path="stats"),
    st.Page("apropos.py", title="À propos", url_path="a-propos"),
])

st.markdown("""
<style>
.stApp {
    --prune: #602C49;
    --prune-fonce: #382334;
    --ivoire: #FAF7EF;
    --laiton: #C5A26B;
    --bordure: #DED2C2;
}

.block-container {
    max-width: 1160px;
    padding: 2rem clamp(1.25rem, 3vw, 3rem) 4rem;
}

.stApp h1, .stApp h2, .stApp h3 {
    font-family: Georgia, "Times New Roman", serif;
    letter-spacing: -.025em;
}

.intelys-accueil {
    position: relative;
    isolation: isolate;
    overflow: hidden;
    display: grid;
    align-content: center;
    min-height: clamp(22rem, 57vh, 37rem);
    padding: clamp(1.65rem, 6vw, 5rem);
    border-radius: .65rem;
    background: linear-gradient(120deg, #382334 20%, #5B344E 100%);
}

.intelys-accueil::after {
    position: absolute;
    z-index: -1;
    right: -3rem;
    bottom: -7rem;
    width: clamp(12rem, 33vw, 28rem);
    aspect-ratio: 1 / 1.18;
    border: 1px solid #C5A26B69;
    border-radius: 50% 50% 4% 4%;
    box-shadow: 0 0 0 1.2rem #C5A26B17, 0 0 0 2.4rem #C5A26B13;
    transform: rotate(12deg);
    content: "";
}

.intelys-accueil h1 {
    max-width: 14ch;
    margin: 0;
    padding: 0;
    color: var(--ivoire);
    font-size: clamp(2.2rem, 5.6vw, 5.1rem);
    line-height: 1.04;
    font-weight: 400;
}

.intelys-accueil h1::before {
    display: block;
    width: 3rem;
    height: 2px;
    margin-bottom: 1.4rem;
    background: var(--laiton);
    content: "";
}

.intelys-entete {
    margin-bottom: 1.1rem;
    padding: 1.25rem 0 1.7rem;
    border-bottom: 1px solid var(--bordure);
}

.intelys-entete h1 {
    margin: 0 0 .45rem;
    padding: 0;
    color: var(--prune-fonce);
    font-size: clamp(2.25rem, 5vw, 4.1rem);
    font-weight: 400;
    line-height: 1.1;
}

.intelys-entete p {
    margin: 0;
    color: #594B54;
}

.stButton > button {
    border-radius: .45rem;
    font-weight: 600;
}

.stButton > button[kind="primary"] {
    background-color: var(--prune);
    border-color: var(--prune);
    color: var(--ivoire);
}

.stButton > button[kind="primary"]:hover {
    background-color: var(--prune-fonce);
    border-color: var(--prune-fonce);
    color: var(--ivoire);
}
</style>
""", unsafe_allow_html=True)
navigation.run()
