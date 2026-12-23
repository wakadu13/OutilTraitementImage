// segmentation.hpp : croissance de région et division-fusion (TD 4),
// équivalent C++ de growing_regions.py et split_merge.py.
// Les images sont en niveaux de gris, CV_8U.
#pragma once

#include <opencv2/core.hpp>

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <functional>
#include <numeric>
#include <queue>
#include <set>
#include <utility>
#include <vector>

namespace seg {

struct Point
{
    int y{0}; // ligne
    int x{0}; // colonne
};

// --- Croissance de région ----------------------------------------------------

class Region
{
public:
    // Ajoute un point et met à jour la moyenne des niveaux de gris, sans tout recalculer
    void ajouterPoint(Point p, double niveau)
    {
        m_points.push_back(p);
        const double n{static_cast<double>(m_points.size())};
        m_moyenne = (m_moyenne * (n - 1.0) + niveau) / n;
    }

    const std::vector<Point>& points() const { return m_points; }
    double moyenne() const { return m_moyenne; }

private:
    std::vector<Point> m_points{};
    double m_moyenne{0.0};
};

// (n - 1) x (n - 1) germes répartis régulièrement dans l'image
inline std::vector<Point> calculerGermes(const cv::Mat& img, int n)
{
    std::vector<Point> germes;
    for (int i{1}; i < n; ++i)
        for (int j{1}; j < n; ++j)
            germes.push_back(Point{i * img.rows / n, j * img.cols / n});
    return germes;
}

// Les 8 voisins d'un pixel : déplacements (dy, dx)
inline const std::array<Point, 8>& voisinage()
{
    static const std::array<Point, 8> voisins{
        Point{-1, -1}, Point{0, -1}, Point{1, -1}, Point{1, 0}, Point{1, 1}, Point{0, 1}, Point{-1, 1}, Point{-1, 0}};
    return voisins;
}

inline bool horsBorne(Point p, const cv::Mat& img)
{
    return p.y < 0 || p.x < 0 || p.y >= img.rows || p.x >= img.cols;
}

// Fait grandir une région à partir de chaque germe : un voisin est ajouté si son
// niveau de gris est à moins de « seuil » de la moyenne de la région.
inline std::vector<Region> regionsCroissantes(const cv::Mat& img, const std::vector<Point>& germes, double seuil)
{
    std::vector<Region> regions;
    cv::Mat vus{cv::Mat::zeros(img.size(), CV_8U)}; // joue le rôle du dictionnaire Python

    for (const Point& germe : germes)
    {
        if (vus.at<uchar>(germe.y, germe.x) != 0)
            continue; // ce germe appartient déjà à une région

        Region r;
        r.ajouterPoint(germe, img.at<uchar>(germe.y, germe.x));
        vus.at<uchar>(germe.y, germe.x) = 1;
        std::queue<Point> file;
        file.push(germe);

        while (!file.empty())
        {
            const Point point{file.front()};
            file.pop();
            for (const Point& v : voisinage())
            {
                const Point n{point.y + v.y, point.x + v.x};
                if (horsBorne(n, img) || vus.at<uchar>(n.y, n.x) != 0)
                    continue;
                const double niveau{static_cast<double>(img.at<uchar>(n.y, n.x))};
                if (std::abs(niveau - r.moyenne()) < seuil)
                {
                    file.push(n);
                    r.ajouterPoint(n, niveau);
                    vus.at<uchar>(n.y, n.x) = 1;
                }
            }
        }
        regions.push_back(r);
    }
    return regions;
}

// Image des étiquettes : chaque pixel prend la moyenne de sa région (0 = aucune région)
inline cv::Mat etiquettes(const cv::Mat& img, const std::vector<Region>& regions)
{
    cv::Mat labels{cv::Mat::zeros(img.size(), CV_8U)};
    for (const Region& r : regions)
        for (const Point& p : r.points())
            labels.at<uchar>(p.y, p.x) = cv::saturate_cast<uchar>(r.moyenne());
    return labels;
}

// --- Division-fusion ---------------------------------------------------------

// Un bloc homogène produit par la division
struct Bloc
{
    cv::Rect zone;
    double moyenne{0.0};
};

using Predicat = std::function<bool(const cv::Mat&)>;

// Prédicat 1 : écart type inférieur à un seuil
inline Predicat ecartTypeInferieur(double seuil)
{
    return [seuil](const cv::Mat& bloc) {
        cv::Scalar moyenne;
        cv::Scalar ecartType;
        cv::meanStdDev(bloc, moyenne, ecartType);
        return ecartType[0] < seuil;
    };
}

// Prédicat 2 : étendue (max - min) inférieure à un seuil
inline Predicat etendueInferieure(double seuil)
{
    return [seuil](const cv::Mat& bloc) {
        double mini{0.0};
        double maxi{0.0};
        cv::minMaxLoc(bloc, &mini, &maxi);
        return maxi - mini < seuil;
    };
}

// Division (split) : un bloc non homogène est coupé en 4, récursivement.
inline void diviser(const cv::Mat& img, cv::Rect zone, const Predicat& homogene, std::vector<Bloc>& blocs)
{
    if (zone.width <= 0 || zone.height <= 0)
        return;
    if ((zone.width == 1 && zone.height == 1) || homogene(img(zone)))
    {
        blocs.push_back(Bloc{zone, cv::mean(img(zone))[0]});
        return;
    }
    const int w{zone.width / 2};
    const int h{zone.height / 2};
    diviser(img, cv::Rect(zone.x, zone.y, w, h), homogene, blocs);
    diviser(img, cv::Rect(zone.x + w, zone.y, zone.width - w, h), homogene, blocs);
    diviser(img, cv::Rect(zone.x, zone.y + h, w, zone.height - h), homogene, blocs);
    diviser(img, cv::Rect(zone.x + w, zone.y + h, zone.width - w, zone.height - h), homogene, blocs);
}

inline std::vector<Bloc> diviser(const cv::Mat& img, const Predicat& homogene)
{
    std::vector<Bloc> blocs;
    diviser(img, cv::Rect(0, 0, img.cols, img.rows), homogene, blocs);
    return blocs;
}

// Carte des blocs : numéro du bloc auquel appartient chaque pixel
inline cv::Mat carteDesBlocs(cv::Size taille, const std::vector<Bloc>& blocs)
{
    cv::Mat carte(taille, CV_32S, cv::Scalar(0));
    for (std::size_t k{0}; k < blocs.size(); ++k)
        carte(blocs[k].zone).setTo(static_cast<int>(k));
    return carte;
}

// Fusion (merge) : deux blocs voisins sont réunis si leurs moyennes diffèrent de
// moins de « seuil ». Renvoie, pour chaque bloc, le numéro de sa région finale.
inline std::vector<int> fusionner(cv::Size taille, const std::vector<Bloc>& blocs, double seuil,
                                  std::vector<double>& moyennes)
{
    const cv::Mat carte{carteDesBlocs(taille, blocs)};

    // 1. Couples de blocs voisins (qui se touchent par un côté)
    std::set<std::pair<int, int>> voisins;
    for (int y{0}; y < carte.rows; ++y)
        for (int x{0}; x < carte.cols; ++x)
        {
            const int a{carte.at<int>(y, x)};
            if (x + 1 < carte.cols && carte.at<int>(y, x + 1) != a)
                voisins.insert(std::minmax(a, carte.at<int>(y, x + 1)));
            if (y + 1 < carte.rows && carte.at<int>(y + 1, x) != a)
                voisins.insert(std::minmax(a, carte.at<int>(y + 1, x)));
        }

    // 2. Chaque bloc commence seul dans sa région ; on réunit les régions proches.
    std::vector<int> parent(blocs.size());
    std::iota(parent.begin(), parent.end(), 0);
    std::vector<double> aire(blocs.size());
    moyennes.assign(blocs.size(), 0.0);
    for (std::size_t k{0}; k < blocs.size(); ++k)
    {
        aire[k] = static_cast<double>(blocs[k].zone.area());
        moyennes[k] = blocs[k].moyenne;
    }
    const auto racine{[&parent](int k) {
        while (parent[static_cast<std::size_t>(k)] != k)
            k = parent[static_cast<std::size_t>(k)];
        return k;
    }};
    for (const auto& [a, b] : voisins)
    {
        const auto ra{static_cast<std::size_t>(racine(a))};
        const auto rb{static_cast<std::size_t>(racine(b))};
        if (ra == rb || std::abs(moyennes[ra] - moyennes[rb]) >= seuil)
            continue;
        moyennes[ra] = (moyennes[ra] * aire[ra] + moyennes[rb] * aire[rb]) / (aire[ra] + aire[rb]);
        aire[ra] += aire[rb];
        parent[rb] = static_cast<int>(ra);
    }
    std::vector<int> region(blocs.size());
    for (std::size_t k{0}; k < blocs.size(); ++k)
        region[k] = racine(static_cast<int>(k));
    return region;
}

// Image où chaque bloc est rempli par sa moyenne (résultat de la division seule)
inline cv::Mat imageDesBlocs(cv::Size taille, const std::vector<Bloc>& blocs)
{
    cv::Mat sortie(taille, CV_8U, cv::Scalar(0));
    for (const Bloc& b : blocs)
        sortie(b.zone).setTo(cv::saturate_cast<uchar>(b.moyenne));
    return sortie;
}

// Image où chaque bloc est rempli par la moyenne de sa région finale (après fusion)
inline cv::Mat imageDesRegions(cv::Size taille, const std::vector<Bloc>& blocs, const std::vector<int>& region,
                               const std::vector<double>& moyennes)
{
    cv::Mat sortie(taille, CV_8U, cv::Scalar(0));
    for (std::size_t k{0}; k < blocs.size(); ++k)
        sortie(blocs[k].zone).setTo(cv::saturate_cast<uchar>(moyennes[static_cast<std::size_t>(region[k])]));
    return sortie;
}

// Division puis fusion : chaque pixel prend la moyenne de sa région finale
inline cv::Mat splitMerge(const cv::Mat& img, const Predicat& homogene, double seuilFusion)
{
    const std::vector<Bloc> blocs{diviser(img, homogene)};
    std::vector<double> moyennes;
    const std::vector<int> region{fusionner(img.size(), blocs, seuilFusion, moyennes)};
    return imageDesRegions(img.size(), blocs, region, moyennes);
}

// Nombre de régions distinctes après fusion
inline int nombreDeRegions(const std::vector<int>& region)
{
    return static_cast<int>(std::set<int>(region.begin(), region.end()).size());
}

} // namespace seg
