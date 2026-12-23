"""Noyau Jupyter « C++20 (programmes) » : une cellule = un programme complet."""
import base64
import json
import os
import shutil
from pathlib import Path

from ipykernel.kernelapp import IPKernelApp
from ipykernel.kernelbase import Kernel

import moteur
import progression

try:
    from IPython.core.error import StdinNotImplementedError
except ImportError:
    StdinNotImplementedError = NotImplementedError

ICI = Path(__file__).resolve().parent


class NoyauCpp(Kernel):
    implementation = "cpp20-programmes"
    implementation_version = "1.0"
    banner = "C++20 : chaque cellule est un programme complet, compilé par clang++."
    language_info = {
        "name": "c++",
        "version": "20",
        "mimetype": "text/x-c++src",
        "codemirror_mode": "text/x-c++src",
        "pygments_lexer": "cpp",
        "file_extension": ".cpp",
    }

    def _ecrire(self, flux, texte):
        self.send_response(self.iopub_socket, "stream", {"name": flux, "text": texte})

    def _carte(self, markdown):
        self.send_response(self.iopub_socket, "display_data",
                           {"data": {"text/markdown": markdown, "text/plain": markdown}, "metadata": {}})

    def _ok(self):
        return {"status": "ok", "execution_count": self.execution_count, "payload": [], "user_expressions": {}}

    def _erreur(self, nom, message):
        contenu = {"ename": nom, "evalue": message, "traceback": [f"\x1b[1;31m{nom}\x1b[0m {message}".rstrip()]}
        self.send_response(self.iopub_socket, "error", contenu)
        return {"status": "error", "execution_count": self.execution_count, **contenu}

    def do_execute(self, code, silent, store_history=True, user_expressions=None, allow_stdin=False, **_):
        if not code.strip():
            return self._ok()
        self._allow_stdin = allow_stdin  # exigé par raw_input
        dossier = moteur.dossier_temporaire()
        try:
            return self._lancer(code, dossier, allow_stdin)
        except moteur.ErreurCellule as e:
            return self._erreur("Directive", str(e))
        except KeyboardInterrupt:
            return self._erreur("Interrompu", "Programme arrêté à ta demande.")
        finally:
            shutil.rmtree(dossier, ignore_errors=True)

    def _lancer(self, code, dossier, allow_stdin):
        cellule = moteur.analyser(code)
        if cellule.notes or cellule.progression:
            self._progression(cellule, allow_stdin)
            if not moteur.sans_commentaires("".join(cellule.fichiers.values())).strip():
                return self._ok()
        if not cellule.fichiers:
            return self._ok()
        # Les en-têtes rangés à côté du notebook (TD) s'incluent directement : #include "utilitaires.hpp"
        ok, messages, executable = moteur.construire(cellule, dossier, inclure=os.getcwd())
        if messages:
            self._ecrire("stderr", messages)
        if not ok:
            self._noter(cellule, code, False)
            aide = moteur.indice_compilation(messages)
            return self._erreur("Compilation impossible.", ("💡 " + aide) if aide else "Commence par la première erreur.")
        if not executable:
            self._ecrire("stdout", "✔ Compile. Pas de main() : rien à exécuter.\n")
            return self._ok()

        # Les fichiers créés par les programmes sont visibles à côté des notebooks.
        cwd = Path(os.getcwd()) / "fichiers_crees"
        cwd.mkdir(exist_ok=True)
        images = moteur.images_du_dossier(cwd)
        try:
            return self._executer(cellule, code, dossier, cwd, allow_stdin)
        finally:
            self._montrer_images(cwd, images)

    def _montrer_images(self, cwd, avant):
        """Affiche sous la cellule les images que le programme vient d'écrire (cv::imwrite, QPixmap::save...)."""
        nouvelles = moteur.images_nouvelles(cwd, avant)
        for f in nouvelles[:moteur.IMAGES_MAX]:
            try:
                if f.stat().st_size > moteur.IMAGE_OCTETS_MAX:
                    self._ecrire("stderr", f"{f.name} : image trop lourde pour être affichée ici.\n")
                    continue
                donnees = base64.b64encode(f.read_bytes()).decode("ascii")
            except OSError:
                continue
            mime = "image/png" if f.suffix.lower() == ".png" else "image/jpeg"
            self.send_response(self.iopub_socket, "display_data", {
                "data": {mime: donnees, "text/plain": f.name}, "metadata": {"atelier": {"titre": f.name}}})
        if len(nouvelles) > moteur.IMAGES_MAX:
            self._ecrire("stdout", f"({len(nouvelles) - moteur.IMAGES_MAX} autres images dans fichiers_crees/)\n")

    def _executer(self, cellule, code, dossier, cwd, allow_stdin):
        if cellule.verifier:
            return self._verifier(cellule, code, dossier, cwd)
        if cellule.fenetre:
            self._ecrire("stdout", "🪟 Une fenêtre s'ouvre sur ton écran : ferme-la (ou clique ■ Arrêter) pour terminer.\n")

        def demander():
            if not allow_stdin:
                self._ecrire("stderr", "\n(saisie impossible ici : utilise //@ entree ...)\n")
                return None
            try:
                ligne = self.raw_input("std::cin ← ")
            except (StdinNotImplementedError, EOFError):
                return None
            if ligne.strip() == "^D":  # équivalent de Ctrl+D dans un terminal
                self._ecrire("stdout", "^D\n")
                return None
            self._ecrire("stdout", ligne + "\n")  # comme l'écho d'un terminal
            return ligne

        entree = "\n".join(cellule.entree) + "\n" if cellule.entree else None
        retour, _, raison = moteur.executer(dossier, cwd, entree, cellule.temps, cellule.memoire,
                                            self._ecrire, demander, cellule.arguments,
                                            qt="qt" in cellule.bibliotheques, fenetre=cellule.fenetre)
        message = moteur.message_fin(retour, raison, cellule.temps, cellule.memoire)
        if raison or retour < 0:
            return self._erreur("Arrêt anormal.", message)
        if message:
            self._ecrire("stderr", f"\n{message}\n")
        return self._ok()

    def _progression(self, cellule, allow_stdin):
        for _, numero in cellule.notes:
            if not progression.trouver(numero)[0]:
                raise moteur.ErreurCellule(f"Exercice inconnu : {numero}")
        try:
            for mot, numero in cellule.notes:
                if mot == "bilan":
                    mot = self._demander_bilan(numero, allow_stdin)
                    if not mot:
                        self._carte(f"Exercice {numero} : rien de noté.")
                        continue
                etats = progression.noter(numero, mot == "fait", forcer=mot == "refaire")
                etat = "✅ noté **réussi**" if mot == "fait" else "🔁 noté **à revoir**"
                self._carte(f"Exercice {numero} {etat}. {progression.bilan_chapitre(numero, etats)}")
            if cellule.progression:
                page, texte = progression.tableau()
                self.send_response(self.iopub_socket, "display_data",
                                   {"data": {"text/html": page, "text/plain": texte}, "metadata": {}})
        except OSError as e:
            self._ecrire("stderr", f"Progression : {e}\n")

    def _demander_bilan(self, numero, allow_stdin):
        if allow_stdin:
            try:
                reponse = self.raw_input(f"Exercice {numero} réussi ? o = oui, r = à revoir, Entrée = plus tard : ")
            except (StdinNotImplementedError, EOFError):
                return None
            return {"o": "fait", "r": "refaire", "n": "refaire"}.get(reponse.strip().lower()[:1])
        return None

    def _noter(self, cellule, code, reussi):
        """Enregistre le résultat d'une vérification, sans jamais gêner la cellule."""
        numero = cellule.verifier
        if not numero or (not reussi and "// À toi de jouer !" in code):  # squelette pas encore rempli
            return
        try:
            if progression.trouver(numero)[0]:
                self._carte(progression.bilan_chapitre(numero, progression.noter(numero, reussi)))
        except OSError as e:
            self._ecrire("stderr", f"Progression non enregistrée : {e}\n")

    def _verifier(self, cellule, code, dossier, cwd):
        corriges = json.loads((ICI / "corriges.json").read_text(encoding="utf-8"))
        corrige = corriges.get(cellule.verifier)
        essais = corrige["essais"] if corrige else [{"entree": None, "sortie": None}]
        verdicts = []
        for essai in essais:
            if essai["entree"]:
                self._ecrire("stdout", "⌨  Saisie de test : " + " ⏎ ".join(essai["entree"].strip().split("\n")) + "\n")
            retour, sortie, raison = moteur.executer(
                dossier, cwd, essai["entree"] or "", cellule.temps, cellule.memoire, self._ecrire,
                arguments=cellule.arguments, qt="qt" in cellule.bibliotheques)
            if not sortie.endswith("\n"):
                self._ecrire("stdout", "\n")
            message = moteur.message_fin(retour, raison, cellule.temps, cellule.memoire)
            if raison or retour < 0:
                self._noter(cellule, code, False)
                return self._erreur("Arrêt anormal.", message)
            if essai["sortie"] is None:
                continue
            verdict = moteur.comparer(sortie, essai["sortie"]) if corrige["stable"] else "variable"
            verdicts.append(verdict)
            if verdict != "identique":
                titre = {"valeurs": "Sortie du corrigé", "different": "Sortie attendue",
                         "variable": "Exemple de sortie du corrigé"}[verdict]
                self._carte(f"**{titre} :**\n\n```text\n{essai['sortie'].strip()}\n```")
        if not corrige:
            self._carte(f"ℹ️ Pas de vérification automatique pour l'exercice {cellule.verifier}.")
        elif "different" in verdicts:
            self._carte("❌ **Le résultat ne correspond pas.** Compare avec la sortie attendue "
                        f"(seul le texte diffère ? alors c'est bon : note-le avec `//@ fait {cellule.verifier}`).")
            self._noter(cellule, code, False)
        elif "variable" in verdicts:
            self._carte("🎲 **Résultat variable** d'une exécution à l'autre : compare toi-même avec l'exemple, "
                        "puis note ton résultat dans la cellule `//@ bilan`, sous la correction.")
        elif "valeurs" in verdicts:
            self._carte("✅ **Les bonnes valeurs y sont** ; seul le texte diffère du corrigé.")
            self._noter(cellule, code, True)
        else:
            self._carte(f"✅ **Exercice {cellule.verifier} réussi !**")
            self._noter(cellule, code, True)
        return self._ok()


if __name__ == "__main__":
    IPKernelApp.launch_instance(kernel_class=NoyauCpp)
