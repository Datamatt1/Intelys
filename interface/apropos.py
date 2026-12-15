"""Étude de cas INTELYS pour la page À propos de l’application."""

import streamlit as st


st.markdown(
    """
    <header class="intelys-entete">
        <h1>À propos d’INTELYS</h1>
        <p>Un projet de formation Data Analyst, du catalogue brut à une application
        de recommandation de livres.</p>
    </header>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    **INTELYS est l’entreprise fictive que nous avons créée pour ce projet d’équipe.**
    Notre client fictif est un réseau de médiathèques rurales de la Creuse.
    Son besoin était simple. À partir d’un livre qu’une personne a aimé,
    comment lui proposer une prochaine lecture, dès sa première visite ?

    Nous avons conçu un prototype dans lequel il suffit de rechercher un titre ou un auteur,
    de choisir un ouvrage et d’obtenir jusqu’à cinq suggestions. Le choix du livre fournit
    au moteur son point de départ, même sans historique de lecture.
    """
)

col_depart, col_catalogue, col_genres = st.columns(3)
col_depart.metric("Ouvrages dans l’extrait initial", "49 067")
col_catalogue.metric("Ouvrages dans le catalogue de la démo", "2 401")
col_genres.metric("Genres dans la démo", "4")

lien_recommandations, lien_catalogue, lien_stats = st.columns(3)
lien_recommandations.page_link("recommandation.py", label="Essayer les recommandations")
lien_catalogue.page_link("livres.py", label="Explorer le catalogue")
lien_stats.page_link("stats.py", label="Voir les statistiques")

st.divider()
st.header("D’où viennent les données ?")
st.markdown(
    """
    Notre formateur nous a fourni un extrait d’**Open Library**, le catalogue ouvert
    de l’Internet Archive. Il contenait cinq fichiers CSV sur les **livres**, les
    **auteurs**, les **liens entre livres et auteurs**, les **sujets** et les
    **notes des lecteurs**. Les couvertures sont affichées via Open Library.

    Pour cadrer le service, nous avons aussi étudié les données de l’**Insee** sur la
    Creuse, le baromètre du **Centre national du livre** sur les habitudes de lecture
    et les ressources de l’**Observatoire de la lecture publique**. Cette étude nous
    a aidés à définir le public visé et à privilégier un parcours simple.
    """
)

with st.expander("Consulter les sources"):
    st.markdown(
        """
        - [Exports d’Open Library](https://openlibrary.org/developers/dumps)
        - [API des couvertures Open Library](https://openlibrary.org/dev/docs/api/covers)
        - [Insee – dossier complet de la Creuse](https://www.insee.fr/fr/statistiques/2011101?geo=DEP-23)
        - [CNL – baromètre 2025 « Les Français et la lecture »](https://centrenationaldulivre.fr/sites/default/files/2025-04/Barom%C3%A8tre%20Les%20Fran%C3%A7ais%20et%20la%20lecture%20Synth%C3%A8se%202025-04-08.pdf)
        - [Ministère de la Culture – Observatoire de la lecture publique](https://www.culture.gouv.fr/thematiques/livre-et-lecture/pour-les-professionnels-des-bibliotheques/donnees-sur-les-bibliotheques/observatoire-de-la-lecture-publique)
        """
    )

st.header("Comment le projet a avancé")
st.markdown(
    """
    **Cadrer le besoin.** Nous avons étudié le territoire et les usages de lecture.
    Nous avons choisi une recherche par titre ou par auteur et des suggestions
    illustrées, accessibles dès la première visite.

    **Construire un catalogue commun.** Avec Python et pandas, nous avons vérifié
    les valeurs manquantes et l’échelle des notes, retiré des doublons et uniformisé
    les sujets. Nous avons relié les tables avec les identifiants des œuvres et des auteurs.
    Un même livre peut avoir plusieurs auteurs et plusieurs sujets. Pour compter les ouvrages,
    nous nous sommes appuyés sur leur identifiant unique.

    **Définir les règles et analyser le catalogue.** Nous avons retenu jusqu’aux trois
    premiers auteurs selon leur rang et écarté des libellés de sujets trop génériques
    ou techniques. La démo couvre quatre genres — **policier, histoire, science-fiction
    et vie pratique**. Nous avons ensuite utilisé SQL avec DuckDB pour explorer le catalogue.
    La page **Stats** restitue cinq indicateurs sur les auteurs, les genres, les notes et les
    livres les plus lus.

    **Comparer les méthodes, puis livrer une démo.** Nous avons testé la proximité
    entre les sujets et celle entre les résumés avant de les combiner. Nous avons
    précalculé les représentations des résumés pour accélérer leur chargement.
    Streamlit réunit l’accueil, le catalogue, les fiches détaillées, les statistiques
    et le moteur de recommandation.
    """
)

st.header("Comment le moteur choisit les livres")
principes, evaluation = st.columns(2)
with principes:
    st.subheader("Des sujets et des résumés")
    st.markdown(
        """
        La méthode des **plus proches voisins** (KNN) repère les ouvrages qui ressemblent le
        plus au livre choisi. Le moteur combine les sujets communs et le sens des résumés,
        représenté par un modèle multilingue. Les sujets servent aussi à compléter les
        résultats lorsque la comparaison hybride fournit trop peu de candidats.

        La sélection finale écarte les candidats ayant moins de quatre avis. Elle associe,
        selon les candidats disponibles, jusqu’à trois suggestions principales et deux
        découvertes tirées parmi les livres proches.
        """
    )

with evaluation:
    st.subheader("Ce que les essais ont révélé")
    st.markdown(
        """
        Nous avons préparé des grilles pour juger la pertinence des suggestions et testé
        la similarité des résumés avec **24 cas construits pour isoler des difficultés**.
        Dans 20 cas, le résumé attendu était classé devant le résumé piège.

        Dans un exemple de science-fiction, le modèle a rapproché deux phrases affirmant
        que la même planète était habitée et inhabitée. Les mots et le décor sont presque
        identiques, alors que le sens change. Ces essais éclairent les limites de la
        comparaison des résumés. La pertinence pour les lecteurs reste à mesurer en usage réel.
        """
    )

st.header("Ce que ce projet nous a appris")
st.markdown(
    """
    - **Relier les données à un besoin concret.** Le contexte et le public orientent
      les critères du catalogue et les choix d’interface.
    - **Justifier un filtre par ses effets.** En comparant les volumes avant et après
      nettoyage, nous avons pu voir ce que chaque règle conservait ou écartait.
    - **Évaluer un modèle avec des exemples.** Examiner les résultats titre par titre
      nous a aidés à repérer les erreurs qu’un score global peut masquer.
    - **Travailler en équipe et livrer un outil testable.** Les branches Git, les revues
      de code et les restitutions de sprint nous ont appris à partager nos choix et à
      présenter les résultats à un public non technique.
    """
)

st.header("L’équipe")
st.write("Projet réalisé à quatre pendant notre formation Data Analyst.")
st.caption("Rôles présentés lors de la revue du sprint 3.")
equipe = [
    ("Luisa", "Revue de code"),
    ("Sara", "Développement"),
    ("Zoubert", "Product Owner"),
    ("Matthieu", "Scrum Master"),
]
for colonne, (nom, role) in zip(st.columns(len(equipe)), equipe):
    with colonne, st.container(border=True):
        st.markdown(f"**{nom}**")
        st.caption(role)
