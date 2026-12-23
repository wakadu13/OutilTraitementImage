# Chapitre 31 : Une application complète : interface, images et base de données

> **Objectif du chapitre** : assembler les chapitres 29 et 30 et les TD de traitement d'images en une vraie application : une architecture en couches, l'accès à une base depuis Qt (`QSqlDatabase`, `QSqlQuery`), l'affichage d'une table avec l'architecture modèle/vue (`QSqlTableModel`, `QTableView`), et un atelier qui applique un traitement à l'image choisie et enregistre ce qu'il a fait.

> Les programmes de ce chapitre commencent par `//@ bibliotheque qt` (le module Qt SQL est compris), ou `//@ bibliotheque qt opencv` quand ils traitent des images.

---

## 31.1 Trois couches qui ne se mélangent pas

Une application qui dure sépare trois responsabilités :

| Couche | Contenu | Dépend de |
|---|---|---|
| **Traitements** | les fonctions des TD : `cv::Mat` en entrée, `cv::Mat` en sortie | OpenCV seulement |
| **Données** | le catalogue d'images et le journal des traitements : un dépôt (chapitre 29) | la base seulement |
| **Interface** | fenêtres, widgets, signaux et slots (chapitre 30) | les deux autres |

Les flèches ne vont que dans un sens : l'interface appelle les traitements et le dépôt, jamais l'inverse. Tu y gagnes trois choses : chaque couche se **teste** seule (un traitement sans fenêtre, une requête sans image), se **remplace** seule (changer de base, refaire l'interface), et se **lit** seule.

Le test à te poser devant chaque ligne de code : *« est-ce que je pourrais la garder telle quelle si mon application était un programme en ligne de commande ? »* Si oui, elle n'a rien à faire dans une classe de widget.

---

## 31.2 La base de données vue par Qt

Tu peux tout à fait utiliser `bdd.hpp` du chapitre 29 dans une application Qt. Mais Qt a son propre module, **Qt SQL**, avec deux avantages : le même code fonctionne avec SQLite, PostgreSQL ou MySQL (on change seulement le nom du pilote), et ses **modèles** alimentent directement les tableaux de l'interface (31.3).

| Chapitre 29 (`bdd.hpp`) | Qt SQL |
|---|---|
| `bdd::Base base{"catalogue.db"};` | `QSqlDatabase::addDatabase("QSQLITE")`, `setDatabaseName`, `open()` |
| `bdd::Requete r{base, sql};` | `QSqlQuery r{}; r.prepare(sql);` |
| `r.lier(1, valeur)` | `r.addBindValue(valeur)` ou `r.bindValue(":nom", valeur)` |
| `r.executer()` / `r.suivante()` | `r.exec()` / `r.next()` |
| `r.texte(0)`, `r.entier(1)` | `r.value(0).toString()`, `r.value(1).toInt()` |
| exception `bdd::Erreur` | valeur de retour `false`, détail dans `r.lastError().text()` |

Deux différences de style : Qt **n'utilise pas les exceptions** (chaque appel renvoie un booléen, à tester), et la connexion ouverte par `addDatabase` devient la **connexion par défaut** du programme : un `QSqlQuery` créé sans argument l'utilise.

```cpp
//@ bibliotheque qt
#include <QCoreApplication>
#include <QSqlDatabase>
#include <QSqlError>
#include <QSqlQuery>

#include <iostream>

int main(int argc, char* argv[])
{
    QCoreApplication app{argc, argv};   // pas de fenêtre ici : QCoreApplication suffit

    QSqlDatabase base{QSqlDatabase::addDatabase("QSQLITE")};
    base.setDatabaseName(":memory:");
    if (!base.open())
    {
        std::cerr << "Ouverture impossible : " << base.lastError().text().toStdString() << '\n';
        return 1;
    }

    QSqlQuery requete{};
    requete.exec("CREATE TABLE images (id INTEGER PRIMARY KEY, nom TEXT NOT NULL UNIQUE,"
                 " largeur INTEGER NOT NULL, hauteur INTEGER NOT NULL)");

    // Requête préparée : les ? sont remplis dans l'ordre par addBindValue.
    requete.prepare("INSERT INTO images (nom, largeur, hauteur) VALUES (?, ?, ?)");
    requete.addBindValue("einstein.png");
    requete.addBindValue(347);
    requete.addBindValue(347);
    requete.exec();
    std::cout << "Identifiant créé : " << requete.lastInsertId().toInt() << '\n';

    requete.addBindValue("einstein.png");   // même nom : la contrainte UNIQUE refuse
    requete.addBindValue(10);
    requete.addBindValue(10);
    if (!requete.exec())
        std::cout << "Refusé : " << requete.lastError().text().toStdString() << '\n';

    requete.exec("SELECT nom, largeur * hauteur FROM images");
    while (requete.next())
        std::cout << requete.value(0).toString().toStdString() << " : " << requete.value(1).toInt() << " pixels\n";
    return 0;
}
```

`value()` renvoie un **`QVariant`** : une boîte qui peut contenir un entier, un réel, une chaîne… et qu'on convertit avec `toInt()`, `toDouble()`, `toString()`. `isNull()` teste le `NULL` SQL.

Les règles du chapitre 29 restent vraies : paramètres liés pour toute valeur extérieure, transactions pour les écritures groupées (`base.transaction()`, `base.commit()`, `base.rollback()`), et tout le SQL regroupé dans un dépôt.

---

## 31.3 Modèle et vue : afficher une table

Au chapitre 30, `QListWidget` stockait ses propres éléments. Pour des données qui vivent dans une base, Qt sépare :

- le **modèle** : il sait lire (et écrire) les données. `QSqlTableModel` représente une table entière, `QSqlQueryModel` le résultat d'un `SELECT` quelconque (en lecture seule) ;
- la **vue** : elle affiche un modèle. `QTableView`, `QListView`, `QTreeView`.

La vue ne copie rien : elle demande au modèle ce qu'elle doit afficher, cellule par cellule. Plusieurs vues peuvent montrer le même modèle, et toutes se mettent à jour quand il change.

```cpp
//@ bibliotheque qt
#include "atelier_qt.hpp"

#include <QApplication>
#include <QHeaderView>
#include <QSqlDatabase>
#include <QSqlQuery>
#include <QSqlTableModel>
#include <QTableView>

#include <iostream>

int main(int argc, char* argv[])
{
    QApplication app{argc, argv};

    QSqlDatabase base{QSqlDatabase::addDatabase("QSQLITE")};
    base.setDatabaseName(":memory:");
    base.open();
    QSqlQuery requete{};
    requete.exec("CREATE TABLE images (id INTEGER PRIMARY KEY, nom TEXT, largeur INTEGER, hauteur INTEGER)");
    requete.exec("INSERT INTO images (nom, largeur, hauteur) VALUES ('einstein.png', 347, 347),"
                 " ('fourgon.png', 430, 407), ('court.png', 1181, 885), ('sunset.jpg', 284, 177)");

    QTableView vue{};

    auto* modele{new QSqlTableModel{&vue}};
    modele->setTable("images");
    modele->setSort(2, Qt::DescendingOrder);   // colonne 2 : la largeur
    modele->setHeaderData(1, Qt::Horizontal, "Nom");
    modele->setHeaderData(2, Qt::Horizontal, "Largeur");
    modele->setHeaderData(3, Qt::Horizontal, "Hauteur");
    modele->select();   // exécute le SELECT

    vue.setModel(modele);
    vue.hideColumn(0);   // l'identifiant n'intéresse pas l'utilisateur
    vue.setSelectionBehavior(QAbstractItemView::SelectRows);
    vue.horizontalHeader()->setStretchLastSection(true);
    vue.resize(420, 190);

    std::cout << modele->rowCount() << " lignes, première : "
              << modele->index(0, 1).data().toString().toStdString() << '\n';
    return atelier::executer(app, vue);
}
```

Pas une boucle, pas une copie : quatre lignes de configuration, et la table est à l'écran. Mieux, elle est **modifiable** : avec `//@ fenetre`, double-clique sur une cellule, change la valeur, valide : le modèle écrit dans la base.

À connaître sur `QSqlTableModel` :

| Fonction | Rôle |
|---|---|
| `setFilter("largeur > 400")` | la clause `WHERE` (sans le mot `WHERE`) ; attention, c'est du texte SQL : jamais de saisie utilisateur dedans |
| `setSort(colonne, ordre)` | la clause `ORDER BY` |
| `select()` | relit la table (à rappeler après une modification faite ailleurs) |
| `record(ligne).value("nom")` | une valeur par nom de colonne |
| `setEditStrategy(QSqlTableModel::OnManualSubmit)` | les modifications attendent `submitAll()` (ou `revertAll()` pour annuler) |
| `insertRecord`, `removeRow` | ajouter, supprimer une ligne |

Pour filtrer d'après ce que tape l'utilisateur, on intercale un **`QSortFilterProxyModel`** entre le modèle et la vue : il filtre et trie en mémoire, sans SQL, donc sans risque d'injection (exercice 31.3).

---

## 31.4 L'atelier : catalogue, traitement, journal

Voici l'application en modèle réduit, dans une seule cellule pour pouvoir l'exécuter. Elle a tout d'une grande :

- à gauche, le **catalogue** (table `images`) dans un `QTableView` ;
- au centre, l'image choisie, après **seuillage** ;
- à droite, le réglage du seuil et le bouton **Enregistrer**, qui ajoute une ligne à la table `traitements` ;
- en bas à droite, le **journal** des traitements de l'image choisie (un `QSqlQueryModel` sur une jointure).

Repère les trois couches : l'espace de noms `traitements` (OpenCV pur), l'espace de noms `depot` (tout le SQL), la classe `Atelier` (l'interface, qui ne contient ni algorithme ni SQL).

Pour rester autonome, le catalogue contient des images de test fabriquées par le programme ; dans ton outil, la colonne `nom` serait un chemin de fichier lu par `cv::imread`.

```cpp
//@ bibliotheque qt opencv
#include "atelier_qt.hpp"
#include "image_qt.hpp"

#include <QApplication>
#include <QHBoxLayout>
#include <QHeaderView>
#include <QLabel>
#include <QPushButton>
#include <QSlider>
#include <QSqlDatabase>
#include <QSqlQuery>
#include <QSqlQueryModel>
#include <QSqlRecord>
#include <QSqlTableModel>
#include <QTableView>
#include <QVBoxLayout>

#include <iostream>
#include <utility>

// ---------- Couche 1 : les traitements (aucune trace de Qt ni de SQL) ----------
namespace traitements
{
cv::Mat seuiller(const cv::Mat& gris, int seuil)
{
    cv::Mat binaire;
    cv::threshold(gris, binaire, seuil, 255, cv::THRESH_BINARY);
    return binaire;
}
}   // namespace traitements

// ---------- Couche 2 : les données (tout le SQL est ici) ----------
namespace depot
{
bool ouvrir(const QString& fichier)
{
    QSqlDatabase base{QSqlDatabase::addDatabase("QSQLITE")};
    base.setDatabaseName(fichier);
    if (!base.open())
        return false;
    QSqlQuery requete{};
    requete.exec("PRAGMA foreign_keys = ON");
    requete.exec("CREATE TABLE IF NOT EXISTS images (id INTEGER PRIMARY KEY, nom TEXT NOT NULL UNIQUE,"
                 " largeur INTEGER NOT NULL, hauteur INTEGER NOT NULL)");
    requete.exec("CREATE TABLE IF NOT EXISTS traitements (id INTEGER PRIMARY KEY,"
                 " image_id INTEGER NOT NULL REFERENCES images (id) ON DELETE CASCADE,"
                 " nom TEXT NOT NULL, parametre REAL)");
    return true;
}

void ajouterImage(const QString& nom, int largeur, int hauteur)
{
    QSqlQuery requete{};
    requete.prepare("INSERT OR IGNORE INTO images (nom, largeur, hauteur) VALUES (?, ?, ?)");
    requete.addBindValue(nom);
    requete.addBindValue(largeur);
    requete.addBindValue(hauteur);
    requete.exec();
}

bool noterTraitement(int imageId, const QString& nom, double parametre)
{
    QSqlQuery requete{};
    requete.prepare("INSERT INTO traitements (image_id, nom, parametre) VALUES (?, ?, ?)");
    requete.addBindValue(imageId);
    requete.addBindValue(nom);
    requete.addBindValue(parametre);
    return requete.exec();
}

// Le journal d'une image, prêt à être donné à un QSqlQueryModel.
QSqlQuery journal(int imageId)
{
    QSqlQuery requete{};
    requete.prepare("SELECT nom AS Traitement, parametre AS Valeur FROM traitements WHERE image_id = ? ORDER BY id");
    requete.addBindValue(imageId);
    requete.exec();
    return requete;
}
}   // namespace depot

// ---------- Couche 3 : l'interface ----------
class Atelier : public QWidget
{
public:
    Atelier()
    {
        setWindowTitle("Atelier d'images");

        m_catalogue = new QSqlTableModel{this};
        m_catalogue->setTable("images");
        m_catalogue->setHeaderData(1, Qt::Horizontal, "Image");
        m_catalogue->setHeaderData(2, Qt::Horizontal, "Largeur");
        m_catalogue->setHeaderData(3, Qt::Horizontal, "Hauteur");
        m_catalogue->select();

        m_table = new QTableView{};
        m_table->setModel(m_catalogue);
        m_table->hideColumn(0);
        m_table->setSelectionBehavior(QAbstractItemView::SelectRows);
        m_table->setSelectionMode(QAbstractItemView::SingleSelection);
        m_table->setEditTriggers(QAbstractItemView::NoEditTriggers);
        m_table->horizontalHeader()->setStretchLastSection(true);
        m_table->setFixedWidth(340);

        m_vue = new QLabel{"Choisis une image"};
        m_vue->setAlignment(Qt::AlignCenter);
        m_vue->setMinimumSize(330, 250);

        m_texteSeuil = new QLabel{};
        m_seuil = new QSlider{Qt::Horizontal};
        m_seuil->setRange(0, 255);
        m_seuil->setValue(128);
        m_enregistrer = new QPushButton{"Enregistrer le traitement"};
        m_enregistrer->setEnabled(false);   // rien à enregistrer tant qu'aucune image n'est choisie

        m_journal = new QSqlQueryModel{this};
        auto* vueJournal{new QTableView{}};
        vueJournal->setModel(m_journal);
        vueJournal->horizontalHeader()->setStretchLastSection(true);
        vueJournal->setFixedWidth(230);

        auto* reglages{new QVBoxLayout{}};
        reglages->addWidget(m_texteSeuil);
        reglages->addWidget(m_seuil);
        reglages->addWidget(m_enregistrer);
        reglages->addWidget(new QLabel{"Journal de l'image :"});
        reglages->addWidget(vueJournal);

        auto* disposition{new QHBoxLayout{this}};
        disposition->addWidget(m_table);
        disposition->addWidget(m_vue, 1);   // 1 : c'est l'image qui prend la place libre
        disposition->addLayout(reglages);

        connect(m_table->selectionModel(), &QItemSelectionModel::currentRowChanged, this,
                [this](const QModelIndex& courant) { choisir(courant.row()); });
        connect(m_seuil, &QSlider::valueChanged, this, [this]() { actualiser(); });
        connect(m_enregistrer, &QPushButton::clicked, this, [this]() { enregistrer(); });
        actualiser();
    }

    // Pour piloter l'interface depuis le main, comme le ferait l'utilisateur.
    void choisirLigne(int ligne) { m_table->selectRow(ligne); }
    void reglerSeuil(int seuil) { m_seuil->setValue(seuil); }
    void cliquerEnregistrer() { m_enregistrer->click(); }
    int lignesDuJournal() const { return m_journal->rowCount(); }

private:
    void choisir(int ligne)
    {
        if (ligne < 0)
            return;
        const QSqlRecord fiche{m_catalogue->record(ligne)};
        m_imageId = fiche.value("id").toInt();
        m_source = images::imageDeTest(fiche.value("largeur").toInt(), fiche.value("hauteur").toInt());
        m_enregistrer->setEnabled(true);
        actualiser();
    }

    // Une seule fonction recalcule tout l'affichage à partir de l'état.
    void actualiser()
    {
        m_texteSeuil->setText(QString{"Seuil : %1"}.arg(m_seuil->value()));
        if (m_source.empty())
            return;
        m_vue->setPixmap(images::versPixmap(traitements::seuiller(m_source, m_seuil->value())));
        m_journal->setQuery(depot::journal(m_imageId));
    }

    void enregistrer()
    {
        if (depot::noterTraitement(m_imageId, "seuil", m_seuil->value()))
            actualiser();   // le journal relit la base
    }

    QSqlTableModel* m_catalogue{nullptr};
    QSqlQueryModel* m_journal{nullptr};
    QTableView* m_table{nullptr};
    QLabel* m_vue{nullptr};
    QLabel* m_texteSeuil{nullptr};
    QSlider* m_seuil{nullptr};
    QPushButton* m_enregistrer{nullptr};
    cv::Mat m_source{};
    int m_imageId{0};
};

int main(int argc, char* argv[])
{
    QApplication app{argc, argv};
    if (!depot::ouvrir(":memory:"))   // dans ton outil : un fichier, par exemple "catalogue.db"
        return 1;
    depot::ajouterImage("paysage (test)", 320, 240);
    depot::ajouterImage("portrait (test)", 200, 260);
    depot::ajouterImage("vignette (test)", 160, 120);

    Atelier fenetre{};
    fenetre.choisirLigne(1);
    fenetre.reglerSeuil(90);
    fenetre.cliquerEnregistrer();
    fenetre.reglerSeuil(170);
    fenetre.cliquerEnregistrer();
    std::cout << "Journal du portrait : " << fenetre.lignesDuJournal() << " lignes\n";

    return atelier::executer(app, fenetre);
}
```

Essaie avec `//@ fenetre` : clique sur les images du catalogue, déplace le curseur, enregistre. Remplace ensuite `":memory:"` par `"catalogue.db"` : le journal survit d'un lancement à l'autre (le fichier est dans `fichiers_crees/`).

Ce qu'il faut remarquer :

- **L'état est petit et explicite** : l'image source, son identifiant, la position du curseur. `actualiser()` reconstruit l'affichage à partir de lui ; aucun slot ne modifie directement l'image affichée.
- **L'interface se pilote par programme** (`choisirLigne`, `reglerSeuil`, `cliquerEnregistrer`) : c'est ce qui permet de la tester automatiquement, comme le fait le `main`.
- Ajouter un traitement (gamma, Sobel, médian) revient à ajouter une fonction dans `traitements`, un choix dans une liste déroulante, et son nom dans `noterTraitement`. Rien d'autre ne bouge.

---

## 31.5 Pour aller plus loin

| Sujet | Piste |
|---|---|
| Traitements longs | `QtConcurrent::run` + `QFutureWatcher` : le calcul dans un autre fil, le résultat par un signal ; une `QProgressBar` pour patienter |
| Annuler / rétablir | `QUndoStack` et une classe `QUndoCommand` par traitement |
| Images dans la base | stocke le **chemin** du fichier, pas l'image ; à la rigueur une vignette en `BLOB` (`QByteArray`) |
| Réglages de l'utilisateur | `QSettings` (dernier dossier ouvert, taille de la fenêtre) |
| Zoom et déplacement dans l'image | `QGraphicsView` et `QGraphicsPixmapItem`, ou un widget dessiné avec `QPainter` |
| Traductions | `tr("texte")` dans les classes `Q_OBJECT`, et l'outil Qt Linguist |
| Tests | Qt Test (`QTest::mouseClick`, `QSignalSpy`) pour l'interface ; des tests ordinaires (chapitre 9) pour les traitements et le dépôt |
| Distribution | `windeployqt` sous Windows, un paquet ou une AppImage sous Linux |

Le `CMakeLists.txt` de la section 30.11 n'a besoin que d'un module de plus :

```cmake
find_package(Qt6 REQUIRED COMPONENTS Widgets Sql)
target_link_libraries(outil_images PRIVATE Qt6::Widgets Qt6::Sql ${OpenCV_LIBS})
```

---

## Résumé du chapitre 31

- Sépare **traitements** (OpenCV), **données** (dépôt) et **interface** (Qt) ; seule l'interface connaît les deux autres.
- **Qt SQL** : `QSqlDatabase::addDatabase("QSQLITE")` ouvre la connexion par défaut ; `QSqlQuery` prépare (`prepare`), lie (`addBindValue`), exécute (`exec`) et parcourt (`next`, `value`). Les erreurs passent par des valeurs de retour et `lastError()`.
- **Modèle/vue** : un `QSqlTableModel` (table modifiable) ou un `QSqlQueryModel` (résultat d'un `SELECT`) alimente un `QTableView` sans copie des données ; `select()` ou `setQuery` rafraîchit.
- Un `QSortFilterProxyModel` filtre et trie ce que voit l'utilisateur, sans SQL.
- Dans une classe d'interface, garde un **état minimal** et une fonction `actualiser()` qui en déduit tout l'affichage ; les slots ne font que modifier l'état.
- Une interface pilotable par programme est une interface testable.

---

## Exercices

### Exercice 31.1 — Questions de cours

1. Dans l'atelier de la section 31.4, dans quelle couche ajouterais-tu : une fonction de flou gaussien ? la requête qui compte les traitements par image ? une case à cocher « Inverser » ?
2. Quel est l'intérêt de Qt SQL par rapport à l'API de SQLite utilisée au chapitre 29 ? Et son inconvénient pour la gestion des erreurs ?
3. Quelle est la différence entre `QSqlTableModel` et `QSqlQueryModel` ?
4. Pourquoi ne faut-il pas écrire `modele->setFilter("nom LIKE '%" + saisie + "%'")` ? Que fait-on à la place ?
5. Pourquoi la classe `Atelier` a-t-elle une fonction `actualiser()` unique plutôt que du code d'affichage dans chaque slot ?

<details>
<summary>Voir la correction</summary>

1. Le flou gaussien dans la couche **traitements** (`cv::Mat` → `cv::Mat`, sans Qt). La requête dans la couche **données** (le dépôt). La case à cocher dans l'**interface** ; son slot modifie l'état puis appelle `actualiser()`, et l'inversion elle-même est une fonction de la couche traitements.
2. Le même code fonctionne avec plusieurs SGBD, et les modèles Qt SQL se branchent directement sur les vues de l'interface. En contrepartie, Qt SQL n'utilise pas d'exceptions : il faut tester la valeur de retour de chaque `exec()` et lire `lastError()`, sinon une erreur passe inaperçue.
3. `QSqlTableModel` représente une table entière : on peut la filtrer, la trier, et surtout la **modifier** (édition dans la vue, ajout et suppression de lignes). `QSqlQueryModel` présente le résultat d'une requête `SELECT` quelconque (une jointure, par exemple), en lecture seule.
4. Le filtre est du texte SQL : une saisie contenant une apostrophe casse la requête ou en change le sens (injection SQL). On filtre avec un `QSortFilterProxyModel` (`setFilterFixedString`), qui compare des chaînes en mémoire, ou avec une requête préparée et un paramètre lié.
5. Parce que l'affichage ne dépend que de l'état (image, seuil, identifiant). Avec une seule fonction qui le reconstruit, tous les chemins (choisir une image, déplacer le curseur, enregistrer) donnent forcément un affichage cohérent, et ajouter un réglage ne demande pas de retoucher chaque slot.

</details>

### Exercice 31.2 — Un dépôt avec `QSqlQuery`

Écris les deux fonctions du dépôt avec **Qt SQL** :

- `ajouter(nom, largeur, hauteur)` insère une image avec une requête préparée et renvoie `true` si l'insertion a réussi (`false` pour un nom déjà présent, grâce à la contrainte `UNIQUE`) ;
- `grandes(largeurMin)` renvoie les noms des images dont la largeur vaut au moins `largeurMin`, par ordre alphabétique.

```cpp
//@ bibliotheque qt
#include <QCoreApplication>
#include <QSqlDatabase>
#include <QSqlQuery>
#include <QStringList>

#include <iostream>

bool ajouter(const QString& nom, int largeur, int hauteur)
{
    // À toi de jouer !
    (void)nom, (void)largeur, (void)hauteur;
    return false;
}

QStringList grandes(int largeurMin)
{
    QStringList noms{};
    // À toi de jouer !
    (void)largeurMin;
    return noms;
}

int main(int argc, char* argv[])
{
    QCoreApplication app{argc, argv};
    QSqlDatabase base{QSqlDatabase::addDatabase("QSQLITE")};
    base.setDatabaseName(":memory:");
    base.open();
    QSqlQuery{}.exec("CREATE TABLE images (id INTEGER PRIMARY KEY, nom TEXT NOT NULL UNIQUE,"
                     " largeur INTEGER NOT NULL, hauteur INTEGER NOT NULL)");

    std::cout << std::boolalpha;
    std::cout << "fourgon.png : " << ajouter("fourgon.png", 430, 407) << '\n';
    std::cout << "court.png : " << ajouter("court.png", 1181, 885) << '\n';
    std::cout << "einstein.png : " << ajouter("einstein.png", 347, 347) << '\n';
    std::cout << "court.png (doublon) : " << ajouter("court.png", 10, 10) << '\n';
    std::cout << "Au moins 400 : " << grandes(400).join(", ").toStdString() << '\n';
    std::cout << "Au moins 2000 : " << grandes(2000).size() << " image(s)\n";
    return 0;
}
```

<details>
<summary>Voir la correction</summary>

```cpp
//@ bibliotheque qt
#include <QCoreApplication>
#include <QSqlDatabase>
#include <QSqlQuery>
#include <QStringList>

#include <iostream>

bool ajouter(const QString& nom, int largeur, int hauteur)
{
    QSqlQuery requete{};
    requete.prepare("INSERT INTO images (nom, largeur, hauteur) VALUES (?, ?, ?)");
    requete.addBindValue(nom);
    requete.addBindValue(largeur);
    requete.addBindValue(hauteur);
    return requete.exec();
}

QStringList grandes(int largeurMin)
{
    QStringList noms{};
    QSqlQuery requete{};
    requete.prepare("SELECT nom FROM images WHERE largeur >= ? ORDER BY nom");
    requete.addBindValue(largeurMin);
    requete.exec();
    while (requete.next())
        noms << requete.value(0).toString();
    return noms;
}

int main(int argc, char* argv[])
{
    QCoreApplication app{argc, argv};
    QSqlDatabase base{QSqlDatabase::addDatabase("QSQLITE")};
    base.setDatabaseName(":memory:");
    base.open();
    QSqlQuery{}.exec("CREATE TABLE images (id INTEGER PRIMARY KEY, nom TEXT NOT NULL UNIQUE,"
                     " largeur INTEGER NOT NULL, hauteur INTEGER NOT NULL)");

    std::cout << std::boolalpha;
    std::cout << "fourgon.png : " << ajouter("fourgon.png", 430, 407) << '\n';
    std::cout << "court.png : " << ajouter("court.png", 1181, 885) << '\n';
    std::cout << "einstein.png : " << ajouter("einstein.png", 347, 347) << '\n';
    std::cout << "court.png (doublon) : " << ajouter("court.png", 10, 10) << '\n';
    std::cout << "Au moins 400 : " << grandes(400).join(", ").toStdString() << '\n';
    std::cout << "Au moins 2000 : " << grandes(2000).size() << " image(s)\n";
    return 0;
}
```

Sortie :

```
fourgon.png : true
court.png : true
einstein.png : true
court.png (doublon) : false
Au moins 400 : court.png, fourgon.png
Au moins 2000 : 0 image(s)
```

`exec()` renvoie `false` quand la base refuse l'instruction : c'est la contrainte `UNIQUE` qui détecte le doublon, pas un test écrit à la main. `QStringList` est une liste de `QString` avec quelques fonctions pratiques (`join`, `filter`, `sort`).

</details>

### Exercice 31.3 — Filtrer un tableau pendant la frappe

Au-dessus du tableau du catalogue, un champ de recherche. Chaque caractère tapé doit restreindre le tableau aux images dont le **nom** contient le texte, sans tenir compte de la casse.

Intercale un `QSortFilterProxyModel` entre le modèle et la vue : `setSourceModel`, `setFilterKeyColumn` (la colonne du nom), `setFilterCaseSensitivity`, et le slot `setFilterFixedString` à connecter au signal `textChanged` du champ. C'est le **proxy** que la vue doit afficher.

```cpp
//@ bibliotheque qt
#include "atelier_qt.hpp"

#include <QApplication>
#include <QHeaderView>
#include <QLineEdit>
#include <QSortFilterProxyModel>
#include <QSqlDatabase>
#include <QSqlQuery>
#include <QSqlTableModel>
#include <QTableView>
#include <QVBoxLayout>

#include <iostream>

int main(int argc, char* argv[])
{
    QApplication app{argc, argv};
    QSqlDatabase base{QSqlDatabase::addDatabase("QSQLITE")};
    base.setDatabaseName(":memory:");
    base.open();
    QSqlQuery requete{};
    requete.exec("CREATE TABLE images (id INTEGER PRIMARY KEY, nom TEXT, largeur INTEGER)");
    requete.exec("INSERT INTO images (nom, largeur) VALUES ('einstein.png', 347), ('Fighter.jpg', 800),"
                 " ('fighter4.jpg', 640), ('fourgon.png', 430), ('sunset.jpg', 284), ('small_sunset.jpg', 120)");

    QWidget fenetre{};
    auto* recherche{new QLineEdit{}};
    recherche->setPlaceholderText("Rechercher une image…");
    auto* vue{new QTableView{}};
    auto* disposition{new QVBoxLayout{&fenetre}};
    disposition->addWidget(recherche);
    disposition->addWidget(vue);

    auto* modele{new QSqlTableModel{&fenetre}};
    modele->setTable("images");
    modele->select();
    QAbstractItemModel* affiche{modele};   // ce que la vue affiche : à remplacer par ton proxy

    // À toi de jouer !

    vue->setModel(affiche);
    vue->hideColumn(0);
    vue->horizontalHeader()->setStretchLastSection(true);

    for (const char* saisie : {"", "fighter", "SUNSET", "x' OR '1'='1"})
    {
        recherche->setText(saisie);
        std::cout << '"' << saisie << "\" : " << affiche->rowCount() << " ligne(s)\n";
    }
    recherche->setText("sun");
    fenetre.resize(380, 220);
    return atelier::executer(app, fenetre);
}
```

<details>
<summary>Voir la correction</summary>

```cpp
//@ bibliotheque qt
#include "atelier_qt.hpp"

#include <QApplication>
#include <QHeaderView>
#include <QLineEdit>
#include <QSortFilterProxyModel>
#include <QSqlDatabase>
#include <QSqlQuery>
#include <QSqlTableModel>
#include <QTableView>
#include <QVBoxLayout>

#include <iostream>

int main(int argc, char* argv[])
{
    QApplication app{argc, argv};
    QSqlDatabase base{QSqlDatabase::addDatabase("QSQLITE")};
    base.setDatabaseName(":memory:");
    base.open();
    QSqlQuery requete{};
    requete.exec("CREATE TABLE images (id INTEGER PRIMARY KEY, nom TEXT, largeur INTEGER)");
    requete.exec("INSERT INTO images (nom, largeur) VALUES ('einstein.png', 347), ('Fighter.jpg', 800),"
                 " ('fighter4.jpg', 640), ('fourgon.png', 430), ('sunset.jpg', 284), ('small_sunset.jpg', 120)");

    QWidget fenetre{};
    auto* recherche{new QLineEdit{}};
    recherche->setPlaceholderText("Rechercher une image…");
    auto* vue{new QTableView{}};
    auto* disposition{new QVBoxLayout{&fenetre}};
    disposition->addWidget(recherche);
    disposition->addWidget(vue);

    auto* modele{new QSqlTableModel{&fenetre}};
    modele->setTable("images");
    modele->select();
    QAbstractItemModel* affiche{modele};   // ce que la vue affiche : à remplacer par ton proxy

    auto* proxy{new QSortFilterProxyModel{&fenetre}};
    proxy->setSourceModel(modele);
    proxy->setFilterKeyColumn(1);   // la colonne « nom »
    proxy->setFilterCaseSensitivity(Qt::CaseInsensitive);
    QObject::connect(recherche, &QLineEdit::textChanged, proxy, &QSortFilterProxyModel::setFilterFixedString);
    affiche = proxy;

    vue->setModel(affiche);
    vue->hideColumn(0);
    vue->horizontalHeader()->setStretchLastSection(true);

    for (const char* saisie : {"", "fighter", "SUNSET", "x' OR '1'='1"})
    {
        recherche->setText(saisie);
        std::cout << '"' << saisie << "\" : " << affiche->rowCount() << " ligne(s)\n";
    }
    recherche->setText("sun");
    fenetre.resize(380, 220);
    return atelier::executer(app, fenetre);
}
```

Sortie :

```
"" : 6 ligne(s)
"fighter" : 2 ligne(s)
"SUNSET" : 2 ligne(s)
"x' OR '1'='1" : 0 ligne(s)
```

Le proxy se place entre le modèle et la vue : `vue → proxy → modèle → base`. Il ne relance aucune requête : il masque les lignes qui ne correspondent pas. La saisie malveillante n'est qu'un texte cherché dans les noms. Le proxy sait aussi trier : `vue->setSortingEnabled(true)` rend les en-têtes de colonnes cliquables.

</details>

### Exercice 31.4 — Supprimer l'image sélectionnée

Ajoute le comportement du bouton **Supprimer** : il retire du catalogue la ligne sélectionnée dans le tableau. Détails :

- la ligne courante s'obtient par `vue->currentIndex().row()` (−1 si rien n'est sélectionné : le bouton ne fait alors rien) ;
- `modele->removeRow(ligne)` supprime la ligne dans la base, puis `modele->select()` relit la table ;
- grâce à `ON DELETE CASCADE`, les traitements de l'image disparaissent avec elle (à condition que les clés étrangères soient activées, ce que fait le programme fourni) ;
- l'étiquette du bas affiche `N image(s), M traitement(s)` et doit être mise à jour après chaque suppression.

```cpp
//@ bibliotheque qt
#include "atelier_qt.hpp"

#include <QApplication>
#include <QHeaderView>
#include <QLabel>
#include <QPushButton>
#include <QSqlDatabase>
#include <QSqlQuery>
#include <QSqlTableModel>
#include <QTableView>
#include <QVBoxLayout>

#include <iostream>

int compter(const QString& table)
{
    QSqlQuery requete{"SELECT COUNT(*) FROM " + table};   // nom de table fixé par le programme, jamais saisi
    requete.next();
    return requete.value(0).toInt();
}

int main(int argc, char* argv[])
{
    QApplication app{argc, argv};
    QSqlDatabase base{QSqlDatabase::addDatabase("QSQLITE")};
    base.setDatabaseName(":memory:");
    base.open();
    QSqlQuery requete{};
    requete.exec("PRAGMA foreign_keys = ON");
    requete.exec("CREATE TABLE images (id INTEGER PRIMARY KEY, nom TEXT NOT NULL)");
    requete.exec("CREATE TABLE traitements (id INTEGER PRIMARY KEY,"
                 " image_id INTEGER NOT NULL REFERENCES images (id) ON DELETE CASCADE, nom TEXT NOT NULL)");
    requete.exec("INSERT INTO images (id, nom) VALUES (1, 'einstein.png'), (2, 'fourgon.png'), (3, 'sunset.jpg')");
    requete.exec("INSERT INTO traitements (image_id, nom) VALUES (1, 'gamma'), (2, 'gaussien'), (2, 'sobel'), (2, 'canny')");

    QWidget fenetre{};
    auto* vue{new QTableView{}};
    auto* supprimer{new QPushButton{"Supprimer"}};
    auto* bilan{new QLabel{}};
    auto* disposition{new QVBoxLayout{&fenetre}};
    disposition->addWidget(vue);
    disposition->addWidget(supprimer);
    disposition->addWidget(bilan);

    auto* modele{new QSqlTableModel{&fenetre}};
    modele->setTable("images");
    modele->select();
    vue->setModel(modele);
    vue->setSelectionBehavior(QAbstractItemView::SelectRows);
    vue->horizontalHeader()->setStretchLastSection(true);

    // À toi de jouer !

    std::cout << bilan->text().toStdString() << '\n';
    supprimer->click();   // rien n'est sélectionné
    std::cout << bilan->text().toStdString() << '\n';
    vue->selectRow(1);    // fourgon.png
    supprimer->click();
    std::cout << bilan->text().toStdString() << '\n';

    fenetre.resize(360, 220);
    return atelier::executer(app, fenetre);
}
```

<details>
<summary>Voir la correction</summary>

```cpp
//@ bibliotheque qt
#include "atelier_qt.hpp"

#include <QApplication>
#include <QHeaderView>
#include <QLabel>
#include <QPushButton>
#include <QSqlDatabase>
#include <QSqlQuery>
#include <QSqlTableModel>
#include <QTableView>
#include <QVBoxLayout>

#include <iostream>

int compter(const QString& table)
{
    QSqlQuery requete{"SELECT COUNT(*) FROM " + table};   // nom de table fixé par le programme, jamais saisi
    requete.next();
    return requete.value(0).toInt();
}

int main(int argc, char* argv[])
{
    QApplication app{argc, argv};
    QSqlDatabase base{QSqlDatabase::addDatabase("QSQLITE")};
    base.setDatabaseName(":memory:");
    base.open();
    QSqlQuery requete{};
    requete.exec("PRAGMA foreign_keys = ON");
    requete.exec("CREATE TABLE images (id INTEGER PRIMARY KEY, nom TEXT NOT NULL)");
    requete.exec("CREATE TABLE traitements (id INTEGER PRIMARY KEY,"
                 " image_id INTEGER NOT NULL REFERENCES images (id) ON DELETE CASCADE, nom TEXT NOT NULL)");
    requete.exec("INSERT INTO images (id, nom) VALUES (1, 'einstein.png'), (2, 'fourgon.png'), (3, 'sunset.jpg')");
    requete.exec("INSERT INTO traitements (image_id, nom) VALUES (1, 'gamma'), (2, 'gaussien'), (2, 'sobel'), (2, 'canny')");

    QWidget fenetre{};
    auto* vue{new QTableView{}};
    auto* supprimer{new QPushButton{"Supprimer"}};
    auto* bilan{new QLabel{}};
    auto* disposition{new QVBoxLayout{&fenetre}};
    disposition->addWidget(vue);
    disposition->addWidget(supprimer);
    disposition->addWidget(bilan);

    auto* modele{new QSqlTableModel{&fenetre}};
    modele->setTable("images");
    modele->select();
    vue->setModel(modele);
    vue->setSelectionBehavior(QAbstractItemView::SelectRows);
    vue->horizontalHeader()->setStretchLastSection(true);

    const auto actualiser{[bilan]() {
        bilan->setText(QString{"%1 image(s), %2 traitement(s)"}.arg(compter("images")).arg(compter("traitements")));
    }};
    QObject::connect(supprimer, &QPushButton::clicked, &fenetre, [vue, modele, actualiser]() {
        const int ligne{vue->currentIndex().row()};
        if (ligne < 0)
            return;
        modele->removeRow(ligne);
        modele->select();
        actualiser();
    });
    actualiser();

    std::cout << bilan->text().toStdString() << '\n';
    supprimer->click();   // rien n'est sélectionné
    std::cout << bilan->text().toStdString() << '\n';
    vue->selectRow(1);    // fourgon.png
    supprimer->click();
    std::cout << bilan->text().toStdString() << '\n';

    fenetre.resize(360, 220);
    return atelier::executer(app, fenetre);
}
```

Sortie :

```
3 image(s), 4 traitement(s)
3 image(s), 4 traitement(s)
2 image(s), 1 traitement(s)
```

La suppression de `fourgon.png` emporte ses trois traitements : c'est la base qui garantit la cohérence, pas l'interface. Dans une vraie application, demande une confirmation avant de supprimer (`QMessageBox::question`), et désactive le bouton tant que rien n'est sélectionné, plutôt que de le laisser sans effet.

</details>

---

⬅️ [Chapitre 30](30-interfaces-graphiques-qt.md) · ➡️ [Annexe A — Bibliothèques, CMake et raylib](A-bibliotheques-cmake-raylib.md)
