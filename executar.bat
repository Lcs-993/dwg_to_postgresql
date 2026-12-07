@echo off
chcp 65001 >nul
setlocal
cd /d %~dp0

:: Verifica se o ambiente virtual existe
if not exist "venv\Scripts\activate.bat" (
    echo [ERRO] Ambiente virtual nao encontrado em venv\
    echo        Execute: python -m venv venv
    echo        Depois: pip install -r requirements.txt
    echo.
    pause
    exit /b 1
)

:: Ativa o ambiente virtual
call venv\Scripts\activate.bat

:menu
cls
echo ============================================
echo   PIPELINE DWG - SHAPEFILE
echo ============================================
echo.
echo   1 - Processar apenas arquivos novos ou alterados
echo   2 - Reprocessar TODOS os arquivos
echo   0 - Sair
echo.
set "opcao="
set /p "opcao=Escolha uma opcao: "
echo.

if "%opcao%"=="1" goto mudancas
if "%opcao%"=="2" goto todos
if "%opcao%"=="0" goto fim

echo [AVISO] Opcao invalida. Escolha 0, 1 ou 2.
ping -n 2 127.0.0.1 >nul
goto menu

:mudancas
echo Modo: processar apenas arquivos novos ou alterados
echo.
python -m src.main
goto fim_etapa

:todos
echo Modo: reprocessar todos os arquivos (checkpoint ignorado)
echo.
python -m src.main --reprocessar
goto fim_etapa

:fim_etapa
echo.
if errorlevel 1 (
    echo [ERRO] Processamento finalizado com erros. Veja o resumo acima.
) else (
    echo [OK] Processamento finalizado.
)
echo.
pause
goto menu

:fim
endlocal
