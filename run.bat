@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

title Pipeline DWG -> Shapefile

cd /d %~dp0

echo.
echo ============================================
echo  PIPELINE DWG -> SHAPEFILE (Versao 1)
echo ============================================
echo.

:: Verifica se o ambiente virtual existe
if not exist "venv\Scripts\activate.bat" (
    echo [ERRO] Ambiente virtual nao encontrado em venv\
    echo       Execute: python -m venv venv
    echo       Depois: pip install -r requirements.txt
    echo.
    pause
    exit /b 1
)

:: Verifica se o arquivo .env existe
if not exist ".env" (
    echo [AVISO] Arquivo .env nao encontrado.
    echo       Copie .env.example para .env e ajuste os caminhos.
    echo.
)

:: Ativa o ambiente virtual
echo [1/4] Ativando ambiente virtual...
call venv\Scripts\activate.bat

if errorlevel 1 (
    echo [ERRO] Falha ao ativar o ambiente virtual.
    pause
    exit /b 1
)

:: Executa o pipeline
echo [2/4] Iniciando processamento dos DWGs...
echo.
python -m src.main %*

set codigo_saida=%errorlevel%

echo.
echo [3/4] Processamento finalizado.
echo.

:: Exibe resumo do log se existir
if exist "logs\processamento.csv" (
    echo [4/4] Ultimo registro do log (processamento.csv):
    echo --------------------------------------------------
    type "logs\processamento.csv" | more /e +2
    echo --------------------------------------------------
) else (
    echo [AVISO] Nenhum log de processamento encontrado.
)

echo.
if %codigo_saida% equ 0 (
    echo SUCESSO: Pipeline concluido sem erros.
) else (
    echo ERRO: Pipeline finalizou com codigo %codigo_saida%.
)

echo.
pause
endlocal