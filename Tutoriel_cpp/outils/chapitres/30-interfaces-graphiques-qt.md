# Chapitre 30 : Interfaces graphiques avec Qt

> **Objectif du chapitre** : créer une application à fenêtres en C++ avec Qt : widgets, mises en page, signaux et slots, classes de widgets personnalisées, fenêtre principale avec menus, affichage d'images OpenCV, dessin avec `QPainter`, et organisation d'un vrai projet Qt avec CMake.

> Dans ce chapitre, chaque programme commence par `//@ bibliotheque qt`. Le notebook exécute alors le programme **hors écran** et affiche une **capture** de la fenêtre sous la cellule. Ajoute la ligne `//@ fenetre` pour ouvrir une **vraie fenêtre** sur ton écran, avec laquelle tu peux interagir (ferme-la pour terminer la cellule).

---

## 30.1 Quelle bibliothèque pour une interface en C++ ?

Le C++ standard ne sait qu'écrire dans un terminal. Pour des fenêtres, des boutons et des menus, il faut une bibliothèque.

| Bibliothèque | Style | Pour quoi |
|---|---|---|
| **Qt** (Widgets ou QML) | interface « retenue » : on crée des objets, Qt les dessine | applications de bureau complètes, multi-plateformes ; la référence dans l'industrie |
| **Dear ImGui** | interface « immédiate » : redessinée à chaque image | outils de débogage, éditeurs de jeux (elle se greffe sur raylib, annexe A) |
| **wxWidgets**, **GTK** (gtkmm) | retenue, widgets natifs | alternatives à Qt |
| **raygui** | immédiate, très simple | petits outils dans un programme raylib |

On utilise ici **Qt 6**, avec son module **Qt Widgets** : c'est le choix classique pour un outil de bureau (VLC, QGIS, Krita ou le logiciel de ton oscilloscope sont écrits avec). Qt apporte bien plus que des boutons : chaînes Unicode (`QString`), fichiers, réseau, bases de données (chapitre 31)…

> **Si tu viens de Python** : PyQt et PySide sont les mêmes classes Qt, appelées depuis Python. Tout ce chapitre se transpose presque mot pour mot.

---

## 30.2 Une première fenêtre

```cpp
//@ bibliotheque qt
#include "atelier_qt.hpp"

#include <QApplication>
#include <QLabel>

int main(int argc, char* argv[])
{
    QApplication app{argc, argv};   // un seul par programme

    QLabel fenetre{"Bonjour, Qt !"};   // un widget sans parent est une fenêtre
    fenetre.setWindowTitle("Ma première fenêtre");
    fenetre.setAlignment(Qt::AlignCenter);
    fenetre.resize(320, 120);

    return atelier::executer(app, fenetre);
}
```

Trois idées :

1. **`QApplication`** représente le programme : il lit les arguments, connaît l'écran, et surtout possède la **boucle d'événements**.
2. Un **widget** est un élément d'interface (`QLabel`, `QPushButton`…). Un widget sans parent devient une fenêtre.
3. Un programme Qt se termine normalement par `fenetre.show(); return app.exec();`. `exec()` lance la boucle d'événements : le programme attend un clic, une touche, une demande de rafraîchissement, appelle ton code, puis attend de nouveau. `exec()` ne rend la main qu'à la fermeture de la dernière fenêtre.

C'est un changement de logique par rapport à tes programmes précédents : ce n'est plus ton `main` qui décide de l'ordre des opérations, c'est l'utilisateur. On parle de **programmation événementielle**. (La boucle `while (!WindowShouldClose())` de raylib est la même idée, écrite à la main.)

### Le petit en-tête du notebook

Hors écran, personne ne peut fermer la fenêtre : `app.exec()` ne se terminerait jamais. Les exemples appellent donc `atelier::executer(app, fenetre)`, qui fait ce qu'il faut dans les deux cas.

📄 **`atelier_qt.hpp`** (fourni : il est rangé à côté des notebooks)

```cpp
// atelier_qt.hpp : lancer une interface Qt dans le notebook comme dans un vrai programme.
#pragma once

#include <QApplication>
#include <QString>
#include <QWidget>

namespace atelier
{
// Capture d'un widget dans un fichier image : le notebook l'affiche sous la cellule.
inline void capturer(QWidget& widget, const QString& fichier = "fenetre.png")
{
    QApplication::processEvents();   // laisse Qt terminer la mise en page et le dessin
    widget.grab().save(fichier);
}

// Affiche la fenêtre, puis :
// - dans le notebook (hors écran) : enregistre une capture et rend la main tout de suite ;
// - avec //@ fenetre, ou dans un vrai programme : lance la boucle d'événements jusqu'à la fermeture.
inline int executer(QApplication& app, QWidget& fenetre, const QString& capture = "fenetre.png")
{
    fenetre.show();
    if (QApplication::platformName() != "offscreen")
        return app.exec();
    capturer(fenetre, capture);
    return 0;
}
}   // namespace atelier
```

Dans ton projet, tu n'en as pas besoin : écris simplement `fenetre.show(); return app.exec();`.

Essaie : ajoute `//@ fenetre` en première ligne de la cellule ci-dessus et relance. La fenêtre s'ouvre sur ton bureau (la capture, elle, ne montre que le contenu de la fenêtre, sans la barre de titre).

---

## 30.3 Les widgets et l'arbre des objets

Les widgets courants :

| Widget | Rôle | Valeur |
|---|---|---|
| `QLabel` | texte ou image | `text()`, `setPixmap()` |
| `QPushButton` | bouton | signal `clicked` |
| `QLineEdit` | une ligne de texte | `text()` |
| `QCheckBox`, `QRadioButton` | case à cocher, choix exclusif | `isChecked()` |
| `QSpinBox`, `QDoubleSpinBox` | nombre entier, à virgule | `value()` |
| `QSlider` | curseur | `value()` |
| `QComboBox` | liste déroulante | `currentText()`, `currentIndex()` |
| `QGroupBox` | cadre avec titre | contient d'autres widgets |

### Parent, enfants… et `new` sans `delete`

Chaque widget (plus généralement chaque `QObject`) peut avoir un **parent**. Un widget enfant s'affiche **dans** son parent, et surtout : **un parent détruit ses enfants**. C'est le modèle mémoire de Qt, et il explique un style qui surprend après le chapitre 22 :

```cpp
auto* bouton{new QPushButton{"OK"}};   // new...
disposition->addWidget(bouton);        // ...mais le parent en devient propriétaire : pas de delete
```

La règle pratique :

- la **fenêtre principale** est une variable locale de `main` (détruite à la fin du programme) ;
- **tout le reste** est créé avec `new` et rattaché à un parent (directement, ou en l'ajoutant à une mise en page) : la fenêtre le détruira ;
- n'utilise **pas** `std::unique_ptr` pour un objet qui a un parent : il serait détruit deux fois.

---

## 30.4 Les mises en page

On ne place jamais les widgets au pixel près : on les confie à une **mise en page** (*layout*), qui calcule tailles et positions, et les recalcule quand la fenêtre est redimensionnée, quand la police change ou quand le texte est traduit.

| Mise en page | Disposition |
|---|---|
| `QVBoxLayout` | en colonne |
| `QHBoxLayout` | en ligne |
| `QGridLayout` | en grille (`addWidget(w, ligne, colonne)`) |
| `QFormLayout` | formulaire : une étiquette et un champ par ligne |

Les mises en page s'emboîtent (`addLayout`), et `addStretch()` ajoute un ressort qui absorbe la place libre.

```cpp
//@ bibliotheque qt
#include "atelier_qt.hpp"

#include <QApplication>
#include <QCheckBox>
#include <QHBoxLayout>
#include <QLabel>
#include <QLineEdit>
#include <QPushButton>
#include <QVBoxLayout>

int main(int argc, char* argv[])
{
    QApplication app{argc, argv};

    QWidget fenetre{};
    fenetre.setWindowTitle("Ouvrir une image");

    auto* titre{new QLabel{"<b>Image à traiter</b>"}};   // un QLabel comprend un peu de HTML
    auto* chemin{new QLineEdit{}};
    chemin->setPlaceholderText("chemin du fichier");
    auto* parcourir{new QPushButton{"Parcourir…"}};
    auto* gris{new QCheckBox{"Convertir en niveaux de gris"}};
    gris->setChecked(true);
    auto* ouvrir{new QPushButton{"Ouvrir"}};

    auto* ligne{new QHBoxLayout{}};   // le champ et son bouton, côte à côte
    ligne->addWidget(chemin);
    ligne->addWidget(parcourir);

    auto* colonne{new QVBoxLayout{&fenetre}};   // installée sur la fenêtre, qui adopte tous les widgets
    colonne->addWidget(titre);
    colonne->addLayout(ligne);
    colonne->addWidget(gris);
    colonne->addStretch();
    colonne->addWidget(ouvrir, 0, Qt::AlignRight);

    fenetre.resize(420, 180);
    return atelier::executer(app, fenetre);
}
```

Essaie : avec `//@ fenetre`, agrandis la fenêtre. Le champ de texte s'étire, les boutons gardent leur taille, le ressort pousse « Ouvrir » vers le bas.

Et un formulaire, avec `QFormLayout` :

```cpp
//@ bibliotheque qt
#include "atelier_qt.hpp"

#include <QApplication>
#include <QComboBox>
#include <QDoubleSpinBox>
#include <QFormLayout>
#include <QSlider>
#include <QSpinBox>

int main(int argc, char* argv[])
{
    QApplication app{argc, argv};
    QWidget fenetre{};

    auto* filtre{new QComboBox{}};
    filtre->addItems({"Moyenneur", "Gaussien", "Médian", "Sobel"});

    auto* taille{new QSpinBox{}};
    taille->setRange(3, 15);
    taille->setSingleStep(2);   // 3, 5, 7... : un noyau a une taille impaire
    taille->setSuffix(" px");

    auto* sigma{new QDoubleSpinBox{}};
    sigma->setRange(0.1, 10.0);
    sigma->setSingleStep(0.1);
    sigma->setValue(1.0);

    auto* seuil{new QSlider{Qt::Horizontal}};
    seuil->setRange(0, 255);
    seuil->setValue(128);

    auto* formulaire{new QFormLayout{&fenetre}};
    formulaire->addRow("Filtre :", filtre);
    formulaire->addRow("Taille du noyau :", taille);
    formulaire->addRow("Sigma :", sigma);
    formulaire->addRow("Seuil :", seuil);

    return atelier::executer(app, fenetre);
}
```

---

## 30.5 Signaux et slots

Comment un bouton prévient-il le reste du programme qu'on a cliqué dessus ? Par un **signal**. Un widget **émet** des signaux (`clicked`, `valueChanged`, `textChanged`…) ; on **connecte** un signal à une fonction à appeler, que Qt nomme un **slot**.

```cpp
QObject::connect(emetteur, &Classe::signal, contexte, fonction);
```

- `emetteur` et `&Classe::signal` : qui émet, et quel signal (un pointeur de fonction membre, chapitre 20) ;
- `fonction` : une lambda, ou une fonction membre de `contexte` ;
- `contexte` : l'objet « à qui appartient » la connexion. Quand il est détruit, la connexion disparaît : la lambda ne sera jamais appelée avec des pointeurs morts.

```cpp
//@ bibliotheque qt
#include "atelier_qt.hpp"

#include <QApplication>
#include <QLabel>
#include <QPushButton>
#include <QVBoxLayout>

#include <iostream>

int main(int argc, char* argv[])
{
    QApplication app{argc, argv};
    QWidget fenetre{};

    auto* etiquette{new QLabel{"Clique sur le bouton"}};
    auto* bouton{new QPushButton{"Appliquer le filtre"}};
    auto* disposition{new QVBoxLayout{&fenetre}};
    disposition->addWidget(etiquette);
    disposition->addWidget(bouton);

    int applications{0};
    QObject::connect(bouton, &QPushButton::clicked, etiquette, [&applications, etiquette]() {
        ++applications;
        etiquette->setText(QString{"Filtre appliqué %1 fois"}.arg(applications));
    });

    // click() simule un clic : c'est ainsi qu'on teste une interface sans souris.
    bouton->click();
    bouton->click();
    std::cout << etiquette->text().toStdString() << '\n';

    return atelier::executer(app, fenetre);
}
```

À noter :

- `QString` est la chaîne de Qt (Unicode). `QString{"… %1 …"}.arg(valeur)` remplace `%1` par la valeur ; `toStdString()` et `QString::fromStdString(s)` font le pont avec `std::string`.
- La lambda capture `applications` **par référence** : c'est sûr ici, car la variable vit aussi longtemps que la fenêtre (jusqu'à la fin de `main`). Capturer par référence une variable locale d'une fonction qui se termine est le piège classique (chapitre 20).

### Relier deux widgets sans écrire de fonction

Un slot peut être une fonction membre d'un autre widget. Un curseur et un champ numérique qui se suivent, dans les deux sens :

```cpp
//@ bibliotheque qt
#include "atelier_qt.hpp"

#include <QApplication>
#include <QHBoxLayout>
#include <QSlider>
#include <QSpinBox>

#include <iostream>

int main(int argc, char* argv[])
{
    QApplication app{argc, argv};
    QWidget fenetre{};

    auto* curseur{new QSlider{Qt::Horizontal}};
    curseur->setRange(0, 255);
    auto* champ{new QSpinBox{}};
    champ->setRange(0, 255);

    auto* ligne{new QHBoxLayout{&fenetre}};
    ligne->addWidget(curseur);
    ligne->addWidget(champ);

    QObject::connect(curseur, &QSlider::valueChanged, champ, &QSpinBox::setValue);
    QObject::connect(champ, &QSpinBox::valueChanged, curseur, &QSlider::setValue);

    curseur->setValue(128);
    std::cout << "Champ : " << champ->value() << '\n';
    champ->setValue(42);
    std::cout << "Curseur : " << curseur->value() << '\n';

    fenetre.resize(360, 60);
    return atelier::executer(app, fenetre);
}
```

Pourquoi pas de boucle infinie (le curseur change le champ, qui change le curseur…) ? Parce que `valueChanged` n'est émis que si la valeur **change vraiment**. C'est une règle à respecter dans tes propres classes.

---

## 30.6 Tes propres widgets : hériter, `Q_OBJECT`, signaux

Dès que l'interface grossit, on ne laisse pas tout dans `main` : on écrit une **classe** par morceau d'interface, qui hérite de `QWidget` (chapitre 24), crée ses enfants dans son constructeur et garde des pointeurs vers ceux dont elle a besoin.

Pour déclarer ses **propres signaux**, une classe doit contenir la macro `Q_OBJECT`. Les sections `signals:` et `public slots:`, comme le mot `emit`, ne sont pas du C++ standard : avant la compilation, un outil de Qt, **moc** (*meta-object compiler*), lit la classe et génère le code C++ qui réalise les signaux.

```cpp
//@ bibliotheque qt
#include "atelier_qt.hpp"

#include <QApplication>
#include <QLabel>
#include <QSlider>
#include <QVBoxLayout>

#include <iostream>

// Un réglage : un titre, un curseur et la valeur affichée.
class Reglage : public QWidget
{
    Q_OBJECT

public:
    explicit Reglage(const QString& titre, int minimum, int maximum, QWidget* parent = nullptr)
        : QWidget{parent}, m_titre{titre}
    {
        m_etiquette = new QLabel{};
        m_curseur = new QSlider{Qt::Horizontal};
        m_curseur->setRange(minimum, maximum);

        auto* disposition{new QVBoxLayout{this}};
        disposition->addWidget(m_etiquette);
        disposition->addWidget(m_curseur);

        // Le signal du curseur est relayé par notre propre signal.
        connect(m_curseur, &QSlider::valueChanged, this, [this](int nouvelle) {
            actualiser();
            emit valeurChangee(nouvelle);
        });
        actualiser();
    }

    int valeur() const { return m_curseur->value(); }

public slots:
    void fixer(int nouvelle) { m_curseur->setValue(nouvelle); }

signals:
    void valeurChangee(int nouvelle);   // déclaré seulement : c'est moc qui écrit le corps

private:
    void actualiser() { m_etiquette->setText(QString{"%1 : %2"}.arg(m_titre).arg(m_curseur->value())); }

    QString m_titre{};
    QLabel* m_etiquette{nullptr};
    QSlider* m_curseur{nullptr};
};

int main(int argc, char* argv[])
{
    QApplication app{argc, argv};
    QWidget fenetre{};

    auto* seuil{new Reglage{"Seuil", 0, 255}};
    auto* taille{new Reglage{"Taille du noyau", 1, 15}};
    auto* disposition{new QVBoxLayout{&fenetre}};
    disposition->addWidget(seuil);
    disposition->addWidget(taille);

    QObject::connect(seuil, &Reglage::valeurChangee, &fenetre,
                     [](int valeur) { std::cout << "Nouveau seuil : " << valeur << '\n'; });

    seuil->fixer(128);
    seuil->fixer(128);   // même valeur : aucun signal
    seuil->fixer(200);
    taille->fixer(5);

    fenetre.resize(320, 160);
    return atelier::executer(app, fenetre);
}

#include "cellule.moc"
```

La dernière ligne demande une explication. Quand une classe `Q_OBJECT` est déclarée dans un fichier `.cpp`, le code généré par moc doit être inclus à la fin de ce fichier : `#include "nom_du_fichier.moc"`. Dans le notebook, une cellule s'appelle `cellule.cpp`, d'où `cellule.moc`.

Dans un vrai projet, tu déclares la classe dans `Reglage.hpp`, tu la définis dans `Reglage.cpp`, et CMake lance moc tout seul (`set(CMAKE_AUTOMOC ON)`, voir 30.11) : aucune ligne spéciale à écrire.

> **L'erreur typique** : `undefined reference to vtable for Reglage` (ou `undefined reference to Reglage::valeurChangee`). Elle signifie que moc n'est pas passé sur la classe : `Q_OBJECT` ajouté sans relancer CMake, ou `#include "….moc"` oublié.

À retenir pour concevoir une classe de widget : **des slots pour recevoir des ordres, des signaux pour annoncer ce qui change**, et rien de public sur ses widgets internes. `Reglage` peut remplacer son curseur par une molette sans que le reste du programme le sache : c'est l'encapsulation du chapitre 14.

---

## 30.7 La fenêtre principale : menus, barre d'outils, barre d'état

`QMainWindow` fournit le squelette d'une application : une barre de menus, des barres d'outils, une barre d'état, et un **widget central**.

Une commande (« Ouvrir », « Négatif »…) est représentée par une **`QAction`** : un texte, un raccourci, un état coché ou non, et un signal `triggered`. La même action se place dans un menu **et** dans une barre d'outils.

```cpp
//@ bibliotheque qt
#include "atelier_qt.hpp"

#include <QAction>
#include <QApplication>
#include <QFileDialog>
#include <QLabel>
#include <QMainWindow>
#include <QMenuBar>
#include <QMessageBox>
#include <QStatusBar>
#include <QToolBar>

class Fenetre : public QMainWindow
{
public:
    Fenetre()
    {
        setWindowTitle("Outil de traitement d'images");

        m_vue = new QLabel{"Aucune image"};
        m_vue->setAlignment(Qt::AlignCenter);
        setCentralWidget(m_vue);

        // & devant une lettre : raccourci Alt + lettre pour ouvrir le menu.
        QMenu* menuFichier{menuBar()->addMenu("&Fichier")};
        QAction* actionOuvrir{menuFichier->addAction("&Ouvrir…")};
        actionOuvrir->setShortcut(QKeySequence::Open);   // Ctrl+O, ou l'équivalent du système
        menuFichier->addSeparator();
        QAction* quitter{menuFichier->addAction("&Quitter")};
        quitter->setShortcut(QKeySequence::Quit);

        QMenu* menuImage{menuBar()->addMenu("&Image")};
        m_negatif = menuImage->addAction("&Négatif");
        m_negatif->setCheckable(true);

        QToolBar* outils{addToolBar("Outils")};
        outils->addAction(actionOuvrir);
        outils->addAction(m_negatif);

        connect(actionOuvrir, &QAction::triggered, this, &Fenetre::ouvrir);
        connect(quitter, &QAction::triggered, this, &QWidget::close);
        connect(m_negatif, &QAction::toggled, this,
                [this](bool coche) { statusBar()->showMessage(coche ? "Négatif activé" : "Négatif désactivé"); });

        statusBar()->showMessage("Prêt");
        resize(520, 300);
    }

private:
    void ouvrir()
    {
        // Boîte de dialogue standard : renvoie une chaîne vide si l'utilisateur annule.
        const QString fichier{QFileDialog::getOpenFileName(this, "Ouvrir une image", QString{},
                                                           "Images (*.png *.jpg *.jpeg *.bmp)")};
        if (fichier.isEmpty())
            return;
        const QPixmap image{fichier};
        if (image.isNull())
        {
            QMessageBox::warning(this, "Ouverture impossible", "Ce fichier n'est pas une image lisible.");
            return;
        }
        m_vue->setPixmap(image);
        statusBar()->showMessage(QString{"%1 : %2 x %3"}.arg(fichier).arg(image.width()).arg(image.height()));
    }

    QLabel* m_vue{nullptr};
    QAction* m_negatif{nullptr};
};

int main(int argc, char* argv[])
{
    QApplication app{argc, argv};
    Fenetre fenetre{};
    return atelier::executer(app, fenetre);
}
```

Cette classe n'a pas besoin de `Q_OBJECT` : elle ne déclare aucun signal, et `connect` accepte n'importe quelle fonction membre comme slot. (Par habitude, beaucoup de projets mettent `Q_OBJECT` dans toute classe dérivée de `QObject`.)

Essaie : ajoute `//@ fenetre` et ouvre une image par le menu (par exemple dans `TDTraitementImage/images/`). Hors écran, ne déclenche pas « Ouvrir » : une boîte de dialogue attend une réponse que personne ne peut donner.

### Les boîtes de dialogue standard

| Besoin | Fonction |
|---|---|
| choisir un fichier à ouvrir, à enregistrer | `QFileDialog::getOpenFileName`, `getSaveFileName` |
| informer, avertir, signaler une erreur | `QMessageBox::information`, `warning`, `critical` |
| poser une question | `QMessageBox::question(this, titre, texte) == QMessageBox::Yes` |
| demander un texte, un nombre | `QInputDialog::getText`, `getInt`, `getDouble` |
| choisir une couleur | `QColorDialog::getColor` |

Ces fonctions sont **modales** : elles bloquent la fenêtre jusqu'à la réponse, puis renvoient le résultat. Pour un dialogue sur mesure, on dérive de `QDialog` et on l'affiche avec `exec()`.

---

## 30.8 Afficher une image OpenCV

Qt a ses propres classes d'images : **`QImage`** (un tableau de pixels en mémoire, qu'on peut lire et modifier) et **`QPixmap`** (une image prête à être affichée). Un `QLabel` affiche un `QPixmap`.

Tes traitements, eux, produisent des `cv::Mat`. Il faut un pont entre les deux mondes :

📄 **`image_qt.hpp`** (fourni : il est rangé à côté des notebooks)

```cpp
// image_qt.hpp : passer de cv::Mat (OpenCV) à QImage (Qt) et inversement.
#pragma once

#include <opencv2/core.hpp>
#include <opencv2/imgproc.hpp>

#include <QImage>
#include <QPixmap>

namespace images
{
// cv::Mat -> QImage. La copie (.copy()) est indispensable : sans elle, le QImage pointerait
// sur les pixels du cv::Mat, qui peut être détruit avant lui.
inline QImage versQImage(const cv::Mat& mat)
{
    const auto pas{static_cast<qsizetype>(mat.step)};   // nombre d'octets par ligne
    switch (mat.type())
    {
    case CV_8UC1: return QImage{mat.data, mat.cols, mat.rows, pas, QImage::Format_Grayscale8}.copy();
    case CV_8UC3: return QImage{mat.data, mat.cols, mat.rows, pas, QImage::Format_BGR888}.copy();   // OpenCV : B, G, R
    case CV_8UC4: return QImage{mat.data, mat.cols, mat.rows, pas, QImage::Format_ARGB32}.copy();
    default: return QImage{};   // type non géré : image vide (isNull())
    }
}

inline QPixmap versPixmap(const cv::Mat& mat)
{
    return QPixmap::fromImage(versQImage(mat));
}

// QImage -> cv::Mat en niveaux de gris (CV_8UC1).
inline cv::Mat versMatGris(const QImage& image)
{
    const QImage gris{image.convertToFormat(QImage::Format_Grayscale8)};
    const cv::Mat vue(gris.height(), gris.width(), CV_8UC1, const_cast<uchar*>(gris.constBits()),
                      static_cast<std::size_t>(gris.bytesPerLine()));
    return vue.clone();   // même raison : on ne garde pas de pointeur vers les pixels du QImage
}

// Une image de test fabriquée par le programme : un dégradé, un disque clair, un rectangle sombre.
inline cv::Mat imageDeTest(int largeur = 320, int hauteur = 240)
{
    cv::Mat image(hauteur, largeur, CV_8UC1);
    for (int y{0}; y < hauteur; ++y)
        for (int x{0}; x < largeur; ++x)
            image.at<uchar>(y, x) = static_cast<uchar>(x * 255 / largeur);
    cv::circle(image, cv::Point{largeur / 3, hauteur / 2}, hauteur / 4, cv::Scalar{230}, cv::FILLED);
    cv::rectangle(image, cv::Rect{2 * largeur / 3, hauteur / 4, largeur / 5, hauteur / 2}, cv::Scalar{40}, cv::FILLED);
    return image;
}
}   // namespace images
```

Avec ce pont, relier un curseur à un traitement tient en quelques lignes. Ici, un **seuillage en direct** : à chaque mouvement du curseur, l'image est recalculée et réaffichée.

```cpp
//@ bibliotheque qt opencv
#include "atelier_qt.hpp"
#include "image_qt.hpp"

#include <QApplication>
#include <QLabel>
#include <QSlider>
#include <QVBoxLayout>

int main(int argc, char* argv[])
{
    QApplication app{argc, argv};
    QWidget fenetre{};

    const cv::Mat source = images::imageDeTest();   // dans ton outil : cv::imread(chemin, cv::IMREAD_GRAYSCALE)

    auto* vue{new QLabel{}};
    auto* valeur{new QLabel{}};
    auto* curseur{new QSlider{Qt::Horizontal}};
    curseur->setRange(0, 255);

    auto* disposition{new QVBoxLayout{&fenetre}};
    disposition->addWidget(vue);
    disposition->addWidget(valeur);
    disposition->addWidget(curseur);

    QObject::connect(curseur, &QSlider::valueChanged, vue, [&source, vue, valeur](int seuil) {
        cv::Mat binaire;
        cv::threshold(source, binaire, seuil, 255, cv::THRESH_BINARY);
        vue->setPixmap(images::versPixmap(binaire));
        valeur->setText(QString{"Seuil : %1"}.arg(seuil));
    });
    curseur->setValue(128);   // émet valueChanged : l'image est calculée une première fois

    return atelier::executer(app, fenetre);
}
```

Essaie avec `//@ fenetre` : déplace le curseur, l'image suit. Puis remplace `imageDeTest()` par une vraie image : `cv::imread("../../TDTraitementImage/images/einstein.png", cv::IMREAD_GRAYSCALE)`.

C'est le schéma de toute ton application : **un widget émet un signal → un slot appelle un traitement OpenCV → le résultat est converti et affiché**. Les fonctions de traitement que tu as écrites dans les TD (transformation gamma, convolution, Sobel…) se branchent ici sans modification.

> **Ne bloque jamais la boucle d'événements.** Pendant qu'un slot calcule, la fenêtre est figée : pas de rafraîchissement, pas de clic. Tant que le calcul dure moins d'un dixième de seconde, personne ne le voit. Au-delà, on le déporte dans un autre fil d'exécution (`QtConcurrent::run` et `QFutureWatcher`, ou `QThread`) et on affiche le résultat quand le signal de fin arrive.

---

## 30.9 Dessiner soi-même : `paintEvent` et `QPainter`

Pour un affichage qu'aucun widget ne fournit (un histogramme, une courbe, une sélection à la souris), on écrit son propre widget et on redéfinit sa fonction virtuelle **`paintEvent`** (chapitre 25). Qt l'appelle chaque fois que le widget doit être redessiné ; on y dessine avec un **`QPainter`**.

Deux règles :

- on ne dessine **que** dans `paintEvent` ;
- quand les données changent, on appelle `update()` : Qt planifie un nouveau `paintEvent`.

```cpp
//@ bibliotheque qt opencv
#include "atelier_qt.hpp"
#include "image_qt.hpp"

#include <QApplication>
#include <QLabel>
#include <QPainter>
#include <QVBoxLayout>

#include <algorithm>
#include <array>
#include <cmath>

// Affiche l'histogramme d'une image en niveaux de gris.
class VueHistogramme : public QWidget
{
public:
    explicit VueHistogramme(QWidget* parent = nullptr) : QWidget{parent} { setMinimumSize(256, 120); }

    void montrer(const cv::Mat& gris)
    {
        m_barres.fill(0);
        for (int y{0}; y < gris.rows; ++y)
            for (int x{0}; x < gris.cols; ++x)
                ++m_barres[gris.at<uchar>(y, x)];
        update();   // demande un nouveau dessin
    }

protected:
    void paintEvent(QPaintEvent*) override
    {
        QPainter peintre{this};
        peintre.fillRect(rect(), Qt::white);

        const int maximum{*std::max_element(m_barres.begin(), m_barres.end())};
        if (maximum == 0)
            return;
        // Échelle logarithmique : sans elle, un grand aplat uni écraserait toutes les autres barres.
        const double echelle{(height() - 4) / std::log(1.0 + maximum)};
        const int largeurBarre{width() / 256 + 1};
        for (int niveau{0}; niveau < 256; ++niveau)
        {
            const int hauteurBarre{
                static_cast<int>(echelle * std::log(1.0 + m_barres[static_cast<std::size_t>(niveau)]))};
            peintre.fillRect(niveau * width() / 256, height() - hauteurBarre, largeurBarre, hauteurBarre,
                             QColor{32, 79, 180});
        }
    }

private:
    std::array<int, 256> m_barres{};
};

int main(int argc, char* argv[])
{
    QApplication app{argc, argv};
    QWidget fenetre{};

    const cv::Mat image = images::imageDeTest();
    auto* vue{new QLabel{}};
    vue->setPixmap(images::versPixmap(image));
    auto* histogramme{new VueHistogramme{}};
    histogramme->montrer(image);

    auto* disposition{new QVBoxLayout{&fenetre}};
    disposition->addWidget(vue);
    disposition->addWidget(histogramme);

    return atelier::executer(app, fenetre);
}
```

`QPainter` sait aussi tracer des lignes (`drawLine`), des polygones, du texte (`drawText`), des images (`drawImage`), avec un stylo (`setPen`) et un pinceau (`setBrush`). Les autres fonctions virtuelles utiles d'un widget : `mousePressEvent`, `mouseMoveEvent`, `wheelEvent`, `keyPressEvent`, `resizeEvent`.

---

## 30.10 Listes et tableaux

Pour présenter une collection, deux widgets prêts à l'emploi :

- `QListWidget` : une liste d'éléments (`addItem`, signal `currentRowChanged(int)`) ;
- `QTableWidget` : un tableau (`setItem(ligne, colonne, new QTableWidgetItem{texte})`).

```cpp
//@ bibliotheque qt
#include "atelier_qt.hpp"

#include <QApplication>
#include <QHBoxLayout>
#include <QLabel>
#include <QListWidget>

#include <iostream>

int main(int argc, char* argv[])
{
    QApplication app{argc, argv};
    QWidget fenetre{};

    auto* liste{new QListWidget{}};
    liste->addItems({"einstein.png", "fourgon.png", "fighter4.jpg", "sunset.jpg"});
    auto* detail{new QLabel{"Choisis une image"}};
    detail->setMinimumWidth(180);

    auto* ligne{new QHBoxLayout{&fenetre}};
    ligne->addWidget(liste);
    ligne->addWidget(detail);

    QObject::connect(liste, &QListWidget::currentRowChanged, detail, [liste, detail](int rang) {
        if (rang >= 0)
            detail->setText(QString{"Image n° %1 :\n%2"}.arg(rang + 1).arg(liste->item(rang)->text()));
    });

    liste->setCurrentRow(2);   // comme si l'utilisateur cliquait sur la troisième ligne
    std::cout << detail->text().toStdString() << '\n';

    fenetre.resize(420, 150);
    return atelier::executer(app, fenetre);
}
```

Ces deux widgets stockent eux-mêmes leurs données, ce qui oblige à les recopier depuis ton programme. Quand les données vivent déjà ailleurs (dans une base de données, par exemple), Qt propose mieux : l'architecture **modèle/vue**, où la vue (`QTableView`) interroge directement un **modèle**. C'est l'objet du chapitre 31.

---

## 30.11 Un vrai projet Qt

Hors du notebook, voici l'organisation habituelle :

```
outil-images/
├── CMakeLists.txt
└── src/
    ├── main.cpp            QApplication, création de la fenêtre, app.exec()
    ├── Fenetre.hpp/.cpp    la fenêtre principale
    ├── Reglage.hpp/.cpp    un widget par fichier
    └── traitements.hpp/.cpp   les fonctions OpenCV, sans aucune dépendance à Qt
```

```cmake
cmake_minimum_required(VERSION 3.20)
project(OutilImages LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_AUTOMOC ON)   # lance moc sur les classes qui contiennent Q_OBJECT

find_package(Qt6 REQUIRED COMPONENTS Widgets)
find_package(OpenCV REQUIRED)

add_executable(outil_images
    src/main.cpp
    src/Fenetre.cpp src/Fenetre.hpp
    src/Reglage.cpp src/Reglage.hpp
    src/traitements.cpp src/traitements.hpp
)
target_link_libraries(outil_images PRIVATE Qt6::Widgets ${OpenCV_LIBS})
```

Pour installer Qt :

- avec **pixi**, comme dans ce projet : `pixi add qt6-main` (c'est déjà fait ici : `TD1_cpp/pixi.toml` l'apporte avec OpenCV) ;
- sous Windows sans WSL : l'installateur officiel de Qt, qui fournit aussi **Qt Creator**, un environnement de développement fait pour Qt ;
- sous Linux : les paquets de la distribution (`qt6-base-dev` sous Ubuntu).

Deux outils à connaître ensuite :

- **Qt Designer** (intégré à Qt Creator) : on dessine la fenêtre à la souris, enregistrée dans un fichier `.ui` que CMake transforme en classe C++ (`set(CMAKE_AUTOUIC ON)`). Pratique pour les grands formulaires ; écrire l'interface en code, comme ici, reste la meilleure façon de comprendre.
- **`windeployqt`** (Windows) : copie à côté de ton exécutable les bibliothèques Qt dont il a besoin, pour le distribuer.

Garde la séparation du schéma ci-dessus : **les traitements ne connaissent pas Qt, l'interface ne contient pas d'algorithme**. Tes fonctions de traitement restent testables sans fenêtre, et réutilisables dans un programme en ligne de commande.

---

## Résumé du chapitre 30

- Un programme Qt crée un `QApplication`, affiche une fenêtre, puis entre dans la **boucle d'événements** (`app.exec()`) : c'est l'utilisateur qui décide de l'ordre des opérations.
- Un **widget** sans parent est une fenêtre. **Un parent détruit ses enfants** : on crée les widgets avec `new` et on les rattache à un parent ou à une mise en page, sans `delete` ni `unique_ptr`.
- Les **mises en page** (`QVBoxLayout`, `QHBoxLayout`, `QGridLayout`, `QFormLayout`) calculent positions et tailles ; elles s'emboîtent.
- **Signaux et slots** : `connect(emetteur, &Classe::signal, contexte, slot)`. Le slot est une lambda ou une fonction membre. Un signal « valeur changée » ne s'émet que si la valeur change vraiment.
- Une classe de widget hérite de `QWidget`, construit ses enfants dans son constructeur, expose des **slots** et des **signaux**. Déclarer un signal demande `Q_OBJECT` et le passage de **moc** (`CMAKE_AUTOMOC`).
- `QMainWindow` : menus, barres d'outils, barre d'état, widget central ; une commande est une `QAction`.
- Les boîtes de dialogue standard (`QFileDialog`, `QMessageBox`, `QInputDialog`) sont modales.
- `cv::Mat` → `QImage` → `QPixmap` → `QLabel` pour afficher un résultat OpenCV ; toujours copier les pixels.
- Pour dessiner : redéfinir `paintEvent`, utiliser `QPainter`, appeler `update()` quand les données changent.
- Ne jamais bloquer la boucle d'événements avec un long calcul.
- Séparer les traitements (sans Qt) de l'interface (sans algorithme).

---

## Exercices

### Exercice 30.1 — Questions de cours

1. Que fait `app.exec()` ? Quand cette fonction se termine-t-elle ?
2. Pourquoi crée-t-on les widgets avec `new` sans jamais écrire `delete` ? Dans quel cas y aurait-il une fuite de mémoire ?
3. Pourquoi utilise-t-on des mises en page plutôt que des positions en pixels ?
4. Dans `connect(bouton, &QPushButton::clicked, etiquette, lambda)`, à quoi sert le troisième argument ?
5. Dans quel cas une classe doit-elle contenir `Q_OBJECT` ? Quel outil intervient alors, et que signifie l'erreur `undefined reference to vtable` ?
6. Pourquoi faut-il copier les pixels quand on convertit un `cv::Mat` en `QImage` ?
7. Un traitement dure trois secondes et tu l'appelles directement dans un slot. Que voit l'utilisateur ? Que faudrait-il faire ?

<details>
<summary>Voir la correction</summary>

1. Elle lance la boucle d'événements : le programme attend les événements (clics, touches, demandes de rafraîchissement) et appelle le code correspondant. Elle se termine quand la dernière fenêtre est fermée (ou après un appel à `QApplication::quit()`), et renvoie le code de retour du programme.
2. Parce qu'un `QObject` détruit ses enfants : un widget rattaché à un parent (directement ou par une mise en page installée sur un widget) sera détruit avec lui. Il y aurait une fuite pour un widget créé avec `new` qui n'a jamais de parent et qu'on ne détruit pas soi-même.
3. La mise en page s'adapte toute seule : redimensionnement de la fenêtre, taille de la police, résolution de l'écran, longueur des textes traduits. Des positions fixes seraient fausses dès qu'un de ces paramètres change.
4. C'est l'objet de contexte : la connexion lui est attachée. Quand il est détruit, Qt supprime la connexion, et la lambda (qui utilise ce widget) ne sera plus jamais appelée.
5. Quand elle déclare ses propres signaux (ou utilise d'autres services du système de méta-objets, comme `qobject_cast` ou les propriétés). L'outil `moc` génère alors du code C++ pour la classe. L'erreur `undefined reference to vtable` signifie que ce code généré n'a pas été compilé ou lié : moc n'est pas passé.
6. Le constructeur de `QImage` qui reçoit un pointeur ne copie pas les pixels : il se contente de pointer dessus. Si le `cv::Mat` est détruit ou modifié ensuite, le `QImage` désigne une zone invalide (pointeur pendant, chapitre 12).
7. La fenêtre se fige pendant trois secondes : elle ne se redessine plus et ne répond plus aux clics, et le système peut la signaler comme « ne répond pas ». Il faut exécuter le traitement dans un autre fil d'exécution (`QtConcurrent::run`, `QThread`) et mettre l'interface à jour quand le signal de fin arrive.

</details>

### Exercice 30.2 — Un formulaire de réglages

Complète `creerFormulaire` : elle renvoie un widget contenant un `QFormLayout` avec trois lignes, puis une rangée de deux boutons alignés à droite.

| Étiquette | Widget | Réglages |
|---|---|---|
| `Nom :` | `QLineEdit` | texte indicatif (`setPlaceholderText`) : `nom du réglage` |
| `Gamma :` | `QDoubleSpinBox` | de 0,1 à 5, pas de 0,1, valeur 1 |
| `Seuil :` | `QSlider` horizontal | de 0 à 255, valeur 128 |

Boutons : `Annuler` et `Appliquer`. Le `main` fourni contrôle le résultat avec `findChild`, qui retrouve un widget enfant d'après son type.

Indice de structure : un `QVBoxLayout` sur le widget, qui contient le formulaire (`addLayout`) puis un `QHBoxLayout` commençant par `addStretch()`.

```cpp
//@ bibliotheque qt
#include "atelier_qt.hpp"

#include <QApplication>
#include <QDoubleSpinBox>
#include <QFormLayout>
#include <QHBoxLayout>
#include <QLineEdit>
#include <QPushButton>
#include <QSlider>
#include <QVBoxLayout>

#include <iostream>

QWidget* creerFormulaire()
{
    auto* widget{new QWidget{}};
    // À toi de jouer !

    return widget;
}

int main(int argc, char* argv[])
{
    QApplication app{argc, argv};
    QWidget* fenetre{creerFormulaire()};

    if (const auto* gamma{fenetre->findChild<QDoubleSpinBox*>()})
        std::cout << "gamma : " << gamma->value() << " (de " << gamma->minimum() << " à " << gamma->maximum() << ")\n";
    if (const auto* seuil{fenetre->findChild<QSlider*>()})
        std::cout << "seuil : " << seuil->value() << " (de " << seuil->minimum() << " à " << seuil->maximum() << ")\n";
    if (const auto* formulaire{fenetre->findChild<QFormLayout*>()})
        std::cout << "lignes du formulaire : " << formulaire->rowCount() << '\n';
    std::cout << "boutons : " << fenetre->findChildren<QPushButton*>().size() << '\n';

    const int code{atelier::executer(app, *fenetre)};
    delete fenetre;   // la fenêtre n'a pas de parent : c'est à nous de la détruire
    return code;
}
```

<details>
<summary>Voir la correction</summary>

```cpp
//@ bibliotheque qt
#include "atelier_qt.hpp"

#include <QApplication>
#include <QDoubleSpinBox>
#include <QFormLayout>
#include <QHBoxLayout>
#include <QLineEdit>
#include <QPushButton>
#include <QSlider>
#include <QVBoxLayout>

#include <iostream>

QWidget* creerFormulaire()
{
    auto* widget{new QWidget{}};

    auto* nom{new QLineEdit{}};
    nom->setPlaceholderText("nom du réglage");

    auto* gamma{new QDoubleSpinBox{}};
    gamma->setRange(0.1, 5.0);
    gamma->setSingleStep(0.1);
    gamma->setValue(1.0);

    auto* seuil{new QSlider{Qt::Horizontal}};
    seuil->setRange(0, 255);
    seuil->setValue(128);

    auto* formulaire{new QFormLayout{}};
    formulaire->addRow("Nom :", nom);
    formulaire->addRow("Gamma :", gamma);
    formulaire->addRow("Seuil :", seuil);

    auto* boutons{new QHBoxLayout{}};
    boutons->addStretch();
    boutons->addWidget(new QPushButton{"Annuler"});
    boutons->addWidget(new QPushButton{"Appliquer"});

    auto* colonne{new QVBoxLayout{widget}};
    colonne->addLayout(formulaire);
    colonne->addLayout(boutons);
    return widget;
}

int main(int argc, char* argv[])
{
    QApplication app{argc, argv};
    QWidget* fenetre{creerFormulaire()};

    if (const auto* gamma{fenetre->findChild<QDoubleSpinBox*>()})
        std::cout << "gamma : " << gamma->value() << " (de " << gamma->minimum() << " à " << gamma->maximum() << ")\n";
    if (const auto* seuil{fenetre->findChild<QSlider*>()})
        std::cout << "seuil : " << seuil->value() << " (de " << seuil->minimum() << " à " << seuil->maximum() << ")\n";
    if (const auto* formulaire{fenetre->findChild<QFormLayout*>()})
        std::cout << "lignes du formulaire : " << formulaire->rowCount() << '\n';
    std::cout << "boutons : " << fenetre->findChildren<QPushButton*>().size() << '\n';

    const int code{atelier::executer(app, *fenetre)};
    delete fenetre;   // la fenêtre n'a pas de parent : c'est à nous de la détruire
    return code;
}
```

Sortie :

```
gamma : 1 (de 0.1 à 5)
seuil : 128 (de 0 à 255)
lignes du formulaire : 3
boutons : 2
```

Règle l'intervalle (`setRange`) **avant** la valeur : une valeur hors de l'intervalle courant est ramenée dans les bornes. Les mises en page `formulaire` et `boutons` sont créées sans parent, puis adoptées par `colonne` : tous les widgets finissent enfants de `widget`.

</details>

### Exercice 30.3 — Un compteur de clics

La fenêtre contient une étiquette et deux boutons. Écris les deux connexions : `+1` augmente un compteur et affiche `Compteur : N` dans l'étiquette ; `Remise à zéro` le ramène à 0. Il te faut une variable pour le compteur : à toi de choisir où la déclarer et comment la capturer.

```cpp
//@ bibliotheque qt
#include "atelier_qt.hpp"

#include <QApplication>
#include <QLabel>
#include <QPushButton>
#include <QVBoxLayout>

#include <iostream>

int main(int argc, char* argv[])
{
    QApplication app{argc, argv};
    QWidget fenetre{};

    auto* etiquette{new QLabel{"Compteur : 0"}};
    auto* plus{new QPushButton{"+1"}};
    auto* zero{new QPushButton{"Remise à zéro"}};
    auto* disposition{new QVBoxLayout{&fenetre}};
    disposition->addWidget(etiquette);
    disposition->addWidget(plus);
    disposition->addWidget(zero);

    // À toi de jouer !

    plus->click();
    plus->click();
    plus->click();
    std::cout << etiquette->text().toStdString() << '\n';
    zero->click();
    std::cout << etiquette->text().toStdString() << '\n';
    plus->click();
    std::cout << etiquette->text().toStdString() << '\n';

    return atelier::executer(app, fenetre);
}
```

<details>
<summary>Voir la correction</summary>

```cpp
//@ bibliotheque qt
#include "atelier_qt.hpp"

#include <QApplication>
#include <QLabel>
#include <QPushButton>
#include <QVBoxLayout>

#include <iostream>

int main(int argc, char* argv[])
{
    QApplication app{argc, argv};
    QWidget fenetre{};

    auto* etiquette{new QLabel{"Compteur : 0"}};
    auto* plus{new QPushButton{"+1"}};
    auto* zero{new QPushButton{"Remise à zéro"}};
    auto* disposition{new QVBoxLayout{&fenetre}};
    disposition->addWidget(etiquette);
    disposition->addWidget(plus);
    disposition->addWidget(zero);

    int compteur{0};
    const auto afficher{[&compteur, etiquette]() { etiquette->setText(QString{"Compteur : %1"}.arg(compteur)); }};

    QObject::connect(plus, &QPushButton::clicked, etiquette, [&compteur, afficher]() {
        ++compteur;
        afficher();
    });
    QObject::connect(zero, &QPushButton::clicked, etiquette, [&compteur, afficher]() {
        compteur = 0;
        afficher();
    });

    plus->click();
    plus->click();
    plus->click();
    std::cout << etiquette->text().toStdString() << '\n';
    zero->click();
    std::cout << etiquette->text().toStdString() << '\n';
    plus->click();
    std::cout << etiquette->text().toStdString() << '\n';

    return atelier::executer(app, fenetre);
}
```

Sortie :

```
Compteur : 3
Compteur : 0
Compteur : 1
```

Le compteur est une variable de `main`, capturée par référence : elle vit aussi longtemps que la fenêtre. Dans une vraie application, ce serait un membre d'une classe de widget (exercice 30.5).

</details>

### Exercice 30.4 — Un convertisseur dans les deux sens

Deux champs numériques : des degrés Celsius et des degrés Fahrenheit ($F = C \times 9 / 5 + 32$). Modifier l'un met l'autre à jour, **dans les deux sens**.

Le danger : à cause des arrondis (deux décimales), mettre à jour F peut modifier légèrement C, qui remodifie F… Pour l'éviter, coupe les signaux du champ que tu modifies le temps de la mise à jour : `const QSignalBlocker verrou{champ};` les bloque jusqu'à la fin du bloc (encore du RAII).

```cpp
//@ bibliotheque qt
#include "atelier_qt.hpp"

#include <QApplication>
#include <QDoubleSpinBox>
#include <QFormLayout>
#include <QSignalBlocker>

#include <iostream>

int main(int argc, char* argv[])
{
    QApplication app{argc, argv};
    QWidget fenetre{};

    auto* celsius{new QDoubleSpinBox{}};
    celsius->setRange(-273.15, 10000.0);
    celsius->setSuffix(" °C");
    auto* fahrenheit{new QDoubleSpinBox{}};
    fahrenheit->setRange(-459.67, 18032.0);
    fahrenheit->setSuffix(" °F");
    fahrenheit->setValue(32.0);

    auto* formulaire{new QFormLayout{&fenetre}};
    formulaire->addRow("Celsius :", celsius);
    formulaire->addRow("Fahrenheit :", fahrenheit);

    // À toi de jouer !

    celsius->setValue(100.0);
    std::cout << "100 °C = " << fahrenheit->value() << " °F\n";
    fahrenheit->setValue(98.6);
    std::cout << "98.6 °F = " << celsius->value() << " °C\n";
    fahrenheit->setValue(-40.0);
    std::cout << "-40 °F = " << celsius->value() << " °C\n";

    return atelier::executer(app, fenetre);
}
```

<details>
<summary>Voir la correction</summary>

```cpp
//@ bibliotheque qt
#include "atelier_qt.hpp"

#include <QApplication>
#include <QDoubleSpinBox>
#include <QFormLayout>
#include <QSignalBlocker>

#include <iostream>

int main(int argc, char* argv[])
{
    QApplication app{argc, argv};
    QWidget fenetre{};

    auto* celsius{new QDoubleSpinBox{}};
    celsius->setRange(-273.15, 10000.0);
    celsius->setSuffix(" °C");
    auto* fahrenheit{new QDoubleSpinBox{}};
    fahrenheit->setRange(-459.67, 18032.0);
    fahrenheit->setSuffix(" °F");
    fahrenheit->setValue(32.0);

    auto* formulaire{new QFormLayout{&fenetre}};
    formulaire->addRow("Celsius :", celsius);
    formulaire->addRow("Fahrenheit :", fahrenheit);

    QObject::connect(celsius, &QDoubleSpinBox::valueChanged, fahrenheit, [fahrenheit](double c) {
        const QSignalBlocker verrou{fahrenheit};   // fahrenheit n'émet rien pendant ce bloc
        fahrenheit->setValue(c * 9.0 / 5.0 + 32.0);
    });
    QObject::connect(fahrenheit, &QDoubleSpinBox::valueChanged, celsius, [celsius](double f) {
        const QSignalBlocker verrou{celsius};
        celsius->setValue((f - 32.0) * 5.0 / 9.0);
    });

    celsius->setValue(100.0);
    std::cout << "100 °C = " << fahrenheit->value() << " °F\n";
    fahrenheit->setValue(98.6);
    std::cout << "98.6 °F = " << celsius->value() << " °C\n";
    fahrenheit->setValue(-40.0);
    std::cout << "-40 °F = " << celsius->value() << " °C\n";

    return atelier::executer(app, fenetre);
}
```

Sortie :

```
100 °C = 212 °F
98.6 °F = 37 °C
-40 °F = -40 °C
```

Sans les `QSignalBlocker`, le programme fonctionne souvent quand même (un champ n'émet rien si sa valeur arrondie ne change pas), mais rien ne garantit que les arrondis se stabilisent : mieux vaut couper explicitement la boucle.

</details>

### Exercice 30.5 — Un widget avec son propre signal

Écris la classe `SelecteurSeuil` : un `QSlider` horizontal (0 à 255) et un `QCheckBox` « Inverser ». Elle expose :

- un signal `reglageChange(int seuil, bool inverse)`, émis quand le curseur **ou** la case change ;
- les accesseurs `seuil()` et `inverse()` ;
- un slot public `reinitialiser()`, qui remet le seuil à 128 et décoche la case.

Le `main` fourni connecte le signal à un affichage. Contrainte : `reinitialiser()` ne doit émettre le signal **qu'une fois** (et pas une fois pour le curseur puis une fois pour la case), et pas du tout si rien ne change.

```cpp
//@ bibliotheque qt
#include "atelier_qt.hpp"

#include <QApplication>
#include <QCheckBox>
#include <QSignalBlocker>
#include <QSlider>
#include <QVBoxLayout>

#include <iostream>

class SelecteurSeuil : public QWidget
{
    Q_OBJECT

public:
    explicit SelecteurSeuil(QWidget* parent = nullptr) : QWidget{parent}
    {
        m_curseur = new QSlider{Qt::Horizontal};
        m_curseur->setRange(0, 255);
        m_curseur->setValue(128);
        m_inverser = new QCheckBox{"Inverser"};
        auto* disposition{new QVBoxLayout{this}};
        disposition->addWidget(m_curseur);
        disposition->addWidget(m_inverser);
        // À toi de jouer ! (les connexions)
    }

    int seuil() const { return m_curseur->value(); }
    bool inverse() const { return m_inverser->isChecked(); }
    void fixer(int seuil, bool inverse)   // pour les essais du main
    {
        m_curseur->setValue(seuil);
        m_inverser->setChecked(inverse);
    }

public slots:
    void reinitialiser()
    {
        // À toi de jouer !
    }

signals:
    void reglageChange(int seuil, bool inverse);

private:
    QSlider* m_curseur{nullptr};
    QCheckBox* m_inverser{nullptr};
};

int main(int argc, char* argv[])
{
    QApplication app{argc, argv};
    SelecteurSeuil selecteur{};
    QObject::connect(&selecteur, &SelecteurSeuil::reglageChange, &selecteur, [](int seuil, bool inverse) {
        std::cout << "signal : seuil " << seuil << (inverse ? ", inversé" : "") << '\n';
    });

    selecteur.fixer(200, false);
    selecteur.fixer(200, true);
    std::cout << "-- réinitialisation\n";
    selecteur.reinitialiser();
    std::cout << "-- encore\n";
    selecteur.reinitialiser();
    std::cout << "état : " << selecteur.seuil() << ' ' << std::boolalpha << selecteur.inverse() << '\n';

    return atelier::executer(app, selecteur);
}

#include "cellule.moc"
```

<details>
<summary>Voir la correction</summary>

```cpp
//@ bibliotheque qt
#include "atelier_qt.hpp"

#include <QApplication>
#include <QCheckBox>
#include <QSignalBlocker>
#include <QSlider>
#include <QVBoxLayout>

#include <iostream>

class SelecteurSeuil : public QWidget
{
    Q_OBJECT

public:
    explicit SelecteurSeuil(QWidget* parent = nullptr) : QWidget{parent}
    {
        m_curseur = new QSlider{Qt::Horizontal};
        m_curseur->setRange(0, 255);
        m_curseur->setValue(128);
        m_inverser = new QCheckBox{"Inverser"};
        auto* disposition{new QVBoxLayout{this}};
        disposition->addWidget(m_curseur);
        disposition->addWidget(m_inverser);

        connect(m_curseur, &QSlider::valueChanged, this, [this]() { emit reglageChange(seuil(), inverse()); });
        connect(m_inverser, &QCheckBox::toggled, this, [this]() { emit reglageChange(seuil(), inverse()); });
    }

    int seuil() const { return m_curseur->value(); }
    bool inverse() const { return m_inverser->isChecked(); }
    void fixer(int seuil, bool inverse)   // pour les essais du main
    {
        m_curseur->setValue(seuil);
        m_inverser->setChecked(inverse);
    }

public slots:
    void reinitialiser()
    {
        if (seuil() == 128 && !inverse())
            return;   // rien ne change : aucun signal
        {
            const QSignalBlocker verrouCurseur{m_curseur};
            const QSignalBlocker verrouCase{m_inverser};
            m_curseur->setValue(128);
            m_inverser->setChecked(false);
        }
        emit reglageChange(seuil(), inverse());   // un seul signal pour les deux changements
    }

signals:
    void reglageChange(int seuil, bool inverse);

private:
    QSlider* m_curseur{nullptr};
    QCheckBox* m_inverser{nullptr};
};

int main(int argc, char* argv[])
{
    QApplication app{argc, argv};
    SelecteurSeuil selecteur{};
    QObject::connect(&selecteur, &SelecteurSeuil::reglageChange, &selecteur, [](int seuil, bool inverse) {
        std::cout << "signal : seuil " << seuil << (inverse ? ", inversé" : "") << '\n';
    });

    selecteur.fixer(200, false);
    selecteur.fixer(200, true);
    std::cout << "-- réinitialisation\n";
    selecteur.reinitialiser();
    std::cout << "-- encore\n";
    selecteur.reinitialiser();
    std::cout << "état : " << selecteur.seuil() << ' ' << std::boolalpha << selecteur.inverse() << '\n';

    return atelier::executer(app, selecteur);
}

#include "cellule.moc"
```

Sortie :

```
signal : seuil 200
signal : seuil 200, inversé
-- réinitialisation
signal : seuil 128
-- encore
état : 128 false
```

`reinitialiser` bloque les signaux des deux widgets internes pendant qu'elle les modifie, puis émet elle-même **un** signal qui décrit l'état final. Celui qui reçoit le signal (et relance peut-être un traitement coûteux) n'est prévenu qu'une fois, avec des valeurs cohérentes.

</details>

### Exercice 30.6 — Correction gamma en direct

Reprends le schéma du seuillage de la section 30.8 pour une **correction gamma** : un curseur de 1 à 50 représente un gamma de 0,1 à 5,0 (valeur du curseur divisée par 10). À chaque changement, applique $s = 255 \times (r / 255)^{\gamma}$ à l'image de test, affiche le résultat et le texte `Gamma : 0.5`.

Écris la fonction `gamma`, puis la connexion. Pour le traitement, le plus efficace est une **table de correspondance** de 256 valeurs (TD 2), appliquée par `cv::LUT(source, table, resultat)`.

```cpp
//@ bibliotheque qt opencv
#include "atelier_qt.hpp"
#include "image_qt.hpp"

#include <QApplication>
#include <QLabel>
#include <QSlider>
#include <QVBoxLayout>

#include <cmath>
#include <iostream>

cv::Mat gamma(const cv::Mat& source, double exposant)
{
    // À toi de jouer !
    (void)exposant;
    return source.clone();
}

int main(int argc, char* argv[])
{
    QApplication app{argc, argv};
    QWidget fenetre{};
    const cv::Mat source = images::imageDeTest();

    auto* vue{new QLabel{}};
    auto* texte{new QLabel{}};
    auto* curseur{new QSlider{Qt::Horizontal}};
    curseur->setRange(1, 50);
    auto* disposition{new QVBoxLayout{&fenetre}};
    disposition->addWidget(vue);
    disposition->addWidget(texte);
    disposition->addWidget(curseur);

    // À toi de jouer ! (la connexion)

    for (const int position : {5, 10, 22})
    {
        curseur->setValue(position);
        std::cout << texte->text().toStdString() << " -> moyenne "
                  << std::lround(cv::mean(gamma(source, position / 10.0))[0]) << '\n';
    }
    return atelier::executer(app, fenetre);
}
```

<details>
<summary>Voir la correction</summary>

```cpp
//@ bibliotheque qt opencv
#include "atelier_qt.hpp"
#include "image_qt.hpp"

#include <QApplication>
#include <QLabel>
#include <QSlider>
#include <QVBoxLayout>

#include <cmath>
#include <iostream>

cv::Mat gamma(const cv::Mat& source, double exposant)
{
    cv::Mat table(1, 256, CV_8UC1);
    for (int niveau{0}; niveau < 256; ++niveau)
        table.at<uchar>(0, niveau) = cv::saturate_cast<uchar>(255.0 * std::pow(niveau / 255.0, exposant));
    cv::Mat resultat;
    cv::LUT(source, table, resultat);
    return resultat;
}

int main(int argc, char* argv[])
{
    QApplication app{argc, argv};
    QWidget fenetre{};
    const cv::Mat source = images::imageDeTest();

    auto* vue{new QLabel{}};
    auto* texte{new QLabel{}};
    auto* curseur{new QSlider{Qt::Horizontal}};
    curseur->setRange(1, 50);
    auto* disposition{new QVBoxLayout{&fenetre}};
    disposition->addWidget(vue);
    disposition->addWidget(texte);
    disposition->addWidget(curseur);

    QObject::connect(curseur, &QSlider::valueChanged, vue, [&source, vue, texte](int position) {
        const double exposant{position / 10.0};
        vue->setPixmap(images::versPixmap(gamma(source, exposant)));
        texte->setText(QString{"Gamma : %1"}.arg(exposant));
    });

    for (const int position : {5, 10, 22})
    {
        curseur->setValue(position);
        std::cout << texte->text().toStdString() << " -> moyenne "
                  << std::lround(cv::mean(gamma(source, position / 10.0))[0]) << '\n';
    }
    return atelier::executer(app, fenetre);
}
```

Sortie :

```
Gamma : 0.5 -> moyenne 171
Gamma : 1 -> moyenne 133
Gamma : 2.2 -> moyenne 91
```

Un gamma inférieur à 1 éclaircit l'image (la moyenne monte), un gamma supérieur à 1 l'assombrit. La table de correspondance ne coûte que 256 appels à `std::pow`, quelle que soit la taille de l'image : le curseur reste fluide même sur une grande photo. Essaie avec `//@ fenetre`.

</details>

### Exercice 30.7 — Dessiner un profil d'intensité

Écris le widget `VueProfil` : il reçoit une image en niveaux de gris et un numéro de ligne, et trace la **courbe des niveaux de gris le long de cette ligne** (en abscisse la colonne, en ordonnée le niveau, 0 en bas et 255 en haut), sur fond blanc.

Avec `QPainter` : `setPen(QPen{couleur, epaisseur})` puis `drawLine(x1, y1, x2, y2)` entre deux points consécutifs, ou `drawPolyline` sur un `QPolygon`. Rappel : l'axe vertical de l'écran pointe **vers le bas**.

Pas de vérification automatique ici : compare ta capture à celle de la correction. Sur l'image de test, la ligne du milieu traverse le dégradé, le disque clair puis le rectangle sombre.

```cpp
//@ bibliotheque qt opencv
#include "atelier_qt.hpp"
#include "image_qt.hpp"

#include <QApplication>
#include <QPainter>

class VueProfil : public QWidget
{
public:
    explicit VueProfil(QWidget* parent = nullptr) : QWidget{parent} { setMinimumSize(320, 140); }

    void montrer(const cv::Mat& gris, int ligne)
    {
        m_image = gris.clone();
        m_ligne = ligne;
        update();
    }

protected:
    void paintEvent(QPaintEvent*) override
    {
        QPainter peintre{this};
        peintre.fillRect(rect(), Qt::white);
        // À toi de jouer !
    }

private:
    cv::Mat m_image{};
    int m_ligne{0};
};

int main(int argc, char* argv[])
{
    QApplication app{argc, argv};
    const cv::Mat image = images::imageDeTest();
    VueProfil profil{};
    profil.montrer(image, image.rows / 2);
    return atelier::executer(app, profil);
}
```

<details>
<summary>Voir la correction</summary>

```cpp
//@ bibliotheque qt opencv
#include "atelier_qt.hpp"
#include "image_qt.hpp"

#include <QApplication>
#include <QPainter>

class VueProfil : public QWidget
{
public:
    explicit VueProfil(QWidget* parent = nullptr) : QWidget{parent} { setMinimumSize(320, 140); }

    void montrer(const cv::Mat& gris, int ligne)
    {
        m_image = gris.clone();
        m_ligne = ligne;
        update();
    }

protected:
    void paintEvent(QPaintEvent*) override
    {
        QPainter peintre{this};
        peintre.fillRect(rect(), Qt::white);
        if (m_image.empty() || m_ligne < 0 || m_ligne >= m_image.rows)
            return;

        // Passage des coordonnées de l'image à celles du widget.
        const auto abscisse{[this](int colonne) { return colonne * (width() - 1) / (m_image.cols - 1); }};
        const auto ordonnee{[this](int niveau) { return (height() - 1) - niveau * (height() - 1) / 255; }};

        QPolygon courbe{};
        for (int colonne{0}; colonne < m_image.cols; ++colonne)
            courbe << QPoint{abscisse(colonne), ordonnee(m_image.at<uchar>(m_ligne, colonne))};

        peintre.setRenderHint(QPainter::Antialiasing);
        peintre.setPen(QPen{QColor{32, 79, 180}, 2});
        peintre.drawPolyline(courbe);
    }

private:
    cv::Mat m_image{};
    int m_ligne{0};
};

int main(int argc, char* argv[])
{
    QApplication app{argc, argv};
    const cv::Mat image = images::imageDeTest();
    VueProfil profil{};
    profil.montrer(image, image.rows / 2);
    return atelier::executer(app, profil);
}
```

La courbe monte régulièrement (le dégradé), saute à un plateau haut (le disque, niveau 230), reprend le dégradé, puis tombe à un plateau bas (le rectangle, niveau 40). Les deux lambdas font la conversion de coordonnées : c'est là que l'axe vertical est retourné. Comme le calcul utilise `width()` et `height()` au moment du dessin, la courbe s'adapte quand la fenêtre est redimensionnée.

Ce genre de widget est un outil précieux pour le TD 4 : sur un profil, un contour est un saut brusque.

</details>

### Exercice 30.8 — Une visionneuse avec menus

Complète la classe `Visionneuse`, une `QMainWindow` qui affiche une image en niveaux de gris.

- Menu **Image** : une action cochable `Négatif` et une action `Réinitialiser` (qui décoche le négatif).
- Menu **Fichier** : une action `Quitter` reliée à `close`.
- La barre d'état affiche en permanence `320 x 240, négatif : non` (ou `oui`).
- `charger(image)` remplace l'image affichée.

Le traitement est fourni : `cv::bitwise_not`. Le `main` simule les actions, que tu dois donc ranger dans les membres `m_negatif` et `m_reinitialiser`.

```cpp
//@ bibliotheque qt opencv
#include "atelier_qt.hpp"
#include "image_qt.hpp"

#include <QAction>
#include <QApplication>
#include <QLabel>
#include <QMainWindow>
#include <QMenuBar>
#include <QStatusBar>

#include <iostream>

class Visionneuse : public QMainWindow
{
public:
    Visionneuse()
    {
        m_vue = new QLabel{};
        m_vue->setAlignment(Qt::AlignCenter);
        setCentralWidget(m_vue);
        // À toi de jouer ! (menus, actions, connexions)
    }

    void charger(const cv::Mat& image)
    {
        m_image = image.clone();
        actualiser();
    }

    QAction* actionNegatif() const { return m_negatif; }
    QAction* actionReinitialiser() const { return m_reinitialiser; }

private:
    void actualiser()
    {
        // À toi de jouer ! (affiche l'image, en négatif si l'action est cochée, et met à jour la barre d'état)
    }

    cv::Mat m_image{};
    QLabel* m_vue{nullptr};
    QAction* m_negatif{nullptr};
    QAction* m_reinitialiser{nullptr};
};

int main(int argc, char* argv[])
{
    QApplication app{argc, argv};
    Visionneuse fenetre{};
    fenetre.charger(images::imageDeTest());
    std::cout << fenetre.statusBar()->currentMessage().toStdString() << '\n';

    if (fenetre.actionNegatif() && fenetre.actionReinitialiser())
    {
        fenetre.actionNegatif()->trigger();   // comme un clic dans le menu
        std::cout << fenetre.statusBar()->currentMessage().toStdString() << '\n';
        fenetre.actionReinitialiser()->trigger();
        std::cout << fenetre.statusBar()->currentMessage().toStdString() << '\n';
        fenetre.actionNegatif()->trigger();
    }
    std::cout << "menus : " << fenetre.menuBar()->actions().size() << '\n';
    return atelier::executer(app, fenetre);
}
```

<details>
<summary>Voir la correction</summary>

```cpp
//@ bibliotheque qt opencv
#include "atelier_qt.hpp"
#include "image_qt.hpp"

#include <QAction>
#include <QApplication>
#include <QLabel>
#include <QMainWindow>
#include <QMenuBar>
#include <QStatusBar>

#include <iostream>

class Visionneuse : public QMainWindow
{
public:
    Visionneuse()
    {
        m_vue = new QLabel{};
        m_vue->setAlignment(Qt::AlignCenter);
        setCentralWidget(m_vue);

        QMenu* menuFichier{menuBar()->addMenu("&Fichier")};
        QAction* quitter{menuFichier->addAction("&Quitter")};
        quitter->setShortcut(QKeySequence::Quit);
        connect(quitter, &QAction::triggered, this, &QWidget::close);

        QMenu* menuImage{menuBar()->addMenu("&Image")};
        m_negatif = menuImage->addAction("&Négatif");
        m_negatif->setCheckable(true);
        m_reinitialiser = menuImage->addAction("&Réinitialiser");

        connect(m_negatif, &QAction::toggled, this, [this]() { actualiser(); });
        connect(m_reinitialiser, &QAction::triggered, this, [this]() { m_negatif->setChecked(false); });
    }

    void charger(const cv::Mat& image)
    {
        m_image = image.clone();
        actualiser();
    }

    QAction* actionNegatif() const { return m_negatif; }
    QAction* actionReinitialiser() const { return m_reinitialiser; }

private:
    void actualiser()
    {
        if (m_image.empty())
            return;
        cv::Mat affichee;   // l'image d'origine n'est jamais modifiée
        if (m_negatif->isChecked())
            cv::bitwise_not(m_image, affichee);
        else
            affichee = m_image;
        m_vue->setPixmap(images::versPixmap(affichee));
        statusBar()->showMessage(QString{"%1 x %2, négatif : %3"}
                                     .arg(m_image.cols)
                                     .arg(m_image.rows)
                                     .arg(m_negatif->isChecked() ? "oui" : "non"));
    }

    cv::Mat m_image{};
    QLabel* m_vue{nullptr};
    QAction* m_negatif{nullptr};
    QAction* m_reinitialiser{nullptr};
};

int main(int argc, char* argv[])
{
    QApplication app{argc, argv};
    Visionneuse fenetre{};
    fenetre.charger(images::imageDeTest());
    std::cout << fenetre.statusBar()->currentMessage().toStdString() << '\n';

    if (fenetre.actionNegatif() && fenetre.actionReinitialiser())
    {
        fenetre.actionNegatif()->trigger();   // comme un clic dans le menu
        std::cout << fenetre.statusBar()->currentMessage().toStdString() << '\n';
        fenetre.actionReinitialiser()->trigger();
        std::cout << fenetre.statusBar()->currentMessage().toStdString() << '\n';
        fenetre.actionNegatif()->trigger();
    }
    std::cout << "menus : " << fenetre.menuBar()->actions().size() << '\n';
    return atelier::executer(app, fenetre);
}
```

Sortie :

```
320 x 240, négatif : non
320 x 240, négatif : oui
320 x 240, négatif : non
menus : 2
```

Une seule fonction, `actualiser`, calcule l'affichage à partir de l'**état** (l'image d'origine et l'action cochée ou non). Toutes les actions se contentent de modifier l'état : « Réinitialiser » décoche l'action, ce qui émet `toggled`, qui appelle `actualiser`. On ne garde jamais l'image modifiée : repartir de l'originale évite d'accumuler les erreurs. C'est l'organisation à suivre dans l'application du chapitre 31.

</details>

---

⬅️ [Chapitre 29](29-bases-de-donnees-sqlite.md) · ➡️ [Chapitre 31 — Une application complète : interface, images et base de données](31-application-complete.md)
