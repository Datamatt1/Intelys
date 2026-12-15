@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3.11 -m venv .venv
    if errorlevel 1 py -3 -m venv .venv
    if errorlevel 1 python -m venv .venv
    if errorlevel 1 goto erreur
)
if not exist ".venv\intelys_client_installe" (
    echo Installation des bibliotheques de l'application...
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 goto erreur
    echo OK>".venv\intelys_client_installe"
)
".venv\Scripts\python.exe" -m streamlit run "interface\streamlit.py" --server.address localhost
if errorlevel 1 goto erreur
exit /b 0
:erreur
echo Une erreur est survenue. Verifiez Python et votre connexion Internet.
pause
exit /b 1
