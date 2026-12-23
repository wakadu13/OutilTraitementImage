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
