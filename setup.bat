@echo off
setlocal
cd /d "%~dp0"

echo === JH Studio - configuracao do ambiente local ===

where py >nul 2>nul
if %errorlevel%==0 (
  py -3.12 -m venv .venv 2>nul
  if errorlevel 1 py -3 -m venv .venv
) else (
  python -m venv .venv
)
if errorlevel 1 (
  echo Nao foi possivel criar o ambiente virtual. Verifique se o Python 3.12 esta instalado.
  pause
  exit /b 1
)

echo Instalando dependencias de execucao...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
  echo Falha ao instalar as dependencias.
  pause
  exit /b 1
)

echo Inicializando o banco de dados local...
".venv\Scripts\python.exe" scripts\init_db.py
if errorlevel 1 (
  echo Falha ao inicializar o banco.
  pause
  exit /b 1
)

echo.
echo Ambiente pronto. Para testes de interface e automatizados, instale tambem:
echo   .venv\Scripts\python.exe -m pip install -r requirements-dev.txt
echo.
echo Para iniciar o sistema, execute iniciar.bat ou:
echo   .venv\Scripts\python.exe run.py
echo Acesse http://127.0.0.1:5000 no navegador.
pause
endlocal
