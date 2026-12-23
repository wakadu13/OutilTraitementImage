"""Convertit tutoriel-cpp.zip en notebooks pour le noyau « C++20 (programmes) ».

A lancer dans l'environnement pixi de TD1_cpp (Linux / WSL) :
    python generer.py <tutoriel-cpp.zip> <dossier de sortie> [--force]

Sans --force, un notebook existant n'est jamais écrasé (il contient tes réponses).
En revanche, les indices (indices.txt) et les cellules de bilan sont ajoutés ou mis à jour
dans tous les notebooks, sans toucher aux autres cellules.
Les sorties de référence (corriges.json) sont calculées en exécutant les corrigés.

Les chapitres ajoutés au tutoriel d'origine (29 et suivants) sont dans outils/chapitres/*.md, au même
format que ceux du zip. Deux possibilités en plus :
- un programme peut commencer par //@ bibliotheque sqlite (ou qt, opencv) ;
- un bloc précédé d'une ligne « 📄 **`nom.hpp`** ... » est un en-tête fourni : il est écrit à côté des
  notebooks, et les programmes l'incluent directement (#include "nom.hpp").
"""
import hashlib
import json
import pickle
import re
import shutil
import sys
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import nbformat
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

ICI = Path(__file__).resolve().parent
NOYAU = ICI / "jupyter/kernels/cpp20-programmes"
CHAPITRES = ICI / "chapitres"
FOURNIS = {}  # en-têtes fournis à côté des notebooks : {nom: contenu}
sys.path.insert(0, str(NOYAU))
import moteur  # noqa: E402

# Saisies de test des exercices qui lisent le clavier (un essai par élément).
SAISIES = {
    "1.3": ["7"], "1.4": ["3 8"], "1.5": ["3725", "59"], "1.6": ["10 12 15"], "1.7": ["4.5\n2"],
    "1.9": ["1.5"], "1.10": ["472", "905"], "2.5": ["6\n7"], "2.6": ["6\n7"],
    "4.4": ["12", "-7"], "4.5": ["g"], "4.9": ["100"], "5.4": ["25\nJean Dupont"],
    "5.6": ["Jean Dupont\nAda Lovelace", "Zoé\nLéa"], "5.9": ["le petit chat dort\nt"],
    "8.3": ["7"], "8.8": ["3 * 4", "5 / 0", "2 ? 3"], "9.3": ["12\n15\n9\n-1"],
    "9.4": ["abc\n2.5\n4"], "9.5": ["x\n*abc"], "9.8": ["1\nabc\n9\n4"], "13.3": ["3/4\n2/5"],
    "16.3": ["3\n10\n20\n30"], "19.3": ["3\nZoé\nAlex\nSam"],
    "20.2": ["6 * 7", "1 / 0", "1 ? 2"], "27.3": ["6 8\n1 0\n0 1"],
}
# Le jeu dépend du hasard : il se joue, il ne se vérifie pas.
SANS_VERIFICATION = {"8.11"}
# Lignes spéciales nécessaires à certains exercices.
REGLAGES = {"18.7": "//@ options -O2\n", "20.8": "//@ arguments somme 4 8 15\n"}

INSTALLATION = """## 0.6 Tes outils (Windows + WSL + Jupyter)

> Section adaptée à ton installation (l'original décrivait macOS).

Tout est déjà prêt : `lancer_jupyter.bat`, à la racine du projet, démarre JupyterLab dans Ubuntu (WSL) avec `clang++`, CMake et Ninja.

Dans ces notebooks, **une cellule = un programme complet**, compilé puis exécuté comme dans un terminal. Pour travailler avec de vrais fichiers, ouvre un terminal dans JupyterLab (`File > New > Terminal`) : `clang++`, `cmake` et `ninja` y sont disponibles.

Pour VS Code, installe l'extension **WSL**, ouvre le dossier depuis Ubuntu (`code .`), puis ajoute **clangd** et **CMake Tools**.

"""

# Adaptations de macOS vers Windows + WSL : (chapitre, ancien, nouveau).
ADAPTATIONS = [
    ("00", "Ton Mac à puce Apple utilise le jeu d'instructions **ARM64** ; un PC classique utilise **x86-64**.",
     "Ton PC utilise le jeu d'instructions **x86-64** ; un Mac à puce Apple utilise **ARM64**."),
    ("00", "Lance `xcode-select --install`.", "Passe par `lancer_jupyter.bat`, qui active l'environnement."),
    ("00", "Undefined symbols for architecture arm64 »**", "undefined reference to … »**"),
    ("00", "« Undefined symbols for architecture arm64 » ou « undefined reference »", "« undefined reference to … »"),
    ("00", "Undefined symbols for architecture arm64: \"dessinerCarte()\"", "undefined reference to `dessinerCarte()`"),
    ("00", "`Cmd+Shift+P`", "`Ctrl+Shift+P`"),
    ("00", "Sur un Mac à puce Apple, la version", "La version"),
    ("01", "(`Cmd+/` dans VS Code)", "(`Ctrl+/`, dans Jupyter comme dans VS Code)"),
    ("01", "`Shift+Option+F`", "`Shift+Alt+F`"),
    ("02", "Undefined symbols for architecture arm64: \"lireEntier()\", \"afficherResultat(int)\"",
     "undefined reference to 'lireEntier()'` et `undefined reference to 'afficherResultat(int)'"),
    ("02", "Undefined symbols: \"lireEntier()\"", "undefined reference to 'lireEntier()'"),
    ("02", "duplicate symbol 'calculer(int, int)'", "multiple definition of 'calculer(int, int)'"),
    ("03", "Sur macOS, c'est **LLDB**, utilisé dans VS Code via l'extension **CodeLLDB**.",
     "Sous Linux (WSL), c'est **GDB** ou **LLDB** ; dans VS Code, l'extension **CodeLLDB** (à installer « dans WSL ») "
     "convient. Dans ces notebooks, la ligne `//@ memoire` en tête de cellule localise déjà les erreurs mémoire."),
]

REPONSE = "    // À toi de jouer !\n"


def lire_blocs(texte):
    """Découpe en ("md", texte) et ("code", langage, contenu). Les <details> restent entiers."""
    blocs, tampon, code, langage, details = [], [], None, "", 0

    def vider():
        if "".join(tampon).strip():
            blocs.append(("md", "\n".join(tampon).strip("\n")))
        tampon.clear()

    for ligne in texte.split("\n"):
        if code is None and ligne.startswith("```") and not details:
            vider()
            code, langage = [], ligne[3:].strip()
        elif code is not None:
            if ligne.startswith("```"):
                blocs.append(("code", langage, "\n".join(code)))
                code = None
            else:
                code.append(ligne)
        else:
            details += ligne.count("<details>") - ligne.count("</details>")
            tampon.append(ligne)
    vider()
    return blocs


ETIQUETTE = re.compile(r"\*\*`?([\w/]+\.(?:hpp|cpp|h))`?\*\*[^\n]*\s*$")


def assembler(fichiers, nom, code):
    """Ajoute à un main() les fichiers du même projet dont il dépend."""
    texte = re.sub(r"^// NOCHECK \((?:dépend|utilise)[^\n]*\n", "", code)
    voulus = re.findall(r"NOCHECK \(dépend de ([\w/]+\.cpp)", code)
    inclus = re.findall(r'#include "([\w/]+\.(?:hpp|h))"', code)
    utiles = []
    while inclus or voulus:
        f = (inclus or voulus).pop(0)
        if f in fichiers and f not in utiles:
            utiles.append(f)
            inclus += re.findall(r'#include "([\w/]+\.(?:hpp|h))"', fichiers[f])
            if not f.endswith(".cpp"):
                voulus.append(re.sub(r"\.\w+$", ".cpp", f))
    if not utiles:
        return None
    utiles.sort(key=lambda f: f.endswith(".cpp"))
    parties = [f"//@ fichier {f}\n{fichiers[f].strip()}\n" for f in utiles]
    return "\n".join(parties + [f"//@ fichier {nom}\n{texte.strip()}"])


def est_raylib(code):
    return bool(re.search(r"raylib|raymath|\b(Draw|Is(Key|Mouse)|Get(Frame|Screen|Random))\w*\(|\bInitWindow\(", code))


def programmes(blocs):
    """Programmes exécutables d'une suite de blocs (pour les corrigés)."""
    fichiers, precedents, resultat = {}, "", []
    for bloc in blocs:
        if bloc[0] == "md":
            precedents = bloc[1]
            continue
        _, langage, code = bloc
        m = ETIQUETTE.search(precedents)
        precedents = ""
        if langage != "cpp":
            continue
        if m:
            fichiers[m[1]] = code
        if moteur.a_un_main(code) and not est_raylib(code):
            resultat.append(assembler(fichiers, m[1] if m else "main.cpp", code) or code)
    return resultat


class Essais:
    """Compile et exécute des cellules, avec un cache sur disque."""

    def __init__(self, cache):
        self.fichier, self.cache, self.inclure = cache, {}, None
        if cache.exists():
            self.cache = pickle.loads(cache.read_bytes())

    @staticmethod
    def _cle(code, entree):
        fournis = sorted((n, c) for n, c in FOURNIS.items() if f'"{n}"' in code)  # le résultat en dépend
        return hashlib.sha256(repr((code, entree, *fournis)).encode()).hexdigest()

    def _un(self, tache):
        code, entree = tache
        cle = self._cle(code, entree)
        if cle in self.cache:
            return
        dossier = moteur.dossier_temporaire()
        try:
            c = moteur.analyser(code)
            ok, messages, executable = moteur.construire(c, dossier, inclure=self.inclure)
            r = {"compile": ok, "messages": messages, "executable": executable, "sortie": "", "code": 0,
                 "raison": "", "erreurs": "", "stable": True}
            if ok and executable:
                cwd = dossier / "cwd"
                cwd.mkdir()
                sorties = []
                for _ in range(2):  # deux fois : repère le hasard, les adresses, les durées
                    err = []
                    r["code"], s, r["raison"] = moteur.executer(
                        dossier, cwd, entree or "", c.temps, c.memoire,
                        lambda f, t: err.append(t) if f == "stderr" else None,
                        arguments=c.arguments, qt="qt" in c.bibliotheques)
                    sorties.append(s)
                    r["erreurs"] = "".join(err)
                r["sortie"], r["stable"] = sorties[0], sorties[0] == sorties[1]
            self.cache[cle] = r
        finally:
            shutil.rmtree(dossier, ignore_errors=True)

    def tout(self, taches):
        with ThreadPoolExecutor(8) as ex:
            list(ex.map(self._un, taches))
        self.fichier.write_bytes(pickle.dumps(self.cache))

    def __contains__(self, tache):
        return self._cle(*tache) in self.cache

    def __getitem__(self, tache):
        return self.cache[self._cle(*tache)]


def md(cellules, texte):
    if not texte.strip():
        return
    if cellules and cellules[-1].cell_type == "markdown" and not cellules[-1].metadata.get("fixe"):
        cellules[-1].source += "\n\n" + texte.strip("\n")
    else:
        cellules.append(new_markdown_cell(texte.strip("\n")))


def cloture(langage, code):
    return f"```{langage}\n{code}\n```"


def directives(code):
    """Active les sanitizers sur les exemples de comportement indéfini."""
    if re.match(r"// ERREUR[^\n]*comportement indéfini", code) or "ERREUR LOGIQUE : comportement" in code:
        return "//@ memoire\n" + code
    if re.search(r"#include <(expected|print|generator)>", code):
        return "//@ options -std=c++23\n" + code
    return code


def rendre(blocs, cellules, essais, taches, fichiers, verifier="", solution=None):
    """Transforme des blocs en cellules. Les programmes deviennent exécutables."""
    precedents = ""
    n_code = 0
    for bloc in blocs:
        if bloc[0] == "md":
            md(cellules, bloc[1])
            precedents = bloc[1]
            continue
        _, langage, code = bloc
        m = ETIQUETTE.search(precedents)
        fourni = m and "📄" in precedents.rstrip().rsplit("\n", 1)[-1]
        precedents = ""
        if fourni:
            FOURNIS[m[1]] = code.strip("\n") + "\n"
        elif m and langage == "cpp":
            fichiers[m[1]] = code
        source = None
        if langage == "cpp" and not est_raylib(code):
            if moteur.a_un_main(code):
                projet = assembler(fichiers, m[1] if m else "main.cpp", code)
                source = projet or directives(re.sub(r"^// NOCHECK[^\n]*\n", "", code))
            elif not re.search(r"NOCHECK|ERREUR|#pragma once", code) and not m:
                # Fragment : exécutable seulement s'il compile et affiche quelque chose.
                taches.add((code, None))
                if essais is not None:
                    r = essais[(code, None)]
                    if r["compile"] and r["sortie"].strip() and not r["code"] and not r["raison"]:
                        source = code
        if source and solution is None and "NOCHECK" in code:
            taches.add((source, None))  # extrait de leçon incomplet : reste du texte
            if essais is not None and not essais[(source, None)]["compile"]:
                source = None
        if source and solution and "#include" not in code:
            inclusions = re.findall(r"(?m)^#include <.*$", solution)
            complet = "\n".join(inclusions + ["", source])
            taches.add((complet, None))
            if essais is not None and (complet, None) in essais and essais[(complet, None)]["compile"]:
                source = complet
            else:
                source = "\n".join(inclusions + [
                    "", "// À toi : ajoute ici ce qui manque (classes, fonctions) pour que main() compile.", "", source])
        elif source and solution == "":
            taches.add((source, None))
            if essais is not None and "unknown type name" in essais[(source, None)]["messages"]:
                source = "// Colle d'abord ici les classes de l'exercice cité dans l'énoncé.\n\n" + source
        if source is None:
            md(cellules, cloture(langage, code))
            continue
        if verifier:
            source = f"//@ verifier {verifier}\n{source}"
        taches.add((source, None))
        cellules.append(new_code_cell(source))
        n_code += 1
    return n_code


def exercice(texte, cellules, essais, taches, corriges, rapport, fichiers):
    titre = texte.split("\n", 1)[0]
    numero = re.match(r"### Exercice (\S+)", titre)[1]
    i, j = texte.index("<details>"), texte.rindex("</details>") + len("</details>")
    enonce, correction, suite = texte[:i], texte[i:j], texte[j:]
    blocs_corr = lire_blocs(re.sub(r"</?details>|<summary>.*?</summary>", "", correction))
    reglage = REGLAGES.get(numero, "")
    solutions = [reglage + directives(s) for s in programmes(blocs_corr)]
    blocs = lire_blocs(enonce)
    questions = "Questions de cours" in titre
    prediction = bool(re.search(r"[Pp]rédi|Sans (compiler|exécuter)|qu'affiche", enonce))
    mains = [b for b in blocs if b[0] == "code" and b[1] == "cpp" and moteur.a_un_main(b[2]) and not est_raylib(b[2])]

    # Référence : la sortie du premier corrigé complet.
    verifiable = False
    entrees = SAISIES.get(numero, [None])
    if solutions and not questions and numero not in SANS_VERIFICATION:
        for e in entrees:
            taches.add((solutions[0], e))
        if essais is not None:
            rs = [essais[(solutions[0], e)] for e in entrees]
            verifiable = all(r["compile"] and r["code"] >= 0 and not r["raison"] and r["sortie"].strip() for r in rs)
            if not verifiable:
                rapport.append(f"{numero} : corrigé non vérifiable "
                               f"({[(r['compile'], r['code'], r['raison']) for r in rs]})")
            if "std::cin" in solutions[0] and numero not in SAISIES:
                rapport.append(f"{numero} : lit std::cin sans saisie de test")
            if verifiable:
                corriges[numero] = {
                    "stable": all(r["stable"] for r in rs),
                    "essais": [{"entree": e + "\n" if e else None, "sortie": r["sortie"]}
                               for e, r in zip(entrees, rs)]}
    balise = numero if verifiable else ""

    if prediction and mains:
        rendre(blocs, cellules, essais, taches, fichiers, solution=(solutions or [""])[0])
        # La prédiction s'écrit avant d'exécuter : la case passe devant le programme.
        k = next(k for k in range(len(cellules) - 1, -1, -1) if cellules[k].cell_type == "code")
        while k > 0 and cellules[k - 1].cell_type == "code":
            k -= 1
        cellules.insert(k, new_markdown_cell(
            "✍️ **Ma prédiction** (double-clique pour écrire, *avant* d'exécuter la cellule suivante) :\n\n- ",
            metadata={"fixe": True}))
    elif mains:
        rendre(blocs, cellules, essais, taches, fichiers, verifier=balise, solution=(solutions or [""])[0])
    else:
        rendre(blocs, cellules, essais, taches, fichiers)
        if questions:
            n = len(re.findall(r"(?m)^\d+\. ", enonce))
            cellules.append(new_markdown_cell(
                "✍️ **Mes réponses** (double-clique pour écrire) :\n\n" + "\n".join(f"{k}. " for k in range(1, n + 1)),
                metadata={"fixe": True}))
        elif solutions:
            cellules.append(new_code_cell(squelette(solutions[0], balise, reglage)))
        elif any(b[0] == "code" and b[1] == "cpp" and not est_raylib(b[2]) for b in blocs_corr):
            cellules.append(new_code_cell("// Ta réponse (un fragment sans main() est accepté)\n"))
        elif est_raylib(texte) or "🎮" in titre:
            cellules.append(new_markdown_cell(
                "🎮 *À faire dans un projet raylib : ce noyau n'ouvre pas de fenêtre.*", metadata={"fixe": True}))
        else:
            cellules.append(new_markdown_cell("✍️ **Ma réponse** (double-clique pour écrire) :\n\n",
                                              metadata={"fixe": True}))
    cellules.append(new_markdown_cell(correction, metadata={"fixe": True}))
    if suite.strip():
        md(cellules, suite)


def squelette(solution, balise, reglage):
    """Point de départ : les mêmes fichiers que le corrigé, vides."""
    tete = f"//@ verifier {balise}\n" if balise else ""
    tete += reglage or "".join(re.findall(r"(?m)^//@ (?:options|bibliotheque) .*\n", solution))
    vide = "#include <iostream>\n\nint main()\n{\n" + REPONSE + "\n    return 0;\n}"
    noms = re.findall(r"(?m)^//@ fichier (\S+)$", solution)
    if not noms:
        return tete + vide
    parties = []
    for nom in noms:
        if nom == noms[-1]:
            contenu = vide
        elif nom.endswith(".cpp"):
            h = re.sub(r"\.cpp$", ".hpp", nom)
            contenu = (f'#include "{h}"\n' if h in noms else "") + "// Tes définitions"
        else:
            contenu = "#pragma once\n// Tes déclarations"
        parties.append(f"//@ fichier {nom}\n{contenu}\n")
    return tete + "\n".join(parties).rstrip()


def adapter(nom, texte, rapport):
    if nom.startswith("00"):
        texte, n = re.subn(r"(?ms)^## 0\.6 .*?(?=^### Le mot « IDE »)", lambda _: INSTALLATION, texte)
        if n != 1:
            rapport.append("adaptation 0.6 non appliquée")
    for chapitre, ancien, nouveau in ADAPTATIONS:
        if nom.startswith(chapitre):
            if ancien not in texte:
                rapport.append(f"adaptation non trouvée ({chapitre}) : {ancien[:50]}")
            texte = texte.replace(ancien, nouveau)
    return re.sub(r"\]\(([\w-]+)\.md(#[^)]*)?\)",
                  lambda m: f"]({'Sommaire' if m[1] == 'README' else m[1]}.ipynb)", texte)


def chapitre(nom, texte, essais, taches, corriges, rapport):
    texte = adapter(nom, texte, rapport)
    cellules, fichiers = [], {}
    lecon, _, exos = texte.partition("\n## Exercices\n")
    for section in re.split(r"(?m)^(?=##+ )", lecon):  # une cellule Markdown par section
        if section.strip():
            if cellules:
                cellules[-1].metadata["fixe"] = True
            rendre(lire_blocs(section), cellules, essais, taches, fichiers)
    if exos:
        cellules[-1].metadata["fixe"] = True
        morceaux = re.split(r"(?m)^(?=### Exercice )", exos)
        md(cellules, "## Exercices\n\n" + morceaux[0].strip())
        for m in morceaux[1:]:
            cellules[-1].metadata["fixe"] = True
            exercice(m, cellules, essais, taches, corriges, rapport, fichiers)
    for k, c in enumerate(cellules):
        c.metadata.pop("fixe", None)
        c.id = f"{nom[:2].lower()}-{k:03d}"
        if c.cell_type == "markdown":
            c.source = re.sub(r"(?m)^---\s*$\s*\Z", "", c.source).rstrip()
    return notebook([c for c in cellules if c.source.strip()])


def notebook(cellules):
    return new_notebook(cells=cellules, metadata={
        "kernelspec": {"name": "cpp20-programmes", "display_name": "C++20 (programmes)", "language": "c++"},
        "language_info": {"name": "c++", "file_extension": ".cpp", "mimetype": "text/x-c++src"}})


EXERCICE = re.compile(r"(?m)^### Exercice (\S+)(?: — )?(.*)$")
CORRECTION = re.compile(r"\s*<details>\s*<summary>Voir la correction")


def lire_indices():
    """{numéro: [indice, ...]} depuis indices.txt (une ligne « 1.3 § indice § indice »)."""
    indices = {}
    for ligne in (ICI / "indices.txt").read_text(encoding="utf-8").splitlines():
        if ligne.strip() and not ligne.startswith("# "):
            numero, *liste = [m.strip() for m in ligne.split(" § ")]
            assert liste and numero not in indices, f"indices.txt : {ligne[:40]}"
            indices[numero] = liste
    return indices


def cellule_indices(liste):
    """Indices repliés l'un dans l'autre : il faut ouvrir le premier pour voir le deuxième."""
    texte = ""
    for k, indice in reversed(list(enumerate(liste, 1))):
        texte = f"<details>\n<summary>💡 Indice {k} sur {len(liste)}</summary>\n\n{indice}\n\n{texte}</details>\n"
    return texte.strip()


def catalogue(nom, nb, corriges, titres):
    """Liste des exercices d'un notebook fraîchement généré."""
    exercices = []
    for c in nb.cells:
        if c.cell_type == "markdown":
            for m in EXERCICE.finditer(c.source):
                titre = re.sub(r"[`*]", "", m[2]).strip()
                exercices.append({"numero": m[1], "titre": titre, "auto": False,
                                  "ancre": f"cell-id={c.id}"})
        elif exercices and f"//@ verifier {exercices[-1]['numero']}\n" in c.source:
            exercices[-1]["auto"] = corriges[exercices[-1]["numero"]]["stable"]
    return {"id": nom[:2].lstrip("0").rstrip("-") or "0", "titre": titres[nom],
            "notebook": f"{nom}.ipynb", "exercices": exercices}


def enrichir(nb, exercices, indices):
    """Place indices et bilans autour des corrections. Relançable ; ne touche à aucune autre cellule."""
    auto = {e["numero"]: e["auto"] for e in exercices}
    par_id = {c.id: c for c in nb.cells}
    cellules, numero, absents = [], None, set(auto)

    def poser(cellule):
        ancienne = par_id.get(cellule.id)
        if ancienne is None:
            cellules.append(cellule)
        elif cellule.cell_type == "markdown":
            ancienne.source = cellule.source

    for c in nb.cells:
        if c.cell_type == "markdown":
            numeros = EXERCICE.findall(c.source)
            numero = numeros[-1][0] if numeros else numero
        if not (c.cell_type == "markdown" and CORRECTION.match(c.source) and numero in absents):
            cellules.append(c)
            continue
        absents.discard(numero)
        suffixe = numero.replace(".", "-")
        poser(new_markdown_cell(cellule_indices(indices[numero]), id=f"indice-{suffixe}"))
        cellules.append(c)
        if not auto[numero]:
            poser(new_code_cell(f"//@ bilan {numero}", id=f"bilan-{suffixe}"))
    nb.cells = cellules
    return sorted(absents)


def page_progression():
    return notebook([
        new_markdown_cell("""# Ma progression

Clique dans la cellule ci-dessous puis `Maj + Entrée` pour **actualiser** le tableau. [Retour au sommaire](Sommaire.ipynb)""",
                          id="pr-000"),
        new_code_cell("//@ progression", id="pr-001"),
        new_markdown_cell("""- Les exercices avec `//@ verifier` sont notés **tout seuls** à chaque exécution. Une réussite reste acquise, même si tu relances ensuite un essai raté.
- Pour les autres, exécute la cellule `//@ bilan` placée sous la correction et réponds `o` (réussi) ou `r` (à revoir).
- Tu as ouvert la correction trop vite ? Note `//@ refaire 1.3` dans une cellule : l'exercice revient dans la liste « À refaire ». À l'inverse, `//@ fait 1.3` le valide à la main.
- Tout est enregistré dans `progression.json`, à côté des notebooks. Supprime ce fichier pour repartir de zéro.""",
                          id="pr-002"),
    ])


def sommaire(readme, chapitres, ajoutes):
    table = re.search(r"(?ms)^\| # \|.*?(?=\n\n|\Z)", readme)[0]
    table = re.sub(r"(?m) \| (État|✅) \|$", " |", table).replace("|---|---|---|", "|---|---|")
    table = re.sub(r"\.md\)", ".ipynb)", table)
    lignes = "".join(f"| {chapitres[nom]['id']} | [{chapitres[nom]['titre']}]({nom}.ipynb) |\n" for nom in ajoutes)
    table = table.replace("| A |", lignes + "| A |", 1)  # avant les annexes
    numerotes = sum(c["id"].isdigit() for c in chapitres.values())
    exercices = sum(len(c["exercices"]) for c in chapitres.values())
    return notebook([
        new_markdown_cell(f"""# Apprendre le C++ moderne : sommaire

{numerotes} chapitres, {len(chapitres) - numerotes} annexes et **{exercices} exercices corrigés**, à suivre dans l'ordre.

📊 **[Ma progression](Progression.ipynb)** : exercices réussis, à revoir, et le prochain à faire.

{table}""", id="so-000"),
        new_markdown_cell("""## Mode d'emploi

- **Une cellule = un programme complet**, avec son `main()`. `Maj + Entrée` compile (C++20, tous les avertissements) puis exécute. Les cellules sont indépendantes : tu peux les relancer dans n'importe quel ordre.
- Un fragment sans `main()` est accepté aussi : il est placé dans un `main()` automatiquement.
- `std::cin` fonctionne : un champ de saisie apparaît sous la cellule. Tape `^D` pour simuler `Ctrl+D` (fin de saisie).
- Le bouton ■ arrête un programme. Une boucle infinie est coupée au bout de 10 s de calcul.
- Les fichiers créés par tes programmes apparaissent dans `fichiers_crees/`. Les images (`.png`, `.jpg`) qu'un programme vient d'écrire s'affichent sous la cellule.

Des lignes spéciales, à placer dans la cellule, règlent le comportement :

| Ligne | Effet |
|---|---|
| `//@ verifier 1.3` | compare ta sortie à celle du corrigé (déjà écrit dans les exercices concernés) |
| `//@ entree 7 2` | envoie ce texte à `std::cin`, sans rien demander |
| `//@ memoire` | détecte les erreurs mémoire et les comportements indéfinis, avec la ligne fautive |
| `//@ options -O2 -DDEBUG` | ajoute des options de compilation |
| `//@ arguments a b` | arguments de la ligne de commande (`argv`) |
| `//@ temps 60` | augmente la limite de temps de calcul |
| `//@ bilan 1.1` | demande si tu as réussi l'exercice, et le note dans ta progression |
| `//@ fait 1.3` / `//@ refaire 1.3` | note l'exercice réussi / à revoir |
| `//@ progression` | affiche le tableau de progression |
| `//@ fichier io.hpp` | la suite de la cellule va dans ce fichier (projets à plusieurs fichiers) |
| `//@ bibliotheque sqlite` | utilise une bibliothèque de l'environnement : `sqlite`, `qt` ou `opencv` (chapitres 29 à 31 ; plusieurs noms possibles) |
| `//@ fenetre` | avec `qt` : ouvre une vraie fenêtre sur ton écran, au lieu de travailler hors écran |

Dans un exercice, la ligne `//@ verifier` utilise des saisies de test. **Enlève-la pour taper toi-même** les valeurs.

**Bloqué ?** Chaque exercice a 2 ou 3 indices repliés, du simple coup de pouce à la piste presque complète. Ouvre-les un par un, avant la correction.

## Essaie""", id="so-001"),
        new_code_cell("""#include <iostream>
#include <string>

int main()
{
    std::cout << "Ton prénom : ";
    std::string prenom{};
    std::getline(std::cin, prenom);
    std::cout << "Bonjour " << prenom << ", le noyau C++ fonctionne !\\n";
    return 0;
}""", id="so-002"),
        new_markdown_cell("Et voici `//@ memoire` sur un bug classique (l'erreur est voulue) :", id="so-003"),
        new_code_cell("""//@ memoire
#include <iostream>
#include <vector>

int main()
{
    std::vector<int> notes{12, 15, 9};
    int* premiere{&notes[0]};
    notes.push_back(18);             // le vecteur déménage en mémoire...
    std::cout << *premiere << '\\n';  // ...et le pointeur vise l'ancienne adresse
    return 0;
}""", id="so-004"),
    ])


def main():
    zip_, sortie = Path(sys.argv[1]), Path(sys.argv[2])
    force = "--force" in sys.argv
    with zipfile.ZipFile(zip_) as z:
        textes = {Path(n).stem: z.read(n).decode("utf-8") for n in sorted(z.namelist()) if n.endswith(".md")}
    readme = textes.pop("README")
    ajoutes = {f.stem: f.read_text(encoding="utf-8") for f in sorted(CHAPITRES.glob("*.md"))}
    textes = dict(sorted({**textes, **ajoutes}.items()))  # 00 ... 28, 29 ..., puis les annexes A et B
    essais = Essais(Path(tempfile.gettempdir()) / "tutoriel-cpp-essais.pickle")

    # Les décisions (fragment exécutable ?) dépendent des essais : on collecte, on teste, on écrit.
    taches = set()
    for nom, t in textes.items():
        chapitre(nom, t, None, taches, {}, [])
    essais.inclure = Path(tempfile.mkdtemp(prefix="tutoriel-cpp-fournis-"))
    for nom, contenu in FOURNIS.items():  # connus depuis le premier passage
        (essais.inclure / nom).write_text(contenu, encoding="utf-8")
    print(f"{len(taches)} essais...", flush=True)
    essais.tout(taches)
    corriges, rapport, notebooks, encore = {}, [], {}, set()
    for nom, t in textes.items():
        notebooks[nom] = chapitre(nom, t, essais, encore, corriges, rapport)
    liens = re.findall(r"\[(.*)\]\(([\w-]+)\.md\)", readme)
    liens += [(re.match(r"# (?:Chapitre \d+|Annexe \w+) : (.*)", t)[1], nom) for nom, t in ajoutes.items()]
    titres = {nom: re.sub(r"`|^Annexe : (les )?", "", titre) for titre, nom in liens}
    titres = {nom: t[0].upper() + t[1:] for nom, t in titres.items()}
    chapitres = {nom: catalogue(nom, nb, corriges, titres) for nom, nb in notebooks.items()}
    indices = lire_indices()
    connus = {e["numero"] for c in chapitres.values() for e in c["exercices"]}
    assert connus == set(indices), f"indices.txt : écarts {sorted(connus ^ set(indices))}"
    notebooks["Sommaire"] = sommaire(readme, chapitres, list(ajoutes))
    notebooks["Progression"] = page_progression()

    for nom, nb in notebooks.items():
        cible = sortie / f"{nom}.ipynb"
        garder = cible.exists() and not force
        neuf = nb
        if garder:
            nb = nbformat.read(cible, as_version=4)
        avant = nbformat.writes(nb) if garder else None
        if nom in chapitres:
            absents = enrichir(nb, chapitres[nom]["exercices"], indices)
            if absents:
                rapport.append(f"{nom} : correction introuvable, pas d'indices pour {absents}")
        elif garder:  # Sommaire, Progression : seuls les textes sont remis à jour
            textes_neufs = {c.id: c.source for c in neuf.cells if c.cell_type == "markdown"}
            for c in nb.cells:
                c.source = textes_neufs.get(c.id, c.source)
        nbformat.validate(nb)
        notebooks[nom] = nb
        if nbformat.writes(nb) != avant:
            nbformat.write(nb, cible)
            print(f"{'complété' if garder else 'écrit'} : {cible.name}")
    for nom, contenu in FOURNIS.items():
        cible = sortie / nom
        if not cible.exists() or cible.read_text(encoding="utf-8") != contenu:
            cible.write_text(contenu, encoding="utf-8")
            print(f"écrit : {nom}")
    shutil.rmtree(essais.inclure, ignore_errors=True)
    (NOYAU / "corriges.json").write_text(json.dumps(corriges, ensure_ascii=False, indent=1), encoding="utf-8")
    (NOYAU / "exercices.json").write_text(
        json.dumps(list(chapitres.values()), ensure_ascii=False, indent=1), encoding="utf-8")
    n_code = sum(c.cell_type == "code" for nb in notebooks.values() for c in nb.cells)
    print(f"{len(notebooks)} notebooks, {n_code} cellules de code, {len(corriges)} exercices vérifiables "
          f"({sum(c['stable'] for c in corriges.values())} à sortie stable)")
    print("\n".join(rapport))


if __name__ == "__main__":
    main()
