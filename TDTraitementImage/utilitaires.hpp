// utilitaires.hpp : équivalent C++ / OpenCV de utilitaires.py, pour les TD 2 à 4.
//
// Rappels par rapport à NumPy / scikit-image :
//   - une image est un cv::Mat ; img.rows = hauteur, img.cols = largeur,
//     img.channels() = 1 (gris), 3 (couleur) ou 4 (couleur + transparence) ;
//   - OpenCV range les canaux dans l'ordre B, G, R (et non R, G, B) ;
//   - CV_8U = entiers 0..255 (uint8), CV_64F = double (float64 de NumPy).
//
// Dans le site, une cellule est un programme : il n'y a pas de plt.imshow.
// u::show(img, "titre") enregistre l'image dans le dossier courant, et le site
// affiche sous la cellule toutes les images que le programme a créées.
#pragma once

#include <opencv2/core.hpp>
#include <opencv2/imgcodecs.hpp>
#include <opencv2/imgproc.hpp>

#include <algorithm>
#include <cmath>
#include <filesystem>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace u {

// Les programmes s'exécutent dans fichiers_crees/, à côté du dossier images/.
inline const std::string IMAGES{"../images/"};

// 1) Lire une image telle qu'elle est dans le fichier (transparence comprise).
//    Le nom est cherché tel quel, puis dans le dossier IMAGES.
inline cv::Mat readImage(const std::string& nom)
{
    const std::string chemin{std::filesystem::exists(nom) ? nom : IMAGES + nom};
    const cv::Mat img{std::filesystem::exists(chemin) ? cv::imread(chemin, cv::IMREAD_UNCHANGED) : cv::Mat{}};
    if (img.empty())
        throw std::runtime_error("Impossible de lire l'image " + nom);
    return img;
}

// 2) Créer une image unie (couleur donnée en B, G, R)
inline cv::Mat createColoredImage(int hauteur, int largeur, const cv::Scalar& couleur)
{
    return cv::Mat(hauteur, largeur, CV_8UC3, couleur);
}

// 3) Min et max de l'image (tous canaux confondus)
inline std::pair<double, double> getMinMax(const cv::Mat& img)
{
    double mini{0.0};
    double maxi{0.0};
    cv::minMaxLoc(img.reshape(1), &mini, &maxi); // reshape(1) : vue à 1 canal
    return {mini, maxi};
}

// Image à 3 canaux B, G, R (supprime la transparence, ou duplique le gris)
inline cv::Mat toBGR(const cv::Mat& img)
{
    cv::Mat sortie;
    if (img.channels() == 4)
        cv::cvtColor(img, sortie, cv::COLOR_BGRA2BGR);
    else if (img.channels() == 1)
        cv::cvtColor(img, sortie, cv::COLOR_GRAY2BGR);
    else
        sortie = img.clone();
    return sortie;
}

// 4) Conversion en niveaux de gris, entiers de 0 à 255 (CV_8U)
inline cv::Mat toIntGray(const cv::Mat& img)
{
    cv::Mat gris;
    if (img.channels() == 4)
        cv::cvtColor(img, gris, cv::COLOR_BGRA2GRAY);
    else if (img.channels() == 3)
        cv::cvtColor(img, gris, cv::COLOR_BGR2GRAY);
    else
        gris = img.clone();
    if (gris.depth() != CV_8U)
        gris.convertTo(gris, CV_8U, 255.0); // flottant 0..1 -> 0..255
    return gris;
}

// 5) Conversion en niveaux de gris, flottants de 0 à 1 (CV_64F)
inline cv::Mat toFloatGray(const cv::Mat& img)
{
    cv::Mat sortie;
    toIntGray(img).convertTo(sortie, CV_64F, 1.0 / 255.0);
    return sortie;
}

// 6) Niveaux de gris 0..255 directement à partir d'un nom de fichier
inline cv::Mat toIntGrayFromFile(const std::string& nom)
{
    return toIntGray(readImage(nom));
}

// Image prête à être enregistrée : les entiers 8 bits sont gardés tels quels,
// tout le reste (double, int...) est étalé entre 0 et 255, comme le fait
// plt.imshow(img, cmap="gray") avec les valeurs min et max.
inline cv::Mat versAffichable(const cv::Mat& img)
{
    if (img.depth() == CV_8U)
        return img;
    cv::Mat sortie;
    const auto [mini, maxi]{getMinMax(img)};
    const double etendue{maxi - mini};
    if (etendue <= 0.0)
        img.convertTo(sortie, CV_8U, 0.0, std::clamp(mini, 0.0, 255.0));
    else
        img.convertTo(sortie, CV_8U, 255.0 / etendue, -mini * 255.0 / etendue);
    return sortie;
}

// 12) Sauvegarder une image (format déduit de l'extension)
inline void saveImage(const std::string& nom, const cv::Mat& img)
{
    if (!cv::imwrite(nom, versAffichable(img)))
        throw std::runtime_error("Impossible d'écrire " + nom);
}

// 7) et 8) Afficher une image : elle est enregistrée sous « NN_titre.png »
// (NN = numéro d'ordre dans le programme) et le site l'affiche sous la cellule.
// Pour garder un résultat en taille réelle, à l'endroit de ton choix : u::saveImage.
inline std::string show(const cv::Mat& img, const std::string& titre = "image")
{
    static int compteur{0};
    ++compteur;
    std::string propre{titre};
    for (char& c : propre)
    {
        const bool garde{(c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9')
                         || c == '-' || c == '.' || static_cast<unsigned char>(c) >= 128};
        if (!garde)
            c = '_';
    }
    std::ostringstream nom;
    nom << std::setw(2) << std::setfill('0') << compteur << '_' << propre << ".png";
    // Les très grandes images sont réduites pour l'affichage (pas pour les calculs).
    const int largeurMax{1200};
    cv::Mat vue{versAffichable(img)};
    if (vue.cols > largeurMax)
        cv::resize(vue, vue, cv::Size(largeurMax, vue.rows * largeurMax / vue.cols), 0.0, 0.0, cv::INTER_AREA);
    saveImage(nom.str(), vue);
    return nom.str();
}

// 10) Deux images côte à côte (même hauteur imposée), séparées par un trait blanc
inline cv::Mat compareImages(const cv::Mat& img1, const cv::Mat& img2)
{
    cv::Mat gauche{toBGR(versAffichable(img1))};
    cv::Mat droite{toBGR(versAffichable(img2))};
    if (droite.rows != gauche.rows)
        cv::resize(droite, droite, cv::Size(droite.cols * gauche.rows / droite.rows, gauche.rows));
    const cv::Mat trait(gauche.rows, 6, CV_8UC3, cv::Scalar(255, 255, 255));
    cv::Mat sortie;
    cv::hconcat(std::vector<cv::Mat>{gauche, trait, droite}, sortie);
    return sortie;
}
inline std::string compare(const cv::Mat& img1, const cv::Mat& img2, const std::string& titre = "comparaison")
{
    return show(compareImages(img1, img2), titre);
}

// 11) Histogramme des niveaux de gris, dessiné dans une image de 512 x 240
inline cv::Mat histoImage(const cv::Mat& img)
{
    const cv::Mat gris{toIntGray(img)};
    std::vector<int> effectifs(256, 0);
    for (int y{0}; y < gris.rows; ++y)
        for (int x{0}; x < gris.cols; ++x)
            ++effectifs[gris.at<uchar>(y, x)];
    const int maxi{std::max(1, *std::max_element(effectifs.begin(), effectifs.end()))};

    const int hauteur{240};
    cv::Mat dessin(hauteur, 512, CV_8UC3, cv::Scalar(255, 255, 255));
    for (int k{0}; k < 256; ++k)
    {
        const int barre{effectifs[static_cast<std::size_t>(k)] * (hauteur - 10) / maxi};
        cv::rectangle(dessin, cv::Point(2 * k, hauteur - 1), cv::Point(2 * k + 1, hauteur - 1 - barre),
                      cv::Scalar(160, 90, 30), cv::FILLED);
    }
    return dessin;
}
inline std::string showHisto(const cv::Mat& img, const std::string& titre = "histogramme")
{
    return show(histoImage(img), titre);
}

// 13) Assembler des images dans une grille (2 lignes de 4 par défaut)
inline cv::Mat grille(const std::vector<cv::Mat>& images, int colonnes = 4, cv::Size taille = cv::Size(240, 240))
{
    std::vector<cv::Mat> lignes;
    std::vector<cv::Mat> ligne;
    for (const cv::Mat& img : images)
    {
        cv::Mat vignette;
        cv::resize(toBGR(versAffichable(img)), vignette, taille, 0.0, 0.0, cv::INTER_AREA);
        cv::copyMakeBorder(vignette, vignette, 3, 3, 3, 3, cv::BORDER_CONSTANT, cv::Scalar(255, 255, 255));
        ligne.push_back(vignette);
        if (static_cast<int>(ligne.size()) == colonnes)
        {
            cv::Mat assemblee;
            cv::hconcat(ligne, assemblee);
            lignes.push_back(assemblee);
            ligne.clear();
        }
    }
    if (!ligne.empty())
    {
        while (static_cast<int>(ligne.size()) < colonnes)
            ligne.push_back(cv::Mat(ligne.front().size(), CV_8UC3, cv::Scalar(255, 255, 255)));
        cv::Mat assemblee;
        cv::hconcat(ligne, assemblee);
        lignes.push_back(assemblee);
    }
    cv::Mat sortie;
    cv::vconcat(lignes, sortie);
    return sortie;
}
inline std::string showGrille(const std::vector<cv::Mat>& images, const std::string& titre = "grille",
                              int colonnes = 4)
{
    return show(grille(images, colonnes), titre);
}

// Équivalent de print(img.shape, img.dtype, img.min(), img.max(), img.mean(), img.std())
inline void infos(const cv::Mat& img, const std::string& nom = "image")
{
    const auto [mini, maxi]{getMinMax(img)};
    cv::Scalar moyenne;
    cv::Scalar ecartType;
    cv::meanStdDev(img.reshape(1), moyenne, ecartType);
    std::cout << nom << " : " << img.rows << " x " << img.cols << " x " << img.channels() << ", "
              << cv::typeToString(img.type()) << std::defaultfloat << std::setprecision(6) << ", min " << mini << ", max " << maxi << ", moyenne "
              << std::fixed << std::setprecision(2) << moyenne[0] << ", écart type " << ecartType[0] << '\n'
              << std::defaultfloat << std::setprecision(6);
}

// Noms des fichiers .png, .jpg et .jpeg d'un dossier, triés
inline std::vector<std::string> listeImages(const std::string& dossier = IMAGES)
{
    std::vector<std::string> noms;
    for (const auto& entree : std::filesystem::directory_iterator(dossier))
    {
        const std::string extension{entree.path().extension().string()};
        if (extension == ".png" || extension == ".jpg" || extension == ".jpeg")
            noms.push_back(entree.path().filename().string());
    }
    std::sort(noms.begin(), noms.end());
    return noms;
}

} // namespace u
