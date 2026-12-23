// filtresFourier.hpp : transformée de Fourier et filtres fréquentiels (TD 3),
// équivalent C++ de np.fft et de filtresFourier.py.
//
// Une transformée est un cv::Mat à 2 canaux de double (CV_64FC2) :
// canal 0 = partie réelle, canal 1 = partie imaginaire.
// Un filtre est un cv::Mat de double (CV_64F) de la taille de l'image.
#pragma once

#include <opencv2/core.hpp>

#include <cmath>
#include <utility>
#include <vector>

namespace ff {

using Point = std::pair<int, int>; // (ligne, colonne)

// --- Transformée -------------------------------------------------------------

// np.fft.fft2(img)
inline cv::Mat fft2(const cv::Mat& img)
{
    cv::Mat reel;
    img.convertTo(reel, CV_64F);
    cv::Mat transformee;
    cv::dft(reel, transformee, cv::DFT_COMPLEX_OUTPUT);
    return transformee;
}

// np.fft.ifft2(F) : résultat complexe
inline cv::Mat ifft2(const cv::Mat& transformee)
{
    cv::Mat sortie;
    cv::dft(transformee, sortie, cv::DFT_INVERSE | cv::DFT_SCALE | cv::DFT_COMPLEX_OUTPUT);
    return sortie;
}

// Décalage circulaire : le pixel (y, x) va en ((y + dy) % rows, (x + dx) % cols)
inline cv::Mat decalageCirculaire(const cv::Mat& img, int dy, int dx)
{
    cv::Mat sortie(img.size(), img.type());
    for (int y{0}; y < img.rows; ++y)
    {
        const int ny{(y + dy) % img.rows};
        for (int x{0}; x < img.cols; ++x)
        {
            const int nx{(x + dx) % img.cols};
            if (img.channels() == 2)
                sortie.at<cv::Vec2d>(ny, nx) = img.at<cv::Vec2d>(y, x);
            else
                sortie.at<double>(ny, nx) = img.at<double>(y, x);
        }
    }
    return sortie;
}

// np.fft.fftshift : amène la fréquence nulle au centre (rows/2, cols/2)
inline cv::Mat fftshift(const cv::Mat& img)
{
    return decalageCirculaire(img, img.rows / 2, img.cols / 2);
}

// np.fft.ifftshift : l'opération inverse
inline cv::Mat ifftshift(const cv::Mat& img)
{
    return decalageCirculaire(img, (img.rows + 1) / 2, (img.cols + 1) / 2);
}

// np.abs(F)
inline cv::Mat module(const cv::Mat& transformee)
{
    std::vector<cv::Mat> canaux;
    cv::split(transformee, canaux);
    cv::Mat sortie;
    cv::magnitude(canaux[0], canaux[1], sortie);
    return sortie;
}

// np.angle(F), entre -pi et pi
inline cv::Mat phase(const cv::Mat& transformee)
{
    cv::Mat sortie(transformee.size(), CV_64F);
    for (int y{0}; y < transformee.rows; ++y)
        for (int x{0}; x < transformee.cols; ++x)
        {
            const cv::Vec2d z{transformee.at<cv::Vec2d>(y, x)};
            sortie.at<double>(y, x) = std::atan2(z[1], z[0]);
        }
    return sortie;
}

// 20 * log(1 + |F|) : le spectre tel qu'on l'affiche (le + 1 évite log(0))
inline cv::Mat spectre(const cv::Mat& transformee)
{
    cv::Mat sortie{module(transformee) + 1.0};
    cv::log(sortie, sortie);
    return sortie * 20.0;
}

// F * filtre (le filtre réel multiplie la partie réelle et la partie imaginaire)
inline cv::Mat appliquerFiltre(const cv::Mat& transformee, const cv::Mat& filtre)
{
    std::vector<cv::Mat> canaux;
    cv::split(transformee, canaux);
    canaux[0] = canaux[0].mul(filtre);
    canaux[1] = canaux[1].mul(filtre);
    cv::Mat sortie;
    cv::merge(canaux, sortie);
    return sortie;
}

// Toute la chaîne : FFT, centrage, filtre, décentrage, FFT inverse, module.
// Renvoie une image de double (à afficher avec u::show, qui l'étale sur 0..255).
inline cv::Mat filtrer(const cv::Mat& img, const cv::Mat& filtre)
{
    const cv::Mat centree{fftshift(fft2(img))};
    return module(ifft2(ifftshift(appliquerFiltre(centree, filtre))));
}

// Module de la transformée inverse, borné et converti en entiers 0..255
inline cv::Mat versImage(const cv::Mat& reel)
{
    cv::Mat sortie;
    reel.convertTo(sortie, CV_8U);
    return sortie;
}

// Zero padding : place la transformée centrée au milieu d'une transformée plus
// grande remplie de zéros. La transformée inverse donne l'image agrandie.
inline cv::Mat zeroPadding(const cv::Mat& centree, int lignes, int colonnes)
{
    cv::Mat grande{cv::Mat::zeros(lignes, colonnes, CV_64FC2)};
    const int debutY{lignes / 2 - centree.rows / 2};
    const int debutX{colonnes / 2 - centree.cols / 2};
    centree.copyTo(grande(cv::Rect(debutX, debutY, centree.cols, centree.rows)));
    return grande;
}

// --- Filtres -----------------------------------------------------------------

inline double distance(double y1, double x1, double y2, double x2)
{
    return std::sqrt((y1 - y2) * (y1 - y2) + (x1 - x2) * (x1 - x2));
}

// Construit un filtre en appelant valeur(d) pour chaque point, d = distance au centre
template <typename Fonction>
cv::Mat filtreRadial(cv::Size taille, Fonction valeur)
{
    cv::Mat filtre(taille, CV_64F);
    const double cy{static_cast<double>(taille.height / 2)};
    const double cx{static_cast<double>(taille.width / 2)};
    for (int y{0}; y < taille.height; ++y)
        for (int x{0}; x < taille.width; ++x)
            filtre.at<double>(y, x) = valeur(distance(y, x, cy, cx));
    return filtre;
}

// Passe-bas
inline cv::Mat idealFilterLP(double D0, cv::Size taille)
{
    return filtreRadial(taille, [D0](double d) { return d < D0 ? 1.0 : 0.0; });
}
inline cv::Mat butterworthLP(double D0, cv::Size taille, int n)
{
    return filtreRadial(taille, [D0, n](double d) { return 1.0 / (1.0 + std::pow(d / D0, 2 * n)); });
}
inline cv::Mat gaussianLP(double D0, cv::Size taille)
{
    return filtreRadial(taille, [D0](double d) { return std::exp(-d * d / (2.0 * D0 * D0)); });
}

// Passe-haut
inline cv::Mat idealFilterHP(double D0, cv::Size taille)
{
    return filtreRadial(taille, [D0](double d) { return d < D0 ? 0.0 : 1.0; });
}
inline cv::Mat butterworthHP(double D0, cv::Size taille, int n)
{
    return filtreRadial(taille, [D0, n](double d) { return 1.0 - 1.0 / (1.0 + std::pow(d / D0, 2 * n)); });
}
inline cv::Mat gaussianHP(double D0, cv::Size taille)
{
    return filtreRadial(taille, [D0](double d) { return 1.0 - std::exp(-d * d / (2.0 * D0 * D0)); });
}
inline cv::Mat exponentialHP(double D0, cv::Size taille, int n)
{
    return filtreRadial(taille, [D0, n](double d) { return d == 0.0 ? 0.0 : std::exp(-std::pow(D0 / d, n)); });
}
// Rehaussement : atténue un peu les basses fréquences, amplifie les hautes
inline cv::Mat boostFilterHP(double D0, cv::Size taille)
{
    return filtreRadial(taille, [D0](double d) { return d < D0 ? 0.8 : 1.2; });
}

// Filtre de Notch (coupe-bande) : met à zéro un disque de rayon d0 autour de
// chaque point (u_k, v_k), donné par rapport au centre, et autour de son symétrique.
inline cv::Mat notchReject(cv::Size taille, double d0, const std::vector<Point>& points)
{
    cv::Mat filtre(taille, CV_64F, cv::Scalar(1.0));
    const double cy{static_cast<double>(taille.height / 2)};
    const double cx{static_cast<double>(taille.width / 2)};
    for (int u{0}; u < taille.height; ++u)
        for (int v{0}; v < taille.width; ++v)
            for (const auto& [uk, vk] : points)
            {
                const double dPlus{distance(u + uk, v + vk, cy, cx)};
                const double dMoins{distance(u - uk, v - vk, cy, cx)};
                if (dPlus <= d0 || dMoins <= d0)
                    filtre.at<double>(u, v) = 0.0;
            }
    return filtre;
}

} // namespace ff
