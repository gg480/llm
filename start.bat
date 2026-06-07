@echo off
chcp 65001 >nul
title LLM-Router Launcher
powershell -ExecutionPolicy Bypass -File "%~dp0scripts\start.ps1" %*
pause
