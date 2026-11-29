@echo off
rem Kaynak koddan calistirir (Python 3.12 + requirements.txt gerekir).
rem Oyuncular icin: Releases kismindaki zip'teki ROBRUN_Turkce_Ceviri.exe
start "" pythonw "%~dp0cevirmen\cevirmen.py"
