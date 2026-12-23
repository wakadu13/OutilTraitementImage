// outils.hpp : fonctions communes aux exercices de traitement d'image (phase 3).
// A placer dans le dossier exercices/, a cote des fichiers .cpp.
#pragma once

#include <opencv2/core.hpp>
#include <opencv2/highgui.hpp>
#include <opencv2/imgcodecs.hpp>
#include <opencv2/imgproc.hpp>

#include <cstdlib>
#include <filesystem>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

const std::string IMAGES = "../TD1/image/";      // dossier des images, vu depuis TD1_cpp

// Lit une image couleur (3 canaux B, G, R) ; lance une exception si le fichier est illisible.
inline cv::Mat charger(const std::string& fichier) {
    cv::Mat img = cv::imread(IMAGES + fichier, cv::IMREAD_COLOR);
    if (img.empty()) throw std::runtime_error("Impossible de lire " + IMAGES + fichier);
    return img;
}

// Vrai si la variable d'environnement SANS_FENETRE existe : aucune fenetre n'est alors ouverte.
inline bool sansFenetre() { return std::getenv("SANS_FENETRE") != nullptr; }

// Enregistre l'image dans sorties/<nom>.png et l'affiche dans une fenetre.
inline void montrer(const std::string& nom, const cv::Mat& img) {
    cv::Mat vue = img;
    if (img.depth() != CV_8U) img.convertTo(vue, CV_8U, 255.0);     // flottants 0..1 -> entiers 0..255
    std::filesystem::create_directories("sorties");
    cv::imwrite("sorties/" + nom + ".png", vue);
    if (!sansFenetre()) cv::imshow(nom, vue);
}

// A appeler a la fin de main : garde les fenetres ouvertes jusqu'a l'appui sur une touche.
inline void attendre() {
    if (!sansFenetre()) cv::waitKey(0);
}

// Place plusieurs images cote a cote, ramenees a la meme hauteur (pratique pour comparer).
inline cv::Mat coteACote(const std::vector<cv::Mat>& images, int hauteur = 300) {
    std::vector<cv::Mat> pretes;
    for (const cv::Mat& img : images) {
        cv::Mat c = img.clone();
        if (c.channels() == 1) cv::cvtColor(c, c, cv::COLOR_GRAY2BGR);
        cv::resize(c, c, cv::Size(c.cols * hauteur / c.rows, hauteur));
        pretes.push_back(c);
    }
    cv::Mat resultat;
    cv::hconcat(pretes, resultat);
    return resultat;
}
