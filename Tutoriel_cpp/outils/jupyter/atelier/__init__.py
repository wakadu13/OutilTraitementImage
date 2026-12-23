"""Extension du serveur Jupyter : le site « Atelier », sur /atelier/.

Le site lit et modifie les mêmes notebooks que JupyterLab, et exécute le code avec les mêmes
noyaux. Il n'a pas de données à lui : les réponses sont dans les .ipynb, les résultats dans
Tutoriel_cpp/progression.json.
"""
import html
import json
import os
import re
import sys
from pathlib import Path

import nbformat
from jupyter_server.base.handlers import APIHandler, JupyterHandler
from jupyter_server.utils import url_path_join
from nbconvert.filters.markdown_mistune import markdown2html_mistune
from tornado import web

ICI = Path(__file__).resolve().parent
TUTO = ICI.parents[2]
RACINE = TUTO.parent
sys.path.insert(0, str(ICI.parent / "kernels/cpp20-programmes"))
import progression  # noqa: E402

PARTIES = [
    ("Premiers pas", 0, 3),
    ("Types, opérateurs et contrôle", 4, 8),
    ("Fonctions et robustesse", 9, 11),
    ("Pointeurs, structures et classes", 12, 15),
    ("Tableaux, algorithmes et mémoire", 16, 20),
    ("Objets avancés", 21, 25),
    ("Templates, erreurs et fichiers", 26, 28),
    ("Bases de données et interfaces graphiques", 29, 31),
]
TITRE = re.compile(r"\A\s*(#{1,2} .+|### .*Exercice.*)")
EXERCICE_TUTO = re.compile(r"### Exercice (\S+)")


def nu(titre):
    """Texte d'un titre Markdown, sans sa mise en forme."""
    return re.sub(r"\s+", " ", re.sub(r"^#+ |[`*]|\b__?|__?\b", "", titre)).strip(" :")


def lire_cahier(chemin):
    nb = nbformat.read(RACINE / chemin, as_version=4)
    if any("id" not in c for c in nb.cells):  # anciens notebooks, sans identifiants de cellules
        nb.nbformat_minor = max(nb.nbformat_minor, 5)
        for i, c in enumerate(nb.cells):
            c.setdefault("id", f"cellule-{i}")
    return nb


def cahiers_td():
    """Notebooks des TD : tout dossier TD*, y compris ceux ajoutés plus tard."""
    return [f.relative_to(RACINE).as_posix() for f in sorted(RACINE.glob("TD*/*.ipynb"))]


def verifier_chemin(chemin):
    """Seuls les notebooks proposés par le site sont accessibles."""
    tuto = {f"Tutoriel_cpp/{f.name}" for f in TUTO.glob("*.ipynb")}
    if chemin not in tuto and chemin not in cahiers_td():
        raise web.HTTPError(404, f"Notebook inconnu : {chemin}")
    return chemin


def titre_etape(source):
    lignes = [l for l in source.strip().split("\n") if l.strip()]
    if not lignes:
        return "Début"
    titre = nu(lignes[0])
    if titre == "Question" and len(lignes) > 1:
        suite = nu(lignes[1])
        titre = suite if len(suite) <= 70 else suite[:68].rsplit(" ", 1)[0] + "…"
    return titre


def titre_cahier(nb):
    """Dernier titre des premières lignes : « OUTILS… / TD 1 : … » donne « TD 1 : … »."""
    tete = []
    for ligne in nb.cells[0].source.split("\n"):
        if ligne.startswith("#"):
            tete.append(nu(ligne))
        elif ligne.strip():
            break
    return tete[-1] if tete else "Sans titre"


def etapes(chemin, nb):
    """Découpe un notebook en étapes : une leçon ou un exercice par écran."""
    tuto = chemin.startswith("Tutoriel_cpp/")
    resultat = []
    for c in nb.cells:
        if not resultat or (c.cell_type == "markdown" and TITRE.match(c.source)):
            exercice = None
            titre = titre_etape(c.source) if c.cell_type == "markdown" else "Début"
            if m := EXERCICE_TUTO.match(c.source.strip()) if tuto else None:
                exercice = m[1]
            elif not tuto and re.match(r"#+ .*(Exercice \d|Question)", c.source.strip()):
                exercice = f"{chemin}#{c.id}"
            resultat.append({"id": c.id, "titre": titre, "exercice": exercice, "cellules": []})
        resultat[-1]["cellules"].append(c)
    if len(resultat) > 1 and resultat[0]["titre"] in titre_cahier(nb):
        resultat[0]["titre"] = "Introduction"
    # Un titre seul (« ## Exercices ») n'est pas une étape : il rejoint la suivante.
    for e, suivante in zip(resultat, resultat[1:]):
        if len(e["cellules"]) == 1 and "\n" not in e["cellules"][0].source.strip():
            suivante["cellules"][:0] = e["cellules"]
            e["cellules"] = []
    return [e for e in resultat if e["cellules"]]


def plan():
    """Tout ce que la page d'accueil affiche."""
    chapitres, etats = progression.catalogue(), progression.lire()

    def fiche(chemin, numero, titre, exercices):
        liste = [{"numero": n, "titre": t, "etape": i, "etat": etats.get(n, {}).get("etat")} for n, t, i in exercices]
        return {"chemin": chemin, "numero": numero, "titre": titre, "exercices": liste}

    tuto = [fiche(f"Tutoriel_cpp/{c['notebook']}", c["id"], c["titre"],
                  [(e["numero"], e["titre"], e["ancre"].removeprefix("cell-id=")) for e in c["exercices"]])
            for c in chapitres]
    parties = [{"titre": t, "cahiers": [c for c in tuto if c["numero"].isdigit() and a <= int(c["numero"]) <= b]}
               for t, a, b in PARTIES]
    parties.append({"titre": "Annexes", "cahiers": [c for c in tuto if not c["numero"].isdigit()]})

    tds = []
    for chemin in cahiers_td():
        try:
            nb = lire_cahier(chemin)
        except Exception:  # un notebook abîmé ne doit pas bloquer tout le site
            continue
        fiches = fiche(chemin, "", titre_cahier(nb), [(e["exercice"], e["titre"], e["id"])
                                                      for e in etapes(chemin, nb) if e["exercice"]])
        fiches["langage"] = "Python" if nb.metadata.get("kernelspec", {}).get("language") == "python" else "C++"
        tds.append(fiches)
    documents = [f.relative_to(RACINE).as_posix()
                 for motif in ("*.pdf", "TD*/*.pdf", "Claude outputs/*.pdf") for f in sorted(RACINE.glob(motif))]
    return {"parties": parties, "tds": tds, "documents": documents}


def rendre(source):
    return markdown2html_mistune(source)


def cellule(c):
    r = {"id": c.id, "type": c.cell_type, "source": c.source}
    if c.cell_type == "markdown":
        r["html"] = rendre(c.source)
    elif c.cell_type == "code":
        r["sorties"], r["compteur"] = c.outputs, c.execution_count
    return r


class Page(JupyterHandler):
    @web.authenticated
    def get(self):
        conf = {"base": self.base_url, "xsrf": self.xsrf_token.decode()}
        version = max(int(f.stat().st_mtime) for f in (ICI / "static").glob("*.*"))
        page = (ICI / "static/index.html").read_text(encoding="utf-8")
        page = (page.replace("{{conf}}", json.dumps(conf).replace("<", "\\u003c"))
                .replace("{{base}}", html.escape(self.base_url)).replace("{{version}}", str(version)))
        self.set_header("Cache-Control", "no-store")
        self.finish(page)


class Api(APIHandler):
    @web.authenticated
    def get(self, action):
        if action == "plan":
            return self.finish(plan())
        if action != "cahier":
            raise web.HTTPError(404)
        chemin = verifier_chemin(self.get_query_argument("chemin"))
        nb = lire_cahier(chemin)
        noyau = nb.metadata.get("kernelspec", {}).get("name", "python3")
        etats = progression.lire()
        self.finish({"chemin": chemin, "titre": titre_cahier(nb), "noyau": noyau,
                     "independant": noyau == "cpp20-programmes",  # une cellule = un programme
                     "tutoriel": chemin.startswith("Tutoriel_cpp/"),
                     "etapes": [{**e, "etat": etats.get(e["exercice"] or "", {}).get("etat"),
                                 "cellules": [cellule(c) for c in e["cellules"]]} for e in etapes(chemin, nb)]})

    @web.authenticated
    def post(self, action):
        demande = self.get_json_body() or {}
        if action == "markdown":
            return self.finish({"html": rendre(str(demande.get("source", "")))})
        if action == "noter":
            exercice, reussi = str(demande["exercice"]), bool(demande["reussi"])
            if not progression.trouver(exercice)[0]:
                chemin = verifier_chemin(exercice.partition("#")[0])
                if exercice not in {e["exercice"] for e in etapes(chemin, lire_cahier(chemin))}:
                    raise web.HTTPError(404, "Exercice inconnu")
            return self.finish(progression.noter(exercice, reussi, forcer=not reussi)[exercice])
        if action == "cellule":
            return self.finish(self._enregistrer(demande))
        raise web.HTTPError(404)

    def _enregistrer(self, demande):
        """Remplace une seule cellule : le reste du fichier est relu juste avant."""
        chemin = verifier_chemin(demande["chemin"])
        nb = lire_cahier(chemin)
        c = next((c for c in nb.cells if c.id == demande["id"]), None)
        if c is None:
            raise web.HTTPError(404, "Cette cellule n'existe plus : recharge la page.")
        c.source = str(demande["source"])
        if c.cell_type == "code" and "sorties" in demande:
            c.outputs = [nbformat.from_dict(s) for s in demande["sorties"]]
            c.execution_count = demande.get("compteur")
        nbformat.validate(nb)
        cible = RACINE / chemin
        provisoire = cible.with_name(f".{cible.name}.tmp")
        nbformat.write(nb, provisoire)
        os.replace(provisoire, cible)
        return cellule(c) if c.cell_type == "markdown" else {"id": c.id}


def _jupyter_server_extension_points():
    return [{"module": "atelier"}]


def _load_jupyter_server_extension(app):
    racine = url_path_join(app.web_app.settings["base_url"], "atelier")
    app.web_app.add_handlers(".*$", [
        (racine + "/?", Page),
        (racine + r"/api/(\w+)", Api),
        (racine + r"/static/(.*)", web.StaticFileHandler, {"path": str(ICI / "static")}),
    ])
