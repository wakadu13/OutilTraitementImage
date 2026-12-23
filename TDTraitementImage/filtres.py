"""TD 3 : convolution, noyaux usuels et filtre médian (images en niveaux de gris)."""
import math

import numpy as np

# --- Noyaux ------------------------------------------------------------------

# moyenneurs
blur3 = np.ones((3, 3), dtype="float") * (1.0 / (3 * 3))
blur5 = np.ones((5, 5), dtype="float") * (1.0 / (5 * 5))
blur7 = np.ones((7, 7), dtype="float") * (1.0 / (7 * 7))

croix = np.array((
    [0, 0, 0, 1, 0, 0, 0],
    [0, 0, 0, 1, 0, 0, 0],
    [0, 0, 0, 1, 0, 0, 0],
    [1, 1, 1, 1, 1, 1, 1],
    [0, 0, 0, 1, 0, 0, 0],
    [0, 0, 0, 1, 0, 0, 0],
    [0, 0, 0, 1, 0, 0, 0]), dtype="int") / 13

# gaussien 5 x 5 (la somme des coefficients vaut 273)
gaussien2 = np.array((
    [1, 4, 7, 4, 1],
    [4, 16, 26, 16, 4],
    [7, 26, 41, 26, 7],
    [4, 16, 26, 16, 4],
    [1, 4, 7, 4, 1]), dtype="int") / 273

smooth = np.array((
    [1, 2, 1],
    [2, 4, 2],
    [1, 2, 1]), dtype="int") / 16

# rehausseurs (passe-haut)
sharpen = np.array((
    [0, -1, 0],
    [-1, 5, -1],
    [0, -1, 0]), dtype="int")

passeHaut = np.array((
    [1, -2, 1],
    [-2, 5, -2],
    [1, -2, 1]), dtype="int")

passeHaut2 = np.array((
    [0, -1, 0],
    [-1, 10, -1],
    [0, -1, 0]), dtype="int") / 6


def filtreGaussien(P):
    """Noyau gaussien (2P+1) x (2P+1), de somme 1 ; sigma choisi pour valoir 5 % au bord."""
    epsilon = 0.05
    sigma = P * 1.0 / math.sqrt(-2 * math.log(epsilon))
    h = np.zeros((2 * P + 1, 2 * P + 1))
    som = 0
    for m in range(-P, P + 1):
        for n in range(-P, P + 1):
            h[m + P][n + P] = math.exp(-(n * n + m * m) / (2 * sigma * sigma))
            som += h[m + P][n + P]
    h = h / som
    return h


# --- Convolution -------------------------------------------------------------

def convolutionBoucles(img, noyau):
    """L'algorithme du TD, pixel par pixel (lent : 4 boucles Python)."""
    h, w = img.shape[0], img.shape[1]
    kh, kw = noyau.shape[0], noyau.shape[1]
    if kh % 2 == 0 or kw % 2 == 0:
        return img
    mkh, mkw = kh // 2, kw // 2
    resultat = img.astype(np.float64)
    for i in range(mkh, h - mkh):
        for j in range(mkw, w - mkw):
            somme = 0.0
            for k in range(-mkh, mkh + 1):
                for l in range(-mkw, mkw + 1):
                    somme += img[i + k][j + l] * noyau[mkh + k][mkw + l]
            resultat[i][j] = somme
    return np.clip(np.rint(resultat), 0, 255).astype(np.uint8)


def convolution(img, noyau):
    """Même résultat que convolutionBoucles, mais les deux boucles sur l'image sont faites par numpy.

    Les bords (là où le noyau dépasse) gardent leur valeur d'origine. Le résultat est ramené
    entre 0 et 255 : sans cela, une somme négative ou supérieure à 255 « reboucle » en uint8.
    """
    h, w = img.shape[0], img.shape[1]
    kh, kw = noyau.shape[0], noyau.shape[1]
    if kh % 2 == 0 or kw % 2 == 0:
        return img
    mkh, mkw = kh // 2, kw // 2
    source = img.astype(np.float64)
    somme = np.zeros((h - 2 * mkh, w - 2 * mkw))
    for k in range(kh):
        for l in range(kw):
            somme += source[k:k + h - 2 * mkh, l:l + w - 2 * mkw] * noyau[k][l]
    resultat = source.copy()
    resultat[mkh:h - mkh, mkw:w - mkw] = somme
    return np.clip(np.rint(resultat), 0, 255).astype(np.uint8)


# --- Filtre médian -----------------------------------------------------------

def medianBoucles(img, taille_filtre):
    """L'algorithme du TD : chaque pixel devient la médiane de son voisinage."""
    h, w = img.shape[0], img.shape[1]
    centre = (taille_filtre - 1) // 2
    resultat = np.zeros(img.shape, dtype=img.dtype)
    for i in range(centre, h - centre):
        top, bottom = max(i - centre, 0), min(i + centre, h - 1)
        for j in range(centre, w - centre):
            left, right = max(j - centre, 0), min(j + centre, w - 1)
            values = sorted(img[top:bottom + 1, left:right + 1].flatten())
            resultat[i, j] = values[len(values) // 2]
    return resultat


def median(img, taille_filtre):
    """Même résultat que medianBoucles, en triant avec numpy (les bords restent à 0)."""
    h, w = img.shape[0], img.shape[1]
    centre = (taille_filtre - 1) // 2
    n = 2 * centre + 1
    fenetres = np.stack([img[k:k + h - 2 * centre, l:l + w - 2 * centre]
                         for k in range(n) for l in range(n)])
    resultat = np.zeros(img.shape, dtype=img.dtype)
    resultat[centre:h - centre, centre:w - centre] = np.sort(fenetres, axis=0)[(n * n) // 2]
    return resultat
