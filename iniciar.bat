@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo Ambiente virtual nao encontrado. Execute setup.bat primeiro.
  pause
  exit /b 1
)

echo Inicializando o banco de dados (idempotente)...
".venv\Scripts\python.exe" scripts\init_db.py
if errorlevel 1 (
  echo Falha ao inicializar o banco.
  pause
  exit /b 1
)

echo.
echo Iniciando o JH Studio em http://127.0.0.1:5000
echo O navegador padrao abrira automaticamente quando o servidor estiver pronto.
echo Para nao abrir o navegador, defina JH_STUDIO_NO_BROWSER=1 antes de executar.
echo Feche esta janela ou pressione Ctrl+C para encerrar o servidor.
".venv\Scripts\python.exe" run.py
endlocal
