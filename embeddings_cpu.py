"""Encodage E5 sur CPU et sauvegarde des vecteurs. Aucun entraînement."""
from pathlib import Path
import hashlib
import os
import numpy as np
import pandas as pd

RACINE = Path(__file__).resolve().parent
FICHIER_CSV = RACINE / 'data/final/oeuvres.csv'
CACHE = RACINE / 'data/final/embeddings_e5_cpu.npz'
PARTIEL = RACINE / 'data/final/embeddings_e5_cpu_partiel.npz'
MODELE = 'intfloat/multilingual-e5-small'


def livres_avec_resume(livres):
    livres = livres.dropna(subset=['resume']).copy()
    livres = livres[livres['resume'].str.strip() != '']
    return livres.drop_duplicates('work_id').set_index('work_id').drop(columns='sujet')


def empreinte(livres):
    # Si un résumé, un identifiant ou le modèle change, le cache est invalidé.
    contenu = livres[['resume']].to_json(force_ascii=False, orient='split')
    return hashlib.sha256((MODELE + '|query: |normalise|v1|' + contenu).encode('utf-8')).hexdigest()


def lire_cache(livres, chemin=CACHE):
    try:
        with np.load(chemin, allow_pickle=False) as fichier:
            if str(fichier['empreinte'].item()) != empreinte(livres):
                return None
            vecteurs = fichier['embeddings'].astype(np.float32)
        if vecteurs.ndim == 2 and vecteurs.shape[1] == 384 and len(vecteurs) <= len(livres) and np.isfinite(vecteurs).all():
            if chemin == CACHE and len(vecteurs) != len(livres):
                return None
            return vecteurs
    except (OSError, ValueError, KeyError, EOFError):
        pass
    return None


def sauvegarder(chemin, vecteurs, signature):
    # Ecriture atomique : une interruption ne détruit pas le dernier checkpoint.
    temporaire = chemin.with_suffix('.tmp')
    with temporaire.open('wb') as fichier:
        np.savez_compressed(fichier, embeddings=vecteurs, empreinte=signature)
    os.replace(temporaire, chemin)


def charger_modele_cpu():
    # Ne pas importer torch tant que le cache suffit.
    os.environ['TOKENIZERS_PARALLELISM'] = 'false'
    os.environ['OMP_NUM_THREADS'] = '2'
    os.environ['MKL_NUM_THREADS'] = '2'
    import torch
    from sentence_transformers import SentenceTransformer
    torch.set_num_threads(2)
    modele = SentenceTransformer(MODELE, device='cpu')
    modele.eval()
    return modele


def preparer_embeddings(livres, progression=None):
    """Retourne les vecteurs du cache ou encode par petits lots sur CPU."""
    vecteurs = lire_cache(livres)
    if vecteurs is not None:
        return vecteurs
    if livres.empty:
        return np.empty((0, 384), dtype=np.float32)
    signature = empreinte(livres)
    vecteurs = lire_cache(livres, PARTIEL)
    if vecteurs is None:
        vecteurs = np.empty((0, 384), dtype=np.float32)
    resumes = ('query: ' + livres['resume']).tolist()
    # 32 résumés par checkpoint, 4 par passage dans le modèle.
    if progression:
        progression(len(vecteurs), len(resumes))
    if len(vecteurs) < len(resumes):
        modele = charger_modele_cpu()
        for debut in range(len(vecteurs), len(resumes), 32):
            bloc = modele.encode(resumes[debut:debut + 32], batch_size=4,
                                 show_progress_bar=False, normalize_embeddings=True,
                                 convert_to_numpy=True, device='cpu')
            vecteurs = np.concatenate([vecteurs, bloc.astype(np.float32)], axis=0)
            sauvegarder(PARTIEL, vecteurs, signature)
            if progression:
                progression(len(vecteurs), len(resumes))
        del modele
    sauvegarder(CACHE, vecteurs, signature)
    PARTIEL.unlink(missing_ok=True)
    return vecteurs


if __name__ == '__main__':
    livres = pd.read_csv(FICHIER_CSV, dtype={'isbn13':'string', 'isbn13_fr':'string'})
    livres = livres_avec_resume(livres)
    preparer_embeddings(livres, lambda n, total: print(f'{n}/{total} résumés encodés', flush=True))
    print('Cache prêt :', CACHE)
