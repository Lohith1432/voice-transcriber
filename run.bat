@echo off
rem Transcribes every audio file in input\ into transcripts\, then keeps watching for new ones.
cd /d "%~dp0"
".venv\Scripts\python.exe" transcribe.py %*
pause
