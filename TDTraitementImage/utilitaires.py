import numpy as np
import matplotlib.pyplot as plt
import skimage.io
from skimage.io import imsave, imread
from skimage.color import rgb2gray # couleur vers niveaux de gris
from skimage.color import rgba2rgb # suppression de la transparence

# 1) lire image
def readImage(fname):
    img=imread(fname)
    return img

# 2) Creer image colorée avec hauteur et largeur déterminées
def createColoredImage(height, width, color):
    img = np.zeros((height, width, 3), dtype=int)
    img[:, :, :] = color
    return img

# 3) Récupérer le min et le max de l'image
def getMinMax(img):
    return np.min(img), np.max(img)

# 4) Conversion en niveaux de gris en entiers de 0 à 255
def toIntGray(img):
    # renvoie une image en niveaux de gris (entiers entre 0 et 255)
    img = np.asarray(img)
    if (len(img.shape) == 3 and img.shape[2] == 4):
        #  PNG avec le format RGBA
        img=rgb2gray(rgba2rgb(img))
        # les  valeurs sont des flottants entre 0 et 1
    elif (len(img.shape) == 3):
        img=rgb2gray(img)
        # flottants entre 0 et 1
    if (img.dtype != np.uint8):
        if np.issubdtype(img.dtype, np.floating) and img.size > 0 and img.max() <= 1.0:
            img = img * 255   # flottants entre 0 et 1
        # sinon : valeurs déjà entre 0 et 255 (entiers, ou flottants issus d'un calcul)
        img = np.clip(np.rint(img), 0, 255).astype(np.uint8)
    return img

# 5) Conversion en niveaux de gris en flottants de 0 à 1
def toFloatGray(img):
    # renvoie une image en niveaux de gris (flottants entre 0 et 1)
    img = np.asarray(img)
    if (len(img.shape) == 3 and img.shape[2] == 4):
        img=rgb2gray(rgba2rgb(img))
    elif (len(img.shape) == 3):
        img=rgb2gray(img)
    elif (img.dtype == np.uint8):
        img = img.astype(np.float64) / 255.
    return img

# 6) Conversion en niveaux de gris en entiers de 0 à 255 à partir d'un nom de fichier
def toIntGrayFromFile(fname):
    return toIntGray(readImage(fname))

# 7) Affiche image
def printImage(img):
    plt.imshow(img)

# 8) Affiche image avec des niveaux de gris
def printImageGray(img):
    plt.imshow(img, cmap=plt.cm.gray)

# anciens noms, utilisés dans certaines sessions
printColor = printImage
printGrayLevel = printImageGray

# 9) Affiche image avec des niveaux de gris dans une grille
def plotImageGray(subplt, img):
    subplt.imshow(img, cmap=plt.cm.gray)

# 10) Comparer deux images
def compareImages(img1, img2, titre1=None, titre2=None):
    plt.figure(figsize=(20,10)) # specifying the overall grid size

    listImages=[img1, img2]
    titres=[titre1, titre2]
    for i in range(2):
        plt.subplot(1,2,i+1)
        printImageGray(listImages[i])
        if titres[i]:
            plt.title(titres[i])
    plt.show()

# 11) Afficher histogramme
def printHisto(img):
    plt.hist(toIntGray(img).flatten(), bins=256, range=(0, 256))

# 12) Sauvegarder image
def saveImage(fname, img):
    skimage.io.imsave(fname, img)

# 13) Affiche une liste d'images dans une grille (2 lignes x 4 colonnes par défaut)
def printImagesInGrid(imgList, titres=None, lignes=2, colonnes=4):
    plt.figure(figsize=(4 * colonnes, 4 * lignes)) # specifying the overall grid size

    for i in range(min(len(imgList), lignes * colonnes)):
        plt.subplot(lignes, colonnes, i+1)
        printImageGray(imgList[i])
        if titres:
            plt.title(titres[i])
    plt.show()

# 14) Comparer deux images et leurs histogrammes
def compareHistos(img1, img2, titre1=None, titre2=None):
    plt.figure(figsize=(16, 8))
    for i, (img, titre) in enumerate([(img1, titre1), (img2, titre2)]):
        plt.subplot(2, 2, i + 1)
        printImageGray(img)
        if titre:
            plt.title(titre)
        plt.subplot(2, 2, i + 3)
        printHisto(img)
    plt.show()
