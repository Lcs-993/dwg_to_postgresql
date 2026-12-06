@echo off
cd /d %~dp0

:: Ativa o ambiente virtual
call venv\Scripts\activate.bat

:: Executa o pipeline
python -m src.main

:: Mantém a janela aberta para você ver o resultado
pause