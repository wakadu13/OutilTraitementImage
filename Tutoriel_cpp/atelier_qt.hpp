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
