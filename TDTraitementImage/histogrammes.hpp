// histogrammes.hpp : équivalent C++ de histogrammes.py (TD 2).
// Toutes les fonctions prennent une image en niveaux de gris CV_8U (0..255)
// et renvoient une nouvelle image du même type.
#pragma once

#include <opencv2/core.hpp>
#include <opencv2/imgproc.hpp>

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <utility>
#include <vector>

namespace h {

using Histogramme = std::array<int, 256>;
using Table = std::array<uchar, 256>; // table de correspondance (lookup table)

// H(k) = nombre de pixels de valeur k
inline Histogramme histogramme(const cv::Mat& img)
{
    Histogramme effectifs{};
    for (int y{0}; y < img.rows; ++y)
        for (int x{0}; x < img.cols; ++x)
            ++effectifs[img.at<uchar>(y, x)];
    return effectifs;
}

// Valeurs min et max réellement présentes dans l'image
inline std::pair<int, int> minMax(const cv::Mat& img)
{
    double mini{0.0};
    double maxi{0.0};
    cv::minMaxLoc(img, &mini, &maxi);
    return {static_cast<int>(mini), static_cast<int>(maxi)};
}

// Arrondit et borne entre 0 et 255
inline uchar versOctet(double valeur)
{
    return cv::saturate_cast<uchar>(valeur);
}

// I(i, j) = table[I(i, j)] pour tous les pixels
inline cv::Mat appliquerTable(const cv::Mat& img, const Table& table)
{
    cv::Mat sortie{img.clone()};
    for (int y{0}; y < sortie.rows; ++y)
        for (int x{0}; x < sortie.cols; ++x)
            sortie.at<uchar>(y, x) = table[img.at<uchar>(y, x)];
    return sortie;
}

// I' = 255 * (I - min) / (max - min)
inline cv::Mat transformationLineaire(const cv::Mat& img)
{
    const auto [mini, maxi]{minMax(img)};
    if (maxi == mini)
        return img.clone();
    Table table{};
    for (int i{0}; i < 256; ++i)
        table[static_cast<std::size_t>(i)] = versOctet(255.0 * (i - mini) / (maxi - mini));
    return appliquerTable(img, table);
}

// s = c * log(1 + r), avec c = 255 / log(1 + max)
inline cv::Mat transformationLogarithmique(const cv::Mat& img)
{
    const int maxi{minMax(img).second};
    if (maxi == 0)
        return img.clone();
    const double c{255.0 / std::log(1.0 + maxi)};
    Table table{};
    for (int i{0}; i < 256; ++i)
        table[static_cast<std::size_t>(i)] = versOctet(c * std::log(1.0 + i));
    return appliquerTable(img, table);
}

// s = c * ((1 + alpha)^r - 1), r entre 0 et 1, puis normalisation par le maximum
inline cv::Mat transformationExponentielle(const cv::Mat& img, double alpha = 1.01, double c = 20.1)
{
    std::array<double, 256> valeurs{};
    for (int i{0}; i < 256; ++i)
        valeurs[static_cast<std::size_t>(i)] = c * (std::pow(1.0 + alpha, i / 255.0) - 1.0);
    const double maxi{valeurs[static_cast<std::size_t>(minMax(img).second)]};
    if (maxi <= 0.0)
        return img.clone();
    Table table{};
    for (std::size_t i{0}; i < 256; ++i)
        table[i] = versOctet(255.0 * valeurs[i] / maxi);
    return appliquerTable(img, table);
}

// s = 255 * (r / 255)^gamma
inline cv::Mat transformationGamma(const cv::Mat& img, double gamma)
{
    Table table{};
    for (int i{0}; i < 256; ++i)
        table[static_cast<std::size_t>(i)] = versOctet(255.0 * std::pow(i / 255.0, gamma));
    return appliquerTable(img, table);
}

// Fréquences cumulées c(k) = somme des p(i) pour i <= k
inline std::array<double, 256> frequencesCumulees(const cv::Mat& img)
{
    const Histogramme effectifs{histogramme(img)};
    const double total{static_cast<double>(img.rows) * img.cols};
    std::array<double, 256> cumul{};
    double somme{0.0};
    for (std::size_t i{0}; i < 256; ++i)
    {
        somme += effectifs[i] / total;
        cumul[i] = somme;
    }
    return cumul;
}

// f(x, y) = 255 * c(f(x, y))
inline cv::Mat egalisationHistogramme(const cv::Mat& img)
{
    const std::array<double, 256> cumul{frequencesCumulees(img)};
    Table table{};
    for (std::size_t i{0}; i < 256; ++i)
        table[i] = versOctet(255.0 * cumul[i]);
    return appliquerTable(img, table);
}

// Image d'une seule ligne contenant les 256 niveaux : 0, 1, 2, ..., 255.
// Lui appliquer une transformation donne directement sa table de correspondance.
inline cv::Mat rampe()
{
    cv::Mat ligne(1, 256, CV_8U);
    for (int i{0}; i < 256; ++i)
        ligne.at<uchar>(0, i) = static_cast<uchar>(i);
    return ligne;
}

// Dessine la courbe s = T(r) à partir de la rampe transformée :
//     u::show(h::courbe(h::transformationGamma(h::rampe(), 0.5)), "gamma");
// En gris, la droite s = r (aucune transformation).
inline cv::Mat courbe(const cv::Mat& rampeTransformee)
{
    cv::Mat dessin(256, 256, CV_8UC3, cv::Scalar(255, 255, 255));
    cv::line(dessin, cv::Point(0, 255), cv::Point(255, 0), cv::Scalar(200, 200, 200));
    for (int r{1}; r < 256; ++r)
        cv::line(dessin, cv::Point(r - 1, 255 - rampeTransformee.at<uchar>(0, r - 1)),
                 cv::Point(r, 255 - rampeTransformee.at<uchar>(0, r)), cv::Scalar(160, 90, 30), 2);
    return dessin;
}

// Image couleur B, G, R : on n'égalise que la composante V de l'espace HSV
inline cv::Mat egalisationCouleur(const cv::Mat& bgr)
{
    cv::Mat hsv;
    cv::cvtColor(bgr, hsv, cv::COLOR_BGR2HSV);
    std::vector<cv::Mat> canaux;
    cv::split(hsv, canaux);
    canaux[2] = egalisationHistogramme(canaux[2]);
    cv::merge(canaux, hsv);
    cv::Mat sortie;
    cv::cvtColor(hsv, sortie, cv::COLOR_HSV2BGR);
    return sortie;
}

} // namespace h
