"""TD 3 : filtres fréquentiels. Chaque fonction renvoie un masque de la taille de l'image,
à multiplier par la transformée de Fourier centrée (np.fft.fftshift)."""
import numpy as np

# calcul de la distance
# ---------------------
def distance(point1,point2):
    return np.sqrt((point1[0] - point2[0])**2 + (point1[1] - point2[1])**2)

def distancesAuCentre(img_shape):
    """Tableau D[y, x] = distance du point (y, x) au centre (rows/2, cols/2)."""
    rows, cols = img_shape[:2]
    y, x = np.ogrid[:rows, :cols]
    return distance((y, x), (rows/2, cols/2))

def _sansZero(D):
    # évite la division par zéro au centre (fréquence nulle)
    return np.maximum(D, 1e-9)

# ---------------------
# Filtres passe haut
# ---------------------

def boostFilterHP(D0,img_shape):
    # 1.2 partout, 0.8 dans le disque central
    return np.where(distancesAuCentre(img_shape) < D0, 0.8, 1.2)

def idealFilterHP(D0,img_shape):
    return np.where(distancesAuCentre(img_shape) < D0, 0.0, 1.0)

def butterworthHP(D0,img_shape,n):
    return 1 - 1/(1 + (distancesAuCentre(img_shape)/D0)**(2*n))

def butterworthHP2(D0,img_shape,n):
    return 1/(1 + (D0/_sansZero(distancesAuCentre(img_shape)))**(2*n))

def exponentialHP(D0,img_shape,n):
    return np.exp(-(D0/_sansZero(distancesAuCentre(img_shape)))**(n))

def gaussianHP(D0,img_shape):
    return 1 - np.exp(-distancesAuCentre(img_shape)**2/(2*(D0**2)))

# ---------------------
# Filtres passe-bas
# ---------------------

def idealFilterLP(D0,img_shape):
    return np.where(distancesAuCentre(img_shape) < D0, 1.0, 0.0)

def butterworthLP(D0,img_shape,n):
    return 1/(1 + (distancesAuCentre(img_shape)/D0)**(2*n))

def gaussianLP(D0,img_shape):
    return np.exp(-distancesAuCentre(img_shape)**2/(2*(D0**2)))

# ---------------------
# Filtre de Notch (coupe-bande)
# ---------------------

def notchReject(img_shape, d0, points_a_supprimer):
    """Met à zéro un disque de rayon d0 autour de chaque point (u_k, v_k) et de son symétrique.

    Les points sont donnés par rapport au centre du spectre : (décalage en ligne, décalage en colonne).
    """
    P, Q = img_shape[:2]
    centre = (P // 2, Q // 2)
    u, v = np.ogrid[:P, :Q]
    filtre = np.ones((P, Q))
    for u_k, v_k in points_a_supprimer:
        D_plus = distance((u + u_k, v + v_k), centre)
        D_moins = distance((u - u_k, v - v_k), centre)
        filtre[(D_plus <= d0) | (D_moins <= d0)] = 0.0
    return filtre

# ---------------------
# Chaîne complète
# ---------------------

def spectre(img):
    """Transformée de Fourier centrée (fréquence nulle au milieu)."""
    return np.fft.fftshift(np.fft.fft2(img))

def module(fshift):
    """Module en échelle logarithmique, pour l'affichage."""
    return 20 * np.log(np.abs(fshift) + 1)

def filtrer(img, filtre):
    """FFT, centrage, multiplication par le filtre, décentrage, FFT inverse."""
    fshift = spectre(img) * filtre
    return np.abs(np.fft.ifft2(np.fft.ifftshift(fshift)))

def normaliser(img):
    """Ramène un tableau quelconque entre 0 et 255 (entiers)."""
    mini, maxi = np.min(img), np.max(img)
    if maxi == mini:
        return np.zeros(img.shape, dtype=np.uint8)
    return ((img - mini) / (maxi - mini) * 255).astype(np.uint8)

def zeroPadding(img, hauteur, largeur):
    """Agrandit une image en plaçant son spectre au centre d'un spectre plus grand rempli de zéros."""
    h, w = img.shape[:2]
    grand = np.zeros((hauteur, largeur), dtype=np.complex128)
    dy, dx = hauteur // 2 - h // 2, largeur // 2 - w // 2   # les deux centres coïncident
    grand[dy:dy + h, dx:dx + w] = spectre(img)
    resultat = np.abs(np.fft.ifft2(np.fft.ifftshift(grand)))
    return np.clip(resultat * (hauteur * largeur) / (h * w), 0, 255).astype(np.uint8)
