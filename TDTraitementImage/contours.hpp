// contours.hpp : détection de contours (TD 4), équivalent C++ de contours.py.
// Gradients et images intermédiaires sont des cv::Mat de double (CV_64F).
#pragma once

#include "filtres.hpp"

#include <opencv2/core.hpp>

#include <cmath>
#include <numbers>

namespace c {

// --- Noyaux de dérivation ----------------------------------------------------

inline cv::Mat sobelX() { return f::noyau({{-1, 0, 1}, {-2, 0, 2}, {-1, 0, 1}}); }
inline cv::Mat sobelY() { return f::noyau({{-1, -2, -1}, {0, 0, 0}, {1, 2, 1}}); }

inline cv::Mat prewittX() { return f::noyau({{-1, 0, 1}, {-1, 0, 1}, {-1, 0, 1}}); }
inline cv::Mat prewittY() { return f::noyau({{-1, -1, -1}, {0, 0, 0}, {1, 1, 1}}); }

inline cv::Mat diff1X() { return f::noyau({{-1, 1}}); }
inline cv::Mat diff1Y() { return f::noyau({{-1}, {1}}); }

inline cv::Mat diff2X() { return f::noyau({{-1, 0, 1}}); }
inline cv::Mat diff2Y() { return f::noyau({{-1}, {0}, {1}}); }

inline cv::Mat roberts1() { return f::noyau({{1, 0}, {0, -1}}); }
inline cv::Mat roberts2() { return f::noyau({{0, 1}, {-1, 0}}); }

inline cv::Mat laplacien1() { return f::noyau({{0, 1, 0}, {1, -4, 1}, {0, 1, 0}}); }
inline cv::Mat laplacien2() { return f::noyau({{1, 1, 1}, {1, -8, 1}, {1, 1, 1}}); }

// --- Gradient ----------------------------------------------------------------

struct Gradient
{
    cv::Mat G;     // module, ramené entre 0 et 255
    cv::Mat theta; // direction en radians, entre -pi et pi
};

// Dérive l'image dans les deux directions, puis calcule module et direction.
inline Gradient diffFiltering(const cv::Mat& img, const cv::Mat& dfX, const cv::Mat& dfY)
{
    const cv::Mat derivX{f::convolutionReelle(img, dfX)};
    const cv::Mat derivY{f::convolutionReelle(img, dfY)};
    Gradient g{cv::Mat(img.size(), CV_64F), cv::Mat(img.size(), CV_64F)};
    double maxi{0.0};
    for (int y{0}; y < img.rows; ++y)
        for (int x{0}; x < img.cols; ++x)
        {
            const double gx{derivX.at<double>(y, x)};
            const double gy{derivY.at<double>(y, x)};
            g.G.at<double>(y, x) = std::hypot(gx, gy);
            g.theta.at<double>(y, x) = std::atan2(gy, gx);
            maxi = std::max(maxi, g.G.at<double>(y, x));
        }
    if (maxi > 0.0)
        g.G *= 255.0 / maxi;
    return g;
}

// Laplacien : valeur absolue de la dérivée seconde, ramenée entre 0 et 255
inline cv::Mat laplacien(const cv::Mat& img, const cv::Mat& noyau)
{
    cv::Mat sortie{cv::abs(f::convolutionReelle(img, noyau))};
    double maxi{0.0};
    cv::minMaxLoc(sortie, nullptr, &maxi);
    if (maxi > 0.0)
        sortie *= 255.0 / maxi;
    return sortie;
}

// --- Filtre de Canny ---------------------------------------------------------

// 1. Noyau gaussien taille x taille (taille impaire)
inline cv::Mat gaussianKernel(int taille, double sigma = 1.0)
{
    const int demi{taille / 2};
    cv::Mat noyau(2 * demi + 1, 2 * demi + 1, CV_64F);
    const double normal{1.0 / (2.0 * std::numbers::pi * sigma * sigma)};
    for (int y{-demi}; y <= demi; ++y)
        for (int x{-demi}; x <= demi; ++x)
            noyau.at<double>(y + demi, x + demi) = std::exp(-(x * x + y * y) / (2.0 * sigma * sigma)) * normal;
    return noyau;
}

// 3. Suppression des non-maxima : on ne garde un pixel que s'il est le plus
//    fort de ses deux voisins dans la direction du gradient.
inline cv::Mat nonMaxSuppression(const cv::Mat& G, const cv::Mat& theta)
{
    cv::Mat Z{cv::Mat::zeros(G.size(), CV_64F)};
    for (int i{1}; i < G.rows - 1; ++i)
        for (int j{1}; j < G.cols - 1; ++j)
        {
            double angle{theta.at<double>(i, j) * 180.0 / std::numbers::pi};
            if (angle < 0.0)
                angle += 180.0;

            double q{255.0};
            double r{255.0};
            if (angle < 22.5 || angle >= 157.5) // gradient horizontal
            {
                q = G.at<double>(i, j + 1);
                r = G.at<double>(i, j - 1);
            }
            else if (angle < 67.5) // diagonale : vers le bas à droite
            {
                q = G.at<double>(i + 1, j + 1);
                r = G.at<double>(i - 1, j - 1);
            }
            else if (angle < 112.5) // gradient vertical
            {
                q = G.at<double>(i + 1, j);
                r = G.at<double>(i - 1, j);
            }
            else // autre diagonale : vers le bas à gauche
            {
                q = G.at<double>(i + 1, j - 1);
                r = G.at<double>(i - 1, j + 1);
            }

            const double valeur{G.at<double>(i, j)};
            if (valeur >= q && valeur >= r)
                Z.at<double>(i, j) = valeur;
        }
    return Z;
}

// 4. Double seuillage : fort (255), faible (25) ou rien (0)
struct Seuillage
{
    cv::Mat img; // CV_8U
    uchar weak{25};
    uchar strong{255};
};

inline Seuillage threshold(const cv::Mat& img, double lowThresholdRatio = 0.05, double highThresholdRatio = 0.09)
{
    double maxi{0.0};
    cv::minMaxLoc(img, nullptr, &maxi);
    const double seuilHaut{maxi * highThresholdRatio};
    const double seuilBas{seuilHaut * lowThresholdRatio};

    Seuillage s{cv::Mat::zeros(img.size(), CV_8U)};
    for (int i{0}; i < img.rows; ++i)
        for (int j{0}; j < img.cols; ++j)
        {
            const double valeur{img.at<double>(i, j)};
            if (valeur >= seuilHaut)
                s.img.at<uchar>(i, j) = s.strong;
            else if (valeur >= seuilBas)
                s.img.at<uchar>(i, j) = s.weak;
        }
    return s;
}

// 5. Hystérésis : un pixel faible est gardé s'il touche un pixel fort
inline cv::Mat hysteresis(const cv::Mat& img, uchar weak, uchar strong = 255)
{
    cv::Mat sortie{img.clone()};
    for (int i{1}; i < sortie.rows - 1; ++i)
        for (int j{1}; j < sortie.cols - 1; ++j)
        {
            if (sortie.at<uchar>(i, j) != weak)
                continue;
            bool voisinFort{false};
            for (int di{-1}; di <= 1; ++di)
                for (int dj{-1}; dj <= 1; ++dj)
                    if (sortie.at<uchar>(i + di, j + dj) == strong)
                        voisinFort = true;
            sortie.at<uchar>(i, j) = voisinFort ? strong : uchar{0};
        }
    return sortie;
}

// Les cinq étapes à la suite
inline cv::Mat canny(const cv::Mat& gris, int tailleFlou = 5, double lowThresholdRatio = 0.05,
                     double highThresholdRatio = 0.09)
{
    const cv::Mat lisse{f::convolutionReelle(gris, gaussianKernel(tailleFlou))};
    const Gradient g{diffFiltering(lisse, sobelX(), sobelY())};
    const Seuillage s{threshold(nonMaxSuppression(g.G, g.theta), lowThresholdRatio, highThresholdRatio)};
    return hysteresis(s.img, s.weak, s.strong);
}

} // namespace c
