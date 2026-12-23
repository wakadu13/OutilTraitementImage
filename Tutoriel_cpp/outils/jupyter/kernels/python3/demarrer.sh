#!/bin/bash
# Noyau Python avec numpy, matplotlib et scikit-image (installés par lancer.sh).
env="$HOME/.cache/outil-traitement-image-python"
[ -f "$env/pret" ] && export PATH="$env/bin:$PATH"
exec python -m ipykernel_launcher -f "$1"
