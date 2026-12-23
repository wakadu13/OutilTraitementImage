# Chapitre 29 : Bases de données avec SQLite

> **Objectif du chapitre** : savoir quand une base de données remplace avantageusement des fichiers, écrire les requêtes SQL courantes, utiliser SQLite depuis un programme C++ (ouverture, requêtes préparées, lecture des résultats, transactions, jointures), et ranger tout l'accès aux données dans une classe « dépôt ». Le fil rouge : le **catalogue d'images** de ton outil de traitement d'images.

> Dans ce chapitre, chaque programme commence par la ligne `//@ bibliotheque sqlite` : elle demande au notebook de compiler avec SQLite (dans un vrai projet, c'est CMake qui s'en charge, voir 29.10).

---

## 29.1 Pourquoi une base de données ?

Au chapitre 28, tu as sauvegardé des données dans des fichiers texte ou binaires. C'est parfait pour une sauvegarde de partie ou un fichier de configuration. Ça devient pénible dès que :

- les données sont **nombreuses** (retrouver une ligne oblige à relire tout le fichier) ;
- elles sont **liées entre elles** (une image a plusieurs traitements, un traitement appartient à une image) ;
- on veut les **interroger** de mille façons (« les images de plus de 400 pixels de large, triées par date ») ;
- une écriture interrompue (plantage, coupure de courant) ne doit **jamais** laisser le fichier à moitié écrit.

Une **base de données relationnelle** range les données dans des **tables** (des tableaux : une ligne par enregistrement, une colonne par propriété) et se pilote avec un langage dédié, le **SQL**. Le logiciel qui gère la base s'appelle un **SGBD** (système de gestion de base de données).

| | SQLite | PostgreSQL, MySQL, SQL Server… |
|---|---|---|
| Forme | une **bibliothèque** liée à ton programme | un **serveur** à installer et à administrer |
| Stockage | **un seul fichier** (`catalogue.db`) | des dossiers gérés par le serveur |
| Accès | un programme à la fois en écriture | des centaines de clients en même temps, par le réseau |
| Idéal pour | applications de bureau, mobiles, embarqué, outils | sites web, systèmes d'information |

SQLite est le SGBD le plus déployé au monde (navigateurs, téléphones, avions…). Pour une application de bureau comme la tienne, c'est le bon choix : rien à installer, et le SQL appris ici resservira tel quel avec un SGBD serveur.

> **Si tu viens de Python** : c'est le même SQLite que le module `sqlite3` de Python. Un fichier créé par ton programme C++ s'ouvre en Python, et inversement.

---

## 29.2 Le SQL en dix minutes

Le SQL est **déclaratif** : tu décris *ce que* tu veux, pas *comment* le trouver.

### Créer une table

```sql
CREATE TABLE images (
    id      INTEGER PRIMARY KEY,      -- identifiant unique, attribué automatiquement
    nom     TEXT    NOT NULL UNIQUE,  -- obligatoire, sans doublon
    largeur INTEGER NOT NULL CHECK (largeur > 0),
    hauteur INTEGER NOT NULL CHECK (hauteur > 0),
    auteur  TEXT                      -- facultatif : peut valoir NULL
);
```

- Les types de SQLite : `INTEGER`, `REAL`, `TEXT`, `BLOB` (octets bruts) et la valeur spéciale `NULL` (« pas de valeur »).
- La **clé primaire** (`PRIMARY KEY`) identifie chaque ligne. Avec `INTEGER PRIMARY KEY`, SQLite la remplit tout seul (1, 2, 3…).
- Les **contraintes** (`NOT NULL`, `UNIQUE`, `CHECK`) font refuser par la base les données invalides : c'est une assurance contre les bugs du programme.

### Les quatre opérations (« CRUD »)

```sql
INSERT INTO images (nom, largeur, hauteur) VALUES ('einstein.png', 347, 347);   -- Create
SELECT nom, largeur FROM images WHERE largeur >= 400 ORDER BY nom;              -- Read
UPDATE images SET auteur = 'Arthur Sasse' WHERE nom = 'einstein.png';           -- Update
DELETE FROM images WHERE id = 3;                                                -- Delete
```

Attention : un `UPDATE` ou un `DELETE` **sans** `WHERE` s'applique à toutes les lignes.

### Interroger

| Clause | Rôle | Exemple |
|---|---|---|
| `WHERE` | filtrer les lignes | `WHERE largeur > 400 AND auteur IS NOT NULL` |
| `LIKE` | motif de texte (`%` = n'importe quoi) | `WHERE nom LIKE '%.png'` |
| `ORDER BY` | trier | `ORDER BY largeur * hauteur DESC` |
| `LIMIT` | garder les premières lignes | `LIMIT 10` |
| `COUNT`, `SUM`, `AVG`, `MIN`, `MAX` | agréger | `SELECT COUNT(*), AVG(largeur) FROM images` |
| `GROUP BY` | agréger par groupe | `SELECT auteur, COUNT(*) FROM images GROUP BY auteur` |

`NULL` ne se compare pas avec `=` : on écrit `IS NULL` ou `IS NOT NULL`.

> **Bon à savoir** : les mots-clés SQL ne sont pas sensibles à la casse. L'usage est de les écrire en majuscules pour les distinguer des noms de tables et de colonnes.

---

## 29.3 Premier programme : l'API C de SQLite

SQLite est écrite en C. Son API est donc faite de fonctions `sqlite3_...` et de pointeurs. Voyons-la brute une fois, pour comprendre ; on l'habillera ensuite en C++.

```cpp
//@ bibliotheque sqlite
#include <sqlite3.h>

#include <iostream>

int main()
{
    sqlite3* base{nullptr};
    // ":memory:" crée une base temporaire en mémoire vive. Un nom de fichier crée (ou ouvre) ce fichier.
    if (sqlite3_open(":memory:", &base) != SQLITE_OK)
    {
        std::cerr << "Ouverture impossible : " << sqlite3_errmsg(base) << '\n';
        sqlite3_close(base);
        return 1;
    }

    const char* sql{
        "CREATE TABLE images (id INTEGER PRIMARY KEY, nom TEXT NOT NULL, largeur INTEGER, hauteur INTEGER);"
        "INSERT INTO images (nom, largeur, hauteur) VALUES ('einstein.png', 347, 347);"
        "INSERT INTO images (nom, largeur, hauteur) VALUES ('fourgon.png', 430, 407);"};

    char* message{nullptr};
    if (sqlite3_exec(base, sql, nullptr, nullptr, &message) != SQLITE_OK)
    {
        std::cerr << "Erreur SQL : " << message << '\n';
        sqlite3_free(message);   // ce message a été alloué par SQLite : c'est à nous de le libérer
    }

    std::cout << "SQLite " << sqlite3_libversion() << '\n';
    std::cout << "Dernier identifiant attribué : " << sqlite3_last_insert_rowid(base) << '\n';

    sqlite3_close(base);
    return 0;
}
```

Trois choses à retenir :

1. `sqlite3*` est un **pointeur opaque** vers la connexion : on ne regarde jamais dedans, on le passe aux fonctions.
2. Chaque fonction renvoie un **code** (`SQLITE_OK` si tout va bien) : c'est la gestion d'erreurs à la C, du chapitre 9.
3. Tout ce qui est ouvert doit être fermé (`sqlite3_close`), tout ce qui est alloué doit être libéré (`sqlite3_free`).

Les points 2 et 3 sont exactement ce que le C++ sait automatiser : les **exceptions** (chapitre 27) et le **RAII** (chapitres 15 et 22).

Essaie : remplace `images` par `image` dans le deuxième `INSERT` et relance. La base te dit précisément ce qui ne va pas.

---

## 29.4 Requêtes préparées

`sqlite3_exec` convient aux instructions fixes et sans résultat. Pour tout le reste, on utilise une **requête préparée**, en quatre temps :

| Étape | Fonction | Rôle |
|---|---|---|
| préparer | `sqlite3_prepare_v2` | compile le SQL une fois ; les `?` marquent les paramètres |
| lier | `sqlite3_bind_int`, `_double`, `_text`… | donne une valeur à chaque `?` (numérotés **à partir de 1**) |
| avancer | `sqlite3_step` | renvoie `SQLITE_ROW` tant qu'il y a une ligne, puis `SQLITE_DONE` |
| lire | `sqlite3_column_int`, `_double`, `_text`… | lit une colonne de la ligne courante (numérotées **à partir de 0**) |

Et pour finir, `sqlite3_finalize` libère la requête.

```cpp
//@ bibliotheque sqlite
#include <sqlite3.h>

#include <iostream>

int main()
{
    sqlite3* base{nullptr};
    sqlite3_open(":memory:", &base);
    sqlite3_exec(base,
                 "CREATE TABLE images (id INTEGER PRIMARY KEY, nom TEXT, largeur INTEGER, hauteur INTEGER);"
                 "INSERT INTO images (nom, largeur, hauteur) VALUES ('einstein.png', 347, 347),"
                 "('fourgon.png', 430, 407), ('court.png', 1181, 885), ('sunset.jpg', 284, 177);",
                 nullptr, nullptr, nullptr);

    sqlite3_stmt* requete{nullptr};
    sqlite3_prepare_v2(base, "SELECT nom, largeur * hauteur FROM images WHERE largeur >= ? ORDER BY nom;",
                       -1, &requete, nullptr);
    sqlite3_bind_int(requete, 1, 300);   // le premier ? vaut 300

    while (sqlite3_step(requete) == SQLITE_ROW)
    {
        const char* nom{reinterpret_cast<const char*>(sqlite3_column_text(requete, 0))};
        std::cout << nom << " : " << sqlite3_column_int(requete, 1) << " pixels\n";
    }

    sqlite3_finalize(requete);
    sqlite3_close(base);
    return 0;
}
```

(Pour rester lisible, cet exemple ne teste pas les codes de retour. Un vrai programme doit le faire : c'est le rôle de l'enveloppe de la section suivante.)

### Ne jamais coller une valeur dans le texte SQL

Il est tentant de fabriquer la requête par concaténation : `"... WHERE nom = '" + saisie + "'"`. C'est **la** faille de sécurité la plus célèbre du web, l'**injection SQL** : si l'utilisateur tape `x' OR '1'='1`, la requête devient `WHERE nom = 'x' OR '1'='1'`, vraie pour toutes les lignes. Avec `'; DROP TABLE images; --`, c'est pire.

Avec un paramètre `?`, la valeur ne fait jamais partie du texte SQL : elle ne peut pas en changer le sens. Règle sans exception : **toute valeur qui vient de l'extérieur passe par un paramètre lié**. La section suivante le montre en action.

---

## 29.5 Une enveloppe C++ : `bdd.hpp`

Écrire `sqlite3_finalize` et tester chaque code de retour à la main, c'est l'assurance d'en oublier. On range donc l'API C dans trois petites classes :

- `bdd::Base` : la connexion. Ouverte par le constructeur, fermée par le destructeur.
- `bdd::Requete` : une requête préparée. Finalisée par le destructeur.
- `bdd::Transaction` : voir 29.7.

Toute erreur devient une exception `bdd::Erreur`. Les objets ne sont pas copiables (que voudrait dire « copier une connexion » ?) : constructeur de copie et affectation sont supprimés (`= delete`, chapitre 15).

Lis ce fichier en entier : il ne contient que des notions que tu connais.

📄 **`bdd.hpp`** (fourni : il est rangé à côté des notebooks, les programmes suivants l'incluent)

```cpp
// bdd.hpp : une fine couche C++ (RAII et exceptions) au-dessus de l'API C de SQLite.
#pragma once

#include <sqlite3.h>

#include <cstdint>
#include <stdexcept>
#include <string>
#include <string_view>

namespace bdd
{
// Toute erreur signalée par SQLite devient une exception de ce type.
class Erreur : public std::runtime_error
{
public:
    using std::runtime_error::runtime_error;
};

// Une connexion à une base (un fichier, ou ":memory:"). Fermée automatiquement.
class Base
{
public:
    explicit Base(const std::string& chemin)
    {
        if (sqlite3_open(chemin.c_str(), &m_db) != SQLITE_OK)
        {
            const std::string message{sqlite3_errmsg(m_db)};
            sqlite3_close(m_db);
            throw Erreur{"Ouverture de " + chemin + " : " + message};
        }
        executer("PRAGMA foreign_keys = ON;");   // fait respecter les clés étrangères (29.8)
    }
    ~Base() { sqlite3_close(m_db); }
    Base(const Base&) = delete;
    Base& operator=(const Base&) = delete;

    // Exécute une ou plusieurs instructions sans paramètre ni résultat (CREATE TABLE, BEGIN...).
    void executer(const std::string& sql)
    {
        char* message{nullptr};
        if (sqlite3_exec(m_db, sql.c_str(), nullptr, nullptr, &message) != SQLITE_OK)
        {
            const std::string texte{message ? message : "erreur inconnue"};
            sqlite3_free(message);
            throw Erreur{texte};
        }
    }

    std::int64_t dernierId() const { return sqlite3_last_insert_rowid(m_db); }   // après un INSERT
    int lignesModifiees() const { return sqlite3_changes(m_db); }                // après UPDATE ou DELETE
    sqlite3* brut() const { return m_db; }                                       // pour le reste de l'API C

private:
    sqlite3* m_db{nullptr};
};

// Une requête préparée : lier les paramètres (?), puis avancer ligne par ligne.
class Requete
{
public:
    Requete(Base& base, const std::string& sql) : m_db{base.brut()}
    {
        if (sqlite3_prepare_v2(m_db, sql.c_str(), -1, &m_requete, nullptr) != SQLITE_OK)
            throw Erreur{std::string{sqlite3_errmsg(m_db)} + " dans : " + sql};
    }
    ~Requete() { sqlite3_finalize(m_requete); }
    Requete(const Requete&) = delete;
    Requete& operator=(const Requete&) = delete;

    // Paramètres, numérotés à partir de 1. Chaque fonction renvoie *this : les appels s'enchaînent.
    Requete& lier(int position, int valeur) { return verifier(sqlite3_bind_int(m_requete, position, valeur)); }
    Requete& lier(int position, std::int64_t valeur) { return verifier(sqlite3_bind_int64(m_requete, position, valeur)); }
    Requete& lier(int position, double valeur) { return verifier(sqlite3_bind_double(m_requete, position, valeur)); }
    Requete& lier(int position, std::string_view texte)
    {
        return verifier(sqlite3_bind_text(m_requete, position, texte.data(), static_cast<int>(texte.size()),
                                          SQLITE_TRANSIENT));   // TRANSIENT : SQLite garde sa propre copie
    }
    Requete& lierNul(int position) { return verifier(sqlite3_bind_null(m_requete, position)); }

    // Avance d'une ligne. Renvoie false quand il n'y en a plus (ou pour une requête sans résultat).
    bool suivante()
    {
        const int code{sqlite3_step(m_requete)};
        if (code == SQLITE_ROW)
            return true;
        if (code == SQLITE_DONE)
            return false;
        throw Erreur{sqlite3_errmsg(m_db)};
    }

    // Pour INSERT, UPDATE et DELETE : exécute, puis remet la requête à neuf pour la réutiliser.
    void executer()
    {
        const int code{sqlite3_step(m_requete)};
        if (code != SQLITE_DONE && code != SQLITE_ROW)
        {
            const std::string message{sqlite3_errmsg(m_db)};   // à lire avant de réinitialiser
            reinitialiser();
            throw Erreur{message};
        }
        reinitialiser();
    }
    void reinitialiser()
    {
        sqlite3_reset(m_requete);
        sqlite3_clear_bindings(m_requete);
    }

    // Colonnes de la ligne courante, numérotées à partir de 0.
    int entier(int colonne) const { return sqlite3_column_int(m_requete, colonne); }
    std::int64_t entier64(int colonne) const { return sqlite3_column_int64(m_requete, colonne); }
    double reel(int colonne) const { return sqlite3_column_double(m_requete, colonne); }
    std::string texte(int colonne) const
    {
        const unsigned char* t{sqlite3_column_text(m_requete, colonne)};
        return t ? std::string{reinterpret_cast<const char*>(t)} : std::string{};
    }
    bool estNul(int colonne) const { return sqlite3_column_type(m_requete, colonne) == SQLITE_NULL; }

private:
    Requete& verifier(int code)
    {
        if (code != SQLITE_OK)
            throw Erreur{sqlite3_errmsg(m_db)};
        return *this;
    }

    sqlite3* m_db{nullptr};
    sqlite3_stmt* m_requete{nullptr};
};

// Une transaction (29.7) : annulée automatiquement si valider() n'a pas été appelé.
class Transaction
{
public:
    explicit Transaction(Base& base) : m_base{base} { m_base.executer("BEGIN;"); }
    ~Transaction()
    {
        if (!m_validee)
        {
            try
            {
                m_base.executer("ROLLBACK;");
            }
            catch (const Erreur&)
            {
                // un destructeur ne doit jamais laisser sortir une exception (chapitre 27)
            }
        }
    }
    Transaction(const Transaction&) = delete;
    Transaction& operator=(const Transaction&) = delete;

    void valider()
    {
        m_base.executer("COMMIT;");
        m_validee = true;
    }

private:
    Base& m_base;
    bool m_validee{false};
};
}   // namespace bdd
```

Le même programme qu'en 29.4, avec l'enveloppe. Plus de pointeur, plus de `finalize`, et une faute dans le SQL donne une exception au lieu d'un résultat silencieusement faux :

```cpp
//@ bibliotheque sqlite
#include "bdd.hpp"

#include <iostream>

int main()
{
    try
    {
        bdd::Base base{":memory:"};
        base.executer("CREATE TABLE images (id INTEGER PRIMARY KEY, nom TEXT, largeur INTEGER, hauteur INTEGER);"
                      "INSERT INTO images (nom, largeur, hauteur) VALUES ('einstein.png', 347, 347),"
                      "('fourgon.png', 430, 407), ('court.png', 1181, 885), ('sunset.jpg', 284, 177);");

        bdd::Requete requete{base, "SELECT nom, largeur * hauteur FROM images WHERE largeur >= ? ORDER BY nom;"};
        requete.lier(1, 300);
        while (requete.suivante())
            std::cout << requete.texte(0) << " : " << requete.entier(1) << " pixels\n";
    }
    catch (const bdd::Erreur& e)
    {
        std::cerr << "Erreur de base de données : " << e.what() << '\n';
        return 1;
    }
    return 0;
}
```

Essaie : écris `largeurr` dans la requête. L'exception nomme la colonne fautive.

### L'injection SQL en action

Le même filtre, écrit des deux façons, avec une saisie malveillante :

```cpp
//@ bibliotheque sqlite
#include "bdd.hpp"

#include <iostream>
#include <string>

int compter(bdd::Requete& requete)
{
    int n{0};
    while (requete.suivante())
        ++n;
    return n;
}

int main()
{
    bdd::Base base{":memory:"};
    base.executer("CREATE TABLE images (id INTEGER PRIMARY KEY, nom TEXT);"
                  "INSERT INTO images (nom) VALUES ('einstein.png'), ('fourgon.png'), ('court.png');");

    const std::string saisie{"x' OR '1'='1"};   // ce que tape un utilisateur malveillant

    // DANGER : la saisie est collée dans le texte SQL, elle en change le sens.
    bdd::Requete collee{base, "SELECT nom FROM images WHERE nom = '" + saisie + "';"};
    std::cout << "Par concaténation : " << compter(collee) << " ligne(s)\n";

    // Correct : la saisie n'est qu'une valeur, comparée telle quelle à la colonne.
    bdd::Requete liee{base, "SELECT nom FROM images WHERE nom = ?;"};
    liee.lier(1, saisie);
    std::cout << "Par paramètre lié : " << compter(liee) << " ligne(s)\n";
    return 0;
}
```

---

## 29.6 Des lignes aux objets

Le reste du programme ne doit pas manipuler des « colonnes numéro 2 » : dès la sortie de la base, on convertit chaque ligne en un objet du programme (chapitre 13). Une colonne qui peut valoir `NULL` devient naturellement un `std::optional` (chapitre 12).

```cpp
//@ bibliotheque sqlite
#include "bdd.hpp"

#include <iostream>
#include <optional>
#include <string>
#include <vector>

struct Image
{
    std::int64_t id{};
    std::string nom{};
    int largeur{};
    int hauteur{};
    std::optional<std::string> auteur{};
};

std::vector<Image> toutesLesImages(bdd::Base& base)
{
    std::vector<Image> images{};
    bdd::Requete requete{base, "SELECT id, nom, largeur, hauteur, auteur FROM images ORDER BY id;"};
    while (requete.suivante())
    {
        Image image{requete.entier64(0), requete.texte(1), requete.entier(2), requete.entier(3), std::nullopt};
        if (!requete.estNul(4))
            image.auteur = requete.texte(4);
        images.push_back(image);
    }
    return images;
}

int main()
{
    bdd::Base base{":memory:"};
    base.executer("CREATE TABLE images (id INTEGER PRIMARY KEY, nom TEXT NOT NULL, largeur INTEGER, hauteur INTEGER,"
                  " auteur TEXT);");

    // Une seule requête préparée, exécutée plusieurs fois avec des valeurs différentes.
    bdd::Requete ajout{base, "INSERT INTO images (nom, largeur, hauteur, auteur) VALUES (?, ?, ?, ?);"};
    ajout.lier(1, "einstein.png").lier(2, 347).lier(3, 347).lier(4, "Arthur Sasse").executer();
    ajout.lier(1, "joconde.jpg").lier(2, 687).lier(3, 1024).lier(4, "Léonard de Vinci").executer();
    ajout.lier(1, "fourgon.png").lier(2, 430).lier(3, 407).lierNul(4).executer();

    for (const Image& image : toutesLesImages(base))
        std::cout << image.id << ". " << image.nom << " (" << image.largeur << " x " << image.hauteur << "), "
                  << image.auteur.value_or("auteur inconnu") << '\n';
    return 0;
}
```

Remarque l'ordre des colonnes : il est fixé par le `SELECT`, que tu écris toi-même. Évite `SELECT *` dans un programme : le jour où quelqu'un ajoute une colonne à la table, les numéros changent.

---

## 29.7 Transactions : tout ou rien

Une **transaction** regroupe plusieurs instructions en une opération indivisible : soit toutes réussissent (`COMMIT`), soit aucune n'a d'effet (`ROLLBACK`). Même si le programme plante au milieu, le fichier reste cohérent.

L'exemple classique : enregistrer une image **et** le traitement qui l'a produite. Si la deuxième insertion échoue, on ne veut pas garder la première.

`bdd::Transaction` applique le RAII : le constructeur exécute `BEGIN`, et le destructeur exécute `ROLLBACK`, **sauf** si `valider()` a été appelé. Une exception qui traverse le bloc annule donc tout, sans une ligne de code de ta part.

```cpp
//@ bibliotheque sqlite
#include "bdd.hpp"

#include <iostream>
#include <string>
#include <vector>

struct Lot
{
    std::string nom{};
    int largeur{};
    int hauteur{};
};

int nombreImages(bdd::Base& base)
{
    bdd::Requete requete{base, "SELECT COUNT(*) FROM images;"};
    requete.suivante();
    return requete.entier(0);
}

void importer(bdd::Base& base, const std::vector<Lot>& lot)
{
    bdd::Transaction transaction{base};
    bdd::Requete ajout{base, "INSERT INTO images (nom, largeur, hauteur) VALUES (?, ?, ?);"};
    for (const Lot& image : lot)
        ajout.lier(1, image.nom).lier(2, image.largeur).lier(3, image.hauteur).executer();
    transaction.valider();   // atteint seulement si tout s'est bien passé
}

int main()
{
    bdd::Base base{":memory:"};
    base.executer("CREATE TABLE images (id INTEGER PRIMARY KEY, nom TEXT NOT NULL UNIQUE,"
                  " largeur INTEGER CHECK (largeur > 0), hauteur INTEGER CHECK (hauteur > 0));");

    importer(base, {{"einstein.png", 347, 347}, {"fourgon.png", 430, 407}});
    std::cout << "Après le premier lot : " << nombreImages(base) << " images\n";

    try
    {
        importer(base, {{"court.png", 1181, 885}, {"abimee.png", -1, 200}, {"sunset.jpg", 284, 177}});
    }
    catch (const bdd::Erreur& e)
    {
        std::cout << "Lot refusé : " << e.what() << '\n';
    }
    std::cout << "Après le deuxième lot : " << nombreImages(base) << " images\n";   // court.png n'y est pas
    return 0;
}
```

### Les transactions accélèrent aussi les écritures

Sans transaction explicite, **chaque** `INSERT` est sa propre transaction, et SQLite attend que le disque ait vraiment écrit avant de continuer. Insérer 10 000 lignes une par une dans un fichier peut prendre de longues secondes ; les mêmes 10 000 lignes dans une seule transaction prennent quelques millisecondes. Règle pratique : **toute écriture en lot se fait dans une transaction**.

---

## 29.8 Relier les tables : clés étrangères et jointures

Une image subit plusieurs traitements. On ne range pas cela dans une colonne « liste » : on crée une **deuxième table**, dont chaque ligne désigne son image par son identifiant. C'est une **clé étrangère**.

```sql
CREATE TABLE traitements (
    id        INTEGER PRIMARY KEY,
    image_id  INTEGER NOT NULL REFERENCES images (id) ON DELETE CASCADE,
    nom       TEXT    NOT NULL,     -- 'gamma', 'sobel', 'median'...
    parametre REAL                  -- NULL si le traitement n'en a pas
);
```

- `REFERENCES images (id)` : la base **refuse** un traitement qui désigne une image inexistante.
- `ON DELETE CASCADE` : supprimer une image supprime ses traitements.
- Dans SQLite, ces vérifications ne sont actives qu'après `PRAGMA foreign_keys = ON;` (le constructeur de `bdd::Base` s'en charge).

Pour relire les données des deux tables ensemble, on fait une **jointure** :

| Jointure | Garde |
|---|---|
| `images JOIN traitements ON traitements.image_id = images.id` | les couples (image, traitement) qui se correspondent |
| `images LEFT JOIN traitements ON …` | la même chose, **plus** les images sans aucun traitement (colonnes du traitement à `NULL`) |

```cpp
//@ bibliotheque sqlite
#include "bdd.hpp"

#include <iostream>

int main()
{
    bdd::Base base{":memory:"};
    base.executer(
        "CREATE TABLE images (id INTEGER PRIMARY KEY, nom TEXT NOT NULL UNIQUE);"
        "CREATE TABLE traitements (id INTEGER PRIMARY KEY,"
        " image_id INTEGER NOT NULL REFERENCES images (id) ON DELETE CASCADE,"
        " nom TEXT NOT NULL, parametre REAL);"
        "INSERT INTO images (id, nom) VALUES (1, 'einstein.png'), (2, 'fourgon.png'), (3, 'sunset.jpg');"
        "INSERT INTO traitements (image_id, nom, parametre) VALUES"
        " (1, 'gamma', 0.5), (1, 'egalisation', NULL), (2, 'sobel', NULL), (2, 'gaussien', 5), (2, 'canny', 0.09);");

    std::cout << "Historique complet :\n";
    bdd::Requete historique{base,
                            "SELECT images.nom, traitements.nom FROM images"
                            " JOIN traitements ON traitements.image_id = images.id"
                            " ORDER BY images.nom, traitements.id;"};
    while (historique.suivante())
        std::cout << "  " << historique.texte(0) << " <- " << historique.texte(1) << '\n';

    std::cout << "Nombre de traitements par image :\n";
    bdd::Requete compte{base,
                        "SELECT images.nom, COUNT(traitements.id) FROM images"
                        " LEFT JOIN traitements ON traitements.image_id = images.id"
                        " GROUP BY images.id ORDER BY images.nom;"};
    while (compte.suivante())
        std::cout << "  " << compte.texte(0) << " : " << compte.entier(1) << '\n';

    try
    {
        base.executer("INSERT INTO traitements (image_id, nom) VALUES (99, 'sobel');");
    }
    catch (const bdd::Erreur& e)
    {
        std::cout << "Refusé par la base : " << e.what() << '\n';
    }

    base.executer("DELETE FROM images WHERE id = 2;");   // emporte ses trois traitements
    bdd::Requete reste{base, "SELECT COUNT(*) FROM traitements;"};
    reste.suivante();
    std::cout << "Traitements restants : " << reste.entier(0) << '\n';
    return 0;
}
```

### Les index

Chercher une image par son `id` est instantané : la clé primaire est indexée. Chercher par une autre colonne oblige à parcourir la table… sauf si tu crées un **index**, l'équivalent de l'index alphabétique d'un livre :

```sql
CREATE INDEX idx_traitements_image ON traitements (image_id);
```

Un index accélère les lectures sur cette colonne et ralentit un peu les écritures. On en crée sur les colonnes utilisées dans les `WHERE` et les jointures, quand la table grossit. (`UNIQUE` crée déjà un index.)

---

## 29.9 Une vraie base : fichier, schéma et classe « dépôt »

Trois habitudes distinguent un essai d'un programme sérieux.

**1. Un fichier, créé au besoin.** `CREATE TABLE IF NOT EXISTS` permet d'exécuter la création du schéma à chaque lancement sans erreur.

**2. Un schéma versionné.** Ton schéma évoluera (nouvelle colonne, nouvelle table). SQLite te réserve un entier, `PRAGMA user_version`, pour noter la version du schéma dans le fichier : au lancement, tu lis ce numéro et tu appliques les migrations manquantes (`ALTER TABLE … ADD COLUMN …`).

**3. Tout le SQL au même endroit.** Si des requêtes sont éparpillées dans l'interface graphique, changer le schéma devient un cauchemar. On regroupe l'accès aux données dans une classe, souvent appelée **dépôt** (*repository*) : le reste du programme appelle `depot.ajouter(image)` et ignore qu'il y a du SQL derrière. On pourra même remplacer SQLite par autre chose sans toucher à l'interface.

```cpp
//@ bibliotheque sqlite
#include "bdd.hpp"

#include <filesystem>
#include <iostream>
#include <optional>
#include <string>
#include <vector>

struct Image
{
    std::int64_t id{};
    std::string nom{};
    int largeur{};
    int hauteur{};
};

// Tout le SQL qui concerne les images est ici, et nulle part ailleurs.
class DepotImages
{
public:
    explicit DepotImages(const std::string& fichier) : m_base{fichier}
    {
        m_base.executer("CREATE TABLE IF NOT EXISTS images (id INTEGER PRIMARY KEY, nom TEXT NOT NULL UNIQUE,"
                        " largeur INTEGER NOT NULL, hauteur INTEGER NOT NULL);");
    }

    std::int64_t ajouter(const std::string& nom, int largeur, int hauteur)
    {
        bdd::Requete requete{m_base, "INSERT INTO images (nom, largeur, hauteur) VALUES (?, ?, ?);"};
        requete.lier(1, nom).lier(2, largeur).lier(3, hauteur).executer();
        return m_base.dernierId();
    }

    std::optional<Image> chercher(const std::string& nom)
    {
        bdd::Requete requete{m_base, "SELECT id, nom, largeur, hauteur FROM images WHERE nom = ?;"};
        requete.lier(1, nom);
        if (!requete.suivante())
            return std::nullopt;
        return Image{requete.entier64(0), requete.texte(1), requete.entier(2), requete.entier(3)};
    }

    std::vector<Image> lister()
    {
        std::vector<Image> images{};
        bdd::Requete requete{m_base, "SELECT id, nom, largeur, hauteur FROM images ORDER BY nom;"};
        while (requete.suivante())
            images.push_back(Image{requete.entier64(0), requete.texte(1), requete.entier(2), requete.entier(3)});
        return images;
    }

    bool supprimer(std::int64_t id)
    {
        bdd::Requete requete{m_base, "DELETE FROM images WHERE id = ?;"};
        requete.lier(1, id).executer();
        return m_base.lignesModifiees() == 1;
    }

private:
    bdd::Base m_base;
};

int main()
{
    std::filesystem::remove("catalogue.db");   // pour repartir du même état à chaque essai

    {
        DepotImages depot{"catalogue.db"};
        depot.ajouter("einstein.png", 347, 347);
        const std::int64_t id{depot.ajouter("fourgon.png", 430, 407)};
        depot.ajouter("sunset.jpg", 284, 177);
        std::cout << "fourgon.png supprimée : " << std::boolalpha << depot.supprimer(id) << '\n';
    }   // le dépôt est détruit ici : le fichier est fermé

    DepotImages depot{"catalogue.db"};   // on rouvre le fichier : les données sont toujours là
    for (const Image& image : depot.lister())
        std::cout << image.id << ". " << image.nom << " (" << image.largeur << " x " << image.hauteur << ")\n";

    if (const std::optional<Image> image{depot.chercher("sunset.jpg")})
        std::cout << "Trouvée : " << image->nom << ", identifiant " << image->id << '\n';
    std::cout << "joconde.jpg présente : " << depot.chercher("joconde.jpg").has_value() << '\n';
    return 0;
}
```

Le fichier `catalogue.db` apparaît dans `fichiers_crees/`. Tu peux l'explorer avec l'outil graphique **DB Browser for SQLite**, ou en ligne de commande avec `sqlite3 catalogue.db` (puis `.tables`, `.schema`, et n'importe quel `SELECT`). Prends ce réflexe : regarder directement dans la base est le meilleur moyen de déboguer.

---

## 29.10 Dans un vrai projet, et avec d'autres SGBD

Hors du notebook, c'est CMake qui trouve SQLite (annexe A) :

```cmake
find_package(SQLite3 REQUIRED)
target_link_libraries(mon_outil PRIVATE SQLite::SQLite3)
```

SQLite tient aussi en deux fichiers (`sqlite3.c` et `sqlite3.h`, la distribution dite *amalgamation*) qu'on peut simplement ajouter aux sources du projet : pratique sous Windows.

Et ailleurs ?

| Besoin | Outil |
|---|---|
| une enveloppe C++ toute faite pour SQLite | **SQLiteCpp**, **sqlite_modern_cpp**, **sqlite_orm** |
| PostgreSQL | **libpq** (API C) ou **libpqxx** (C++) |
| MySQL / MariaDB | **MySQL Connector/C++** |
| plusieurs SGBD avec le même code | **Qt SQL** (chapitre 31), **SOCI**, **ODBC** |

Le principe reste partout le même : ouvrir une connexion, préparer une requête, lier les paramètres, parcourir les lignes, valider la transaction. Ce que tu viens d'apprendre avec SQLite se transpose directement.

---

## Résumé du chapitre 29

- Une base relationnelle range les données dans des **tables** liées par des **clés** ; on l'interroge en **SQL** (`CREATE TABLE`, `INSERT`, `SELECT … WHERE … ORDER BY`, `UPDATE`, `DELETE`).
- **SQLite** est une bibliothèque : la base est un simple fichier (ou `":memory:"`), sans serveur.
- L'API C : `sqlite3_open` / `sqlite3_close`, `sqlite3_exec` pour les instructions fixes, et les requêtes préparées (`prepare`, `bind`, `step`, `column`, `finalize`).
- En C++, on enveloppe ces ressources dans des classes **RAII** non copiables et on transforme les codes d'erreur en **exceptions**.
- **Toute valeur extérieure passe par un paramètre lié `?`** : jamais de concaténation dans le SQL (injection).
- Les paramètres se numérotent à partir de **1**, les colonnes à partir de **0**. Une colonne `NULL` se teste avant d'être lue et devient un `std::optional`.
- Une **transaction** rend un groupe d'écritures indivisible, et accélère énormément les insertions en lot.
- Les **clés étrangères** garantissent la cohérence entre tables (`PRAGMA foreign_keys = ON`) ; les **jointures** relisent les tables ensemble ; les **index** accélèrent les recherches.
- Regroupe tout le SQL dans une classe **dépôt** : le reste du programme manipule des objets, pas des requêtes.

---

## Exercices

### Exercice 29.1 — Questions de cours

1. Cite deux situations où une base de données est préférable à un fichier texte.
2. Quelle est la différence entre SQLite et un SGBD comme PostgreSQL ?
3. À quoi sert une clé primaire ? Et une clé étrangère ?
4. Pourquoi ne faut-il jamais construire une requête en concaténant une saisie de l'utilisateur ? Que fait-on à la place ?
5. Dans `bdd::Requete`, pourquoi le constructeur de copie est-il supprimé ?
6. Que se passe-t-il si une exception est levée entre la création d'un `bdd::Transaction` et l'appel à `valider()` ?
7. Quelle est la différence entre `JOIN` et `LEFT JOIN` ?

<details>
<summary>Voir la correction</summary>

1. Par exemple : des données nombreuses qu'on veut interroger selon plusieurs critères sans tout relire ; des données liées entre elles (images et traitements) ; des écritures qui ne doivent jamais laisser le fichier dans un état incohérent ; plusieurs programmes qui lisent les mêmes données.
2. SQLite est une bibliothèque liée au programme, qui lit et écrit directement un fichier : rien à installer. PostgreSQL est un serveur, auquel de nombreux clients se connectent en même temps par le réseau.
3. La clé primaire identifie chaque ligne d'une table de façon unique. Une clé étrangère est une colonne qui contient la clé primaire d'une ligne d'une autre table : elle relie les deux tables, et la base refuse les références vers une ligne inexistante.
4. La saisie peut contenir du SQL et changer le sens de la requête (injection SQL). On écrit un `?` dans la requête et on **lie** la valeur : elle n'est alors jamais interprétée comme du SQL.
5. L'objet possède une ressource (`sqlite3_stmt*`) libérée par son destructeur. Une copie membre à membre donnerait deux objets qui finalisent le même pointeur : double libération. Comme « copier une requête » n'a pas de sens utile, on l'interdit.
6. Pendant la remontée de l'exception, la pile est déroulée : le destructeur de la transaction s'exécute, voit que `valider()` n'a pas été appelé et exécute `ROLLBACK`. Aucune des écritures du bloc n'est conservée.
7. `JOIN` ne garde que les lignes qui ont une correspondance dans les deux tables. `LEFT JOIN` garde en plus les lignes de la table de gauche sans correspondance, en mettant `NULL` dans les colonnes de droite.

</details>

### Exercice 29.2 — Ta première table

Complète le programme : crée une table `images` (`id`, `nom`, `largeur`, `hauteur`), insère les quatre images du tableau `IMAGES` avec **une seule requête préparée** réutilisée, puis affiche celles dont la largeur dépasse 300 pixels, de la plus grande surface à la plus petite, sous la forme `court.png : 1045185 pixels`.

```cpp
//@ bibliotheque sqlite
#include "bdd.hpp"

#include <array>
#include <iostream>
#include <string_view>

struct Fiche
{
    std::string_view nom{};
    int largeur{};
    int hauteur{};
};

constexpr std::array<Fiche, 4> IMAGES{{
    {"einstein.png", 347, 347}, {"fourgon.png", 430, 407}, {"court.png", 1181, 885}, {"sunset.jpg", 284, 177}}};

int main()
{
    bdd::Base base{":memory:"};
    // À toi de jouer !

    return 0;
}
```

<details>
<summary>Voir la correction</summary>

```cpp
//@ bibliotheque sqlite
#include "bdd.hpp"

#include <array>
#include <iostream>
#include <string_view>

struct Fiche
{
    std::string_view nom{};
    int largeur{};
    int hauteur{};
};

constexpr std::array<Fiche, 4> IMAGES{{
    {"einstein.png", 347, 347}, {"fourgon.png", 430, 407}, {"court.png", 1181, 885}, {"sunset.jpg", 284, 177}}};

int main()
{
    bdd::Base base{":memory:"};
    base.executer("CREATE TABLE images (id INTEGER PRIMARY KEY, nom TEXT NOT NULL,"
                  " largeur INTEGER NOT NULL, hauteur INTEGER NOT NULL);");

    bdd::Requete ajout{base, "INSERT INTO images (nom, largeur, hauteur) VALUES (?, ?, ?);"};
    for (const Fiche& fiche : IMAGES)
        ajout.lier(1, fiche.nom).lier(2, fiche.largeur).lier(3, fiche.hauteur).executer();

    bdd::Requete grandes{base, "SELECT nom, largeur * hauteur FROM images WHERE largeur > ?"
                               " ORDER BY largeur * hauteur DESC;"};
    grandes.lier(1, 300);
    while (grandes.suivante())
        std::cout << grandes.texte(0) << " : " << grandes.entier(1) << " pixels\n";
    return 0;
}
```

Sortie :

```
court.png : 1045185 pixels
fourgon.png : 175010 pixels
einstein.png : 120409 pixels
```

Le calcul `largeur * hauteur` et le tri sont faits par la base : le programme ne reçoit que les lignes utiles, déjà dans l'ordre.

</details>

### Exercice 29.3 — Recherche paramétrée

Écris la fonction `chercher` : elle renvoie les noms (triés) des images dont le nom contient `motif` **et** dont la largeur vaut au moins `largeurMin`. Utilise `LIKE` : le motif SQL `%ei%` reconnaît tout nom qui contient `ei`. Le `%` s'ajoute dans la **valeur liée**, pas dans le texte de la requête.

```cpp
//@ bibliotheque sqlite
#include "bdd.hpp"

#include <iostream>
#include <string>
#include <vector>

std::vector<std::string> chercher(bdd::Base& base, const std::string& motif, int largeurMin)
{
    std::vector<std::string> noms{};
    // À toi de jouer !

    return noms;
}

void afficher(const std::string& titre, const std::vector<std::string>& noms)
{
    std::cout << titre << " :";
    for (const std::string& nom : noms)
        std::cout << ' ' << nom;
    std::cout << " (" << noms.size() << ")\n";
}

int main()
{
    bdd::Base base{":memory:"};
    base.executer("CREATE TABLE images (id INTEGER PRIMARY KEY, nom TEXT, largeur INTEGER);"
                  "INSERT INTO images (nom, largeur) VALUES ('einstein.png', 347), ('fighter.jpg', 800),"
                  " ('fighter4.jpg', 640), ('fourgon.png', 430), ('sunset.jpg', 284), ('small_sunset.jpg', 120);");

    afficher("fighter, 0", chercher(base, "fighter", 0));
    afficher("sunset, 200", chercher(base, "sunset", 200));
    afficher(".png, 400", chercher(base, ".png", 400));
    afficher("injection", chercher(base, "x' OR '1'='1", 0));
    return 0;
}
```

<details>
<summary>Voir la correction</summary>

```cpp
//@ bibliotheque sqlite
#include "bdd.hpp"

#include <iostream>
#include <string>
#include <vector>

std::vector<std::string> chercher(bdd::Base& base, const std::string& motif, int largeurMin)
{
    std::vector<std::string> noms{};
    bdd::Requete requete{base, "SELECT nom FROM images WHERE nom LIKE ? AND largeur >= ? ORDER BY nom;"};
    requete.lier(1, "%" + motif + "%").lier(2, largeurMin);
    while (requete.suivante())
        noms.push_back(requete.texte(0));
    return noms;
}

void afficher(const std::string& titre, const std::vector<std::string>& noms)
{
    std::cout << titre << " :";
    for (const std::string& nom : noms)
        std::cout << ' ' << nom;
    std::cout << " (" << noms.size() << ")\n";
}

int main()
{
    bdd::Base base{":memory:"};
    base.executer("CREATE TABLE images (id INTEGER PRIMARY KEY, nom TEXT, largeur INTEGER);"
                  "INSERT INTO images (nom, largeur) VALUES ('einstein.png', 347), ('fighter.jpg', 800),"
                  " ('fighter4.jpg', 640), ('fourgon.png', 430), ('sunset.jpg', 284), ('small_sunset.jpg', 120);");

    afficher("fighter, 0", chercher(base, "fighter", 0));
    afficher("sunset, 200", chercher(base, "sunset", 200));
    afficher(".png, 400", chercher(base, ".png", 400));
    afficher("injection", chercher(base, "x' OR '1'='1", 0));
    return 0;
}
```

Sortie :

```
fighter, 0 : fighter.jpg fighter4.jpg (2)
sunset, 200 : sunset.jpg (1)
.png, 400 : fourgon.png (1)
injection : (0)
```

La dernière ligne est le test de sécurité : la saisie malveillante est cherchée telle quelle dans les noms, et ne trouve rien.

</details>

### Exercice 29.4 — Des lignes aux objets, avec `NULL`

La colonne `parametre` de la table `traitements` peut valoir `NULL`. Écris `lireTraitements`, qui renvoie tous les traitements dans l'ordre des identifiants, avec un `std::optional<double>` pour le paramètre. Le `main` fourni les affiche.

```cpp
//@ bibliotheque sqlite
#include "bdd.hpp"

#include <iostream>
#include <optional>
#include <string>
#include <vector>

struct Traitement
{
    std::string nom{};
    std::optional<double> parametre{};
};

std::vector<Traitement> lireTraitements(bdd::Base& base)
{
    std::vector<Traitement> traitements{};
    // À toi de jouer !

    return traitements;
}

int main()
{
    bdd::Base base{":memory:"};
    base.executer("CREATE TABLE traitements (id INTEGER PRIMARY KEY, nom TEXT NOT NULL, parametre REAL);"
                  "INSERT INTO traitements (nom, parametre) VALUES ('gamma', 0.5), ('egalisation', NULL),"
                  " ('median', 3), ('sobel', NULL), ('seuil', 128);");

    for (const Traitement& t : lireTraitements(base))
    {
        std::cout << t.nom;
        if (t.parametre)
            std::cout << " (" << *t.parametre << ")";
        std::cout << '\n';
    }
    return 0;
}
```

<details>
<summary>Voir la correction</summary>

```cpp
//@ bibliotheque sqlite
#include "bdd.hpp"

#include <iostream>
#include <optional>
#include <string>
#include <vector>

struct Traitement
{
    std::string nom{};
    std::optional<double> parametre{};
};

std::vector<Traitement> lireTraitements(bdd::Base& base)
{
    std::vector<Traitement> traitements{};
    bdd::Requete requete{base, "SELECT nom, parametre FROM traitements ORDER BY id;"};
    while (requete.suivante())
    {
        Traitement t{requete.texte(0), std::nullopt};
        if (!requete.estNul(1))
            t.parametre = requete.reel(1);
        traitements.push_back(t);
    }
    return traitements;
}

int main()
{
    bdd::Base base{":memory:"};
    base.executer("CREATE TABLE traitements (id INTEGER PRIMARY KEY, nom TEXT NOT NULL, parametre REAL);"
                  "INSERT INTO traitements (nom, parametre) VALUES ('gamma', 0.5), ('egalisation', NULL),"
                  " ('median', 3), ('sobel', NULL), ('seuil', 128);");

    for (const Traitement& t : lireTraitements(base))
    {
        std::cout << t.nom;
        if (t.parametre)
            std::cout << " (" << *t.parametre << ")";
        std::cout << '\n';
    }
    return 0;
}
```

Sortie :

```
gamma (0.5)
egalisation
median (3)
sobel
seuil (128)
```

Sans le test `estNul`, `reel(1)` renverrait `0` pour une colonne `NULL` : impossible alors de distinguer « pas de paramètre » de « paramètre nul ».

</details>

### Exercice 29.5 — Statistiques avec `GROUP BY`

La table `images` a une colonne `format` (`'png'` ou `'jpg'`). Affiche, pour chaque format (dans l'ordre alphabétique), le nombre d'images, la largeur moyenne **arrondie à l'entier** et la plus grande hauteur, sous la forme `jpg : 3 images, largeur moyenne 575, hauteur max 1024`. Tout le calcul doit être fait par **une seule** requête SQL (`COUNT`, `AVG`, `MAX`, et `ROUND` pour arrondir).

```cpp
//@ bibliotheque sqlite
#include "bdd.hpp"

#include <iostream>

int main()
{
    bdd::Base base{":memory:"};
    base.executer("CREATE TABLE images (id INTEGER PRIMARY KEY, nom TEXT, format TEXT, largeur INTEGER, hauteur INTEGER);"
                  "INSERT INTO images (nom, format, largeur, hauteur) VALUES"
                  " ('einstein', 'png', 347, 347), ('joconde', 'jpg', 687, 1024), ('fourgon', 'png', 430, 407),"
                  " ('sunset', 'jpg', 284, 177), ('court', 'png', 1181, 885), ('rue', 'jpg', 754, 500);");

    // À toi de jouer !

    return 0;
}
```

<details>
<summary>Voir la correction</summary>

```cpp
//@ bibliotheque sqlite
#include "bdd.hpp"

#include <iostream>

int main()
{
    bdd::Base base{":memory:"};
    base.executer("CREATE TABLE images (id INTEGER PRIMARY KEY, nom TEXT, format TEXT, largeur INTEGER, hauteur INTEGER);"
                  "INSERT INTO images (nom, format, largeur, hauteur) VALUES"
                  " ('einstein', 'png', 347, 347), ('joconde', 'jpg', 687, 1024), ('fourgon', 'png', 430, 407),"
                  " ('sunset', 'jpg', 284, 177), ('court', 'png', 1181, 885), ('rue', 'jpg', 754, 500);");

    bdd::Requete requete{base, "SELECT format, COUNT(*), ROUND(AVG(largeur)), MAX(hauteur) FROM images"
                               " GROUP BY format ORDER BY format;"};
    while (requete.suivante())
        std::cout << requete.texte(0) << " : " << requete.entier(1) << " images, largeur moyenne "
                  << requete.entier(2) << ", hauteur max " << requete.entier(3) << '\n';
    return 0;
}
```

Sortie :

```
jpg : 3 images, largeur moyenne 575, hauteur max 1024
png : 3 images, largeur moyenne 653, hauteur max 885
```

`GROUP BY format` forme un groupe par valeur distincte de `format` ; les fonctions d'agrégation s'appliquent à chaque groupe.

</details>

### Exercice 29.6 — Une transaction qui échoue

Chaque image a un nombre de `credits` de calcul. Écris `transferer` : elle retire `montant` crédits à l'image `source` et les ajoute à l'image `cible`, **dans une transaction**. La contrainte `CHECK (credits >= 0)` de la table fait échouer un retrait trop grand : dans ce cas, rien ne doit avoir changé. Le `main` fourni fait un transfert valide puis un transfert impossible.

Piège à éviter : commence par **ajouter** à la cible, puis retire à la source. Sans transaction, l'échec du retrait laisserait des crédits créés à partir de rien.

```cpp
//@ bibliotheque sqlite
#include "bdd.hpp"

#include <iostream>
#include <string>

void transferer(bdd::Base& base, const std::string& source, const std::string& cible, int montant)
{
    // À toi de jouer !
    (void)base, (void)source, (void)cible, (void)montant;
}

void afficher(bdd::Base& base)
{
    bdd::Requete requete{base, "SELECT nom, credits FROM images ORDER BY nom;"};
    while (requete.suivante())
        std::cout << requete.texte(0) << " = " << requete.entier(1) << "  ";
    std::cout << '\n';
}

int main()
{
    bdd::Base base{":memory:"};
    base.executer("CREATE TABLE images (nom TEXT PRIMARY KEY, credits INTEGER NOT NULL CHECK (credits >= 0));"
                  "INSERT INTO images VALUES ('a.png', 100), ('b.png', 20);");
    afficher(base);

    transferer(base, "a.png", "b.png", 30);
    afficher(base);

    try
    {
        transferer(base, "a.png", "b.png", 500);
    }
    catch (const bdd::Erreur&)
    {
        std::cout << "Transfert de 500 refusé\n";
    }
    afficher(base);
    return 0;
}
```

<details>
<summary>Voir la correction</summary>

```cpp
//@ bibliotheque sqlite
#include "bdd.hpp"

#include <iostream>
#include <string>

void transferer(bdd::Base& base, const std::string& source, const std::string& cible, int montant)
{
    bdd::Transaction transaction{base};

    bdd::Requete ajout{base, "UPDATE images SET credits = credits + ? WHERE nom = ?;"};
    ajout.lier(1, montant).lier(2, cible).executer();

    bdd::Requete retrait{base, "UPDATE images SET credits = credits - ? WHERE nom = ?;"};
    retrait.lier(1, montant).lier(2, source).executer();   // lève bdd::Erreur si le CHECK échoue

    transaction.valider();
}

void afficher(bdd::Base& base)
{
    bdd::Requete requete{base, "SELECT nom, credits FROM images ORDER BY nom;"};
    while (requete.suivante())
        std::cout << requete.texte(0) << " = " << requete.entier(1) << "  ";
    std::cout << '\n';
}

int main()
{
    bdd::Base base{":memory:"};
    base.executer("CREATE TABLE images (nom TEXT PRIMARY KEY, credits INTEGER NOT NULL CHECK (credits >= 0));"
                  "INSERT INTO images VALUES ('a.png', 100), ('b.png', 20);");
    afficher(base);

    transferer(base, "a.png", "b.png", 30);
    afficher(base);

    try
    {
        transferer(base, "a.png", "b.png", 500);
    }
    catch (const bdd::Erreur&)
    {
        std::cout << "Transfert de 500 refusé\n";
    }
    afficher(base);
    return 0;
}
```

Sortie :

```
a.png = 100  b.png = 20  
a.png = 70  b.png = 50  
Transfert de 500 refusé
a.png = 70  b.png = 50  
```

Au second transfert, l'ajout à `b.png` réussit, puis le retrait viole le `CHECK` et lève une exception. Le destructeur de `transaction` exécute `ROLLBACK` : l'ajout est annulé. Enlève la transaction pour voir le bug : `b.png` passerait à 550.

</details>

### Exercice 29.7 — Jointure : l'historique d'une image

Avec les tables `images` et `traitements` de la section 29.8, écris `historique` : elle affiche le nom de l'image, puis ses traitements dans l'ordre où ils ont été appliqués, numérotés à partir de 1 (`  1. gaussien`). Si l'image existe mais n'a aucun traitement, affiche `  (aucun traitement)`. Si l'image n'existe pas, affiche `nom : image inconnue`.

Indice de conception : un `LEFT JOIN` renvoie au moins une ligne pour une image qui existe, même sans traitement.

```cpp
//@ bibliotheque sqlite
#include "bdd.hpp"

#include <iostream>
#include <string>

void historique(bdd::Base& base, const std::string& nomImage)
{
    // À toi de jouer !
    (void)base, (void)nomImage;
}

int main()
{
    bdd::Base base{":memory:"};
    base.executer(
        "CREATE TABLE images (id INTEGER PRIMARY KEY, nom TEXT NOT NULL UNIQUE);"
        "CREATE TABLE traitements (id INTEGER PRIMARY KEY,"
        " image_id INTEGER NOT NULL REFERENCES images (id) ON DELETE CASCADE, nom TEXT NOT NULL);"
        "INSERT INTO images (id, nom) VALUES (1, 'einstein.png'), (2, 'fourgon.png'), (3, 'sunset.jpg');"
        "INSERT INTO traitements (image_id, nom) VALUES (2, 'gaussien'), (1, 'gamma'), (2, 'sobel'), (2, 'canny');");

    historique(base, "fourgon.png");
    historique(base, "sunset.jpg");
    historique(base, "joconde.jpg");
    return 0;
}
```

<details>
<summary>Voir la correction</summary>

```cpp
//@ bibliotheque sqlite
#include "bdd.hpp"

#include <iostream>
#include <string>

void historique(bdd::Base& base, const std::string& nomImage)
{
    bdd::Requete requete{base, "SELECT traitements.nom FROM images"
                               " LEFT JOIN traitements ON traitements.image_id = images.id"
                               " WHERE images.nom = ? ORDER BY traitements.id;"};
    requete.lier(1, nomImage);

    if (!requete.suivante())
    {
        std::cout << nomImage << " : image inconnue\n";
        return;
    }

    std::cout << nomImage << '\n';
    if (requete.estNul(0))   // l'image existe, mais le LEFT JOIN n'a trouvé aucun traitement
    {
        std::cout << "  (aucun traitement)\n";
        return;
    }
    int rang{1};
    do
    {
        std::cout << "  " << rang << ". " << requete.texte(0) << '\n';
        ++rang;
    } while (requete.suivante());
}

int main()
{
    bdd::Base base{":memory:"};
    base.executer(
        "CREATE TABLE images (id INTEGER PRIMARY KEY, nom TEXT NOT NULL UNIQUE);"
        "CREATE TABLE traitements (id INTEGER PRIMARY KEY,"
        " image_id INTEGER NOT NULL REFERENCES images (id) ON DELETE CASCADE, nom TEXT NOT NULL);"
        "INSERT INTO images (id, nom) VALUES (1, 'einstein.png'), (2, 'fourgon.png'), (3, 'sunset.jpg');"
        "INSERT INTO traitements (image_id, nom) VALUES (2, 'gaussien'), (1, 'gamma'), (2, 'sobel'), (2, 'canny');");

    historique(base, "fourgon.png");
    historique(base, "sunset.jpg");
    historique(base, "joconde.jpg");
    return 0;
}
```

Sortie :

```
fourgon.png
  1. gaussien
  2. sobel
  3. canny
sunset.jpg
  (aucun traitement)
joconde.jpg : image inconnue
```

Une seule requête distingue les trois cas : aucune ligne (image inconnue), une ligne dont la colonne vaut `NULL` (aucun traitement), ou une ligne par traitement. Avec un `JOIN` simple, les deux premiers cas seraient indiscernables.

</details>

### Exercice 29.8 — Un dépôt pour les traitements

Complète la classe `Journal`, le dépôt des traitements. Elle crée ses deux tables si elles n'existent pas, puis propose :

- `noter(image, traitement)` : enregistre qu'un traitement a été appliqué à une image. Si l'image n'est pas encore dans la table `images`, elle y est ajoutée ; le tout dans **une transaction** ;
- `compter(image)` : le nombre de traitements de cette image (0 si elle est inconnue) ;
- `plusUtilises(n)` : les `n` traitements les plus fréquents, sous forme de paires (nom, nombre), du plus fréquent au moins fréquent, puis par ordre alphabétique à égalité.

Pour ajouter l'image seulement si elle manque, SQLite propose `INSERT OR IGNORE` : avec la contrainte `UNIQUE` sur le nom, l'insertion d'un doublon est simplement ignorée.

```cpp
//@ bibliotheque sqlite
#include "bdd.hpp"

#include <iostream>
#include <string>
#include <utility>
#include <vector>

class Journal
{
public:
    explicit Journal(const std::string& fichier) : m_base{fichier}
    {
        m_base.executer(
            "CREATE TABLE IF NOT EXISTS images (id INTEGER PRIMARY KEY, nom TEXT NOT NULL UNIQUE);"
            "CREATE TABLE IF NOT EXISTS traitements (id INTEGER PRIMARY KEY,"
            " image_id INTEGER NOT NULL REFERENCES images (id) ON DELETE CASCADE, nom TEXT NOT NULL);");
    }

    void noter(const std::string& image, const std::string& traitement)
    {
        // À toi de jouer !
        (void)image, (void)traitement;
    }

    int compter(const std::string& image)
    {
        // À toi de jouer !
        (void)image;
        return 0;
    }

    std::vector<std::pair<std::string, int>> plusUtilises(int n)
    {
        // À toi de jouer !
        (void)n;
        return {};
    }

private:
    bdd::Base m_base;
};

int main()
{
    Journal journal{":memory:"};
    journal.noter("fourgon.png", "gaussien");
    journal.noter("fourgon.png", "sobel");
    journal.noter("einstein.png", "gamma");
    journal.noter("fighter4.jpg", "gaussien");
    journal.noter("fighter4.jpg", "sobel");
    journal.noter("fighter4.jpg", "canny");
    journal.noter("einstein.png", "gaussien");

    std::cout << "fourgon.png : " << journal.compter("fourgon.png") << " traitements\n";
    std::cout << "joconde.jpg : " << journal.compter("joconde.jpg") << " traitements\n";
    for (const auto& [nom, nombre] : journal.plusUtilises(3))
        std::cout << nom << " x" << nombre << '\n';
    return 0;
}
```

<details>
<summary>Voir la correction</summary>

```cpp
//@ bibliotheque sqlite
#include "bdd.hpp"

#include <iostream>
#include <string>
#include <utility>
#include <vector>

class Journal
{
public:
    explicit Journal(const std::string& fichier) : m_base{fichier}
    {
        m_base.executer(
            "CREATE TABLE IF NOT EXISTS images (id INTEGER PRIMARY KEY, nom TEXT NOT NULL UNIQUE);"
            "CREATE TABLE IF NOT EXISTS traitements (id INTEGER PRIMARY KEY,"
            " image_id INTEGER NOT NULL REFERENCES images (id) ON DELETE CASCADE, nom TEXT NOT NULL);");
    }

    void noter(const std::string& image, const std::string& traitement)
    {
        bdd::Transaction transaction{m_base};

        bdd::Requete ajoutImage{m_base, "INSERT OR IGNORE INTO images (nom) VALUES (?);"};
        ajoutImage.lier(1, image).executer();

        // L'identifiant de l'image est retrouvé par une sous-requête.
        bdd::Requete ajout{m_base, "INSERT INTO traitements (image_id, nom)"
                                   " VALUES ((SELECT id FROM images WHERE nom = ?), ?);"};
        ajout.lier(1, image).lier(2, traitement).executer();

        transaction.valider();
    }

    int compter(const std::string& image)
    {
        bdd::Requete requete{m_base, "SELECT COUNT(traitements.id) FROM images"
                                     " JOIN traitements ON traitements.image_id = images.id"
                                     " WHERE images.nom = ?;"};
        requete.lier(1, image);
        requete.suivante();   // COUNT renvoie toujours une ligne, même s'il vaut 0
        return requete.entier(0);
    }

    std::vector<std::pair<std::string, int>> plusUtilises(int n)
    {
        std::vector<std::pair<std::string, int>> resultat{};
        bdd::Requete requete{m_base, "SELECT nom, COUNT(*) FROM traitements GROUP BY nom"
                                     " ORDER BY COUNT(*) DESC, nom LIMIT ?;"};
        requete.lier(1, n);
        while (requete.suivante())
            resultat.emplace_back(requete.texte(0), requete.entier(1));
        return resultat;
    }

private:
    bdd::Base m_base;
};

int main()
{
    Journal journal{":memory:"};
    journal.noter("fourgon.png", "gaussien");
    journal.noter("fourgon.png", "sobel");
    journal.noter("einstein.png", "gamma");
    journal.noter("fighter4.jpg", "gaussien");
    journal.noter("fighter4.jpg", "sobel");
    journal.noter("fighter4.jpg", "canny");
    journal.noter("einstein.png", "gaussien");

    std::cout << "fourgon.png : " << journal.compter("fourgon.png") << " traitements\n";
    std::cout << "joconde.jpg : " << journal.compter("joconde.jpg") << " traitements\n";
    for (const auto& [nom, nombre] : journal.plusUtilises(3))
        std::cout << nom << " x" << nombre << '\n';
    return 0;
}
```

Sortie :

```
fourgon.png : 2 traitements
joconde.jpg : 0 traitements
gaussien x3
sobel x2
canny x1
```

Le `main` ne contient pas une ligne de SQL : c'est tout l'intérêt du dépôt. Au chapitre 31, c'est une classe de ce genre que ton interface graphique appellera. À égalité (`canny` et `gamma`, une fois chacun), le tri secondaire `nom` départage par ordre alphabétique.

</details>

---

⬅️ [Chapitre 28](28-entrees-sorties-et-fichiers.md) · ➡️ [Chapitre 30 — Interfaces graphiques avec Qt](30-interfaces-graphiques-qt.md)
