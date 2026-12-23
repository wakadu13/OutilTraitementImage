"""TD 4 : segmentation par croissance de région."""
import queue

import numpy as np


class Region:
    def __init__(self, img):
        self.img = img
        self.points = []
        self.nbpoints = 0
        self.moyenne = 0.

    def ajouterPoint(self, p):
        self.points.append(p)
        self.nbpoints = self.nbpoints + 1
        self.moyenne = (self.moyenne * (self.nbpoints - 1) + grayLevel(p, self.img))/self.nbpoints

def seeds_list(image, n):
    h = image.shape[0]
    w = image.shape[1]
    germes = []
    for i in range(1, n):
        for j in range(1, n):
            point = (i * h // n, j * w // n)
            germes.append(point)
    return germes

def voisinage():
    return [[-1, -1], [0, -1], [1, -1], [1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0]]

def key(p):
    return (int(p[0]), int(p[1]))

def grayLevel(p, img):
    if (hasattr(img[p[0], p[1]], "__len__")):
        return 0.2126 * img[p[0], p[1], 0] + 0.7152 * img[p[0], p[1], 1] + 0.0722 * img[p[0], p[1], 2]
    else:
        return float(img[p[0], p[1]])

def out_of_bounds(p, height, width):
    (tempX, tempY) = p
    return(tempX < 0 or tempY < 0 or tempX >= height or tempY >= width)

def regions(img, seeds, thresh):
    """Liste des régions obtenues à partir des germes."""
    height, width = img.shape[:2] # dimensions of the image
    voisins = voisinage() # access to neighbours

    liste = [] # regions
    seen_dictionnary = {} # seen dictionnary

    for p in seeds:
        # un germe déjà absorbé par une région ne crée pas de nouvelle région
        if not (key(p) in seen_dictionnary):
            r = Region(img)
            r.ajouterPoint(key(p))
            seen_dictionnary[key(p)]=p
            q1 = queue.SimpleQueue()
            q1.put(key(p))
            while not (q1.empty()):
                point=q1.get()
                for v in voisins :
                    n = (point[0] + v[0], point[1] + v[1])
                    if  (not (n in seen_dictionnary)
                             and not (out_of_bounds(n, height, width))):
                        gray_diff = abs(grayLevel(n, img) - r.moyenne)
                        if gray_diff < thresh:
                            q1.put(n)
                            r.ajouterPoint(n)
                            seen_dictionnary[n]=n
            liste.append(r) # la région est ajoutée une seule fois
    return liste

def GrowingRegions(img, seeds, thresh):
    """Image des labels : chaque pixel d'une région prend la moyenne de sa région (0 = aucune région)."""
    height, width = img.shape[:2]
    labels = np.zeros((height, width))
    for r in regions(img, seeds, thresh):
        for point in r.points:
            x,y = point
            labels[x,y] = r.moyenne
    return labels
