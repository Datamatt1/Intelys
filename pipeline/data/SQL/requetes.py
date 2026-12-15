import duckdb
import pandas as pd
import matplotlib.pyplot as plt

livres_complet_copie = pd.read_csv("data/final/livres_filtre.csv")


duckdb.sql("""
CREATE TABLE livres AS
SELECT * FROM livres_complet_copie
""")

requete = """
SELECT * FROM livres
"""

print(duckdb.sql(requete).df())

requete1 = """
DESCRIBE livres
"""

print(duckdb.sql(requete1).df())

requete2= """
SELECT nom AS auteur, COUNT(work_id) AS nombre_livres, AVG(note_moyenne) AS note_moyenne FROM livres
GROUP BY nom
ORDER BY COUNT(work_id) DESC
LIMIT 10
"""
print(duckdb.sql(requete2).df())

requete3 = """
SELECT genre, COUNT(genre) AS nombre_livres, AVG(nb_lecteurs) AS nb_moyen_lecteur, AVG(note_moyenne) AS note_moyenne FROM livres
GROUP BY genre
ORDER BY AVG(nb_lecteurs) DESC
"""

print(duckdb.sql(requete3).df())


requete4="""
SELECT work_id, AVG(note_moyenne), nb_notes, genre FROM livres
GROUP BY  nb_notes, work_id, genre
HAVING AVG(note_moyenne)>4.5
ORDER BY nb_notes DESC, AVG(note_moyenne) DESC
LIMIT 50
"""
print(duckdb.sql(requete4).df())

requete5 = """
SELECT genre, COUNT(*) AS nombre_livres
FROM (
    SELECT work_id, AVG(note_moyenne), nb_notes, genre
    FROM livres
    GROUP BY nb_notes, work_id, genre
    HAVING AVG(note_moyenne) > 4.5 AND nb_notes>2
    ORDER BY nb_notes DESC, AVG(note_moyenne) DESC
) AS top_livres
GROUP BY genre
ORDER BY nombre_livres DESC
"""
resultat=duckdb.sql(requete5).df()
print(duckdb.sql(requete5).df())

plt.figure(figsize=(10, 5))
plt.bar(resultat["genre"], resultat["nombre_livres"])
plt.title("Répartition des 50 livres les mieux notés par genre")
plt.xlabel("Genre littéraire")
plt.ylabel("Nombre de livres")
plt.show()

requete6="""
SELECT annee_premiere_publication, AVG(nb_pages_median) AS moyenne_pages FROM livres
GROUP BY annee_premiere_publication
ORDER BY annee_premiere_publication ASC
"""
resultat2=duckdb.sql(requete6).df()
print(duckdb.sql(requete6).df())

plt.figure(figsize=(14, 6))
plt.plot(resultat2["annee_premiere_publication"],resultat2["moyenne_pages"])
plt.title("Évolution du nombre moyen de pages par année")
plt.xlabel("Année de publication")
plt.ylabel("Nombre moyen de pages")
plt.show()


requete7="""
SELECT nom, MAX(annee_premiere_publication) - MIN(annee_premiere_publication) AS activite from LIVRES
GROUP BY nom
ORDER BY activite DESC
LIMIT 50 """

print(duckdb.sql(requete7).df())

requete8= """
SELECT titre, nom, genre, nb_lecteurs FROM livres
ORDER BY nb_lecteurs DESC
LIMIT 10
"""

print(duckdb.sql(requete8).df())

requete9= """
SELECT genre, COUNT(DISTINCT work_id) FROM livres
WHERE nom='Agatha Christie'
GROUP BY genre
"""
print(duckdb.sql(requete9).df())