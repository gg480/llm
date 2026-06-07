@echo off
chcp 65001 >nul
title LLM-Router Launcher
powershell -ExecutionPolicy Bypass -File "%~dp0scripts\start.ps1" -Mode %1

if "%1"=="" (
    echo.
    echo Usage: llm-router.bat [mode]
    echo   (default)   Full mode: Ollama + LiteLLM + Backend
    echo   lite       Backend API only
    echo   web        Ollama + Backend (no LiteLLM)
    echo.
    echo Access dashboard: http://localhost:9433
)
pause
