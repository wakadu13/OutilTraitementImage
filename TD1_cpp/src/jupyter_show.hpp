// jupyter_show.hpp : affiche un cv::Mat sous la cellule, comme plt.imshow.
// A inclure apres jupyter::setupOpenCV() et les en-tetes d'OpenCV.
#pragma once

#include <opencv2/core.hpp>
#include <opencv2/imgcodecs.hpp>
#include <opencv2/imgproc.hpp>

#include <nlohmann/json.hpp>
#include <xeus/xbase64.hpp>
#include <xeus/xinterpreter.hpp>

#include <string>
#include <vector>

// zoom     : agrandit les petites images (pixels bien nets), ex. show(img, 4)
// maxWidth : les grandes images sont reduites a cette largeur pour l'affichage
inline void show(const cv::Mat& img, double zoom = 1.0, int maxWidth = 700) {
    cv::Mat vue = img;
    if (vue.depth() != CV_8U) img.convertTo(vue, CV_8U, 255.0);  // flottant 0..1 -> 0..255
    if (zoom != 1.0) cv::resize(vue, vue, cv::Size(), zoom, zoom, cv::INTER_NEAREST);
    if (vue.cols > maxWidth)
        cv::resize(vue, vue, cv::Size(maxWidth, vue.rows * maxWidth / vue.cols), 0, 0, cv::INTER_AREA);

    std::vector<uchar> png;
    cv::imencode(".png", vue, png);  // le navigateur sait afficher du PNG

    nlohmann::json bundle;
    bundle["image/png"] = xeus::base64encode(std::string(png.begin(), png.end()));
    xeus::get_interpreter().display_data(bundle, nlohmann::json::object(), nlohmann::json::object());
}
