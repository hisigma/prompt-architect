@echo off
chcp 65001 >nul
title PROMPT-ARCHITECT
cd /d "%~dp0"
python prompt_upgrader.py %*
if errorlevel 1 pause
