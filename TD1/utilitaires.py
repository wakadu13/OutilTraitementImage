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
    # renvoie une image en niveau de gris (entieres scalaires entre 0 et 255
    if (len(img.shape) == 3 and img.shape[2] == 4):
        #  PNG avec le format RGBA
        img=rgb2gray(rgba2rgb(img))
        # les  valeurs sont des flottants
    else:
        if (len(img.shape) == 3):
            img=rgb2gray(img)
            # flottant
    if (img.dtype != 'uint8'):
        img = (img * 255).astype(np.uint8)
    return img

# 5) Conversion en niveaux de gris en flottants de 0 à 1 
def toFloatGray(img):
    # renvoie une image en niveau de gris (entieres scalaires entre 0 et 255
    if (len(img.shape) == 3 and img.shape[2] == 4):
        #  PNG avec le format RGBA
        img=rgb2gray(rgba2rgb(img))
        # les  valeurs sont des flottants
    else:
        if (len(img.shape) == 3):
            img=rgb2gray(img)
            # flottant
        else:
            if (img.dtype == 'uint8'):
                img = img.astype(np.float64)
                img /= 255.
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
    
# 9) Affiche image avec des niveaux de gris dans une grille 
def plotImageGray(subplt, img):
    subplt.imshow(img, cmap=plt.cm.gray)   
    
# 10) Comparer deux images 
def compareImages(img1, img2):
    plt.figure(figsize=(20,10)) # specifying the overall grid size

    listImages=[img1, img2]
    for i in range(2):
        plt.subplot(1,2,i+1)    # the number of images in the grid is 5*5 (25)
        printImageGray(listImages[i])
    #    plt.subplots_adjust(wspace=0, hspace=0)
    plt.show()
    
# 11) Afficher histogramme 
def printHisto(img):
    plt.hist(toIntGray(img).flatten(), bins=256)

# 12) Sauvegarder image
def saveImage(fname, img):
    skimage.io.imsave(fname, img)
    
# 13) print images on a 4 X 2 grid
def printImagesInGrid(imgList):
    plt.figure(figsize=(16,8)) # specifying the overall grid size

    for i in range(8):
        plt.subplot(2,4,i+1)    # the number of images in the grid is 5*5 (25)
        printImageGray(imgList[i])
#    plt.subplots_adjust(wspace=0, hspace=0)
    plt.show()
    