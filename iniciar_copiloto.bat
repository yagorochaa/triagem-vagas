@echo off
chcp 65001 >nul
title Copiloto de Vagas TI
cd /d "%~dp0"

echo ==================================================
echo   Copiloto Inteligente de Candidaturas em TI
echo ==================================================
echo.

netstat -ano | findstr ":8000 " | findstr "LISTENING" >nul
if not errorlevel 1 goto api_ativa

echo [1/2] Iniciando API local para extensao do navegador - porta 8000...
start "Copiloto API FastAPI" /d "%~dp0" /min python -m uvicorn api:app --host 127.0.0.1 --port 8000
goto iniciar_ui

:api_ativa
echo [1/2] API local na porta 8000 ja esta ativa.

:iniciar_ui
echo [2/2] Iniciando painel Streamlit em http://localhost:8501 ...
echo       Para encerrar, feche esta janela ou pressione Ctrl+C.
echo.
python -m streamlit run app.py
if errorlevel 1 goto erro
goto fim

:erro
echo.
echo [ERRO] Nao foi possivel iniciar o painel. Pressione qualquer tecla para fechar.
pause >nul

:fim
