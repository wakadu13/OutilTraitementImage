#!/bin/bash
# Démarre Jupyter (noyaux C++ et Python) dans WSL et ouvre le site « Atelier » dans le navigateur.
# Appelé par lancer_jupyter.bat, à la racine du projet.
set -u
outils="$(cd "$(dirname "$0")" && pwd)"
racine="$(cd "$outils/../.." && pwd)"
pixi="$HOME/.pixi/bin/pixi"
page="atelier/"
etat="$HOME/.cache/outil-traitement-image-jupyter.url"

ouvrir() {
    if [ -n "${SANS_NAVIGATEUR:-}" ]; then return; fi
    /mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe -NoProfile -Command "Start-Process '$1'" < /dev/null
}

# Déjà lancé ? On rouvre simplement la page.
if [ -f "$etat" ]; then
    read -r base jeton < "$etat"
    if curl -fs -o /dev/null --max-time 3 "$base/api/status?token=$jeton"; then
        echo "JupyterLab tourne déjà : ouverture du navigateur."
        ouvrir "$base/$page?token=$jeton"
        exit 0
    fi
fi

if [ ! -x "$pixi" ]; then
    echo "Première utilisation : installation de pixi (https://pixi.sh)..."
    curl -fsSL https://pixi.sh/install.sh | bash || { echo "Échec : vérifie ta connexion Internet."; exit 1; }
fi
# L'environnement Linux va dans ~/.cache, à part de celui de Windows.
if ! grep -qs '^detached-environments' "$HOME/.pixi/config.toml"; then
    mkdir -p "$HOME/.pixi"
    touch "$HOME/.pixi/config.toml"
    # En tête de fichier : la clé doit rester hors de toute section [..].
    sed -i '1i detached-environments = true' "$HOME/.pixi/config.toml" 2>/dev/null
    grep -qs '^detached-environments' "$HOME/.pixi/config.toml" \
        || echo 'detached-environments = true' >> "$HOME/.pixi/config.toml"
fi

# Python du TD1 (numpy, matplotlib, scikit-image), à part de l'environnement C++.
# Installé en arrière-plan la première fois : le reste du site n'a pas à l'attendre.
python_td="$HOME/.cache/outil-traitement-image-python"
installer_python() {
    echo "Première utilisation : Python pour les TD s'installe en arrière-plan (quelques minutes)."
    rm -rf "$python_td"
    if "$pixi" run --frozen --manifest-path "$racine/TD1_cpp/pixi.toml" bash -c '
        python -m venv "$1" && "$1/bin/python" -m pip install -q --disable-pip-version-check \
            --only-binary :all: ipykernel numpy matplotlib scikit-image' _ "$python_td" 2> /dev/null
    then
        touch "$python_td/pret"
        echo "Python pour les TD : prêt. (Si le TD1 est déjà ouvert, redémarre son noyau.)"
    else
        echo "Python pour les TD : échec, nouvel essai au prochain lancement. Le reste fonctionne."
    fi
}
installation=
if [ ! -x "$python_td/bin/python" ] || [ ! -f "$python_td/pret" ]; then
    installer_python &
    installation=$!
fi

port=8888
while ss -ltnH "sport = :$port" | grep -q .; do port=$((port + 1)); done
jeton="$(od -An -tx1 -N16 /dev/urandom | tr -d ' \n')"
base="http://localhost:$port"
mkdir -p "$HOME/.cache"
(umask 077; echo "$base $jeton" > "$etat")

# Attend que le serveur réponde (le premier lancement télécharge l'environnement).
(
    for _ in $(seq 1 1800); do
        sleep 1
        if curl -fs -o /dev/null --max-time 2 "$base/api/status?token=$jeton"; then
            echo
            echo "  Prêt : $base/$page?token=$jeton"
            echo "  Laisse cette fenêtre ouverte. Ctrl+C (deux fois) pour tout arrêter."
            echo
            ouvrir "$base/$page?token=$jeton"
            exit
        fi
    done
) &
attente=$!
trap 'kill $attente $installation 2>/dev/null; rm -f "$etat"' EXIT

export JUPYTER_PATH="$outils/jupyter${JUPYTER_PATH:+:$JUPYTER_PATH}"
# Le site : outils/jupyter/atelier, activé par outils/jupyter/config.
export JUPYTER_CONFIG_PATH="$outils/jupyter/config${JUPYTER_CONFIG_PATH:+:$JUPYTER_CONFIG_PATH}"
export PYTHONPATH="$outils/jupyter${PYTHONPATH:+:$PYTHONPATH}"
export JUPYTER_TOKEN="$jeton"
echo "Démarrage de JupyterLab..."
"$pixi" run --frozen --manifest-path "$racine/TD1_cpp/pixi.toml" \
    jupyter lab --no-browser --ServerApp.root_dir="$racine" \
    --ServerApp.port="$port" --ServerApp.port_retries=0 --ServerApp.log_level=WARN
