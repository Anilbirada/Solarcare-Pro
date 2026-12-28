@echo off
title SolarCare Pro Server
cd /d "%~dp0backend"
echo Starting SolarCare Pro (Backend + Mobile Web App + APK Download)...
start "" http://127.0.0.1:8000
python run.py
pause
