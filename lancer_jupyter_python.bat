@echo off
rem Double-clic : ouvre le TD1 Python (environnement uv, sous Windows).
chcp 65001 >nul
title JupyterLab Python
cd /d "%~dp0"
where uv >nul 2>&1
if errorlevel 1 (
    echo uv est introuvable. Installation : https://docs.astral.sh/uv/
    pause
    exit /b 1
)
uv run jupyter lab "TD1/Session TD1.ipynb"
if errorlevel 1 pause
