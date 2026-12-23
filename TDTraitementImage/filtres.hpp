// filtres.hpp : convolution, noyaux classiques et filtre médian (TD 3).
// Un noyau est un cv::Mat de double (CV_64F), comme un tableau NumPy de flottants.
#pragma once

#include <opencv2/core.hpp>

#include <algorithm>
#include <cmath>
#include <initializer_list>
#include <vector>

namespace f {

// --- Noyaux ------------------------------------------------------------------

// Noyau écrit ligne par ligne, comme np.array([[...], [...]]) :
//     f::noyau({{0, -1, 0}, {-1, 5, -1}, {0, -1, 0}})
inline cv::Mat noyau(std::initializer_list<std::initializer_list<double>> lignes)
{
    const int nbLignes{static_cast<int>(lignes.size())};
    const int nbColonnes{static_cast<int>(lignes.begin()->size())};
    cv::Mat resultat(nbLignes, nbColonnes, CV_64F);
    int i{0};
    for (const auto& ligne : lignes)
    {
        int j{0};
        for (const double valeur : ligne)
            resultat.at<double>(i, j++) = valeur;
        ++i;
    }
    return resultat;
}

// Filtre moyenneur n x n : np.ones((n, n)) / (n * n)
inline cv::Mat blur(int n)
{
    return cv::Mat(n, n, CV_64F, cv::Scalar(1.0 / (n * n)));
}

// Croix 7 x 7 (divisée par la somme de ses coefficients pour garder la luminance)
inline cv::Mat croix()
{
    cv::Mat noyau{cv::Mat::zeros(7, 7, CV_64F)};
    noyau.row(3).setTo(1.0);
    noyau.col(3).setTo(1.0);
    return noyau / 13.0;
}

inline cv::Mat gaussien2()
{
    return noyau({{1, 4, 7, 4, 1}, {4, 16, 26, 16, 4}, {7, 26, 41, 26, 7}, {4, 16, 26, 16, 4}, {1, 4, 7, 4, 1}})
           / 273.0;
}

// Gaussienne (2P+1) x (2P+1) dont les bords valent epsilon = 5 % du centre
inline cv::Mat filtreGaussien(int P)
{
    const double epsilon{0.05};
    const double sigma{P / std::sqrt(-2.0 * std::log(epsilon))};
    cv::Mat noyau(2 * P + 1, 2 * P + 1, CV_64F);
    double somme{0.0};
    for (int m{-P}; m <= P; ++m)
        for (int n{-P}; n <= P; ++n)
        {
            const double valeur{std::exp(-(n * n + m * m) / (2.0 * sigma * sigma))};
            noyau.at<double>(m + P, n + P) = valeur;
            somme += valeur;
        }
    return noyau / somme;
}

inline cv::Mat sharpen()
{
    return noyau({{0, -1, 0}, {-1, 5, -1}, {0, -1, 0}});
}

inline cv::Mat passeHaut()
{
    return noyau({{1, -2, 1}, {-2, 5, -2}, {1, -2, 1}});
}

inline cv::Mat passeHaut2()
{
    return noyau({{0, -1, 0}, {-1, 10, -1}, {0, -1, 0}}) / 6.0;
}

inline cv::Mat smooth()
{
    return noyau({{1, 2, 1}, {2, 4, 2}, {1, 2, 1}}) / 16.0;
}

// --- Convolution -------------------------------------------------------------

// Convolution « réelle » : image de double en sortie, valeurs signées, non bornées.
// Sert au calcul des gradients (TD 4). Aux bords, là où le noyau dépasse, l'image
// est prolongée par son pixel le plus proche : pas de faux contour autour de l'image.
// Le noyau peut avoir des dimensions paires (Roberts, différences) : son point
// d'ancrage est alors en haut à gauche du centre.
inline cv::Mat convolutionReelle(const cv::Mat& img, const cv::Mat& noyau)
{
    cv::Mat source;
    img.convertTo(source, CV_64F);
    const int kh{noyau.rows};
    const int kw{noyau.cols};
    const int mkh{(kh - 1) / 2};
    const int mkw{(kw - 1) / 2};
    cv::Mat sortie{cv::Mat::zeros(img.rows, img.cols, CV_64F)};
    for (int i{0}; i < img.rows; ++i)
        for (int j{0}; j < img.cols; ++j)
        {
            double somme{0.0};
            for (int k{0}; k < kh; ++k)
                for (int l{0}; l < kw; ++l)
                {
                    const int y{std::clamp(i + k - mkh, 0, img.rows - 1)};
                    const int x{std::clamp(j + l - mkw, 0, img.cols - 1)};
                    somme += source.at<double>(y, x) * noyau.at<double>(k, l);
                }
            sortie.at<double>(i, j) = somme;
        }
    return sortie;
}

// Convolution du TD 3 : image CV_8U en entrée et en sortie (résultat borné
// entre 0 et 255), bords recopiés de l'image d'origine, noyau de dimensions impaires.
inline cv::Mat convolution(const cv::Mat& img, const cv::Mat& noyau)
{
    const int kh{noyau.rows};
    const int kw{noyau.cols};
    if (kh % 2 == 0 || kw % 2 == 0)
        return img.clone();
    const int mkh{kh / 2};
    const int mkw{kw / 2};
    cv::Mat sortie{img.clone()};
    for (int i{mkh}; i < img.rows - mkh; ++i)
        for (int j{mkw}; j < img.cols - mkw; ++j)
        {
            double somme{0.0};
            for (int k{-mkh}; k <= mkh; ++k)
                for (int l{-mkw}; l <= mkw; ++l)
                    somme += img.at<uchar>(i + k, j + l) * noyau.at<double>(mkh + k, mkw + l);
            sortie.at<uchar>(i, j) = cv::saturate_cast<uchar>(somme);
        }
    return sortie;
}

// --- Filtre médian -----------------------------------------------------------

// Chaque pixel est remplacé par la médiane de son voisinage taille x taille.
inline cv::Mat median(const cv::Mat& img, int taille)
{
    const int centre{(taille - 1) / 2};
    cv::Mat sortie{cv::Mat::zeros(img.rows, img.cols, CV_8U)};
    std::vector<uchar> valeurs;
    for (int i{centre}; i < img.rows - centre; ++i)
        for (int j{centre}; j < img.cols - centre; ++j)
        {
            valeurs.clear();
            for (int v{i - centre}; v <= i + centre; ++v)
                for (int w{j - centre}; w <= j + centre; ++w)
                    valeurs.push_back(img.at<uchar>(v, w));
            std::sort(valeurs.begin(), valeurs.end());
            sortie.at<uchar>(i, j) = valeurs[valeurs.size() / 2];
        }
    return sortie;
}

} // namespace f
