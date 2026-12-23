# TD1 en C++ avec OpenCV

Version C++ du notebook `TD1/Session TD1.ipynb` : création d'images, lecture de
fichiers, niveaux de gris, masques, superposition et transparence.

## Organisation

| Fichier | Rôle | Équivalent Python |
| --- | --- | --- |
| `pixi.toml` | dépendances et commandes du projet | `pyproject.toml` |
| `pixi.lock` (créé au premier lancement) | versions exactes installées | `uv.lock` |
| `.pixi/` (créé au premier lancement) | environnement local | `.venv/` |
| `CMakeLists.txt` | recette de compilation | — |
| `src/utilitaires.hpp` | fonctions utilitaires, espace de noms `u::` | `utilitaires.py` |
| `src/td1.cpp` | les questions du TD, dans l'ordre du notebook | `Session TD1.ipynb` |
| `TD1.ipynb` | le même TD en notebook, noyau C++17 (xeus-cpp) | `Session TD1.ipynb` |
| `src/jupyter_opencv.hpp`, `src/jupyter_show.hpp` | chargement d'OpenCV et affichage `show(img)` dans le notebook | `import`, `plt.imshow` |
| `outils/` | sous Linux, fait utiliser clang (et non GCC) au noyau Jupyter | — |
| `sorties/` (créé à l'exécution) | images produites | affichages `plt.imshow` |

## Installation (une seule fois)

Les notebooks C++ (noyau xeus-cpp) ne fonctionnent pas sous Windows natif : même
avec les Build Tools de Visual Studio, l'interpréteur ne trouve pas les fonctions
du runtime MSVC. On travaille donc sous **Linux via WSL** (Ubuntu), où tout vient
de conda-forge, compilateur compris.

1. **WSL + Ubuntu** (si besoin) : `wsl --install -d Ubuntu` dans PowerShell.
2. **pixi** dans Ubuntu :
   ```
   curl -fsSL https://pixi.sh/install.sh | bash
   echo 'detached-environments = true' >> ~/.pixi/config.toml
   ```
   La deuxième ligne range l'environnement Linux dans `~/.cache` (rapide, et
   séparé d'un éventuel `.pixi/` Windows).

## Utilisation

Depuis ce dossier, dans un terminal Ubuntu
(`cd /mnt/c/Users/<vous>/Documents/OutilTraitementImage/TD1_cpp`) :

```
pixi run start     # installe OpenCV, compile, lance le TD -> images dans sorties/
pixi run show      # idem, avec une fenêtre par image (une touche pour continuer)
pixi run notebook  # ouvre JupyterLab sur les notebooks (noyau C++17)
pixi run build     # compile seulement
pixi add <paquet>  # ajoute une dépendance (comme uv add)
```

Le premier lancement télécharge OpenCV, CMake et Ninja : il prend quelques
minutes. `pixi run notebook` affiche une adresse `http://localhost:8888/lab?token=…`
à ouvrir dans le navigateur Windows. Lancée depuis PowerShell, cette commande
(et elle seule) démarre automatiquement JupyterLab dans Ubuntu.

Avec **VS Code** : installer l'extension « WSL », ouvrir le dossier depuis Ubuntu
(`code .`), puis dans un notebook choisir le noyau « C++17 » de l'environnement
pixi (ou « Existing Jupyter Server » avec l'adresse ci-dessus).

## Parcours de remise en main du C++

Trois notebooks à suivre dans l'ordre, avec exercices et corrigés repliés :

| Notebook | Contenu |
| --- | --- |
| `1_remise_en_main.ipynb` | types, boucles, fonctions, références, `std::vector`, pointeurs, structures |
| `2_poo.ipynb` | classes, opérateurs, statique, héritage, polymorphisme, templates, exceptions, pointeurs intelligents |
| `3_traitement_image.ipynb` | OpenCV : pixels, gris, inversion, symétries, couleurs, seuillage, histogramme, filtres, contours, pipeline orienté objet |

Les deux premiers n'utilisent pas OpenCV : seul le noyau C++17 est nécessaire.

## Correspondance Python → C++

| Python (NumPy / scikit-image) | C++ (OpenCV) |
| --- | --- |
| `np.zeros((h, w, 3), dtype=np.uint8)` | `cv::Mat::zeros(h, w, CV_8UC3)` |
| `img.shape` | `img.rows`, `img.cols`, `img.channels()` |
| `img.dtype` | `img.type()` : `CV_8UC3`, `CV_32FC1`… |
| `img[y, x]` | `img.at<cv::Vec3b>(y, x)` |
| `img[y:y+h, x:x+w]` | `img(cv::Rect(x, y, w, h))` |
| `img[:, :, :] = couleur` | `img.setTo(couleur)` |
| `img[masque] = couleur` | `img.setTo(couleur, masque)` |
| `(img == 0).all(-1)` | `cv::inRange(img, noir, noir, masque)` |
| `b = a.copy()` | `cv::Mat b = a.clone();` |
| `imread(f)` | `cv::imread(f, cv::IMREAD_UNCHANGED)` |
| `imsave(f, img)` | `cv::imwrite(f, img)` |
| `rgb2gray(img)` | `cv::cvtColor(img, gris, cv::COLOR_BGR2GRAY)` |
| `rgba2rgb(img)` | `cv::cvtColor(img, bgr, cv::COLOR_BGRA2BGR)` |
| `resize(img, (h, w))` | `cv::resize(img, out, cv::Size(w, h))` |
| `img.astype(float) / 255` | `img.convertTo(out, CV_32F, 1.0 / 255.0)` |
| `A * B` (pixel à pixel) | `A.mul(B)` |
| `plt.imshow(img)` | `cv::imshow("titre", img); cv::waitKey(0);` |
| `os.listdir`, `fnmatch` | `std::filesystem::directory_iterator` |

## Trois différences à garder en tête

- **Ordre des canaux : B, G, R.** Le rouge est le canal 2, pas le canal 0.
  `u::rgb(r, g, b)` fait la conversion pour écrire les couleurs comme dans le TD.
- **`cv::Size` et `cv::Rect` prennent la largeur d'abord** (`x`, `largeur`),
  alors que `cv::Mat(h, w, …)` et `at(y, x)` prennent la ligne d'abord.
- **`cv::Mat b = a;` ne copie pas les pixels** : les deux variables partagent la
  même image. Utiliser `a.clone()` pour une vraie copie.
