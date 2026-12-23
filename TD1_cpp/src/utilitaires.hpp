// utilitaires.hpp : equivalent C++ / OpenCV de TD1/utilitaires.py
//
// Rappels par rapport a NumPy / scikit-image :
//   - une image est un cv::Mat ; img.rows = hauteur, img.cols = largeur,
//     img.channels() = 1 (gris), 3 (couleur) ou 4 (couleur + transparence)
//   - OpenCV range les canaux dans l'ordre B, G, R (et non R, G, B)
//   - CV_8U  = entiers 0..255 (uint8), CV_32F = flottants (ici entre 0 et 1)
#pragma once

#include <opencv2/core.hpp>
#include <opencv2/highgui.hpp>
#include <opencv2/imgcodecs.hpp>
#include <opencv2/imgproc.hpp>

#include <algorithm>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace u {

// Couleur donnee en R, G, B comme dans le TD, rangee en B, G, R pour OpenCV.
inline cv::Scalar rgb(int r, int g, int b) { return cv::Scalar(b, g, r); }

// 1) Lire une image telle qu'elle est dans le fichier (transparence comprise)
inline cv::Mat readImage(const std::string& fname) {
    cv::Mat img = cv::imread(fname, cv::IMREAD_UNCHANGED);
    if (img.empty()) throw std::runtime_error("Impossible de lire " + fname);
    return img;
}

// 2) Creer une image unie de hauteur et largeur donnees
inline cv::Mat createColoredImage(int height, int width, const cv::Scalar& color) {
    return cv::Mat(height, width, CV_8UC3, color);
}

// 3) Recuperer le min et le max de l'image (tous canaux confondus)
inline std::pair<double, double> getMinMax(const cv::Mat& img) {
    double mn = 0, mx = 0;
    cv::minMaxLoc(img.reshape(1), &mn, &mx);  // reshape(1) : vue a 1 canal
    return {mn, mx};
}

// Supprimer la transparence (equivalent de rgba2rgb) : 4 canaux -> 3 canaux
inline cv::Mat toBGR(const cv::Mat& img) {
    cv::Mat out;
    if (img.channels() == 4)      cv::cvtColor(img, out, cv::COLOR_BGRA2BGR);
    else if (img.channels() == 1) cv::cvtColor(img, out, cv::COLOR_GRAY2BGR);
    else                          out = img.clone();
    return out;
}

// 4) Conversion en niveaux de gris, entiers de 0 a 255
inline cv::Mat toIntGray(const cv::Mat& img) {
    cv::Mat gray;
    if (img.channels() == 4)      cv::cvtColor(img, gray, cv::COLOR_BGRA2GRAY);
    else if (img.channels() == 3) cv::cvtColor(img, gray, cv::COLOR_BGR2GRAY);
    else                          gray = img.clone();
    if (gray.depth() != CV_8U) gray.convertTo(gray, CV_8U, 255.0);  // flottant 0..1 -> 0..255
    return gray;
}

// 5) Conversion en niveaux de gris, flottants de 0 a 1
inline cv::Mat toFloatGray(const cv::Mat& img) {
    cv::Mat gray = toIntGray(img), out;
    gray.convertTo(out, CV_32F, 1.0 / 255.0);
    return out;
}

// 6) Niveaux de gris 0..255 directement a partir d'un nom de fichier
inline cv::Mat toIntGrayFromFile(const std::string& fname) {
    return toIntGray(readImage(fname));
}

// 7) et 8) Afficher une image dans une fenetre (attend une touche).
// imshow affiche une image a 1 canal en gris : pas besoin de cmap.
inline void printImage(const cv::Mat& img, const std::string& title = "image") {
    cv::imshow(title, img);
    cv::waitKey(0);
    cv::destroyWindow(title);
}
inline void printImageGray(const cv::Mat& img, const std::string& title = "image") {
    printImage(toIntGray(img), title);
}

// 10) Mettre deux images cote a cote pour les comparer (meme hauteur imposee)
inline cv::Mat compareImages(const cv::Mat& img1, const cv::Mat& img2) {
    cv::Mat a = toBGR(img1), b = toBGR(img2), out;
    if (b.rows != a.rows)
        cv::resize(b, b, cv::Size(b.cols * a.rows / b.rows, a.rows));
    cv::hconcat(a, b, out);
    return out;
}

// 11) Histogramme des niveaux de gris, rendu sous forme d'image 256 x 200
inline cv::Mat printHisto(const cv::Mat& img) {
    cv::Mat gray = toIntGray(img), hist;
    int histSize = 256, channel = 0;
    float range[] = {0.f, 256.f};
    const float* ranges[] = {range};
    cv::calcHist(&gray, 1, &channel, cv::Mat(), hist, 1, &histSize, ranges);
    cv::normalize(hist, hist, 0, 200, cv::NORM_MINMAX);

    cv::Mat plot(200, 256, CV_8UC3, cv::Scalar(255, 255, 255));
    for (int i = 0; i < 256; ++i)
        cv::line(plot, {i, 199}, {i, 199 - cvRound(hist.at<float>(i))}, cv::Scalar(120, 60, 0));
    return plot;
}

// 12) Sauvegarder une image (format deduit de l'extension)
inline void saveImage(const std::string& fname, const cv::Mat& img) {
    cv::Mat out = img;
    if (img.depth() != CV_8U) img.convertTo(out, CV_8U, 255.0);  // flottant 0..1 -> 0..255
    if (!cv::imwrite(fname, out)) throw std::runtime_error("Impossible d'ecrire " + fname);
}

// 13) Assembler des images dans une grille (2 lignes x 4 colonnes par defaut)
inline cv::Mat printImagesInGrid(const std::vector<cv::Mat>& imgList, int rows = 2, int cols = 4,
                                 cv::Size cell = cv::Size(200, 200)) {
    cv::Mat grid(rows * cell.height, cols * cell.width, CV_8UC3, cv::Scalar(255, 255, 255));
    int n = std::min<int>(static_cast<int>(imgList.size()), rows * cols);
    for (int i = 0; i < n; ++i) {
        cv::Mat small;
        cv::resize(toBGR(imgList[i]), small, cell);
        small.copyTo(grid(cv::Rect((i % cols) * cell.width, (i / cols) * cell.height,
                                   cell.width, cell.height)));
    }
    return grid;
}

}  // namespace u
