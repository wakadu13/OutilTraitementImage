// TD 1 : structures de donnees d'images et manipulation de couleurs RGB
// Version C++ / OpenCV du notebook "Session TD1.ipynb".
//
// Usage : td1 [dossier_des_images] [--show]
//   Les images produites sont enregistrees dans le dossier sorties/.
//   Avec --show, chaque image s'affiche aussi dans une fenetre.

#include "utilitaires.hpp"

#include <filesystem>
#include <iostream>
#include <string>
#include <vector>

namespace fs = std::filesystem;

static fs::path g_images = "../TD1/image";  // dossier des images du TD
static fs::path g_sorties = "sorties";      // dossier des resultats
static bool g_show = false;

// Equivalent de print(img.shape) : (hauteur, largeur, canaux)
static void printShape(const std::string& nom, const cv::Mat& img) {
    std::cout << "  " << nom << " : shape = (" << img.rows << ", " << img.cols << ", "
              << img.channels() << "), type = " << cv::typeToString(img.type()) << "\n";
}

// Enregistre le resultat d'une question, et l'affiche si --show est donne
static void sortie(const std::string& nom, const cv::Mat& img) {
    u::saveImage((g_sorties / (nom + ".png")).string(), img);
    std::cout << "  -> sorties/" << nom << ".png\n";
    if (g_show) u::printImage(img, nom);
}

static std::string chemin(const std::string& fichier) { return (g_images / fichier).string(); }

static void titre(const std::string& t) { std::cout << "\n== " << t << " ==\n"; }

// ---------------------------------------------------------------------------
// 1. Tableaux et creation d'images
// ---------------------------------------------------------------------------
static void creationImages() {
    titre("Creation d'images");

    // np.zeros((200, 100, 3)) : 200 lignes, 100 colonnes, 3 canaux, tout a zero (noir)
    cv::Mat img = cv::Mat::zeros(200, 100, CV_8UC3);
    printShape("img", img);
    sortie("01_image_noire", img);

    // create_colored_image(height, width, color)
    //   ligne 1 : la fonction recoit la hauteur, la largeur et la couleur
    //   lignes 2 et 3 : cv::Mat(h, w, CV_8UC3, couleur) alloue le tableau ET le remplit
    //   ligne 4 : le cv::Mat est renvoye (seul l'en-tete est copie, pas les pixels)
    const cv::Scalar rouge = u::rgb(255, 0, 0), vert = u::rgb(0, 255, 0), bleu = u::rgb(0, 0, 255);

    // Question : image d'un seul pixel rouge
    cv::Mat pixelRouge = u::createColoredImage(1, 1, rouge);
    printShape("pixelRouge", pixelRouge);
    std::cout << "  contenu (ordre B, G, R) : " << pixelRouge << "\n";
    sortie("02_pixel_rouge", pixelRouge);

    // Question : image verte de 200 pixels de large et 300 pixels de haut
    cv::Mat imgVerte = u::createColoredImage(300, 200, vert);
    printShape("imgVerte", imgVerte);
    // Type d'image : 3 canaux = couleur, 4 = couleur + transparence, 1 = niveaux de gris
    std::cout << "  canaux = " << imgVerte.channels() << " -> image couleur\n";
    sortie("03_image_verte", imgVerte);

    // Question : inserer un carre bleu 100 x 100 dans l'image verte.
    // cv::Rect(x, y, largeur, hauteur) designe une zone ; img(zone) est une vue
    // sur les pixels de l'image, comme img[y:y+h, x:x+w] en NumPy.
    cv::Mat avecCarre = imgVerte.clone();
    avecCarre(cv::Rect(50, 100, 100, 100)).setTo(bleu);
    sortie("04_carre_bleu", avecCarre);

    // Question : image verte 200 de large x 100 de haut avec des lignes verticales
    // rouges espacees de 10 pixels, en commencant par la premiere colonne.
    cv::Mat lignes = u::createColoredImage(100, 200, vert);
    for (int x = 0; x < lignes.cols; x += 10) lignes.col(x).setTo(rouge);  // img[:, ::10] = rouge
    sortie("05_lignes_rouges", lignes);
}

// ---------------------------------------------------------------------------
// 2. Fichiers : repertoire courant, liste, filtrage par extension
// ---------------------------------------------------------------------------
static void listeFichiers() {
    titre("Fichiers");
    std::cout << "  repertoire courant : " << fs::current_path().string() << "\n";  // os.getcwd()

    for (const std::string ext : {".jpg", ".png"}) {  // equivalent de fnmatch '*.jpg' / '*.png'
        for (const auto& entree : fs::directory_iterator(g_images))  // os.listdir()
            if (entree.path().extension() == ext)
                std::cout << "  le fichier " << entree.path().filename().string() << " existe\n";
    }
}

// ---------------------------------------------------------------------------
// 3. Lecture d'images et acces aux pixels
// ---------------------------------------------------------------------------
static void lectureImages() {
    titre("Lecture d'images");

    cv::Mat lena = u::readImage(chemin("lena_1972.jpg"));
    printShape("lena", lena);
    cv::Vec3b p = lena.at<cv::Vec3b>(0, 0);  // pixel (ligne 0, colonne 0), ordre B, G, R
    std::cout << "  lena[0, 0] : R=" << int(p[2]) << " G=" << int(p[1]) << " B=" << int(p[0]) << "\n";
    sortie("06_lena", lena);

    // snake.png possede un 4e canal : la transparence (alpha)
    cv::Mat snake = u::readImage(chemin("snake.png"));
    printShape("snake", snake);
    cv::Vec4b q = snake.at<cv::Vec4b>(0, 0);  // ordre B, G, R, A
    std::cout << "  snake[0, 0] : R=" << int(q[2]) << " G=" << int(q[1]) << " B=" << int(q[0])
              << " A=" << int(q[3]) << "\n";

    // Question : saturer le canal rouge de la Joconde.
    // Version "boucles", comme dans le notebook :
    cv::Mat joconde = u::toBGR(u::readImage(chemin("joconde.jpg")));
    for (int y = 0; y < joconde.rows; ++y)
        for (int x = 0; x < joconde.cols; ++x)
            joconde.at<cv::Vec3b>(y, x)[2] = 255;  // canal 2 = rouge
    // Version courte, sans boucle (equivalent de joconde[:, :, 2] = 255) :
    //   std::vector<cv::Mat> canaux; cv::split(joconde, canaux);
    //   canaux[2].setTo(255); cv::merge(canaux, joconde);
    sortie("07_joconde_rouge", joconde);
}

// ---------------------------------------------------------------------------
// 4. Niveaux de gris et noir et blanc
// ---------------------------------------------------------------------------

// Conversion "a la main" avec la formule du cours : L = 0,2126 R + 0,7152 G + 0,0722 B
static cv::Mat conversionNivGris(const cv::Mat& bgr) {
    cv::Mat gris(bgr.rows, bgr.cols, CV_8UC1);
    for (int y = 0; y < bgr.rows; ++y) {
        const cv::Vec3b* ligne = bgr.ptr<cv::Vec3b>(y);  // pointeur sur la ligne y : rapide
        uchar* dst = gris.ptr<uchar>(y);
        for (int x = 0; x < bgr.cols; ++x)
            dst[x] = cv::saturate_cast<uchar>(0.2126 * ligne[x][2] + 0.7152 * ligne[x][1] +
                                              0.0722 * ligne[x][0]);
    }
    return gris;
}

static void niveauxDeGris() {
    titre("Niveaux de gris");

    for (const std::string nom : {"lena_1972", "joconde"}) {
        cv::Mat img = u::toBGR(u::readImage(chemin(nom + ".jpg")));

        cv::Mat grisMain = conversionNivGris(img);  // formule du cours
        cv::Mat grisCv;                             // equivalent de rgb2gray
        cv::cvtColor(img, grisCv, cv::COLOR_BGR2GRAY);
        printShape(nom + " en gris", grisCv);       // 1 seul canal

        // Noir et blanc : seuillage, chaque pixel devient 0 ou 255
        cv::Mat noirBlanc;
        cv::threshold(grisCv, noirBlanc, 128, 255, cv::THRESH_BINARY);

        sortie("08_" + nom + "_gris_formule", grisMain);
        sortie("08_" + nom + "_gris_opencv", grisCv);
        sortie("08_" + nom + "_noir_blanc", noirBlanc);
    }
}

// ---------------------------------------------------------------------------
// 5. Utilisation des utilitaires
// ---------------------------------------------------------------------------
static void utilitaires() {
    titre("Utilitaires");

    cv::Mat img = u::readImage(chemin("joconde.jpg"));
    cv::Mat gris = u::toIntGray(img);
    auto [mn, mx] = u::getMinMax(gris);
    std::cout << "  min = " << mn << ", max = " << mx << "\n";

    cv::Mat grisFloat = u::toFloatGray(img);
    auto [fmn, fmx] = u::getMinMax(grisFloat);
    std::cout << "  en flottants : min = " << fmn << ", max = " << fmx << "\n";

    sortie("09_comparaison", u::compareImages(img, gris));
    sortie("09_histogramme", u::printHisto(img));

    std::vector<cv::Mat> liste;
    for (const std::string f : {"lena_1972.jpg", "joconde.jpg", "sunset.jpg", "bicycles.jpg",
                                "logo.png", "snake.png", "lena_1972.jpg", "joconde.jpg"})
        liste.push_back(u::toIntGrayFromFile(chemin(f)));
    sortie("09_grille", u::printImagesInGrid(liste));
}

// ---------------------------------------------------------------------------
// 6. Masques et superposition d'images
// ---------------------------------------------------------------------------
static void masques() {
    titre("Masques");

    // Etapes 1 et 2 : image en 3 canaux, entiers 0..255
    cv::Mat img = u::toBGR(u::readImage(chemin("bicycles.jpg")));
    printShape("bicycles", img);

    // Etape 3 : masque des pixels noirs. Un masque est une image a 1 canal qui vaut
    // 255 la ou la condition est vraie et 0 ailleurs (equivalent de (img == 0).all(-1)).
    cv::Mat masqueNoir, masqueNonNoir;
    cv::inRange(img, cv::Scalar(0, 0, 0), cv::Scalar(0, 0, 0), masqueNoir);
    // Etape 4 : masque des pixels non noirs = l'inverse du precedent
    cv::bitwise_not(masqueNoir, masqueNonNoir);

    // Etapes 5 et 6 : le fond noir devient blanc (img[masque] = blanc)
    cv::Mat fondBlanc = img.clone();
    fondBlanc.setTo(u::rgb(255, 255, 255), masqueNoir);
    sortie("10_bicycles_fond_blanc", fondBlanc);

    // Etapes 7 et 8 : le motif (les cyclistes) devient noir
    cv::Mat motif = fondBlanc.clone();
    motif.setTo(u::rgb(0, 0, 0), masqueNonNoir);
    sortie("11_bicycles_motif_noir", motif);

    // Question suivante : integrer le motif dans le coucher de soleil
    // 1. redimensionner le fond. Attention : cv::Size(largeur, hauteur),
    //    alors que skimage.transform.resize prend (hauteur, largeur).
    cv::Mat fond = u::toBGR(u::readImage(chemin("sunset.jpg")));
    cv::resize(fond, fond, cv::Size(motif.cols, motif.rows));

    // 2. fusion par multiplication : on passe en flottants entre 0 et 1,
    //    le blanc du motif (1) laisse passer le fond, le noir (0) l'efface.
    cv::Mat fondF, motifF;
    fond.convertTo(fondF, CV_32F, 1.0 / 255.0);
    motif.convertTo(motifF, CV_32F, 1.0 / 255.0);
    cv::Mat fusion = fondF.mul(motifF);  // operateur * de NumPy (pixel a pixel)
    sortie("12_cyclistes_sur_sunset", fusion);
}

// ---------------------------------------------------------------------------
// 7. Transparence
// ---------------------------------------------------------------------------
static void transparence(const std::string& fichierPremierPlan, double facteur,
                         const std::string& nomSortie) {
    titre("Transparence : " + fichierPremierPlan);

    // 1 a 3 : charger le fond (RGB) et le premier plan (RGBA), en flottants entre 0 et 1
    cv::Mat background, foreground;
    u::toBGR(u::readImage(chemin("sunset.jpg"))).convertTo(background, CV_32F, 1.0 / 255.0);
    cv::Mat brut = u::readImage(chemin(fichierPremierPlan));
    if (brut.channels() != 4) throw std::runtime_error(fichierPremierPlan + " n'a pas de canal alpha");
    brut.convertTo(foreground, CV_32F, 1.0 / 255.0);

    // 4 : grossir le premier plan (il doit encore tenir dans le fond une fois place)
    cv::resize(foreground, foreground, cv::Size(), facteur, facteur);
    // 5 : fond de hauteur 1000 et de largeur 2000
    cv::resize(background, background, cv::Size(2000, 1000));
    printShape("background", background);
    printShape("foreground", foreground);

    // 6 : image temporaire a 4 canaux, de la taille du fond, entierement transparente,
    //     dans laquelle on place le premier plan a partir de (100, 100)
    const int x = 100, y = 100;
    cv::Mat gabarit = cv::Mat::zeros(background.rows, background.cols, CV_32FC4);
    foreground.copyTo(gabarit(cv::Rect(x, y, foreground.cols, foreground.rows)));

    // 8 : masque de transparence = le canal alpha recopie sur 3 canaux
    //     (np.stack([template[:, :, 3]] * 3, axis=2))
    std::vector<cv::Mat> canaux;
    cv::split(gabarit, canaux);  // canaux[0..2] = B, G, R ; canaux[3] = alpha
    cv::Mat mask, premierPlan;
    cv::merge(std::vector<cv::Mat>{canaux[3], canaux[3], canaux[3]}, mask);
    cv::merge(std::vector<cv::Mat>{canaux[0], canaux[1], canaux[2]}, premierPlan);

    // 9 : masque inverse et fusion : resultat = fond * (1 - alpha) + premier plan * alpha
    cv::Mat invMask = cv::Scalar(1.0, 1.0, 1.0) - mask;
    cv::Mat result = background.mul(invMask) + premierPlan.mul(mask);

    // 10 : visualiser
    sortie(nomSortie, result);
}

int main(int argc, char** argv) {
    for (int i = 1; i < argc; ++i) {
        std::string arg = argv[i];
        if (arg == "--show") g_show = true;
        else g_images = arg;
    }

    try {
        if (!fs::is_directory(g_images))
            throw std::runtime_error("Dossier d'images introuvable : " + g_images.string());
        fs::create_directories(g_sorties);

        creationImages();
        listeFichiers();
        lectureImages();
        niveauxDeGris();
        utilitaires();
        masques();
        transparence("logo.png", 3.0, "13_logo_sur_sunset");
        transparence("snake.png", 1.5, "14_snake_sur_sunset");
    } catch (const std::exception& e) {
        std::cerr << "Erreur : " << e.what() << "\n";
        return 1;
    }

    std::cout << "\nTermine : les images sont dans " << fs::absolute(g_sorties).string() << "\n";
    return 0;
}
