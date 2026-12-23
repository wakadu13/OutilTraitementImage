"""TD 2 : histogrammes et transformations d'intensité (images en niveaux de gris, entiers 0..255)."""
import numpy as np
from skimage.color import rgb2hsv, hsv2rgb, rgba2rgb

import utilitaires as u


def histogramme(img):
    """H(k) = nombre de pixels de valeur k, pour k = 0..255."""
    img = u.toIntGray(img)
    H = np.zeros(256, dtype=np.int64)
    for k in range(256):
        H[k] = np.count_nonzero(img == k)
    return H


def luminance(img):
    """Moyenne des niveaux de gris."""
    return float(np.mean(u.toIntGray(img)))


def contraste(img):
    """Écart type des niveaux de gris."""
    return float(np.std(u.toIntGray(img)))


def appliquerTable(img, table):
    """Remplace chaque pixel I(i, j) par table[I(i, j)]."""
    return np.asarray(table, dtype=np.uint8)[u.toIntGray(img)]


def transformationLineaire(img):
    """Étale les niveaux de gris sur [0, 255] : I' = 255 (I - min) / (max - min)."""
    img = u.toIntGray(img)
    minI, maxI = u.getMinMax(img)
    if maxI == minI:
        return img.copy()
    table = np.zeros(256, dtype=np.uint8)
    for i in range(256):
        table[i] = min(255, max(0, round(255 * (i - int(minI)) / (int(maxI) - int(minI)))))
    return appliquerTable(img, table)


def transformationLogarithmique(img):
    """s = c log(1 + r), avec c = 255 / log(1 + max) : détaille les zones sombres."""
    img = u.toIntGray(img)
    minI, maxI = u.getMinMax(img)
    if maxI == 0:
        return img.copy()
    c = 255 / np.log(1 + float(maxI))
    return (c * np.log(1 + img.astype(np.float64))).astype(np.uint8)


def transformationExponentielle(img, alpha=1.01, c=20.1):
    """s = c ((1 + alpha)^r - 1), r entre 0 et 1, puis normalisation : détaille les zones claires."""
    r = u.toIntGray(img).astype(np.float64) / 255
    s = c * ((1 + alpha) ** r - 1)
    if s.max() == 0:
        return np.zeros(r.shape, dtype=np.uint8)
    return (s / s.max() * 255).astype(np.uint8)


def transformationGamma(img, gamma):
    """s = 255 r^gamma, r entre 0 et 1. gamma < 1 éclaircit, gamma > 1 assombrit."""
    r = u.toIntGray(img).astype(np.float64) / 255
    return (r ** gamma * 255).astype(np.uint8)


def egalisationHisto(img):
    """Égalisation : chaque niveau k devient 255 x (fréquence cumulée de k)."""
    img = u.toIntGray(img)
    pdf = histogramme(img) / img.size        # densité de probabilité
    cdf = np.cumsum(pdf)                     # fréquences cumulées, de pdf[0] à 1
    return appliquerTable(img, (255 * cdf).astype(np.uint8))


def egalisationCouleur(img):
    """Égalisation d'une image couleur : seule la composante V (HSV) est égalisée."""
    img = np.asarray(img)
    if img.shape[2] == 4:
        img = rgba2rgb(img)
    hsv = rgb2hsv(img)                                   # H, S, V entre 0 et 1
    v = (hsv[:, :, 2] * 255).astype(np.uint8)
    hsv[:, :, 2] = egalisationHisto(v) / 255
    return (hsv2rgb(hsv) * 255).astype(np.uint8)
