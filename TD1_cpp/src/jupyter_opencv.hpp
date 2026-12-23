// jupyter_opencv.hpp : rend OpenCV utilisable dans un notebook C++ (noyau xeus-cpp).
//
// Dans un programme compile, c'est CMake qui indique ou sont les en-tetes et les
// bibliotheques d'OpenCV. Dans un notebook il n'y a pas de CMake : on le dit
// soi-meme a l'interpreteur, une fois, dans la premiere cellule.
//
// A inclure AVANT tout #include <opencv2/...>.
#pragma once

#include <CppInterOp/CppInterOp.h>

#include <cstdlib>
#include <filesystem>
#include <iostream>
#include <string>
#include <vector>

namespace jupyter {

// Cherche OpenCV dans l'environnement du projet (.pixi) et le charge.
inline bool setupOpenCV(const std::vector<std::string>& modules = {"core", "imgproc", "imgcodecs"}) {
    namespace fs = std::filesystem;
    const char* env = std::getenv("CONDA_PREFIX");  // defini par "pixi run"
    if (!env) {
        std::cout << "CONDA_PREFIX n'est pas defini : lancer Jupyter avec \"pixi run notebook\"\n";
        return false;
    }
    const fs::path prefix(env);

    // 1. Dossier des en-tetes : celui qui contient opencv2/core.hpp
    //    (include/ sous Linux et macOS, Library/include/ sous Windows)
    fs::path includeDir;
    for (const char* base : {"include", "Library/include"})
        for (const char* sub : {"opencv5", "opencv4", ""}) {
            fs::path candidat = prefix / base / sub;
            if (includeDir.empty() && fs::exists(candidat / "opencv2" / "core.hpp")) includeDir = candidat;
        }
    if (includeDir.empty()) {
        std::cout << "En-tetes d'OpenCV introuvables dans " << prefix.string() << "\n";
        return false;
    }
    Cpp::AddIncludePath(includeDir.string().c_str());
    std::cout << "En-tetes : " << includeDir.string() << "\n";

    // 2. Bibliotheques : libopencv_core.so, libopencv_core.dylib ou opencv_core<version>.dll
    bool ok = true;
    for (const std::string& m : modules) {
        fs::path trouvee;
        for (const char* dir : {"lib", "Library/bin"}) {
            if (!trouvee.empty() || !fs::is_directory(prefix / dir)) continue;
            for (const auto& entree : fs::directory_iterator(prefix / dir)) {
                const std::string nom = entree.path().filename().string();
                const std::string ext = entree.path().extension().string();
                const bool bonNom = nom.rfind("libopencv_" + m + ".", 0) == 0 ||   // Linux, macOS
                                    (nom.rfind("opencv_" + m, 0) == 0 && ext == ".dll");  // Windows
                if (bonNom && (ext == ".so" || ext == ".dylib" || ext == ".dll")) {
                    trouvee = entree.path();
                    break;
                }
            }
        }
        const bool charge = !trouvee.empty() && Cpp::LoadLibrary(trouvee.string().c_str());
        std::cout << (charge ? "Chargee  : " : "ECHEC    : ") << "opencv_" << m
                  << (trouvee.empty() ? " (introuvable)" : " (" + trouvee.filename().string() + ")") << "\n";
        ok = ok && charge;
    }
    return ok;
}

}  // namespace jupyter
