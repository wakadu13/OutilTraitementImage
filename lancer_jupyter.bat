@echo off
rem Double-clic : demarre le site Atelier (et JupyterLab) dans Ubuntu/WSL et ouvre le navigateur.
chcp 65001 >nul
title Atelier C++
wsl -d Ubuntu -- true >nul 2>&1
if errorlevel 1 (
    echo Ubuntu n'est pas installe dans WSL.
    echo Ouvre PowerShell en administrateur, tape :  wsl --install -d Ubuntu
    echo puis redemarre le PC et relance ce fichier.
    pause
    exit /b 1
)
wsl -d Ubuntu --cd "%~dp0." -- bash ./Tutoriel_cpp/outils/lancer.sh
if errorlevel 1 pause
