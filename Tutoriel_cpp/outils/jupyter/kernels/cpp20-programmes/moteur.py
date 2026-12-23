"""Moteur du noyau « C++20 (programmes) » : compile et exécute une cellule.

Chaque cellule est un vrai programme, compilé par clang++ puis exécuté, comme
dans un terminal. Ce module ne dépend pas de Jupyter (voir noyau_cpp.py).

Lignes spéciales, à placer en tête de cellule (pour le C++, des commentaires) :
    //@ entree 7 2         texte envoyé à std::cin (répétable : une ligne chacune)
    //@ options -O2        options de compilation supplémentaires
    //@ arguments a b      arguments de la ligne de commande (argv)
    //@ memoire            active AddressSanitizer et UBSan
    //@ temps 60           limite de temps de calcul en secondes (10 par défaut)
    //@ verifier 1.3       compare la sortie avec celle du corrigé de l'exercice
    //@ fichier io.hpp     la suite de la cellule va dans ce fichier
    //@ bibliotheque qt    ajoute une bibliothèque : opencv, sqlite ou qt (plusieurs possibles)
    //@ fenetre            (avec qt) ouvre une vraie fenêtre au lieu de travailler hors écran
"""
import os
import re
import resource
import selectors
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

OPTIONS = ["-std=c++20", "-g", "-O0", "-Wall", "-Wextra", "-Wpedantic", "-Wshadow",
           "-Wconversion", "-Wsign-conversion", "-fcolor-diagnostics"]
MEMOIRE = ["-fsanitize=address,undefined", "-fno-omit-frame-pointer"]
SORTIE_MAX = 100_000  # octets : arrête les boucles infinies qui affichent
IMAGES = (".png", ".jpg", ".jpeg")
IMAGES_MAX, IMAGE_OCTETS_MAX = 8, 8_000_000

# Bibliothèques de l'environnement (//@ bibliotheque ...) : dossiers d'en-têtes sous include/
# (le premier qui existe), options de compilation, bibliothèques à lier.
BIBLIOTHEQUES = {
    "opencv": {"entetes": [["opencv5", "opencv4"]], "lier": ["opencv_core", "opencv_imgproc", "opencv_imgcodecs"]},
    "sqlite": {"lier": ["sqlite3"]},
    "qt": {"entetes": [["qt6"], ["qt6/QtCore"], ["qt6/QtGui"], ["qt6/QtWidgets"], ["qt6/QtSql"]],
           "options": ["-fPIC"], "lier": ["Qt6Widgets", "Qt6Gui", "Qt6Sql", "Qt6Core"]},
}
SYNONYMES = {"opencv4": "opencv", "opencv5": "opencv", "cv": "opencv", "sqlite3": "sqlite",
             "qt6": "qt", "qtwidgets": "qt", "qtsql": "qt"}

ENTETES = """algorithm array bitset cassert cctype chrono cmath compare concepts cstddef
cstdint cstdlib exception filesystem format fstream functional iomanip iostream iterator
limits map memory numbers numeric optional random ranges set span sstream stdexcept string
string_view tuple type_traits unordered_map utility variant vector""".split()


class ErreurCellule(Exception):
    """Directive mal écrite."""


@dataclass
class Cellule:
    fichiers: dict = field(default_factory=dict)
    entree: list = field(default_factory=list)
    options: list = field(default_factory=list)
    arguments: list = field(default_factory=list)
    memoire: bool = False
    temps: int = 10
    verifier: str = ""
    notes: list = field(default_factory=list)  # (fait | refaire | bilan, numéro)
    bibliotheques: list = field(default_factory=list)
    fenetre: bool = False
    progression: bool = False


def analyser(code):
    """Sépare les directives //@ du code ; garde les numéros de ligne."""
    c = Cellule()
    nom, lignes = "cellule.cpp", []

    def ranger():
        texte = "\n".join(lignes) + "\n"
        if texte.strip() or nom != "cellule.cpp":
            c.fichiers[nom] = texte

    for ligne in code.split("\n"):
        m = re.match(r"\s*//@\s*(\S+)\s?(.*)$", ligne)
        if not m:
            lignes.append(ligne)
            continue
        mot, reste = sans_accents(m[1].lower()), m[2].rstrip()
        if mot == "fichier":
            ranger()
            nom, lignes = reste.strip(), []
            if not re.fullmatch(r"[\w.-]+(/[\w.-]+)*", nom) or ".." in nom:
                raise ErreurCellule(f"Nom de fichier invalide : « {nom} »")
            continue
        lignes.append("")
        if mot == "entree":
            c.entree.append(reste)
        elif mot == "options":
            c.options += reste.split()
        elif mot == "arguments":
            c.arguments += reste.split()
        elif mot == "memoire":
            c.memoire = True
        elif mot == "temps":
            if not reste.strip().isdigit():
                raise ErreurCellule("Écris par exemple : //@ temps 60")
            c.temps = int(reste)
        elif mot == "verifier":
            c.verifier = reste.strip()
        elif mot in ("fait", "refaire", "bilan"):
            numeros = reste.upper().split()
            if not numeros or (mot == "bilan" and len(numeros) > 1):
                raise ErreurCellule(f"Écris par exemple : //@ {mot} 1.3")
            c.notes += [(mot, n) for n in numeros]
        elif mot == "progression":
            c.progression = True
        elif mot in ("bibliotheque", "bibliotheques"):
            for b in sans_accents(reste.lower()).replace(",", " ").split():
                b = SYNONYMES.get(b, b)
                if b not in BIBLIOTHEQUES:
                    raise ErreurCellule(f"Bibliothèque inconnue : « {b} ». Disponibles : {', '.join(BIBLIOTHEQUES)}")
                if b not in c.bibliotheques:
                    c.bibliotheques.append(b)
            if not c.bibliotheques:
                raise ErreurCellule("Écris par exemple : //@ bibliotheque opencv")
        elif mot == "fenetre":
            c.fenetre = True
        else:
            raise ErreurCellule(f"Directive inconnue : //@ {mot}\nConnues : entree, options, arguments, "
                                "memoire, temps, verifier, fichier, bibliotheque, fenetre, fait, refaire, "
                                "bilan, progression")
    ranger()
    return c


def sans_accents(texte):
    return "".join(c for c in unicodedata.normalize("NFD", texte) if not unicodedata.combining(c))


def prefixe():
    """Dossier de l'environnement (pixi) qui contient include/ et lib/."""
    return Path(os.environ.get("CONDA_PREFIX") or sys.prefix)


def options_bibliotheques(noms):
    """Options de compilation et d'édition de liens pour //@ bibliotheque."""
    if not noms:
        return [], []
    racine = prefixe()
    avant = [f"-isystem{racine / 'include'}"]
    apres = [f"-L{racine / 'lib'}", f"-Wl,-rpath,{racine / 'lib'}"]
    for nom in noms:
        b = BIBLIOTHEQUES[nom]
        for candidats in b.get("entetes", []):
            dossier = next((racine / "include" / c for c in candidats if (racine / "include" / c).is_dir()), None)
            if dossier is None:
                raise ErreurCellule(f"La bibliothèque « {nom} » n'est pas installée dans l'environnement.")
            avant.append(f"-isystem{dossier}")
        avant += b.get("options", [])
        apres += [f"-l{l}" for l in b["lier"]]
    return avant, apres


def preparer_qt(fichiers, dossier):
    """Lance moc sur les fichiers qui déclarent Q_OBJECT. Renvoie (sources en plus, messages).

    En-tête x.hpp : moc_x.cpp est compilé avec le reste. Source x.cpp : x.moc est créé, à inclure
    en fin de fichier (#include "x.moc"), comme dans un projet CMake avec AUTOMOC.
    """
    moc = next((m for m in (prefixe() / "lib/qt6/moc", prefixe() / "lib/qt6/libexec/moc") if m.exists()), None)
    en_plus, messages = [], ""
    for nom, texte in fichiers.items():
        if not re.search(r"\bQ_OBJECT\b", sans_commentaires(texte)):
            continue
        if moc is None:
            return [], "moc (Qt) est introuvable dans l'environnement.\n"
        source = nom.endswith((".cpp", ".cc", ".cxx"))
        base = re.sub(r"\.\w+$", "", Path(nom).name)
        cible = str(Path(nom).with_name(f"{base}.moc" if source else f"moc_{base}.cpp"))
        r = subprocess.run([str(moc), nom, "-o", cible], cwd=dossier, stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, errors="replace")
        messages += r.stderr
        if r.returncode == 0 and not source:
            en_plus.append(cible)
        if source and f'"{base}.moc"' not in texte:
            messages += (f'{nom} : une classe avec Q_OBJECT dans un .cpp demande la ligne  #include "{base}.moc"  '
                         "tout à la fin du fichier.\n")
    return en_plus, messages


def sans_commentaires(code):
    motif = r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"'
    return re.sub(motif, lambda m: m[0] if m[0][0] == '"' else " ", code, flags=re.S)


def a_un_main(code):
    return re.search(r"\b(int|auto)\s+main\s*\(", sans_commentaires(code)) is not None


def compiler(fichiers, dossier, options, bibliotheques=(), inclure=None):
    """bibliotheques : noms de BIBLIOTHEQUES ; inclure : dossier d'en-têtes en plus (celui du notebook)."""
    for nom, texte in fichiers.items():
        chemin = dossier / nom
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text(texte, encoding="utf-8")
    sources = [n for n in fichiers if n.endswith((".cpp", ".cc", ".cxx"))]
    compilateur = shutil.which("x86_64-conda-linux-gnu-clang++") or shutil.which("clang++")
    if not compilateur:
        return False, "clang++ est introuvable : lance Jupyter avec lancer_jupyter.bat\n"
    avant, apres = options_bibliotheques(bibliotheques)
    avis = ""
    if "qt" in bibliotheques:
        en_plus, avis = preparer_qt(fichiers, dossier)
        sources += en_plus
    chemins = ["-I."] + ([f"-I{inclure}"] if inclure else [])
    r = subprocess.run([compilateur, *OPTIONS, *avant, *options, *chemins, *sources, "-o", "programme", *apres],
                       cwd=dossier, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace")
    return r.returncode == 0, avis + r.stderr


def envelopper(code):
    """Met un fragment sans main() dans un main(), pour pouvoir l'essayer."""
    inclusions, corps = [], []
    for ligne in code.split("\n"):
        est_include = re.match(r"\s*#\s*include\b", ligne)
        inclusions.append(ligne if est_include else "")
        corps.append("" if est_include else ligne)
    entetes = "\n".join(f"#include <{e}>" for e in ENTETES)
    return (f'{entetes}\n#line 1 "cellule.cpp"\n' + "\n".join(inclusions)
            + '\nint main() {\n#line 1 "cellule.cpp"\n' + "\n".join(corps) + "\n}\n")


def construire(cellule, dossier, inclure=None):
    """Compile. Renvoie (ok, messages, executable : bool)."""
    options = cellule.options + (MEMOIRE if cellule.memoire else [])
    plus = {"bibliotheques": cellule.bibliotheques, "inclure": inclure}
    if any(a_un_main(t) for t in cellule.fichiers.values()) or len(cellule.fichiers) != 1:
        ok, messages = compiler(cellule.fichiers, dossier, options, **plus)
        return ok, messages, ok

    # Fragment : d'abord comme contenu de main(), sinon comme définitions globales.
    nom, code = next(iter(cellule.fichiers.items()))
    souple = options + ["-Wno-unused"]
    ok, messages = compiler({"cellule.cpp": envelopper(code)}, dossier, souple, **plus)
    if ok:
        return True, messages, True
    entetes = "\n".join(f"#include <{e}>" for e in ENTETES)
    ok2, messages2 = compiler(
        {"cellule.cpp": f'{entetes}\n#line 1 "{nom}"\n{code}\nint main() {{}}\n'}, dossier, souple, **plus)
    if ok2:
        return True, messages2, False
    # Deux échecs : on montre l'essai le plus proche d'un code correct.
    moins = min((messages, messages2), key=lambda m: len(re.findall(r"error:", m)))
    return False, moins, False


def attend_le_clavier(pid):
    """Vrai si le programme est bloqué dans read(0, ...)."""
    try:
        champs = Path(f"/proc/{pid}/syscall").read_text().split()
        return champs[0] == "0" and int(champs[1], 16) == 0
    except (OSError, IndexError, ValueError):
        return False


def images_du_dossier(dossier):
    """{chemin: (date, taille)} des images d'un dossier (pas de ses sous-dossiers)."""
    etat = {}
    for f in Path(dossier).iterdir():
        if f.suffix.lower() in IMAGES and f.is_file():
            s = f.stat()
            etat[f] = (s.st_mtime_ns, s.st_size)
    return etat


def images_nouvelles(dossier, avant):
    """Images créées ou modifiées depuis l'état `avant`, de la plus ancienne à la plus récente."""
    apres = images_du_dossier(dossier)
    return sorted((f for f, e in apres.items() if avant.get(f) != e), key=lambda f: (apres[f][0], f.name))


def executer(dossier, cwd, entree=None, temps=10, memoire=False, sur_sortie=None, demander=None,
             arguments=(), qt=False, fenetre=False):
    """Exécute ./programme. Renvoie (code_retour, sortie standard, raison d'arrêt).

    qt        : programme Qt ; sans `fenetre`, il travaille hors écran (aucune fenêtre ne s'ouvre)

    entree    : texte complet de std::cin, ou None pour le demander au fur et à mesure
    sur_sortie: fonction (flux, texte) appelée en direct, flux = "stdout" ou "stderr"
    demander  : fonction sans argument qui renvoie une ligne tapée, ou None (fin de saisie)
    """
    def limites():
        resource.setrlimit(resource.RLIMIT_CPU, (temps, temps + 1))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_FSIZE, (50_000_000, 50_000_000))
        if not memoire and not fenetre:  # ASan et les pilotes graphiques réservent d'énormes plages d'adresses
            resource.setrlimit(resource.RLIMIT_AS, (4 << 30, 4 << 30))

    env = dict(os.environ)
    symboles = shutil.which("llvm-symbolizer") or shutil.which("addr2line")
    if symboles:
        env["ASAN_OPTIONS"] = f"external_symbolizer_path={symboles}:allow_addr2line=1:print_legend=0"
        env["UBSAN_OPTIONS"] = f"external_symbolizer_path={symboles}:allow_addr2line=1:print_stacktrace=0"
    if qt:
        env["QT_PLUGIN_PATH"] = str(prefixe() / "lib/qt6/plugins")
        if fenetre:
            env.pop("QT_QPA_PLATFORM", None)
        else:
            env["QT_QPA_PLATFORM"] = "offscreen"
            env["QT_LOGGING_RULES"] = "qt.qpa.*=false"
    p = subprocess.Popen(["./programme", *arguments], executable=str(dossier / "programme"), cwd=cwd, env=env, stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         start_new_session=True, preexec_fn=limites)
    sortie, total, raison = [], 0, ""
    # Hors écran, personne ne peut fermer la fenêtre : un app.exec() oublié tournerait sans fin.
    echeance = time.monotonic() + max(3 * temps, 30) if qt and not fenetre else None
    rapport = RapportMemoire(str(dossier))
    decodeurs = {p.stdout: ("stdout", bytearray()), p.stderr: ("stderr", bytearray())}

    def emettre(flux, tampon, fin=False):
        if memoire and flux == "stderr":  # ligne par ligne, pour filtrer le rapport
            coupe = len(tampon) if fin else tampon.rfind(b"\n") + 1
            texte = bytes(tampon[:coupe]).decode("utf-8", "replace")
            del tampon[:coupe]
            texte = rapport.filtrer(texte)
            if texte and sur_sortie:
                sur_sortie(flux, texte)
            return
        if qt and not fenetre and flux == "stderr":  # ligne par ligne, sans les avis du mode hors écran
            coupe = len(tampon) if fin else tampon.rfind(b"\n") + 1
            lignes = bytes(tampon[:coupe]).decode("utf-8", "replace").splitlines(keepends=True)
            del tampon[:coupe]
            texte = "".join(x for x in lignes if "This plugin does not support" not in x)
            if texte and sur_sortie:
                sur_sortie(flux, texte)
            return
        # Ne coupe pas un caractère UTF-8 arrivé en deux morceaux.
        coupe = len(tampon)
        if not fin:
            for i in range(1, min(4, len(tampon) + 1)):
                octet = tampon[-i]
                if octet & 0xC0 == 0x80:
                    continue
                besoin = 4 if octet >= 0xF0 else 3 if octet >= 0xE0 else 2 if octet >= 0xC0 else 1
                if besoin > i:
                    coupe -= i
                break
        texte = bytes(tampon[:coupe]).decode("utf-8", "replace")
        del tampon[:coupe]
        if texte:
            if flux == "stdout":
                sortie.append(texte)
            if sur_sortie:
                sur_sortie(flux, texte)

    try:
        with selectors.DefaultSelector() as sel:
            for tube in decodeurs:
                sel.register(tube, selectors.EVENT_READ)
            if entree is not None:
                try:
                    p.stdin.write(entree.encode())
                    p.stdin.close()
                except BrokenPipeError:
                    pass
            while sel.get_map():
                prets = sel.select(timeout=0.05)
                for cle, _ in prets:
                    donnees = os.read(cle.fileobj.fileno(), 65536)
                    flux, tampon = decodeurs[cle.fileobj]
                    tampon += donnees
                    emettre(flux, tampon, fin=not donnees)
                    if not donnees:
                        sel.unregister(cle.fileobj)
                    total += len(donnees)
                if total > SORTIE_MAX:
                    raison = "sortie"
                    break
                if echeance and time.monotonic() > echeance:
                    raison = "attente"
                    break
                if not prets and entree is None and not p.stdin.closed and attend_le_clavier(p.pid):
                    ligne = demander() if demander else None
                    try:
                        if ligne is None:
                            p.stdin.close()
                        else:
                            p.stdin.write((ligne + "\n").encode())
                            p.stdin.flush()
                    except BrokenPipeError:
                        pass
        if raison:
            os.killpg(p.pid, signal.SIGKILL)
        code = p.wait()
    finally:
        if p.poll() is None:
            os.killpg(p.pid, signal.SIGKILL)
            p.wait()
        for tube in (p.stdin, p.stdout, p.stderr):
            try:
                tube.close()
            except BrokenPipeError:
                pass
    if code == -signal.SIGXCPU or (code == -signal.SIGKILL and not raison):
        raison = "temps"
    return code, "".join(sortie), raison


# --- Rapports d'AddressSanitizer ----------------------------------------------

class RapportMemoire:
    """Garde l'essentiel d'un rapport : le type d'erreur et les lignes de la cellule."""

    TYPES = [
        ("heap-use-after-free", "tu utilises une zone mémoire déjà libérée (pointeur ou référence pendante)."),
        ("heap-buffer-overflow", "tu sors des limites d'un tableau alloué dynamiquement (ou d'un std::vector)."),
        ("stack-buffer-overflow", "tu sors des limites d'un tableau local."),
        ("global-buffer-overflow", "tu sors des limites d'un tableau global ou d'une chaîne littérale."),
        ("stack-use-after", "tu utilises une variable locale qui n'existe plus (référence ou pointeur pendant)."),
        ("double-free", "tu libères deux fois la même zone (delete en double, ou copie superficielle)."),
        ("alloc-dealloc-mismatch", "new va avec delete, new[] avec delete[]."),
        ("stack-overflow", "la pile est pleine : récursion sans fin ?"),
        ("detected memory leaks", "fuite : un new n'a pas son delete."),
        ("SEGV", "accès à une adresse interdite (pointeur nul ?)."),
    ]

    def __init__(self, dossier):
        self.dossier, self.actif, self.muet = dossier, False, False

    def filtrer(self, texte):
        garde = []
        for ligne in texte.splitlines(keepends=True):
            if re.search(r"ERROR: (Address|Leak)Sanitizer", ligne):
                self.actif = True
                garde.append(re.sub(r"^==\d+==", "", ligne))
                garde += [f"💡 {aide}\n" for t, aide in self.TYPES if t in ligne][:1]
                continue
            if self.actif:
                if ligne.startswith("Shadow bytes around"):
                    self.muet = True
                cadre = re.match(r"\s+#\d+ ", ligne)
                if self.muet or ligne.startswith(("==", "SUMMARY")) or (cadre and self.dossier not in ligne):
                    continue
                ligne = re.sub(r"(\s+)#\d+ 0x\w+ in ", r"\1→ ", ligne)
            elif re.match(r"=+$", ligne):
                continue
            garde.append(ligne.replace(self.dossier + "/", ""))
        return "".join(garde)


# --- Explications en français -------------------------------------------------

INDICES = [
    (r"expected ';'", "Il manque un point-virgule, souvent à la fin de la ligne précédente."),
    (r"expected '\}'|extraneous closing brace", "Accolades mal appariées : compte les { et les }."),
    (r"use of undeclared identifier|no member named '\w+' in namespace 'std'|no type named '\w+' in namespace 'std'",
     "Nom inconnu : faute de frappe, majuscule, std:: oublié, #include manquant, ou déclaration placée plus bas."),
    (r"cannot be narrowed", "Conversion avec perte refusée par les accolades {} : change le type ou utilise static_cast."),
    (r"undefined reference", "Erreur de liaison : la fonction est déclarée, mais sa définition est introuvable."),
    (r"multiple definition", "Erreur de liaison : la même fonction est définie deux fois (règle de définition unique)."),
    (r"redefinition of", "Ce nom est défini deux fois dans la même portée."),
    (r"no matching (function|constructor|member function)",
     "Aucune version de la fonction n'accepte ces arguments : compare leur nombre et leurs types."),
    (r"is a private member|is a protected member", "Membre privé ou protégé : passe par une fonction publique de la classe."),
    (r"const-qualified|not marked const|marked const", "Problème de const : tu modifies un objet constant, ou une fonction membre devrait être marquée const."),
    (r"abstract class", "Classe abstraite : il reste une fonction virtuelle pure à redéfinir (signature identique, const compris)."),
    (r"call to deleted|implicitly-deleted", "Copie (ou fonction) interdite : utilise une référence ou std::move."),
    (r"invalid operands to binary expression", "Cet opérateur n'existe pas pour ces types."),
    (r"file not found", "Fichier d'en-tête introuvable : vérifie le nom (ou la ligne //@ fichier correspondante)."),
]


def indice_compilation(messages):
    """Explique la première erreur reconnue."""
    for ligne in messages.split("\n"):
        if "error:" in ligne or "undefined reference" in ligne or "multiple definition" in ligne:
            for motif, aide in INDICES:
                if re.search(motif, re.sub(r"\x1b\[[0-9;]*m", "", ligne)):
                    return aide
    return ""


def message_fin(code, raison, temps, memoire):
    if raison == "temps":
        return (f"Arrêté après {temps} s de calcul : boucle infinie ? "
                f"(Sinon, ajoute en tête : //@ temps {temps * 6})")
    if raison == "sortie":
        return "Arrêté : beaucoup trop d'affichage. Boucle infinie ?"
    if raison == "attente":
        return ("Arrêté : le programme attendait sans fin. Hors écran, personne ne ferme la fenêtre, donc "
                "app.exec() ne rend jamais la main : termine par atelier::executer(app, fenetre), "
                "ou ajoute //@ fenetre pour ouvrir une vraie fenêtre.")
    conseil = "" if memoire else " Ajoute //@ memoire en tête de cellule pour localiser l'erreur."
    connus = {
        -signal.SIGSEGV: "Erreur de segmentation : accès à une adresse interdite (pointeur nul ou pendant, "
                         "indice hors limites, récursion infinie)." + conseil,
        -signal.SIGABRT: "Programme interrompu par abort() : exception non attrapée, assert faux ou mémoire corrompue.",
        -signal.SIGFPE: "Erreur arithmétique : division entière par zéro.",
        -signal.SIGILL: "Instruction illégale : comportement indéfini (par exemple une fonction qui oublie son return).",
        -signal.SIGTRAP: "Programme interrompu : comportement indéfini détecté.",
    }
    if code in connus:
        return connus[code]
    if code < 0:
        return f"Programme tué par le signal {-code}."
    return f"Le programme a renvoyé {code} (0 = succès)." if code else ""


# --- Vérification des exercices -----------------------------------------------

def _simplifier(texte):
    texte = unicodedata.normalize("NFKD", texte.casefold())
    return re.findall(r"[^\W_]+", "".join(c for c in texte if not unicodedata.combining(c)))


def _nombres(texte):
    return [float(n) for n in re.findall(r"(?<![\w.])-?\d+(?:\.\d+)?", texte)]


def _sous_suite(petite, grande):
    reste = iter(grande)
    return all(any(abs(a - b) <= 1e-4 * max(1, abs(a)) for b in reste) for a in petite)


def comparer(obtenu, attendu):
    """"identique", "valeurs" (mêmes nombres, texte différent) ou "different"."""
    if "\n".join(l.rstrip() for l in obtenu.strip().split("\n")) == \
       "\n".join(l.rstrip() for l in attendu.strip().split("\n")):
        return "identique"
    a, b = _nombres(obtenu), _nombres(attendu)
    if not b:
        return "identique" if _simplifier(obtenu) == _simplifier(attendu) else "different"
    if _simplifier(obtenu) == _simplifier(attendu) and a == b:
        return "identique"
    if a and (_sous_suite(b, a) or (len(a) >= 0.7 * len(b) and _sous_suite(a, b))):
        return "valeurs"
    return "different"


def dossier_temporaire():
    return Path(tempfile.mkdtemp(prefix="cellule-cpp-"))
