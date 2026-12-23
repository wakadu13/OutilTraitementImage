"""TD 4 : segmentation par division-fusion (split and merge)."""
import numpy as np
from skimage.transform import resize

import utilitaires as u


class Rectangle:
	def __init__(self, dx, fx, dy, fy):
		self.dx = int(dx)
		self.fx = int(fx)
		self.dy = int(dy); # region of interest
		self.fy = int(fy)

	def merge(self, r):
		# vertical merge or horizontal merge
		# ----------------------------------
		if (self.fy + 1) == r.dy and self.dx == r.dx and self.fx == r.fx:
			# vertical
			return Rectangle(self.dx, self.fx, self.dy, r.fy)
		elif (self.fx + 1) == r.dx and self.dy == r.dy and self.fy == r.fy:
			# horizontal
			return Rectangle(self.dx, r.fx, self.dy, self.fy)
		else:
			raise ValueError("erreur merge : les deux rectangles ne sont pas voisins")

	def height(self):
		return (self.fy - self.dy + 1)

	def width(self):
		return (self.fx - self.dx + 1)

class Region:
	"""Un bloc de l'image ; s'il n'est pas homogène, il a quatre sous-blocs (childs)."""
	# constructeur
	# ------------
	def __init__(self, img, roi, pred):
		self.childs = [] #list of subregions
		self.img = img
		self.roi = roi; # rectangle of interest
		self.validity = False
		self.label = 0.
		self.pred = pred

	def pixels(self):
		return self.img[self.roi.dy:self.roi.fy+1, self.roi.dx:self.roi.fx+1]

	def pred_on_region(self):
		return self.pred(self.pixels())

	def set_mean(self):
		self.label = int(np.mean(self.pixels()))
		self.validity=True

	def update(self):
		self.img[self.roi.dy:self.roi.fy+1, self.roi.dx:self.roi.fx+1] = self.label

def pred1(x):
		return np.std(x) < 10.

def pred2(x):
		return np.abs(int(x.max()) - int(x.min())) < 2

def _feuille(r):
	return r.validity and len(r.childs) == 0

def _fusionner(r, a, b):
	"""Fusionne les sous-blocs a et b de r s'ils sont deux feuilles et que leur union est homogène."""
	r1, r2 = r.childs[a], r.childs[b]
	if not (_feuille(r1) and _feuille(r2)):
		return False
	r12 = Region(r1.img, r1.roi.merge(r2.roi), r1.pred)
	if not r12.pred_on_region():
		return False
	r12.set_mean()
	r.childs[a] = r12
	r2.validity = False
	return True

def merge(r):
	"""Fusion des blocs frères : d'abord les sous-blocs, puis par ligne, sinon par colonne.

	Ordre des sous-blocs : 0 haut-gauche, 1 haut-droite, 2 bas-gauche, 3 bas-droite.
	"""
	if (len(r.childs) > 0):
		for child in r.childs:
			merge(child)
		row1 = _fusionner(r, 0, 1)
		row2 = _fusionner(r, 2, 3)
		if not row1 and not row2:
			_fusionner(r, 0, 2)
			_fusionner(r, 1, 3)
	return r

def split(r):
	if r.roi.width() > 0 and r.roi.height() > 0:
		if r.pred_on_region() or (r.roi.width() == 1 and r.roi.height() == 1):
			r.set_mean()
		elif r.roi.width() == 1 or r.roi.height() == 1:
			r.set_mean()   # bloc d'un pixel d'épaisseur : on ne peut plus le couper en quatre
		else:
			h = int(r.roi.height() / 2)
			w = int(r.roi.width()  / 2)

			r1 = split(Region(r.img, Rectangle(r.roi.dx,r.roi.dx+w-1, r.roi.dy,r.roi.dy+h-1), r.pred))
			r2 = split(Region(r.img, Rectangle(r.roi.dx+w,r.roi.fx, r.roi.dy,r.roi.dy+h-1), r.pred))
			r3 = split(Region(r.img, Rectangle(r.roi.dx,r.roi.dx+w-1, r.roi.dy+h,r.roi.fy), r.pred))
			r4 = split(Region(r.img, Rectangle(r.roi.dx+w,r.roi.fx, r.roi.dy+h,r.roi.fy), r.pred))

			r.childs.append(r1)
			r.childs.append(r2)
			r.childs.append(r3)
			r.childs.append(r4)

	return r

def build_image(r):
	for child in r.childs:
		build_image(child)
	if r.validity:
		r.update()

def feuilles(r):
	"""Liste des blocs homogènes (les feuilles valides de l'arbre)."""
	if len(r.childs) == 0:
		return [r] if r.validity else []
	return [f for child in r.childs for f in feuilles(child)]

def puissance2(img):
	"""Plus grande puissance de 2 inférieure ou égale aux deux dimensions de l'image."""
	return 1 << (int(min(img.shape[0], img.shape[1])).bit_length() - 1)

def carre(img):
	"""Image redimensionnée en carré s x s, s puissance de 2 (entiers 0..255)."""
	s = puissance2(img)
	return u.toIntGray(resize(u.toIntGray(img), (s, s)))

#execution

def splitMerge(img, pred=pred1, afficher=True):
    """Division-fusion d'une image en niveaux de gris. L'image reçue n'est pas modifiée."""
    travail = carre(img)
    s = travail.shape[0]

    r=Region(travail, Rectangle(0, s-1, 0, s-1), pred)
    r=merge(split(r))
    build_image(r)

    if afficher:
        u.printImageGray(r.img)
    return r.img
