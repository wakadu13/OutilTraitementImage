"""Progression de l'élève : enregistrement (progression.json) et tableau de bord."""
import fcntl
import html
import json
import os
import tempfile
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

ICI = Path(__file__).resolve().parent
FICHIER = Path(os.environ.get("TUTORIEL_PROGRESSION") or ICI.parents[3] / "progression.json")
REUSSI, REVOIR = "réussi", "à revoir"


def catalogue():
    """[{id, titre, notebook, exercices: [{numero, titre, ancre, auto}]}], écrit par generer.py."""
    return json.loads((ICI / "exercices.json").read_text(encoding="utf-8"))


def trouver(numero):
    for chapitre in catalogue():
        for exercice in chapitre["exercices"]:
            if exercice["numero"] == numero:
                return chapitre, exercice
    return None, None


def lire():
    if not FICHIER.exists():
        return {}
    try:
        etats = json.loads(FICHIER.read_text(encoding="utf-8"))
        if isinstance(etats, dict) and all(isinstance(e, dict) for e in etats.values()):
            return etats
    except ValueError:
        pass
    raise OSError(f"{FICHIER.name} est illisible : corrige-le ou renomme-le pour repartir de zéro.")


def noter(numero, reussi, forcer=False):
    """Enregistre un essai. Un échec n'efface une réussite que si forcer (//@ refaire)."""
    verrou = Path(tempfile.gettempdir()) / f"tutoriel-cpp-progression-{os.getuid()}.verrou"
    with open(verrou, "w") as v:  # plusieurs notebooks peuvent écrire en même temps
        fcntl.flock(v, fcntl.LOCK_EX)
        etats = lire()
        e = etats.setdefault(numero, {"etat": REVOIR, "essais": 0})
        e["essais"] = e.get("essais", 0) + (not forcer)
        e["date"] = datetime.now().isoformat(timespec="seconds")
        if reussi:
            e["etat"] = REUSSI
        elif forcer:
            e["etat"] = REVOIR
        provisoire = FICHIER.with_suffix(".json.tmp")
        provisoire.write_text(json.dumps(etats, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(provisoire, FICHIER)
    return etats


def compter(exercices, etats):
    liste = [etats.get(e["numero"], {}).get("etat") for e in exercices]
    return liste.count(REUSSI), liste.count(REVOIR)


def bilan_chapitre(numero, etats):
    chapitre, _ = trouver(numero)
    if not chapitre:
        return ""
    reussis, revoir = compter(chapitre["exercices"], etats)
    suite = f", {revoir} à revoir" if revoir else ""
    return (f"Chapitre {chapitre['id']} : **{reussis}/{len(chapitre['exercices'])}** réussis{suite} · "
            "[tableau de progression](Progression.ipynb)")


VERT, ORANGE = "#0aac23", "#fbb315"
GRIS = "var(--jp-border-color2, #c2c2c2)"
DOUX = "color:var(--jp-ui-font-color2, #666)"
CASE = ("display:inline-block;width:18px;height:18px;line-height:18px;margin:1px;border-radius:4px;"
        "font-size:12px;font-weight:bold;text-align:center;text-decoration:none;box-sizing:border-box;")
STYLES = {
    REUSSI: (CASE + f"background:{VERT};color:#fff", "✓", "réussi"),
    REVOIR: (CASE + f"background:{ORANGE};color:#0b0b0b", "↻", "à revoir"),
    None: (CASE + f"border:1px solid {GRIS}", "&nbsp;", "pas encore fait"),
}


def _lien(chapitre, exercice):
    return html.escape(f"{quote(chapitre['notebook'])}#{exercice['ancre']}")


def _case(chapitre, exercice, etats):
    e = etats.get(exercice["numero"], {})
    style, signe, mot = STYLES.get(e.get("etat"), STYLES[None])
    essais = e.get("essais", 0)
    detail = f" ({essais} essai{'s' if essais > 1 else ''})" if essais else ""
    bulle = html.escape(f"{exercice['numero']} {exercice['titre']} : {mot}{detail}")
    return f'<a href="{_lien(chapitre, exercice)}" title="{bulle}" aria-label="{bulle}" style="{style}">{signe}</a>'


def tableau():
    """(html, texte) du tableau de bord."""
    chapitres, etats = catalogue(), lire()
    tous = [(c, e) for c in chapitres for e in c["exercices"]]
    reussis, revoir = compter([e for _, e in tous], etats)
    reste = len(tous) - reussis - revoir
    part = 100 * reussis / len(tous)
    a_refaire = [(c, e) for c, e in tous if etats.get(e["numero"], {}).get("etat") == REVOIR]
    suivant = next(((c, e) for c, e in tous if e["numero"] not in etats), None)

    def ligne_lien(c, e):
        return f'<a href="{_lien(c, e)}">{html.escape(e["numero"] + " " + e["titre"])}</a>'

    h = ['<div style="max-width:900px;color:var(--jp-ui-font-color1, #111)">',
         f'<div><span style="font-size:40px;font-weight:600">{reussis}</span> '
         f'<span style="font-size:18px;{DOUX}">/ {len(tous)} exercices réussis</span></div>',
         f'<div style="height:8px;border-radius:4px;background:{GRIS};margin:8px 0">'
         f'<div style="height:8px;border-radius:4px;background:{VERT};width:{part:.2f}%"></div></div>',
         '<p>' + " &nbsp; ".join(f'<span style="{STYLES[k][0]}">{STYLES[k][1]}</span> {n} {mot}' for k, n, mot in (
             (REUSSI, reussis, "réussis"), (REVOIR, revoir, "à revoir"), (None, reste, "pas encore faits"))) + '</p>']
    if suivant:
        h.append(f"<p>▶ <b>Prochain exercice :</b> {ligne_lien(*suivant)}</p>")
    elif not a_refaire:
        h.append("<p>🏆 <b>Tout est réussi !</b></p>")
    if a_refaire:
        h.append(f'<details open><summary><b>↻ À refaire ({len(a_refaire)})</b></summary><ul>'
                 + "".join(f"<li>{ligne_lien(c, e)}</li>" for c, e in a_refaire) + "</ul></details>")
    g, d = "text-align:left;padding:4px 8px", "text-align:right;padding:4px 8px;white-space:nowrap"
    h.append(f'<table style="width:100%;font-size:13px"><thead><tr><th style="{g}">Chapitre</th>'
             f'<th style="{g}">Exercices (survole ou clique)</th><th style="{d}">Réussis</th>'
             f'<th style="{d}">À revoir</th></tr></thead><tbody>')
    texte = [f"{reussis}/{len(tous)} exercices réussis, {revoir} à revoir"]
    for c in chapitres:
        r, v = compter(c["exercices"], etats)
        n = len(c["exercices"])
        titre = f"{c['id']}. {c['titre']}"
        h.append(f'<tr><td style="{g}"><a href="{quote(c["notebook"])}">{html.escape(titre)}</a></td>'
                 f'<td style="{g};white-space:nowrap">{"".join(_case(c, e, etats) for e in c["exercices"])}</td>'
                 f'<td style="{d}">{r} / {n}</td><td style="{d}">{v or "–"}</td></tr>')
        texte.append(f"{titre} : {r}/{n} réussis, {v} à revoir")
    h.append("</tbody></table></div>")
    return "".join(h), "\n".join(texte)
