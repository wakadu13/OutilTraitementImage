"""TD 4 : détection de contours (gradient, laplacien, Canny)."""
import numpy as np

sobelX = np.array([[-1,0,1],[-2,0,2],[-1,0,1]])
sobelY = np.array([[-1,-2,-1],[0,0,0],[1,2,1]])

prewittX = np.array([[-1,0,1],[-1,0,1],[-1,0,1]])
prewittY = np.array([[-1,-1,-1],[0,0,0],[1,1,1]])

diff1X = np.array([[-1,+1]])
diff1Y = np.array([[-1],[+1]])

diff2X = np.array([[-1, 0, +1]])
diff2Y = np.array([[-1],[0],[+1]])

roberts1 = np.array([[1, 0], [0, -1]])
roberts2 = np.array([[0, 1], [-1, 0]])

laplacien1 = np.array([[0, 1, 0],[1,-4, 1],[0,1,0]])

laplacien2 = np.array([[1,1,1],[1,-8, 1],[1,1,1]])


def convolution2D(img, kernel):
    """Convolution qui garde le signe : le résultat est un tableau de flottants.

    Le signe est nécessaire pour calculer la direction du gradient. Les noyaux de taille
    paire (diff1, Roberts) sont acceptés. Les bords, où le noyau dépasse, valent 0.
    """
    height = img.shape[0] # number of lines
    width  = img.shape[1] # number of columns

    kh = kernel.shape[0] # number of lines of the kernel   (kernel height)
    kw = kernel.shape[1] # number of columns of the kernel (kernel width)

    mkh = (kh - 1) // 2 # middle kernel height
    mkw = (kw - 1) // 2 # middle kernel width

    source = img.astype(np.float64)
    oh, ow = height - kh + 1, width - kw + 1   # zone où le noyau tient en entier
    imgConvol = np.zeros((height, width))      # output
    for k in range(kh):       # kernel rows
        for l in range(kw):   # kernel cols
            imgConvol[mkh:mkh + oh, mkw:mkw + ow] += source[k:k + oh, l:l + ow] * kernel[k][l]
    return imgConvol

def diffFiltering(img, dfX, dfY):
    derivX = convolution2D(img, dfX)
    derivY = convolution2D(img, dfY)
    gradient = derivX + derivY * 1j # composante complexe
    G = np.absolute(gradient)  # calcul du module
    if G.max() > 0:
        G = G / G.max() * 255
    theta = np.angle(gradient) # calcul de la phase
    return (G, theta)

# nom utilisé dans l'énoncé du TD
diffFilters = diffFiltering

def gaussianKernel(size, sigma=1):
    size = int(size) // 2
    x, y = np.mgrid[-size:size+1, -size:size+1]
    g = np.exp(-((x**2 + y**2) / (2.0*sigma**2)))
    return g / g.sum()   # somme 1 : la luminosité de l'image est conservée

gaussian_kernel = gaussianKernel

def nonMaxSuppression(img, D):
    M, N = img.shape
    Z = np.zeros((M,N), dtype=np.int32)
    angle = D * 180. / np.pi
    angle[angle < 0] += 180

    for i in range(1,M-1):
        for j in range(1,N-1):
            q = 255
            r = 255

            #angle 0
            if (0 <= angle[i,j] < 22.5) or (157.5 <= angle[i,j] <= 180):
                q = img[i, j+1]
                r = img[i, j-1]
            #angle 45
            elif (22.5 <= angle[i,j] < 67.5):
                q = img[i+1, j+1]
                r = img[i-1, j-1]
            #angle 90
            elif (67.5 <= angle[i,j] < 112.5):
                q = img[i+1, j]
                r = img[i-1, j]
            #angle 135
            elif (112.5 <= angle[i,j] < 157.5):
                q = img[i-1, j+1]
                r = img[i+1, j-1]

            if (img[i,j] >= q) and (img[i,j] >= r):
                Z[i,j] = img[i,j]
            else:
                Z[i,j] = 0

    return Z

def threshold(img, lowThresholdRatio=0.05, highThresholdRatio=0.09):

    highThreshold = img.max() * highThresholdRatio
    lowThreshold = highThreshold * lowThresholdRatio

    M, N = img.shape
    res = np.zeros((M,N), dtype=np.int32)

    weak = np.int32(25)
    strong = np.int32(255)

    strong_i, strong_j = np.where(img >= highThreshold) # coordonnees au dessus du seuil haut
    weak_i, weak_j = np.where((img < highThreshold) & (img >= lowThreshold)) # coordonnees entre les seuils

    res[strong_i, strong_j] = strong # positionnement des valeurs strong
    res[weak_i, weak_j] = weak # positionnement des valeurs weak

    return (res, weak, strong)

def hysteresis(img, weak, strong=255):
    img = img.copy()   # l'image reçue n'est pas modifiée
    M, N = img.shape
    for i in range(1, M-1):
        for j in range(1, N-1):
            if (img[i,j] == weak):
                if ((img[i+1, j-1] == strong) or (img[i+1, j] == strong) or (img[i+1, j+1] == strong)
                    or (img[i, j-1] == strong) or (img[i, j+1] == strong)
                    or (img[i-1, j-1] == strong) or (img[i-1, j] == strong) or (img[i-1, j+1] == strong)):
                    img[i, j] = strong
                else:
                    img[i, j] = 0
    img[img == weak] = 0   # pixels faibles du bord de l'image
    return img

def canny(img, taille=5, sigma=1, lowThresholdRatio=0.05, highThresholdRatio=0.09):
    """Les cinq étapes du filtre de Canny, sur une image en niveaux de gris."""
    lisse = convolution2D(img, gaussianKernel(taille, sigma))
    G, theta = diffFiltering(lisse, sobelX, sobelY)
    fin = nonMaxSuppression(G, theta)
    seuils, weak, strong = threshold(fin, lowThresholdRatio, highThresholdRatio)
    return hysteresis(seuils, weak, strong)
