// image_qt.hpp : passer de cv::Mat (OpenCV) à QImage (Qt) et inversement.
#pragma once

#include <opencv2/core.hpp>
#include <opencv2/imgproc.hpp>

#include <QImage>
#include <QPixmap>

namespace images
{
// cv::Mat -> QImage. La copie (.copy()) est indispensable : sans elle, le QImage pointerait
// sur les pixels du cv::Mat, qui peut être détruit avant lui.
inline QImage versQImage(const cv::Mat& mat)
{
    const auto pas{static_cast<qsizetype>(mat.step)};   // nombre d'octets par ligne
    switch (mat.type())
    {
    case CV_8UC1: return QImage{mat.data, mat.cols, mat.rows, pas, QImage::Format_Grayscale8}.copy();
    case CV_8UC3: return QImage{mat.data, mat.cols, mat.rows, pas, QImage::Format_BGR888}.copy();   // OpenCV : B, G, R
    case CV_8UC4: return QImage{mat.data, mat.cols, mat.rows, pas, QImage::Format_ARGB32}.copy();
    default: return QImage{};   // type non géré : image vide (isNull())
    }
}

inline QPixmap versPixmap(const cv::Mat& mat)
{
    return QPixmap::fromImage(versQImage(mat));
}

// QImage -> cv::Mat en niveaux de gris (CV_8UC1).
inline cv::Mat versMatGris(const QImage& image)
{
    const QImage gris{image.convertToFormat(QImage::Format_Grayscale8)};
    const cv::Mat vue(gris.height(), gris.width(), CV_8UC1, const_cast<uchar*>(gris.constBits()),
                      static_cast<std::size_t>(gris.bytesPerLine()));
    return vue.clone();   // même raison : on ne garde pas de pointeur vers les pixels du QImage
}

// Une image de test fabriquée par le programme : un dégradé, un disque clair, un rectangle sombre.
inline cv::Mat imageDeTest(int largeur = 320, int hauteur = 240)
{
    cv::Mat image(hauteur, largeur, CV_8UC1);
    for (int y{0}; y < hauteur; ++y)
        for (int x{0}; x < largeur; ++x)
            image.at<uchar>(y, x) = static_cast<uchar>(x * 255 / largeur);
    cv::circle(image, cv::Point{largeur / 3, hauteur / 2}, hauteur / 4, cv::Scalar{230}, cv::FILLED);
    cv::rectangle(image, cv::Rect{2 * largeur / 3, hauteur / 4, largeur / 5, hauteur / 2}, cv::Scalar{40}, cv::FILLED);
    return image;
}
}   // namespace images
